"""Build replay cases from the local OULAD cache.

Every input a method sees is computed from events with day < cutoff in the
same module run. Targets come from first opens in [cutoff, cutoff + 7).
See PROTOCOL.md (nextcourse-v1) and the data contract in README.md.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".local" / "nextcourse" / "cache"
PROTOCOL_ID = "nextcourse-v1"
CUTOFFS = tuple(range(14, 225, 14))
WINDOW = 7
PER_GROUP = 60
RELATED_N = 20
RECENT_DAYS = 7
HISTORY_CAP = 200
LESSON_SECONDS = 600


class HoldoutSealed(RuntimeError):
    pass


def load_split(split: str, *, confirm_holdout: bool = False) -> dict:
    if split not in ("dev", "final"):
        raise ValueError(split)
    if split == "final" and not confirm_holdout:
        raise HoldoutSealed("final split is sealed; pass --confirm-holdout")
    path = CACHE / f"{split}.npz"
    if not path.exists():
        raise SystemExit(f"missing {path}; run: python -m evals.nextcourse.prepare")
    z = np.load(path)
    pres = {p["pid"]: p for p in json.loads((CACHE / "presentations.json").read_text())
            if p["split"] == split}
    return {"split": split, "pres": pres, **{k: z[k] for k in z.files}}


@dataclass
class Group:
    """One (run, cutoff): shared catalogue and cohort signals."""
    run: str
    module: str
    cutoff: int
    week: int
    items: list            # item IDs in run order
    item_type: dict        # id -> activity type
    planned: dict          # id -> planned week or None
    learners: dict         # id -> distinct learners before c
    recent: dict           # id -> distinct learners in [c-7, c)
    cos: np.ndarray        # item x item cosine of pre-c opens
    index: dict            # id -> row in cos
    window_counts: dict    # LEAKY: id -> learners opening in [c, c+7); oracle only
    catalog: list = field(default_factory=list)
    cases: list = field(default_factory=list)


@dataclass
class Case:
    student: int
    run: str
    cutoff: int
    history: list          # [(item id, day)] distinct, chronological, day < c
    enrolled: list         # first-open order, day < c
    candidates: frozenset
    targets: frozenset
    state: dict


def _rank_key(run: str, cutoff: int, student: int) -> str:
    return hashlib.sha1(f"{PROTOCOL_ID}:{run}:{cutoff}:{student}".encode()).hexdigest()


def item_id(site: int) -> str:
    return f"i{int(site)}"


def build_state(history: list, enrolled: list, cutoff: int) -> dict:
    """Product contract state from observed history only (see README)."""
    acts = [{"lesson": f"{iid}/l", "type": "watch", "value": 1.0, "day": int(d)}
            for iid, d in history[-HISTORY_CAP:]]
    return {"enrolled": list(enrolled), "activity": acts, "attempts": [], "interests": [],
            "progress": {}, "routes": {}, "context": {"day": int(cutoff), "week": int(cutoff // 7)}}


def build_catalog(g: Group) -> list:
    cat = []
    nxt = g.week
    for iid in g.items:
        t = g.item_type[iid]
        w = g.planned[iid]
        skills = [t] + ([f"week-{w}"] if w is not None else [])
        row = g.cos[g.index[iid]]
        order = np.argsort(-row, kind="stable")
        related = [g.items[j] for j in order[:RELATED_N + 1]
                   if g.items[j] != iid and row[j] > 0][:RELATED_N]
        cat.append({
            "id": iid,
            "title": f"{t} {iid}",
            "description": "",
            "skills": skills,
            "lessons": [{"id": f"{iid}/l", "title": f"{t} {iid}", "skill": t,
                         "requires": [], "duration": LESSON_SECONDS}],
            "available": w is None or w <= nxt,
            "newly_available": w is not None and w == nxt,
            "signals": {"learners": int(g.learners.get(iid, 0)),
                        "recent_learners": int(g.recent.get(iid, 0)),
                        "planned_week": w, "related": related},
        })
    return cat


def iter_groups(data: dict, *, cutoffs=CUTOFFS, per_group=PER_GROUP, runs=None):
    """Yield Group objects with cases. Deterministic."""
    for pid in sorted(data["pres"]):
        meta = data["pres"][pid]
        run = f"{meta['module']}-{meta['presentation']}"
        if runs and run not in runs:
            continue
        m = data["ev_pid"] == pid
        st, si, dy = data["ev_student"][m], data["ev_site"][m], data["ev_day"][m].astype(np.int32)
        im = data["item_pid"] == pid
        sites = data["item_site"][im]
        types = data["item_type"][im]
        wf = data["item_week_from"][im]
        items = [item_id(s) for s in sites]
        index = {iid: i for i, iid in enumerate(items)}
        item_type = {iid: str(t) for iid, t in zip(items, types)}
        planned = {iid: (int(w) if w >= 0 else None) for iid, w in zip(items, wf)}
        col = np.array([index.get(item_id(s), -1) for s in si])
        keep = col >= 0
        st, si, dy, col = st[keep], si[keep], dy[keep], col[keep]
        rm = data["reg_pid"] == pid
        reg = {int(s): (int(a), int(b)) for s, a, b in
               zip(data["reg_student"][rm], data["reg_from"][rm], data["reg_to"][rm])}
        # first open day per (student, item), over the whole run: used ONLY for targets
        key = st.astype(np.int64) * len(items) + col
        order = np.lexsort((dy, key))
        k2 = key[order]
        first = np.r_[True, k2[1:] != k2[:-1]]
        f_student, f_col, f_day = st[order][first], col[order][first], dy[order][first]
        for c in cutoffs:
            if meta.get("length") and c >= meta["length"]:
                continue
            g = _group(run, meta["module"], c, items, index, item_type, planned,
                       st, col, dy, f_student, f_col, f_day, reg, per_group)
            if g.cases:
                yield g


def _group(run, module, c, items, index, item_type, planned, st, col, dy,
           f_student, f_col, f_day, reg, per_group):
    week = c // WINDOW
    before = dy < c
    b_st, b_col, b_dy = st[before], col[before], dy[before]
    n_items = len(items)
    # cohort signals, pre-c only
    pairs = np.unique(b_st.astype(np.int64) * n_items + b_col)
    p_st, p_col = pairs // n_items, pairs % n_items
    learners_arr = np.bincount(p_col, minlength=n_items)
    rec = (b_dy >= c - RECENT_DAYS)
    rpairs = np.unique(b_st[rec].astype(np.int64) * n_items + b_col[rec])
    recent_arr = np.bincount(rpairs % n_items, minlength=n_items)
    students = np.unique(p_st)
    srow = np.searchsorted(students, p_st)
    X = np.zeros((len(students), n_items), dtype=np.float32)
    X[srow, p_col] = 1.0
    co = X.T @ X
    diag = np.sqrt(np.maximum(np.diag(co), 1e-9))
    cos = co / diag[:, None] / diag[None, :]
    np.fill_diagonal(cos, 0.0)
    # LEAKY window counts, used only by the labelled oracle
    win = (f_day >= c) & (f_day < c + WINDOW)
    win_counts = np.bincount(f_col[win], minlength=n_items)
    g = Group(run=run, module=module, cutoff=c, week=week, items=items, item_type=item_type,
              planned=planned,
              learners={items[i]: int(v) for i, v in enumerate(learners_arr) if v},
              recent={items[i]: int(v) for i, v in enumerate(recent_arr) if v},
              cos=cos, index=index,
              window_counts={items[i]: int(v) for i, v in enumerate(win_counts) if v})
    targets_by = {}
    for s, ci in zip(f_student[win], f_col[win]):
        targets_by.setdefault(int(s), set()).add(items[ci])
    eligible = []
    for s in students.tolist():
        a, b = reg.get(s, (None, None))
        if a is None or a > c or b <= c or s not in targets_by:
            continue
        eligible.append(s)
    eligible.sort(key=lambda s: _rank_key(run, c, s))
    chosen = eligible[:per_group]
    if not chosen:
        return g
    g.catalog = build_catalog(g)
    avail = {it["id"] for it in g.catalog if it["available"]}
    sel = np.isin(b_st, chosen)
    hs, hc, hd = b_st[sel], b_col[sel], b_dy[sel]
    o = np.lexsort((hc, hd, hs))
    per = {}
    for s, ci, d in zip(hs[o].tolist(), hc[o].tolist(), hd[o].tolist()):
        per.setdefault(s, []).append((items[ci], d))
    for s in chosen:
        hist = list(dict.fromkeys(per.get(s, [])))  # distinct (item, day), chronological
        enrolled = list(dict.fromkeys(i for i, _ in hist))
        cands = frozenset(avail - set(enrolled))
        tg = frozenset(targets_by[s]) & cands
        if not tg:
            continue  # every new open was outside the candidate set (planned later)
        g.cases.append(Case(student=s, run=run, cutoff=c, history=hist, enrolled=enrolled,
                            candidates=cands, targets=tg,
                            state=build_state(hist, enrolled, c)))
    return g
