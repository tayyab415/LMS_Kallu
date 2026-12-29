"""A small local store. Playback writes leave the answer history alone."""
from __future__ import annotations

from contextlib import closing, contextmanager
import json
import secrets
import sqlite3

from .learner import new_record, require, topic_of


def _pack(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _parts(a):
    # Keep the fields needed to select and order attempts in columns. Optional
    # details vary between entry, practice and later questions, including old rows.
    detail = {k:v for k,v in a.items() if k not in ("lesson","kind","correct","topic","variant")}
    return a["lesson"], topic_of(a), a["kind"], a.get("variant",0), int(a["correct"]), _pack(detail)


def _load(db, token):
    row = db.execute("SELECT body FROM learners WHERE id=?", (token,)).fetchone()
    if row is None:
        return None, None
    data = json.loads(row[0])
    # Old sessions keep their original state until a successful update commits.
    if "attempts" not in data:
        data["attempts"] = [
            dict(json.loads(extra), lesson=lid, topic=topic, kind=kind, variant=variant, correct=bool(correct))
            for lid,topic,kind,variant,correct,extra in db.execute(
                "SELECT lesson,topic,kind,variant,correct,detail FROM answers "
                "WHERE learner=? ORDER BY seq", (token,))
        ]
    return row[0], data


def _store(db, token, old, data, before):
    """Write one record. before is its answers as the answers table has them now."""
    body = _pack({k:v for k,v in data.items() if k!="attempts"})
    if old is None:
        db.execute("INSERT INTO learners(id,body) VALUES (?,?)", (token,body))
    elif old != body:
        db.execute("UPDATE learners SET body=? WHERE id=?", (body,token))
    answers = data["attempts"]
    if len(answers)<len(before):
        db.execute("DELETE FROM answers WHERE learner=? AND seq>=?",(token,len(answers)))
    for i,a in enumerate(answers):
        if i>=len(before) or a!=before[i]:
            db.execute("INSERT OR REPLACE INTO answers VALUES (?,?,?,?,?,?,?,?)",
                       (token,i,*_parts(a)))


class Records:
    """One anonymous session per cookie, one short transaction per update."""

    def __init__(self, folder):
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.database = folder / "learners.sqlite3"
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS learners (id TEXT PRIMARY KEY, body TEXT NOT NULL)")
            db.execute("""CREATE TABLE IF NOT EXISTS answers (
                learner TEXT NOT NULL REFERENCES learners(id) ON DELETE CASCADE,
                seq INTEGER NOT NULL, lesson TEXT NOT NULL, topic INTEGER NOT NULL,
                kind TEXT NOT NULL, variant INTEGER NOT NULL,
                correct INTEGER NOT NULL CHECK(correct IN (0,1)), detail TEXT NOT NULL,
                PRIMARY KEY(learner,seq)
            ) WITHOUT ROWID""")
            # Teacher decisions on prepared items, live classes and who attended them.
            db.execute("CREATE TABLE IF NOT EXISTS reviews (key TEXT PRIMARY KEY, status TEXT NOT NULL, "
                       "changes TEXT NOT NULL, reason TEXT NOT NULL, at REAL NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, title TEXT NOT NULL, "
                       "course TEXT NOT NULL, start TEXT NOT NULL, minutes INTEGER NOT NULL, "
                       "provider TEXT NOT NULL, join_url TEXT NOT NULL, created REAL NOT NULL, recording TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS attendance (session TEXT NOT NULL, name TEXT NOT NULL, "
                       "student TEXT, minutes INTEGER NOT NULL, joined TEXT NOT NULL, left TEXT NOT NULL)")
            had = [c[1] for c in db.execute("PRAGMA table_info(sessions)")]
            if "owner" not in had:
                # Which browser's class a live session belongs to, as a hash of its base key.
                db.execute("ALTER TABLE sessions ADD COLUMN owner TEXT")
            if "meeting" not in had:
                # The provider's own ID for a real meeting. Empty for a placeholder link, which is
                # every class saved before real meetings existed.
                db.execute("ALTER TABLE sessions ADD COLUMN meeting TEXT")
        self.database.chmod(0o600)

    def get(self, token):
        if not token:
            return None
        with closing(sqlite3.connect(self.database)) as db, db:
            # A single snapshot of the profile and its answers. No writer reservation.
            db.execute("BEGIN")
            return _load(db,token)[1]

    @contextmanager
    def edit(self, token, *, create=False, start=False, sample=True, guard=None):
        """guard(record) runs on an existing record once the write lock is held. It may refuse.

        create makes a record that must not exist yet. start makes it only if it is missing,
        decided once the write lock is held, so two first visits at once both go through.
        """
        with closing(sqlite3.connect(self.database, timeout=5)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            old, data = _load(db,token)
            if create or start and old is None:
                require(old is None)
                data = new_record(sample)
            require(data is not None,"Refresh this page to start a new session.","session_missing")
            if guard and old is not None:
                guard(data)
            # Every answer is flat. Dismissing a review changes just its own row.
            migrated = old is not None and "attempts" not in json.loads(old)
            before = [a.copy() for a in data["attempts"]] if migrated else []
            # A row saved before epochs existed keeps the empty one its open tabs already name it
            # by. A reset or a restore gives it a real one.
            data.setdefault("epoch","" if old is not None else secrets.token_urlsafe(12))
            yield data
            _store(db, token, old, data, before)

    def replace(self, fresh, guard):
        """Put a new record in place of each of several, in one write: all of them or none.

        fresh maps each key to its new record. guard(found) is given what is saved under each
        key, None where there is no row, once the write lock is held. It may refuse, and then
        nothing changes.
        """
        with closing(sqlite3.connect(self.database, timeout=5)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            found = {token: _load(db, token) for token in fresh}
            guard({token: data for token, (old, data) in found.items()})
            for token, data in fresh.items():
                old, was = found[token]
                kept = old is not None and "attempts" not in json.loads(old)
                _store(db, token, old, data, was["attempts"] if kept else [])
