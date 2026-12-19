"""LightFM WARP hybrid challenger. Fit strictly on quarters before q, then rank queries at q.

Training layout: one block per earlier quarter t. Rows are learners who chose something at t
(features from their own earlier courses only). Columns are the courses open at t (features from
the schedule and registration counts before t). LightFM's parameters live on feature tokens, not on
rows or columns, so each block can have its own columns. Fitting block by block keeps WARP's
negative sampling inside the courses that were actually open at t.
"""
from __future__ import annotations

import json
import math
import sys
import time
import warnings
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from evals.replay import metrics
from evals.replay.data import Dataset, tie_key
from evals.replay.protocol import K
from evals.replay.split import Query

from .features import CountIndex, Vocab, build_block, interactions, item_tokens, prefix_quarters, truncate, user_tokens

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / ".local" / "challenger" / "site"
CONFIG_PATH = Path(__file__).with_name("config.json")


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text())


def import_lightfm():
    """The pinned local build only. Raises if missing or if another copy would be imported."""
    if str(SITE) not in sys.path:
        sys.path.insert(0, str(SITE))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # "compiled without OpenMP": single thread, by design
        import lightfm
        from lightfm import LightFM
    want = load_config()["library"]["version"]
    if lightfm.__version__ != want or not Path(lightfm.__file__).resolve().is_relative_to(SITE.resolve()):
        raise RuntimeError(f"unexpected lightfm {lightfm.__version__} at {lightfm.__file__}")
    return LightFM


def lightfm_available() -> tuple[bool, str]:
    try:
        import_lightfm()
        return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {exc} (run python3 evals/challenger/setup_lightfm.py)"


@dataclass(frozen=True)
class PublicQuery:
    """What the challenger may see about a query: earlier courses with quarters, and candidates."""
    prefix: tuple[tuple[str, int], ...]
    candidates: tuple[str, ...]


def strip(qq: Query, view: Dataset) -> PublicQuery:
    return PublicQuery(tuple(prefix_quarters(view, qq)), qq.candidates)


def tie_expected(groups: list[list[str]], targets, k: int) -> dict:
    """Exact expected hit/recall/nDCG@k when each group of equal scores is ordered uniformly at random."""
    w = [1.0 / math.log2(i + 2) for i in range(k)]
    ideal_n = min(len(targets), k)
    if ideal_n == 0:
        return {"hit@k": 0.0, "recall@k": 0.0, "ndcg@k": 0.0}
    pos, sure_hits, exp_hits, dcg, p_none = 0, 0, 0.0, 0.0, 1.0
    for g in groups:
        if pos >= k:
            break
        size, rel = len(g), sum(1 for c in g if c in targets)
        m = min(size, k - pos)
        for i in range(pos, pos + m):
            dcg += w[i] * rel / size
        if m == size:
            sure_hits += rel
        else:
            p_none = math.comb(size - rel, m) / math.comb(size, m)
        exp_hits += m * rel / size
        pos += m
    hit = 1.0 if sure_hits else 1.0 - p_none
    return {"hit@k": hit, "recall@k": exp_hits / ideal_n, "ndcg@k": dcg / sum(w[:ideal_n])}


def blend_rank(scores: dict[str, float], prefix_courses, courses, beta: float) -> list[tuple[str, float]]:
    """Candidates by final score, ties by the replay's SHA-256 key. beta = 0 is the plain LightFM order.
    beta > 0 adds beta * (share of the learner's earlier courses in the candidate's discipline) to the
    LightFM score standardised over this query's candidates."""
    if beta:
        v = np.fromiter(scores.values(), dtype=np.float64)
        mu, sd = v.mean(), v.std() or 1.0
        hist = Counter(courses[c].discipline for c in prefix_courses)
        n = len(prefix_courses)
        scores = {c: (s - mu) / sd + beta * hist[courses[c].discipline] / n for c, s in scores.items()}
    return sorted(scores.items(), key=lambda kv: (-kv[1], tie_key(kv[0])))


class Challenger:
    def __init__(self, variant: str, cfg: dict | None = None):
        self.cfg = cfg or load_config()
        self.variant_name = variant
        self.variant = self.cfg["variants"][variant]
        self.LightFM = import_lightfm()
        self.q = None
        self.info: dict = {}

    # ---------- training ----------
    def _new_models(self):
        m = self.cfg["model"]
        return [self.LightFM(loss=m["loss"], no_components=m["no_components"],
                             learning_schedule=m["learning_schedule"], learning_rate=m["learning_rate"],
                             item_alpha=m["item_alpha"], user_alpha=m["user_alpha"],
                             max_sampled=m["max_sampled"], random_state=s) for s in self.cfg["seeds"]]

    def _train(self, blocks, epochs: int, on_epoch=None):
        uv, iv = Vocab(), Vocab()
        for b in blocks:
            for r in b.user_rows:
                uv.add(r)
            for r in b.item_rows:
                iv.add(r)
        uv.frozen = iv.frozen = True
        mats = [(interactions(b), uv.matrix(b.user_rows), iv.matrix(b.item_rows)) for b in blocks]
        models = self._new_models()
        for e in range(1, epochs + 1):
            for seed, m in zip(self.cfg["seeds"], models):
                for j in np.random.default_rng(seed * 1000 + e).permutation(len(mats)):
                    y, u, i = mats[j]
                    m.fit_partial(y, user_features=u, item_features=i, epochs=1)
            if on_epoch:
                on_epoch(e, models, uv, iv)
        return models, uv, iv

    @staticmethod
    def _scores(models, uv: Vocab, iv: Vocab, user_rows, item_rows) -> np.ndarray:
        """Mean score over seeds. Courses with identical feature rows get bit-identical scores."""
        U = uv.matrix(user_rows)
        I = iv.matrix(item_rows)
        keys = [tuple(zip(I.indices[I.indptr[r]:I.indptr[r + 1]].tolist(), I.data[I.indptr[r]:I.indptr[r + 1]].tolist()))
                for r in range(I.shape[0])]
        uniq: dict = {}
        first = [uniq.setdefault(kk, r) for r, kk in enumerate(keys)]
        reps = sorted(set(first))
        col_of = {r: j for j, r in enumerate(reps)}
        Iu = I[reps]
        S = np.zeros((U.shape[0], len(reps)), dtype=np.float64)
        for m in models:
            ub, ue = m.get_user_representations(U)
            ib, ie = m.get_item_representations(Iu)
            S += ub.astype(np.float64)[:, None] + ib.astype(np.float64)[None, :] + ue.astype(np.float64) @ ie.astype(np.float64).T
        S /= len(models)
        return S[:, [col_of[r] for r in first]]

    def fit(self, ds: Dataset, q: int) -> dict:
        t0 = time.time()
        view = truncate(ds, q)
        assert all(eq < q for evs in view.events.values() for eq in evs.values())
        counts = CountIndex(view)
        first_t = min(c.start_q for c in view.courses.values()) + 1
        blocks = [b for b in (build_block(view, counts, t, self.cfg, self.variant) for t in range(first_t, q)) if b.pos]
        if not blocks:
            raise RuntimeError("no training quarters before q")
        curve = {}
        betas = sorted(self.variant.get("blend_betas", [0.0]))
        if len(blocks) >= 2:
            val, inner = blocks[-1], blocks[:-1]
            grid = sorted(self.cfg["epoch_grid"])

            def on_epoch(e, models, uv, iv):
                if e not in grid:
                    return
                S = self._scores(models, uv, iv, val.user_rows, val.item_rows)
                col = {c: j for j, c in enumerate(val.items)}
                for beta in betas:
                    vals = []
                    for i, qq in enumerate(val.queries):
                        cands = [c for c in val.items if c not in set(qq.prefix)]
                        ranked = blend_rank({c: S[i, col[c]] for c in cands}, qq.prefix, view.courses, beta)
                        vals.append(metrics.score_ranking([c for c, _ in ranked[:K]], qq.targets, set(cands), K)["ndcg@k"])
                    curve[(e, beta)] = float(np.mean(vals))
            self._train(inner, max(grid), on_epoch)
            best = max(curve.values())
            epochs, beta = min(eb for eb, v in curve.items() if v == best)  # ties: fewer epochs, then smaller beta
            val_t = val.t
        else:
            epochs, beta, val_t = self.cfg["fallback_epochs"], 0.0, None
        self.beta = beta
        self.models, self.uv, self.iv = self._train(blocks, epochs)
        self.q, self.view, self.counts = q, view, counts
        self.items = sorted(cid for cid, c in view.courses.items() if c.is_open(q))
        self.item_rows = [item_tokens(view.courses[c], q, counts, self.cfg, self.variant["item_identity"])
                          for c in self.items]
        self.info = {
            "variant": self.variant_name, "train_quarters": [b.t for b in blocks],
            "train_rows": sum(len(b.user_rows) for b in blocks),
            "train_positives": sum(len(b.pos) for b in blocks),
            "train_masked_earlier_courses": sum(len(b.mask) for b in blocks),
            "inner_validation_quarter": val_t,
            "inner_curve_ndcg@3": {f"epochs={e},beta={b}": v for (e, b), v in curve.items()},
            "epochs": epochs, "beta": beta,
            "user_vocab": len(self.uv.index), "item_vocab": len(self.iv.index),
            "fit_seconds": round(time.time() - t0, 2),
        }
        return self.info

    # ---------- scoring ----------
    def rank(self, pqs: list[PublicQuery], k: int = K) -> tuple[list[list[str]], list[list[list[str]]]]:
        """Top-k per query (ties by the replay's SHA-256 key) and the full score-tie groups."""
        if self.q is None:
            raise RuntimeError("fit first")
        rows = [user_tokens(list(p.prefix), self.q, self.view.courses, self.cfg, self.variant["user_courses"])
                for p in pqs]
        S = self._scores(self.models, self.uv, self.iv, rows, self.item_rows)
        col = {c: j for j, c in enumerate(self.items)}
        tops, groups = [], []
        for i, p in enumerate(pqs):
            ranked = blend_rank({c: S[i, col[c]] for c in p.candidates}, [c for c, _ in p.prefix],
                                self.view.courses, self.beta)
            tops.append([c for c, _ in ranked[:k]])
            gs: list[list[str]] = []
            last = None
            for c, sc in ranked:
                if gs and sc == last:
                    gs[-1].append(c)
                elif sum(map(len, gs)) >= k:
                    break  # groups past the top k cannot change any @k metric
                else:
                    gs.append([c])
                last = sc
            groups.append(gs)
        return tops, groups

    def dropped_at_test(self) -> dict:
        return {"user": dict(self.uv.dropped), "item": dict(self.iv.dropped)}
