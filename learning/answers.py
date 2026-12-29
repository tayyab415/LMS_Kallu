"""How likely a learner is to get the next question on a section right.

A tree model fitted on a public benchmark of school maths answers (ASSISTments 2012-13), in a form
this app can feed: no question or skill identity, only what the learner did before. It reads past
right and wrong, when each question was shown, and how long each answer took. It does not read
hints: in the benchmark an answer after a hint is marked wrong by rule, which is not what a hint
means here. Study, numbers and limits: reports/answer-model.md.

The estimate is not checked on this app's own learners. Show it as an estimate.
"""
from __future__ import annotations

from functools import lru_cache
import json
import math
from pathlib import Path
import struct

MODEL_FILE = Path(__file__).with_name("answers-model.json")
NAN = float("nan")
# The study's column order. A name the fitted model does not list is never filled.
NAMES = (
    "item skill item_right item_seen skill_right skill_seen n rate last1 last2 last3 last4 last5 ema30 ema10 "
    "ema03 streak_right streak_wrong ability ability_ema s_n s_rate s_ema s_last s_streak_right s_streak_wrong "
    "s_ability s_steps_since i_n i_last same_skill same_item skill_run skills_seen s_last2 i_steps_since lag "
    "lag_prev s_lag i_lag sit_pos sit_elapsed sittings rows_hour rows_day s_att_hour s_win_hour s_att_day "
    "s_win_day s_att_week s_win_week hour weekday days_in lag_ema sit_rate last_time last_time_rel mean_time "
    "mean_time_rel ema_time_rel fast_wrong_share time_rel_right time_rel_wrong last_hints hint_share hint_ema "
    "bottom_share hint_first_share last_attempts mean_attempts retry_share attempts_ema last_duration "
    "mean_duration idle last_overlap s_hint_share s_mean_attempts s_mean_time_rel s_last_time_rel s_last_hints "
    "s_last_attempts item_time item_hint_rate item_attempts item_bottom_rate last_first_action").split()


@lru_cache(maxsize=1)
def model():
    found = json.loads(MODEL_FILE.read_text())
    found["columns"] = [NAMES.index(name) for name in found["names"]]
    return found


def log_seconds(ms):
    return math.log1p(min(ms, 3.6e6) / 1000.0) if ms is not None and ms >= 0 else NAN


class Tables:
    """What other learners did on each question and skill, smoothed toward their overall mean.

    rows: (item, skill, right, milliseconds or None) for every answer by other learners, in a fixed
    order. With no rows nothing is known: every question counts as unseen and of average difficulty.
    """

    def __init__(self, rows=(), weight=None):
        m = model()["prior_weight"] if weight is None else weight
        rows = list(rows)
        self.p0 = sum(r[2] for r in rows) / len(rows) if rows else model()["p0"]
        times = [(r[0], log_seconds(r[3])) for r in rows]
        times = [(item, v) for item, v in times if v == v]
        # No timed answer at all leaves every time unknown, the same as having no rows.
        self.time0 = sum(v for _, v in times) / len(times) if times else NAN
        self.item_n, self.skill_n, item_c, skill_c, time_n, time_s = {}, {}, {}, {}, {}, {}
        for item, skill, right, _ in rows:
            self.item_n[item] = self.item_n.get(item, 0.0) + 1.0
            self.skill_n[skill] = self.skill_n.get(skill, 0.0) + 1.0
            item_c[item] = item_c.get(item, 0.0) + right
            skill_c[skill] = skill_c.get(skill, 0.0) + right
        for item, v in times:
            time_n[item] = time_n.get(item, 0.0) + 1.0
            time_s[item] = time_s.get(item, 0.0) + v
        smooth = lambda total, n, prior: (total + m * prior) / (n + m)
        self.item_right = {k: smooth(item_c[k], n, self.p0) for k, n in self.item_n.items()}
        self.skill_right = {k: smooth(skill_c[k], n, self.p0) for k, n in self.skill_n.items()}
        self.item_time = {k: smooth(time_s[k], n, self.time0) for k, n in time_n.items()}
        # A question or skill nobody else has answered gets the same sum with nothing in it.
        self.unseen = (smooth(0.0, 0.0, self.p0), smooth(0.0, 0.0, self.time0)) if rows else (self.p0, NAN)

    def item(self, key):
        """Share right, answers seen and usual log seconds for a question."""
        return (self.item_right.get(key, self.unseen[0]), self.item_n.get(key, 0.0),
                self.item_time.get(key, self.unseen[1]))

    def skill(self, key):
        return self.skill_right.get(key, self.unseen[0]), self.skill_n.get(key, 0.0)


class Learner:
    """One learner's answers in time order. features() describes the question about to be shown;
    observe() records how it went. Nothing about a question's own answer reaches its features."""

    def __init__(self, tables):
        self.t = tables
        p0 = tables.p0
        self.i = 0
        self.un = self.uc = 0.0
        self.e30 = self.e10 = self.e03 = p0
        self.st_r = self.st_w = self.res = self.res_e = 0.0
        self.last = [NAN] * 5
        self.prev_skill = self.prev_item = None
        self.run = self.nsk = 0.0
        self.prev_ts = 0
        self.prev_lag = NAN
        self.sit_n = self.sit_pos = self.sit_c = 0.0
        self.sit_start = 0
        self.first_ts = None
        self.lag_e = NAN
        self.times = []
        self.skills = {}
        self.items = {}            # item -> [times answered, last result, last second, last index]
        self.l_rt = self.l_rel = NAN
        self.rt_sum = self.rt_n = self.rel_sum = self.rel_n = 0.0
        self.rel_e = NAN
        self.fastw = self.relc = self.relc_n = self.relw = self.relw_n = 0.0
        self.l_dur = NAN
        self.dur_sum = self.dur_n = 0.0
        self.prev_end = NAN

    def _skill(self, s):
        if s not in self.skills:
            self.skills[s] = dict(n=0.0, c=0.0, ema=self.t.p0, last=NAN, last2=NAN, sr=0.0, sw=0.0, res=0.0,
                                  idx=0, ts=0, rel=0.0, reln=0.0, l_rel=NAN, rows=[])
        return self.skills[s]

    def features(self, item, skill, ts, start_s):
        """ts is the whole second the question is shown, start_s the same moment with its fraction."""
        t, T = ts, self.t
        X = [NAN] * len(NAMES)
        S = self._skill(skill)
        own = self.items.get(item)
        (ite, item_n, item_time), (ste, skill_n) = T.item(item), T.skill(skill)
        X[2] = ite; X[3] = math.log1p(item_n); X[4] = ste; X[5] = math.log1p(skill_n)
        X[6] = self.un; X[7] = (self.uc + T.p0) / (self.un + 1.0)
        X[8:13] = self.last
        X[13] = self.e30; X[14] = self.e10; X[15] = self.e03; X[16] = self.st_r; X[17] = self.st_w
        if self.un > 0:
            X[18] = self.res / self.un
        X[19] = self.res_e
        X[20] = S["n"]; X[21] = (S["c"] + ste) / (S["n"] + 1.0); X[22] = S["ema"]
        X[23] = S["last"]; X[24] = S["sr"]; X[25] = S["sw"]
        if S["n"] > 0:
            X[26] = S["res"] / S["n"]; X[27] = self.i - S["idx"]
        if own:
            X[28] = own[0]; X[29] = own[1]; X[35] = self.i - own[3]
        else:
            X[28] = 0.0
        if self.un > 0:
            X[30] = 1.0 if self.prev_skill == skill else 0.0
            X[31] = 1.0 if self.prev_item == item else 0.0
        X[32] = self.run if self.prev_skill == skill else 0.0
        X[33] = self.nsk; X[34] = S["last2"]
        lag = NAN
        if self.un > 0:
            lag = math.log1p(max(t - self.prev_ts, 0))
            X[36] = lag
        X[37] = self.prev_lag
        if S["n"] > 0:
            X[38] = math.log1p(max(t - S["ts"], 0))
        if own:
            X[39] = math.log1p(max(t - own[2], 0))
        new_sitting = self.un == 0 or t - self.prev_ts > model()["sitting_seconds"]
        sit_pos = 0.0 if new_sitting else self.sit_pos
        X[40] = sit_pos; X[41] = math.log1p(max(t - (t if new_sitting else self.sit_start), 0))
        X[42] = self.sit_n + 1.0 if new_sitting else self.sit_n
        X[43] = sum(1 for v in self.times if v >= t - 3600)
        X[44] = sum(1 for v in self.times if v >= t - 86400)
        a1 = w1 = a2 = w2 = a3 = w3 = 0.0
        for steps, (rts, rc) in enumerate(reversed(S["rows"])):
            d = t - rts
            if steps >= 60 or d > 604800:
                break
            a3 += 1.0; w3 += rc
            if d <= 86400:
                a2 += 1.0; w2 += rc
            if d <= 3600:
                a1 += 1.0; w1 += rc
        X[45] = a1; X[46] = w1; X[47] = a2; X[48] = w2; X[49] = a3; X[50] = w3
        X[53] = (t - (self.first_ts if self.first_ts is not None else t)) / 86400.0
        X[54] = self.lag_e
        if sit_pos > 0:
            X[55] = (0.0 if new_sitting else self.sit_c) / sit_pos
        X[56] = self.l_rt; X[57] = self.l_rel
        if self.rt_n > 0:
            X[58] = self.rt_sum / self.rt_n
        if self.rel_n > 0:
            X[59] = self.rel_sum / self.rel_n
        X[60] = self.rel_e
        if self.un > 0:
            X[61] = self.fastw / self.un
        if self.relc_n > 0:
            X[62] = self.relc / self.relc_n
        if self.relw_n > 0:
            X[63] = self.relw / self.relw_n
        X[73] = self.l_dur
        if self.dur_n > 0:
            X[74] = self.dur_sum / self.dur_n
        if self.un > 0 and self.prev_end == self.prev_end:
            X[75] = math.log1p(min(max(start_s - self.prev_end, 0.0), 1e7))
        if S["reln"] > 0:
            X[79] = S["rel"] / S["reln"]
        X[80] = S["l_rel"]
        X[83] = item_time
        return X, (lag, new_sitting, ite, item_time)

    def observe(self, item, skill, right, ts, start_s, end_s=None, ms=None):
        """A finished answer. end_s and ms are None when the time taken was not recorded."""
        _, (lag, new_sitting, ite, item_time) = self.features(item, skill, ts, start_s)
        t, c = ts, float(right)
        S = self._skill(skill)
        if new_sitting:
            self.sit_n += 1.0; self.sit_pos = 0.0; self.sit_start = t; self.sit_c = 0.0
        if self.first_ts is None:
            self.first_ts = t
        if self.prev_skill != skill:
            self.run = 0.0
        r = c - ite
        self.un += 1.0; self.uc += c
        self.last = [c] + self.last[:4]
        self.e30 += 0.3 * (c - self.e30); self.e10 += 0.1 * (c - self.e10); self.e03 += 0.03 * (c - self.e03)
        if c > 0:
            self.st_r += 1.0; self.st_w = 0.0
        else:
            self.st_w += 1.0; self.st_r = 0.0
        self.res += r; self.res_e += 0.1 * (r - self.res_e)
        if S["n"] == 0:
            self.nsk += 1.0
        S["n"] += 1.0; S["c"] += c; S["ema"] += 0.3 * (c - S["ema"])
        S["last2"] = S["last"]; S["last"] = c
        if c > 0:
            S["sr"] += 1.0; S["sw"] = 0.0
        else:
            S["sw"] += 1.0; S["sr"] = 0.0
        S["res"] += r; S["idx"] = self.i; S["ts"] = t
        S["rows"].append((t, c))
        own = self.items.get(item)
        self.items[item] = [own[0] + 1.0 if own else 1.0, c, t, self.i]
        self.prev_skill = skill; self.prev_item = item; self.run += 1.0
        if lag == lag:
            self.lag_e = lag if self.lag_e != self.lag_e else self.lag_e + 0.1 * (lag - self.lag_e)
        self.prev_lag = lag; self.prev_ts = t
        self.sit_pos += 1.0; self.sit_c += c
        self.times.append(t)
        v = log_seconds(ms)
        self.l_rt = v
        rel = NAN
        if v == v:
            self.rt_sum += v; self.rt_n += 1.0
            rel = v - item_time
            self.rel_sum += rel; self.rel_n += 1.0
            self.rel_e = rel if self.rel_e != self.rel_e else self.rel_e + 0.2 * (rel - self.rel_e)
            if c > 0:
                self.relc += rel; self.relc_n += 1.0
            else:
                self.relw += rel; self.relw_n += 1.0
                if rel < -1.0:
                    self.fastw += 1.0
            S["rel"] += rel; S["reln"] += 1.0
        self.l_rel = rel; S["l_rel"] = rel
        dur = end_s - start_s if end_s is not None else NAN
        dv = math.log1p(min(dur, 7200.0)) if dur >= 0 else NAN
        self.l_dur = dv
        if dv == dv:
            self.dur_sum += dv; self.dur_n += 1.0
        self.prev_end = end_s if end_s is not None else NAN
        self.i += 1

    def chance(self, item, skill, ts, start_s):
        """Estimated chance, 0 to 1, that this learner answers the question right if shown it now."""
        return 1.0 / (1.0 + math.exp(-score(self.features(item, skill, ts, start_s)[0])))


def _f32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def score(row):
    """Sum of leaf values. Values are compared at the precision the trees were fitted with.

    node = [column, threshold, left, right, value, when_missing]; a leaf points at itself.
    when_missing: 0 go right, 1 go left, 2 read the missing value as zero.
    """
    m = model()
    x = [_f32(row[c]) if row[c] == row[c] else NAN for c in m["columns"]]
    total = 0.0
    for nodes in m["trees"]:
        k = 0
        while True:
            f, threshold, left, right, value, mode = nodes[k]
            if left == k:
                total += value
                break
            v = x[f]
            if v != v:
                if mode != 2:
                    k = left if mode == 1 else right
                    continue
                v = 0.0
            k = left if v <= threshold else right
    return total


# ---- this app's records ----

def slot(lesson, topic, variant, kind="", reused=lambda lesson: False):
    """Names a question: its lesson, section and which prepared wording it is.

    An entry question is its own question. Where a section's one question also serves as its
    review (reused), the review is that same question.
    """
    which = "entry" if kind == "diagnostic" else 0 if variant == 2 and reused(lesson) else variant
    return lesson, -1 if topic is None else topic, which


def rows(data, reused=lambda lesson: False):
    """A record's answers as the model reads them, oldest first: (item, skill, right, second shown
    as a whole number, second shown, second answered or None, milliseconds taken or None).

    The skill is the lesson. An answer saved without a date takes the date of the answer saved
    before it, so only its result is read. A miss the learner moved on from is still a miss:
    "dismissed" only takes it out of the review queue.
    """
    out, last = [], next((a["when"] for a in data["attempts"] if a.get("when") is not None), 0.0)
    for a in data["attempts"]:
        dated = a.get("when") is not None
        last = when = a["when"] if dated else last
        took = a.get("took") if dated else None
        start = when - took if took is not None else when
        out.append((slot(a["lesson"], a.get("topic"), a.get("variant", 0), a["kind"], reused), a["lesson"],
                    int(bool(a["correct"])), int(start), start, when if took is not None else None,
                    took * 1000.0 if took is not None else None))
    # Stable: answers with one date keep the order they were saved in.
    return sorted(out, key=lambda r: r[4])


def tables(others, reused=lambda lesson: False):
    """Tables from other learners' records. The learner being estimated must not be among them."""
    return Tables([r[:3] + (r[6],) for data in others for r in rows(data, reused)])


def estimates(data, sections, now, others=(), reused=lambda lesson: False):
    """Chance of a right answer on each (lesson, section) if its review question were shown now.

    Returns {} for a learner with no answers: there is nothing to estimate from.
    """
    history = rows(data, reused)
    if not history:
        return {}
    me = Learner(tables(others, reused))
    for r in history:
        me.observe(*r)
    # Never earlier than the last answer, so a clock set back cannot produce a negative gap.
    now = max(now, max(r[5] or r[4] for r in history))
    return {(lid, topic): me.chance(slot(lid, topic, 2, reused=reused), lid, int(now), now)
            for lid, topic in sections}
