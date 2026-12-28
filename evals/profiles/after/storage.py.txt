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
        self.database.chmod(0o600)

    def get(self, token):
        if not token:
            return None
        with closing(sqlite3.connect(self.database)) as db, db:
            # A single snapshot of the profile and its answers. No writer reservation.
            db.execute("BEGIN")
            return _load(db,token)[1]

    @contextmanager
    def edit(self, token, *, create=False):
        with closing(sqlite3.connect(self.database, timeout=5)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            old, data = _load(db,token)
            if create:
                require(old is None)
                data = new_record()
            require(data is not None,"Refresh this page to start a new session.")
            # Every answer is flat. Dismissing a review changes just its own row.
            migrated = old is not None and "attempts" not in json.loads(old)
            before = [a.copy() for a in data["attempts"]] if migrated else []
            data.setdefault("epoch",secrets.token_urlsafe(12))
            yield data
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
