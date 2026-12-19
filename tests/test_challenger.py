"""Tests for the internal LightFM challenger (evals/challenger). Synthetic fixtures only.

Tests that need the local LightFM build skip with a message when it is missing
(build it with `python3 evals/challenger/setup_lightfm.py`).
"""
from __future__ import annotations

import copy
import csv
import hashlib
import itertools
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

from evals.challenger import features as F
from evals.challenger import run as crun
from evals.challenger.model import (SITE, Challenger, PublicQuery, blend_rank, lightfm_available, load_config,
                                    strip, tie_expected)
from evals.replay import metrics
from evals.replay.data import Dataset, load, quarter_index, quarter_label
from evals.replay.split import build_queries

ROOT = Path(__file__).resolve().parents[1]
HAVE_LFM, WHY = lightfm_available()
needs_lfm = unittest.skipUnless(HAVE_LFM, f"local LightFM build missing: {WHY}")
HEADER = ["course_id_DI", "discipline", "userid_DI", "start_time_DI", "course_start", "course_end",
          "course_length", "course_reqs", "grade_reqs"]
DISCIPLINES = ["Education", "Humanities", "Computer Science", "Business and Management"]
Q_FIRST, Q_LAST = quarter_index("2014 Q1"), quarter_index("2015 Q3")
DEV_Q = quarter_index("2015 Q1")


def make_rows(seed=7, n_users=700, mutate_from=None):
    """Synthetic registrations. Each user leans to one discipline. With mutate_from=q, every event at
    or after q is redrawn from a different generator, while every event before q stays identical."""
    rng = random.Random(seed)
    courses = {}
    for q in range(Q_FIRST, Q_LAST + 1):
        for j, d in enumerate(DISCIPLINES):
            cid = f"C{q}_{j}"
            courses[cid] = (d, q, min(q + (j % 2), Q_LAST), 28 + 7 * j, j == 3, j == 2)
    alt = random.Random(seed + 999)
    rows = []
    for u in range(n_users):
        uid = f"user{u:05d}"
        home = rng.randrange(len(DISCIPLINES))
        quarters = sorted(rng.sample(range(Q_FIRST, Q_LAST + 1), rng.randint(2, 4)))
        for q in quarters:
            # the main generator is consumed the same way in both versions, so the past is identical
            j = home if rng.random() < 0.7 else rng.randrange(len(DISCIPLINES))
            late = rng.random() < 0.6
            if mutate_from is not None and q >= mutate_from:
                j, late = alt.randrange(len(DISCIPLINES)), alt.random() < 0.6
            second = rng.random() < 0.35  # a second same-quarter choice: queries with several targets
            j2 = (j + 1 + rng.randrange(len(DISCIPLINES) - 1)) % len(DISCIPLINES)
            st = quarter_label(q) if q >= quarter_index("2015 Q1") and late else ""
            rows.append((uid, f"C{q}_{j}", st))
            if second and not (mutate_from is not None and q >= mutate_from):
                rows.append((uid, f"C{q}_{j2}", st))
            if mutate_from is not None and q >= mutate_from and alt.random() < 0.5:
                rows.append((uid, f"C{q}_{(j + 1) % len(DISCIPLINES)}", st))
    return rows, courses


def write_fixture(rows, courses) -> Path:
    path = Path(tempfile.mkdtemp()) / "fixture.csv"
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=HEADER)
        w.writeheader()
        for uid, cid, st in rows:
            d, s, e, length, creq, greq = courses[cid]
            w.writerow({"course_id_DI": cid, "discipline": d, "userid_DI": uid, "start_time_DI": st,
                        "course_start": quarter_label(s), "course_end": quarter_label(e),
                        "course_length": length, "course_reqs": int(creq), "grade_reqs": int(greq)})
    return path


def light_cfg():
    cfg = copy.deepcopy(load_config())
    cfg["seeds"] = [1, 2]
    cfg["epoch_grid"] = [1, 2, 4]
    cfg["model"]["no_components"] = 4
    return cfg


ROWS, COURSES = make_rows()
FIXTURE = write_fixture(ROWS, COURSES)
DS = load(FIXTURE)


class TestPriorOnlyFeatures(unittest.TestCase):
    def test_observed_duration_is_never_a_feature(self):
        from evals.replay.data import to_contract_course
        view=F.truncate(DS,DEV_Q)
        counts=F.CountIndex(view)
        for course in view.courses.values():
            self.assertFalse(hasattr(course, "length_days"))
            self.assertNotIn("course_length_days", to_contract_course(course))
            tokens=F.item_tokens(course,DEV_Q,counts,load_config(),True)
            self.assertFalse(any(k.startswith("len=") for k in tokens))

    def test_truncate_keeps_only_the_past(self):
        view = F.truncate(DS, DEV_Q)
        self.assertTrue(all(eq < DEV_Q for evs in view.events.values() for eq in evs.values()))
        self.assertTrue(all(c.start_q <= DEV_Q for c in view.courses.values()))
        self.assertGreater(sum(len(e) for e in view.events.values()), 0)

    def test_advance_registration_has_history_but_no_future_metadata_or_candidate(self):
        from evals.replay.data import Course
        past = Course("past","History",1,4)
        next_ = Course("next","History",3,3)
        early = Course("early","Maths",9,11,1,1)
        ds = Dataset({c.id:c for c in (past,next_,early)}, {"u":{"past":1,"early":2,"next":3}})
        view = F.truncate(ds,3)
        self.assertEqual(view.courses["early"], Course("early","Maths",4,4))
        self.assertEqual(build_queries(view,2)[0],[])
        self.assertTrue(all(not view.courses["early"].is_open(t) for t in (1,2,3)))
        target = build_queries(ds,3)[0][0]
        self.assertEqual(F.prefix_quarters(view,target),[("past",1),("early",2)])
        self.assertNotIn("early",target.candidates)
        ds.courses["early"] = Course("early","Maths",5,6,0,0)
        self.assertEqual(F.truncate(ds,3),view)

    def test_counts_only_before_t(self):
        counts = F.CountIndex(F.truncate(DS, DEV_Q))
        cid = "cn-C%d_0" % (DEV_Q - 2)
        manual = sum(1 for evs in DS.events.values() for c, eq in evs.items() if c == cid and eq < DEV_Q - 1)
        self.assertEqual(counts.before(cid, DEV_Q - 1), manual)
        self.assertEqual(counts.before("cn-C%d_0" % DEV_Q, DEV_Q), 0)

    def test_user_tokens_reject_events_at_or_after_t(self):
        with self.assertRaises(ValueError):
            F.user_tokens([("cn-C%d_0" % DEV_Q, DEV_Q)], DEV_Q, DS.courses, load_config(), True)
        with self.assertRaises(ValueError):
            F.user_tokens([], DEV_Q, DS.courses, load_config(), True)

    def test_tokens_never_carry_user_ids(self):
        cfg = load_config()
        view = F.truncate(DS, DEV_Q)
        counts = F.CountIndex(view)
        users = set(DS.events)
        block = F.build_block(view, counts, DEV_Q - 1, cfg, cfg["variants"]["hybrid"])
        self.assertTrue(block.user_rows)
        for row in block.user_rows:
            for tk in row:
                self.assertTrue(tk.startswith(F.USER_TOKEN_PREFIXES), tk)
                self.assertFalse(any(u in tk for u in users), tk)
        for row in block.item_rows:
            for tk in row:
                self.assertTrue(tk.startswith(F.ITEM_TOKEN_PREFIXES), tk)
                self.assertFalse(any(u in tk for u in users), tk)

    def test_cold_items_get_no_identity_token(self):
        cfg = load_config()
        view = F.truncate(DS, DEV_Q)
        counts = F.CountIndex(view)
        new = view.courses["cn-C%d_0" % DEV_Q]
        old = view.courses["cn-C%d_1" % (DEV_Q - 1)]  # j=1 runs two quarters, so still open at q
        self.assertFalse(any(t.startswith("id=") for t in F.item_tokens(new, DEV_Q, counts, cfg, True)))
        self.assertIn("age=0", F.item_tokens(new, DEV_Q, counts, cfg, True))
        self.assertIn("pop=<1", F.item_tokens(new, DEV_Q, counts, cfg, True))
        self.assertTrue(any(t.startswith("id=") for t in F.item_tokens(old, DEV_Q, counts, cfg, True)))
        self.assertFalse(any(t.startswith("id=") for t in F.item_tokens(old, DEV_Q, counts, cfg, False)))

    def test_vocab_drops_unseen_tokens_and_normalises(self):
        v = F.Vocab()
        v.add({"ubias": 1, "hd=a": 1})
        v.frozen = True
        m = v.matrix([{"ubias": 1.0, "hd=a": 1.0, "took=x": 1.0}])
        self.assertAlmostEqual(float(m.sum()), 1.0, places=6)
        self.assertEqual(v.dropped["took"], 1)
        with self.assertRaises(RuntimeError):
            v.add({"new": 1})

    def test_mask_entries_stay_in_positive_lookup(self):
        cfg = load_config()
        view = F.truncate(DS, DEV_Q)
        block = F.build_block(view, F.CountIndex(view), DEV_Q - 1, cfg, cfg["variants"]["hybrid"])
        self.assertTrue(block.mask, "fixture should have earlier courses still open")
        y = F.interactions(block)
        csr = y.tocsr()  # what LightFM uses for its positives lookup
        self.assertEqual(csr.nnz, len(block.pos) + len(block.mask))
        self.assertEqual(int((y.data == 0).sum()), len(block.mask))
        self.assertEqual(int((y.data == 1).sum()), len(block.pos))


class TestTies(unittest.TestCase):
    @staticmethod
    def brute(groups, targets, k):
        acc = {"hit@k": 0.0, "recall@k": 0.0, "ndcg@k": 0.0}
        perms = list(itertools.product(*[list(itertools.permutations(g)) for g in groups]))
        for p in perms:
            order = [c for g in p for c in g]
            s = metrics.score_ranking(order, frozenset(targets), set(order), k)
            for m in acc:
                acc[m] += s[m] / len(perms)
        return acc

    def test_tie_expected_matches_brute_force(self):
        rng = random.Random(3)
        for _ in range(60):
            items = [f"c{i}" for i in range(rng.randint(3, 7))]
            cuts = sorted(rng.sample(range(1, len(items)), rng.randint(0, len(items) - 1)))
            groups = [items[a:b] for a, b in zip([0] + cuts, cuts + [len(items)])]
            targets = set(rng.sample(items, rng.randint(1, 3)))
            got = tie_expected(groups, targets, 3)
            want = self.brute(groups, targets, 3)
            for m in want:
                self.assertAlmostEqual(got[m], want[m], places=9, msg=(groups, targets, m))

    def test_blend_zero_is_plain_order_and_ties_use_hash(self):
        scores = {"a": 1.0, "b": 2.0, "c": 2.0}
        ranked = [c for c, _ in blend_rank(scores, ["x"], {}, 0.0)]
        from evals.replay.data import tie_key
        self.assertEqual(ranked[0], min(["b", "c"], key=tie_key))
        self.assertEqual(ranked[-1], "a")


@needs_lfm
class TestChallenger(unittest.TestCase):
    def fit_rank(self, ds, variant="hybrid_beta1", cfg=None):
        ch = Challenger(variant, cfg or light_cfg())
        info = ch.fit(ds, DEV_Q)
        return ch, info

    def test_lightfm_is_the_pinned_local_build(self):
        import lightfm
        self.assertEqual(lightfm.__version__, load_config()["library"]["version"])
        self.assertTrue(Path(lightfm.__file__).resolve().is_relative_to(SITE.resolve()))

    def test_public_query_hides_targets(self):
        qs, _ = build_queries(DS, DEV_Q)
        p = strip(qs[0], F.truncate(DS, DEV_Q))
        self.assertEqual(set(PublicQuery.__dataclass_fields__), {"prefix", "candidates"})
        self.assertTrue(all(eq < DEV_Q for _, eq in p.prefix))

    def test_training_uses_only_quarters_before_q(self):
        _, info = self.fit_rank(DS)
        self.assertTrue(info["train_quarters"])
        self.assertTrue(all(t < DEV_Q for t in info["train_quarters"]))
        self.assertLess(info["inner_validation_quarter"], DEV_Q)

    def test_future_events_cannot_change_rankings(self):
        """Redraw every registration at or after q (targets included). Rankings must not move."""
        rows2, courses2 = make_rows(mutate_from=DEV_Q)
        ds2 = load(write_fixture(rows2, courses2))
        self.assertNotEqual(  # the future really differs
            {u: {c: q for c, q in e.items() if q >= DEV_Q} for u, e in DS.events.items()},
            {u: {c: q for c, q in e.items() if q >= DEV_Q} for u, e in ds2.events.items()})
        self.assertEqual(F.truncate(DS, DEV_Q).events, F.truncate(ds2, DEV_Q).events)  # the past is identical
        for variant in ("hybrid", "hybrid_beta1", "hybrid_blend"):
            ch1, _ = self.fit_rank(DS, variant)
            ch2, _ = self.fit_rank(ds2, variant)
            qs, _ = build_queries(DS, DEV_Q)
            pqs = [strip(q, ch1.view) for q in qs]
            self.assertEqual(pqs, [strip(q, ch2.view) for q in qs])
            self.assertEqual(ch1.rank(pqs), ch2.rank(pqs), variant)

    def test_same_feature_rows_tie_exactly(self):
        ch, _ = self.fit_rank(DS, "content")
        pq = PublicQuery(prefix=(("cn-C%d_0" % (DEV_Q - 1), DEV_Q - 1),), candidates=tuple(ch.items))
        dup = ch.items[0]
        ch.view.courses["dup-course"] = ch.view.courses[dup].__class__(
            **{**ch.view.courses[dup].__dict__, "id": "dup-course"})
        ch.items = ch.items + ["dup-course"]
        ch.item_rows = ch.item_rows + [dict(ch.item_rows[0])]
        _, groups = ch.rank([PublicQuery(pq.prefix, pq.candidates + ("dup-course",))], k=len(ch.items) + 1)
        together = [g for g in groups[0] if dup in g]
        self.assertTrue(together and "dup-course" in together[0])

    def test_deterministic_across_hash_seeds(self):
        code = ("import sys, json, hashlib; sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2]);"
                "import test_challenger as T; from evals.challenger.model import Challenger, strip;"
                "from evals.replay.split import build_queries;"
                "ch = Challenger('hybrid_beta1', T.light_cfg()); ch.fit(T.DS, T.DEV_Q);"
                "qs, _ = build_queries(T.DS, T.DEV_Q); tops, _ = ch.rank([strip(q, ch.view) for q in qs]);"
                "print(hashlib.sha256(json.dumps(tops).encode()).hexdigest())")
        outs = set()
        for h in ("1", "2"):
            env = {**os.environ, "PYTHONHASHSEED": h}
            r = subprocess.run([sys.executable, "-c", code, str(ROOT), str(ROOT / "tests")], env=env,
                               capture_output=True, text=True, timeout=300)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            outs.add(r.stdout.strip().splitlines()[-1])
        self.assertEqual(len(outs), 1)

    def test_throughput(self):
        t0 = time.time()
        ch, info = self.fit_rank(DS, "hybrid_beta1", cfg=load_config())  # full frozen config
        fit_s = time.time() - t0
        qs, _ = build_queries(DS, DEV_Q)
        pqs = [strip(q, ch.view) for q in qs] * max(1, 3000 // max(len(qs), 1))
        t1 = time.time()
        tops, _ = ch.rank(pqs)
        qps = len(pqs) / (time.time() - t1)
        self.assertLess(fit_s, 60, info)
        self.assertGreater(qps, 1000)
        self.assertTrue(all(len(t) == 3 and len(set(t)) == 3 for t in tops))
        self.assertTrue(all(set(t) <= set(p.candidates) for t, p in zip(tops, pqs)))


class TestCli(unittest.TestCase):
    def run_main(self, argv):
        err, out = StringIO(), StringIO()
        with redirect_stderr(err), redirect_stdout(out):
            code = crun.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_split_is_required(self):
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            crun.main([])

    def test_holdout_needs_confirmation(self):
        code, _, err = self.run_main(["--split", "holdout", "--data", str(FIXTURE)])
        self.assertEqual(code, 2)
        self.assertIn("refusing", err)

    def test_holdout_refuses_smoke_and_seed_override(self):
        for extra in (["--max-queries", "10"], ["--seeds", "1"]):
            code, _, _ = self.run_main(["--split", "holdout", "--confirm-holdout", "--data", str(FIXTURE)] + extra)
            self.assertEqual(code, 2, extra)

    @needs_lfm
    def test_official_holdout_needs_matching_dev_run(self):
        tmp = Path(tempfile.mkdtemp())
        with mock.patch.object(crun, "OUT_DIR", tmp / "results"), mock.patch.object(crun, "HOLDOUT_LOG", tmp / "log"):
            code, _, err = self.run_main(["--split", "holdout", "--confirm-holdout"])
        self.assertEqual(code, 2)
        self.assertIn("no official dev run", err)
        self.assertFalse((tmp / "log").exists())

    @needs_lfm
    def test_dev_run_writes_aggregates_only(self):
        tmp = Path(tempfile.mkdtemp()) / "r.json"
        with mock.patch.object(crun, "load_config", light_cfg):
            code, out, _ = self.run_main(["--split", "dev", "--data", str(FIXTURE), "--out", str(tmp)])
        self.assertEqual(code, 0)
        text = tmp.read_text()
        r = json.loads(text)
        self.assertFalse(r["run"]["official"])
        for uid in DS.events:
            self.assertNotIn(uid, text)
            self.assertNotIn(uid, out)
        for cid in DS.courses:
            self.assertNotIn(f'"{cid}"', text)
        for m in ("random", "history_discipline_new_runs", "rule_soft_history_discpop", "lightfm[hybrid_beta1]",
                  "lightfm[hybrid_beta1] tie-expected", "oracle_quarter_popularity"):
            self.assertIn(m, r["metrics"])
        self.assertEqual(r["info"]["primary"], "lightfm[hybrid_beta1]")
        self.assertIn("lightfm[hybrid_beta1] - history_discipline_new_runs", r["paired_vs_primary"])
        self.assertNotIn("lightfm[hybrid_beta1] - oracle_quarter_popularity", r["paired_vs_primary"])
        self.assertNotEqual(r["decision"]["best_nonleaky_baseline"], "oracle_quarter_popularity")


class TestIsolation(unittest.TestCase):
    def test_product_never_imports_challenger(self):
        for p in (ROOT / "learning").rglob("*.py"):
            self.assertNotIn("challenger", p.read_text(), p)

    def test_challenger_does_not_edit_replay_protocol(self):
        sha = hashlib.sha256((ROOT / "evals" / "replay" / "PROTOCOL.md").read_bytes()).hexdigest()
        from evals.replay.protocol import protocol_sha256
        self.assertEqual(sha, protocol_sha256())


if __name__ == "__main__":
    unittest.main()
