"""Past-only features for next-answer prediction. One pass per learner, rows in time order.

Arms: C answers only (columns 0-35), T plus the clock (0-55), B plus behaviour on earlier answers (0-87).
The row being predicted contributes its item, skill and start time only.
"""
import numpy as np

try:
    from numba import njit
except Exception:  # plain Python fallback, used for small checks
    def njit(*a, **k):
        if a and callable(a[0]):
            return a[0]
        return lambda f: f

NF = 88
ARMS = {"C": list(range(0, 36)), "T": list(range(0, 56)), "B": list(range(0, 88))}
SIT = 1800
NAMES = [
    "item", "skill", "item_right", "item_seen", "skill_right", "skill_seen", "n", "rate",
    "last1", "last2", "last3", "last4", "last5", "ema30", "ema10", "ema03", "streak_right", "streak_wrong",
    "ability", "ability_ema", "s_n", "s_rate", "s_ema", "s_last", "s_streak_right", "s_streak_wrong",
    "s_ability", "s_steps_since", "i_n", "i_last", "same_skill", "same_item", "skill_run", "skills_seen",
    "s_last2", "i_steps_since",
    "lag", "lag_prev", "s_lag", "i_lag", "sit_pos", "sit_elapsed", "sittings", "rows_hour", "rows_day",
    "s_att_hour", "s_win_hour", "s_att_day", "s_win_day", "s_att_week", "s_win_week", "hour", "weekday",
    "days_in", "lag_ema", "sit_rate",
    "last_time", "last_time_rel", "mean_time", "mean_time_rel", "ema_time_rel", "fast_wrong_share",
    "time_rel_right", "time_rel_wrong", "last_hints", "hint_share", "hint_ema", "bottom_share",
    "hint_first_share", "last_attempts", "mean_attempts", "retry_share", "attempts_ema", "last_duration",
    "mean_duration", "idle", "last_overlap", "s_hint_share", "s_mean_attempts", "s_mean_time_rel",
    "s_last_time_rel", "s_last_hints", "s_last_attempts", "item_time", "item_hint_rate", "item_attempts",
    "item_bottom_rate", "last_first_action",
]
assert len(NAMES) == NF


def clean(rt_ms, hint, bottom, first_action, attempts, overlap_ms, start_s, end_s):
    """Raw behaviour columns to the values the features use. NaN means not recorded."""
    rt = np.asarray(rt_ms, np.float64)
    logrt = np.where(np.isfinite(rt) & (rt >= 0), np.log1p(np.minimum(np.where(np.isfinite(rt), rt, 0.0), 3.6e6) / 1000.0), np.nan)
    ov = np.asarray(overlap_ms, np.float64)
    logov = np.where(np.isfinite(ov) & (ov >= 0), np.log1p(np.minimum(np.where(np.isfinite(ov), ov, 0.0), 3.6e6) / 1000.0), np.nan)
    dur = np.asarray(end_s, np.float64) - np.asarray(start_s, np.float64)
    logdur = np.where(np.isfinite(dur) & (dur >= 0), np.log1p(np.minimum(np.where(np.isfinite(dur), dur, 0.0), 7200.0)), np.nan)
    h = np.clip(np.nan_to_num(np.asarray(hint, np.float64), nan=0.0), 0, 10)
    a = np.clip(np.nan_to_num(np.asarray(attempts, np.float64), nan=0.0), 0, 20)
    b = (np.nan_to_num(np.asarray(bottom, np.float64), nan=0.0) > 0).astype(np.float64)
    fa = np.nan_to_num(np.asarray(first_action, np.float64), nan=-1.0)
    return logrt, h, b, fa, a, logov, logdur


@njit
def build(user, item, skill, correct, ts, start_s, end_s, logrt, hint, bottom, first_action, attempts,
          logov, logdur, hour, weekday, r_ite, r_in, r_ste, r_sn, r_irt, r_ihint, r_iatt, r_ibot,
          n_items, n_skills, p0):
    n = len(user)
    X = np.full((n, 88), np.nan, np.float32)
    i_owner = np.full(n_items, -1, np.int64)
    i_n = np.zeros(n_items, np.float64)
    i_last_c = np.zeros(n_items, np.float64)
    i_last_ts = np.zeros(n_items, np.int64)
    i_last_idx = np.zeros(n_items, np.int64)
    s_n = np.zeros(n_skills, np.float64)
    s_c = np.zeros(n_skills, np.float64)
    s_ema = np.zeros(n_skills, np.float64)
    s_last = np.zeros(n_skills, np.float64)
    s_last2 = np.zeros(n_skills, np.float64)
    s_sr = np.zeros(n_skills, np.float64)
    s_sw = np.zeros(n_skills, np.float64)
    s_res = np.zeros(n_skills, np.float64)
    s_last_idx = np.zeros(n_skills, np.int64)
    s_last_ts = np.zeros(n_skills, np.int64)
    s_hint = np.zeros(n_skills, np.float64)
    s_att = np.zeros(n_skills, np.float64)
    s_rel = np.zeros(n_skills, np.float64)
    s_reln = np.zeros(n_skills, np.float64)
    s_last_rel = np.zeros(n_skills, np.float64)
    s_last_hint = np.zeros(n_skills, np.float64)
    s_last_att = np.zeros(n_skills, np.float64)
    s_row = np.zeros(n_skills, np.int64)
    prev_same = np.full(n, -1, np.int64)
    last = np.full(5, np.nan, np.float64)
    cur = -1
    un = 0.0; uc = 0.0; e30 = p0; e10 = p0; e03 = p0; st_r = 0.0; st_w = 0.0; res = 0.0; res_e = 0.0
    prev_skill = -1; prev_item = -1; run = 0.0; nsk = 0.0
    prev_ts = 0; prev_lag = np.nan; sit_n = 0.0; sit_pos = 0.0; sit_start = 0; sit_c = 0.0
    p1 = 0; p2 = 0; first_ts = 0; lag_e = np.nan
    l_rt = np.nan; l_rel = np.nan; rt_sum = 0.0; rt_n = 0.0; rel_sum = 0.0; rel_n = 0.0; rel_e = np.nan
    fastw = 0.0; relc = 0.0; relc_n = 0.0; relw = 0.0; relw_n = 0.0
    l_hint = np.nan; hint_rows = 0.0; hint_e = 0.0; bot_rows = 0.0; hf_rows = 0.0
    l_att = np.nan; att_sum = 0.0; retry = 0.0; att_e = 1.0
    l_dur = np.nan; dur_sum = 0.0; dur_n = 0.0; prev_end = np.nan; l_ov = np.nan; l_fa = np.nan
    for i in range(n):
        u = user[i]
        if u != cur:
            cur = u
            for k in range(n_skills):
                s_n[k] = 0.0; s_c[k] = 0.0; s_ema[k] = p0; s_last[k] = np.nan; s_last2[k] = np.nan
                s_sr[k] = 0.0; s_sw[k] = 0.0; s_res[k] = 0.0; s_hint[k] = 0.0; s_att[k] = 0.0
                s_rel[k] = 0.0; s_reln[k] = 0.0; s_last_rel[k] = np.nan; s_last_hint[k] = np.nan
                s_last_att[k] = np.nan; s_row[k] = -1
            for k in range(5):
                last[k] = np.nan
            un = 0.0; uc = 0.0; e30 = p0; e10 = p0; e03 = p0; st_r = 0.0; st_w = 0.0; res = 0.0; res_e = 0.0
            prev_skill = -1; prev_item = -1; run = 0.0; nsk = 0.0
            prev_ts = 0; prev_lag = np.nan; sit_n = 0.0; sit_pos = 0.0; sit_start = 0; sit_c = 0.0
            p1 = i; p2 = i; first_ts = ts[i]; lag_e = np.nan
            l_rt = np.nan; l_rel = np.nan; rt_sum = 0.0; rt_n = 0.0; rel_sum = 0.0; rel_n = 0.0; rel_e = np.nan
            fastw = 0.0; relc = 0.0; relc_n = 0.0; relw = 0.0; relw_n = 0.0
            l_hint = np.nan; hint_rows = 0.0; hint_e = 0.0; bot_rows = 0.0; hf_rows = 0.0
            l_att = np.nan; att_sum = 0.0; retry = 0.0; att_e = 1.0
            l_dur = np.nan; dur_sum = 0.0; dur_n = 0.0; prev_end = np.nan; l_ov = np.nan; l_fa = np.nan
        s = skill[i]; q = item[i]; t = ts[i]
        own = i_owner[q] == u
        # ---- C: answers only ----
        X[i, 0] = q; X[i, 1] = s; X[i, 2] = r_ite[i]; X[i, 3] = np.log1p(r_in[i])
        X[i, 4] = r_ste[i]; X[i, 5] = np.log1p(r_sn[i])
        X[i, 6] = un; X[i, 7] = (uc + p0) / (un + 1.0)
        for k in range(5):
            X[i, 8 + k] = last[k]
        X[i, 13] = e30; X[i, 14] = e10; X[i, 15] = e03; X[i, 16] = st_r; X[i, 17] = st_w
        if un > 0:
            X[i, 18] = res / un
        X[i, 19] = res_e
        X[i, 20] = s_n[s]; X[i, 21] = (s_c[s] + r_ste[i]) / (s_n[s] + 1.0); X[i, 22] = s_ema[s]
        X[i, 23] = s_last[s]; X[i, 24] = s_sr[s]; X[i, 25] = s_sw[s]
        if s_n[s] > 0:
            X[i, 26] = s_res[s] / s_n[s]
            X[i, 27] = i - s_last_idx[s]
        if own:
            X[i, 28] = i_n[q]; X[i, 29] = i_last_c[q]; X[i, 35] = i - i_last_idx[q]
        else:
            X[i, 28] = 0.0
        if un > 0:
            X[i, 30] = 1.0 if prev_skill == s else 0.0
            X[i, 31] = 1.0 if prev_item == q else 0.0
        if prev_skill != s:
            run = 0.0
        X[i, 32] = run; X[i, 33] = nsk; X[i, 34] = s_last2[s]
        # ---- T: the clock ----
        lag = np.nan
        if un > 0:
            d = t - prev_ts
            if d < 0:
                d = 0
            lag = np.log1p(d)
            X[i, 36] = lag
        X[i, 37] = prev_lag
        if s_n[s] > 0:
            d = t - s_last_ts[s]
            if d < 0:
                d = 0
            X[i, 38] = np.log1p(d)
        if own:
            d = t - i_last_ts[q]
            if d < 0:
                d = 0
            X[i, 39] = np.log1p(d)
        if un == 0 or t - prev_ts > 1800:
            sit_n += 1.0; sit_pos = 0.0; sit_start = t; sit_c = 0.0
        X[i, 40] = sit_pos; X[i, 41] = np.log1p(max(t - sit_start, 0)); X[i, 42] = sit_n
        while p1 < i and ts[p1] < t - 3600:
            p1 += 1
        while p2 < i and ts[p2] < t - 86400:
            p2 += 1
        X[i, 43] = i - p1; X[i, 44] = i - p2
        a1 = 0.0; w1 = 0.0; a2 = 0.0; w2 = 0.0; a3 = 0.0; w3 = 0.0
        j = s_row[s]; steps = 0
        while j >= 0 and steps < 60:
            d = t - ts[j]
            if d > 604800:
                break
            a3 += 1.0; w3 += correct[j]
            if d <= 86400:
                a2 += 1.0; w2 += correct[j]
            if d <= 3600:
                a1 += 1.0; w1 += correct[j]
            j = prev_same[j]; steps += 1
        X[i, 45] = a1; X[i, 46] = w1; X[i, 47] = a2; X[i, 48] = w2; X[i, 49] = a3; X[i, 50] = w3
        X[i, 51] = hour[i]; X[i, 52] = weekday[i]; X[i, 53] = (t - first_ts) / 86400.0
        X[i, 54] = lag_e
        if sit_pos > 0:
            X[i, 55] = sit_c / sit_pos
        # ---- B: behaviour on earlier answers ----
        X[i, 56] = l_rt; X[i, 57] = l_rel
        if rt_n > 0:
            X[i, 58] = rt_sum / rt_n
        if rel_n > 0:
            X[i, 59] = rel_sum / rel_n
        X[i, 60] = rel_e
        if un > 0:
            X[i, 61] = fastw / un; X[i, 65] = hint_rows / un; X[i, 66] = hint_e; X[i, 67] = bot_rows / un
            X[i, 68] = hf_rows / un; X[i, 70] = att_sum / un; X[i, 71] = retry / un; X[i, 72] = att_e
        if relc_n > 0:
            X[i, 62] = relc / relc_n
        if relw_n > 0:
            X[i, 63] = relw / relw_n
        X[i, 64] = l_hint; X[i, 69] = l_att; X[i, 73] = l_dur
        if dur_n > 0:
            X[i, 74] = dur_sum / dur_n
        if un > 0 and not np.isnan(prev_end):
            d2 = start_s[i] - prev_end
            if d2 < 0:
                d2 = 0.0
            if d2 > 1e7:
                d2 = 1e7
            X[i, 75] = np.log1p(d2)
        X[i, 76] = l_ov
        if s_n[s] > 0:
            X[i, 77] = s_hint[s] / s_n[s]; X[i, 78] = s_att[s] / s_n[s]
        if s_reln[s] > 0:
            X[i, 79] = s_rel[s] / s_reln[s]
        X[i, 80] = s_last_rel[s]; X[i, 81] = s_last_hint[s]; X[i, 82] = s_last_att[s]
        X[i, 83] = r_irt[i]; X[i, 84] = r_ihint[i]; X[i, 85] = r_iatt[i]; X[i, 86] = r_ibot[i]
        X[i, 87] = l_fa
        # ---- now the answer to row i is known: update ----
        c = float(correct[i])
        r = c - r_ite[i]
        un += 1.0; uc += c
        for k in range(4, 0, -1):
            last[k] = last[k - 1]
        last[0] = c
        e30 += 0.3 * (c - e30); e10 += 0.1 * (c - e10); e03 += 0.03 * (c - e03)
        if c > 0:
            st_r += 1.0; st_w = 0.0
        else:
            st_w += 1.0; st_r = 0.0
        res += r; res_e += 0.1 * (r - res_e)
        if s_n[s] == 0:
            nsk += 1.0
        s_n[s] += 1.0; s_c[s] += c; s_ema[s] += 0.3 * (c - s_ema[s])
        s_last2[s] = s_last[s]; s_last[s] = c
        if c > 0:
            s_sr[s] += 1.0; s_sw[s] = 0.0
        else:
            s_sw[s] += 1.0; s_sr[s] = 0.0
        s_res[s] += r; s_last_idx[s] = i; s_last_ts[s] = t
        prev_same[i] = s_row[s]; s_row[s] = i
        if own:
            i_n[q] += 1.0
        else:
            i_owner[q] = u; i_n[q] = 1.0
        i_last_c[q] = c; i_last_ts[q] = t; i_last_idx[q] = i
        prev_skill = s; prev_item = q; run += 1.0
        if not np.isnan(lag):
            if np.isnan(lag_e):
                lag_e = lag
            else:
                lag_e += 0.1 * (lag - lag_e)
        prev_lag = lag; prev_ts = t
        sit_pos += 1.0; sit_c += c
        v = logrt[i]
        l_rt = v
        rel = np.nan
        if not np.isnan(v):
            rt_sum += v; rt_n += 1.0
            rel = v - r_irt[i]
            rel_sum += rel; rel_n += 1.0
            if np.isnan(rel_e):
                rel_e = rel
            else:
                rel_e += 0.2 * (rel - rel_e)
            if c > 0:
                relc += rel; relc_n += 1.0
            else:
                relw += rel; relw_n += 1.0
                if rel < -1.0:
                    fastw += 1.0
            s_rel[s] += rel; s_reln[s] += 1.0
        l_rel = rel; s_last_rel[s] = rel
        h = hint[i]
        l_hint = h; s_last_hint[s] = h
        hh = 1.0 if h > 0 else 0.0
        hint_rows += hh; hint_e += 0.2 * (hh - hint_e); s_hint[s] += hh
        bot_rows += bottom[i]
        if first_action[i] == 1:
            hf_rows += 1.0
        l_fa = first_action[i]
        a = attempts[i]
        l_att = a; s_last_att[s] = a; att_sum += a; s_att[s] += a; att_e += 0.2 * (a - att_e)
        if a > 1:
            retry += 1.0
        dv = logdur[i]
        l_dur = dv
        if not np.isnan(dv):
            dur_sum += dv; dur_n += 1.0
        prev_end = end_s[i]
        l_ov = logov[i]
    return X


def population(item, skill, correct, logrt, hint, attempts, bottom, mask, n_items, n_skills, m=5.0):
    """Smoothed per-item and per-skill statistics from the rows in mask."""
    it, sk = item[mask], skill[mask]
    y = correct[mask].astype(np.float64)
    p0 = float(y.mean())
    n_i = np.bincount(it, minlength=n_items).astype(np.float64)
    n_s = np.bincount(sk, minlength=n_skills).astype(np.float64)
    ite = (np.bincount(it, weights=y, minlength=n_items) + m * p0) / (n_i + m)
    ste = (np.bincount(sk, weights=y, minlength=n_skills) + m * p0) / (n_s + m)
    rt = logrt[mask]
    ok = np.isfinite(rt)
    g_rt = float(rt[ok].mean())
    n_rt = np.bincount(it[ok], minlength=n_items).astype(np.float64)
    irt = (np.bincount(it[ok], weights=rt[ok], minlength=n_items) + m * g_rt) / (n_rt + m)
    hh = (hint[mask] > 0).astype(np.float64)
    ihint = (np.bincount(it, weights=hh, minlength=n_items) + m * float(hh.mean())) / (n_i + m)
    at = attempts[mask]
    iatt = (np.bincount(it, weights=at, minlength=n_items) + m * float(at.mean())) / (n_i + m)
    bt = bottom[mask]
    ibot = (np.bincount(it, weights=bt, minlength=n_items) + m * float(bt.mean())) / (n_i + m)
    return dict(p0=p0, item_n=n_i, skill_n=n_s, item_te=ite, skill_te=ste, item_rt=irt, item_hint=ihint,
                item_att=iatt, item_bot=ibot)


def row_stats(item, skill, user, split, tables_full, tables_fold):
    """Per-row population values. A fit learner's own rows use the tables that leave their fold out."""
    n = len(item)
    out = {k: np.empty(n, np.float64) for k in ("ite", "in", "ste", "sn", "irt", "ihint", "iatt", "ibot")}
    fold = (user // 5) % 5
    def fill(mask, T):
        out["ite"][mask] = T["item_te"][item[mask]]; out["in"][mask] = T["item_n"][item[mask]]
        out["ste"][mask] = T["skill_te"][skill[mask]]; out["sn"][mask] = T["skill_n"][skill[mask]]
        out["irt"][mask] = T["item_rt"][item[mask]]; out["ihint"][mask] = T["item_hint"][item[mask]]
        out["iatt"][mask] = T["item_att"][item[mask]]; out["ibot"][mask] = T["item_bot"][item[mask]]
    fill(split != 0, tables_full)
    for f in range(5):
        fill((split == 0) & (fold == f), tables_fold[f])
    return out


def make(rows):
    """rows: dict of numpy columns in learner order. Returns X (n, 88) float32 and the full-fit tables."""
    user = rows["user_id"].astype(np.int64); item = rows["item_id"].astype(np.int64)
    skill = rows["skill_id"].astype(np.int64); correct = rows["correct"].astype(np.int64)
    ts = rows["timestamp"].astype(np.int64); split = rows["split"].astype(np.int64)
    start_s = rows["start_s"].astype(np.float64); end_s = rows["end_s"].astype(np.float64)
    logrt, hint, bottom, fa, attempts, logov, logdur = clean(
        rows["ms_first_response"], rows["hint_count"], rows["bottom_hint"], rows["first_action"],
        rows["attempt_count"], rows["overlap_time"], start_s, end_s)
    n_items, n_skills = int(item.max()) + 1, int(skill.max()) + 1
    fit = split == 0
    fold = (user // 5) % 5
    full = population(item, skill, correct, logrt, hint, attempts, bottom, fit, n_items, n_skills)
    folds = [population(item, skill, correct, logrt, hint, attempts, bottom, fit & (fold != f), n_items, n_skills)
             for f in range(5)]
    r = row_stats(item, skill, user, split, full, folds)
    X = build(user, item, skill, correct, ts, start_s, end_s, logrt, hint, bottom, fa, attempts, logov, logdur,
              rows["hour"].astype(np.float64), rows["weekday"].astype(np.float64),
              r["ite"], r["in"], r["ste"], r["sn"], r["irt"], r["ihint"], r["iatt"], r["ibot"],
              n_items, n_skills, full["p0"])
    return X, full
