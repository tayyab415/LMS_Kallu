"""Markdown report and actionable examples for a run."""
from __future__ import annotations

from collections import defaultdict


def _f(x, nd=3):
    return "–" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def _ci(e, nd=3):
    if not e or e.get("mean") is None:
        return "–"
    return f"{e['mean']:.{nd}f} [{e['lo']:.{nd}f}, {e['hi']:.{nd}f}]"


def report_md(summary, manifest):
    s, lines = summary, []
    add = lines.append
    add(f"# Recommendation eval: {manifest['split']} / {manifest['name']}\n")
    add(f"Internal only. Synthetic learners; says nothing about real learners. "
        f"World `{manifest['world_fingerprint']}`, population `{manifest['population_fingerprint']}`, "
        f"{s['n_learners']} learners, k={manifest['k']}. Intervals are 95% bootstrap over learners "
        f"(seed {manifest['bootstrap_seed']}).\n")
    add("## Ranking\n")
    add("| system | kind | NDCG@3 | Recall@3 | Hit@3 | Next@3 | MRR@3 | coverage | top-course share | hard failures |")
    add("|---|---|---|---|---|---|---|---|---|---|")
    order = sorted(s["systems"], key=lambda n: -(s["systems"][n]["ndcg"]["mean"] or 0))
    for n in order:
        e = s["systems"][n]
        hf = sum(e["failures"].values())
        add(f"| {n} | {e['kind']} | {_ci(e['ndcg'])} | {_f(e['recall']['mean'])} | {_f(e['hit']['mean'])} | "
            f"{_f(e['next_hit']['mean'])} | {_f(e['mrr']['mean'])} | {_f(e['coverage'], 2)} | "
            f"{_f(e['concentration'], 2)} | {hf} |")
    if s.get("best_baseline"):
        add(f"\nBest baseline by NDCG@3: **{s['best_baseline']}**. `ceiling` uses hidden truth and only shows headroom.\n")
    cohorts = sorted({c for e in s["systems"].values() for c in e["by_cohort"]})
    add("### NDCG@3 by cohort\n")
    add("| system | " + " | ".join(cohorts) + " |")
    add("|---|" + "---|" * len(cohorts))
    for n in order:
        bc = s["systems"][n]["by_cohort"]
        add(f"| {n} | " + " | ".join(_f(bc.get(c)) for c in cohorts) + " |")
    procs = sorted({p for e in s["systems"].values() for p in e["by_process"]})
    add("\n### NDCG@3 by dominant hidden preference process\n")
    add("| system | " + " | ".join(procs) + " |")
    add("|---|" + "---|" * len(procs))
    for n in order:
        bp = s["systems"][n]["by_process"]
        add(f"| {n} | " + " | ".join(_f(bp.get(p)) for p in procs) + " |")
    if s["paired"]:
        add("\n### Paired NDCG@3 difference (system − baseline, same learners)\n")
        add("| system | baseline | mean diff [95% CI] | wins / ties / losses | sign test p | worst cohort |")
        add("|---|---|---|---|---|---|")
        for n, comp in s["paired"].items():
            for b, c in comp.items():
                worst = min(c["by_cohort"].items(), key=lambda kv: kv[1] if kv[1] is not None else 9)
                add(f"| {n} | {b} | {_ci(c, 3)} | {c['wins']} / {c['ties']} / {c['losses']} | "
                    f"{c['sign_p']:.2g} | {worst[0]} ({_f(worst[1])}) |")
    xc = s["crosscheck"]
    diff = "–" if xc["max_abs_diff"] is None else f"{xc['max_abs_diff']:.2e}"
    add(f"\nNDCG cross-check against {xc['tool']}: {xc['rows']} rows, max abs diff {diff}.\n")
    add("## Lesson plans\n")
    add("| system | contexts | needed coverage | needed precision | waste s | first useful | revisit recall | vs order_fill coverage | hard failures |")
    add("|---|---|---|---|---|---|---|---|---|")
    for n, e in s["plan"].items():
        vs = e.get("vs_order_fill_coverage")
        add(f"| {n} | {e['contexts']} | {_ci(e['needed_coverage'])} | {_f(e['needed_precision']['mean'])} | "
            f"{_f(e['waste_seconds']['mean'], 0)} | {_f(e['first_useful']['mean'])} | "
            f"{_f(e['revisit_recall']['mean'])} | {_ci(vs) if vs else '–'} | {sum(e['failures'].values())} |")
    add("\n### Plan guardrails (contexts affected)\n")
    codes = sorted({c for e in s["plan"].values() for c in list(e["failures"]) + list(e["warnings"])})
    if codes:
        add("| system | " + " | ".join(codes) + " |")
        add("|---|" + "---|" * len(codes))
        for n, e in s["plan"].items():
            add(f"| {n} | " + " | ".join(str(e["failures"].get(c, e["warnings"].get(c, 0))) for c in codes) + " |")
        add("\nHard: plan_type, plan_unknown_lesson, plan_duplicate, plan_over_budget, plan_prereq_unmet, "
            "plan_rewatch, seek_invariance, nondeterministic, mutated_input, exception. Others are warnings.")
    add("\n## Reasons\n")
    add("| system | n | hard failures | warnings | sample |")
    add("|---|---|---|---|---|")
    for n, e in s["reason"].items():
        sample = (e["samples"][0] if e["samples"] else "").replace("|", "/")[:90]
        add(f"| {n} | {e['n']} | {e['failures'] or '–'} | {e['warnings'] or '–'} | {sample} |")
    add("\n## Ranking guardrails\n")
    add("| system | failures | warnings | p50 ms | p95 ms |")
    add("|---|---|---|---|---|")
    for n in order:
        e = s["systems"][n]
        add(f"| {n} | {e['failures'] or '–'} | {e['warnings'] or '–'} | {_f(e['ms_p50'], 2)} | {_f(e['ms_p95'], 2)} |")
    return "\n".join(lines) + "\n"


# ---- examples ---------------------------------------------------------------
def _digest(world, L):
    st = L["state"]
    title = lambda cid: world.course_index[cid]["title"] if cid in world.course_index else cid
    sk = lambda s: world.skills[s]["name"] if s in world.skills else f"{s} (unknown)"
    les = lambda lid: (world.lesson_index[lid][1]["title"] if lid in world.lesson_index else lid)
    out = [f"- learner `{L['id']}` cohort **{L['cohort']}**, dominant process **{L['process']}**"]
    out.append(f"- enrolled: {[title(c) for c in st.get('enrolled') or []] or 'none'}")
    out.append(f"- interests: {[sk(s) for s in st.get('interests') or []] or 'none'}")
    atts = st.get("attempts") or []
    out.append(f"- last attempts: " + (", ".join(f"{sk(a['skill'])} {a['kind']} "
               f"{'✓' if a['correct'] else '✗'}" for a in atts[-5:]) or "none"))
    acts = st.get("activity") or []
    out.append(f"- last activity: " + (", ".join(f"{a['type']}({les(a['lesson'])})" for a in acts[-6:]) or "none"))
    out.append(f"- held-out future: {[title(c) for c in L['future']]}")
    return "\n".join(out)


def examples_md(world, learners, res, summary, focus, per_code=3, worst=5):
    lmap = {l["id"]: l for l in learners}
    title = lambda cid: world.course_index[cid]["title"] if cid in world.course_index else str(cid)
    lines = ["# Actionable examples\n", "Internal only. Each example shows the learner, what the system did "
             "and what the rule or held-out future expected.\n"]
    best = summary.get("best_baseline")
    recs = defaultdict(dict)
    for r in res["rec"]:
        recs[r["system"]][r["learner"]] = r
    for name in focus:
        lines.append(f"## {name}\n")
        fails = [f for f in res["failures"] if f["system"] == name]
        by_code = defaultdict(list)
        for f in fails:
            by_code[f["code"]].append(f)
        if not by_code:
            lines.append("No hard failures.\n")
        for code, fs in sorted(by_code.items()):
            lines.append(f"### {code} ({len(fs)} instances)\n")
            for f in fs[:per_code]:
                L = lmap[f["learner"]]
                where = f"{f['task']}" + (f" on **{title(f.get('course'))}** (budget {f.get('budget')})"
                                          if f.get("course") else "")
                lines.append(f"- {where}: `{f['detail']}`")
                lines.append("  " + _digest(world, L).replace("\n", "\n  "))
            lines.append("")
        if best and name in recs:
            gaps = sorted(((recs[best][i]["ndcg"] - r["ndcg"], i) for i, r in recs[name].items()), reverse=True)
            gaps = [g for g in gaps if g[0] > 0][:worst]
            if gaps:
                lines.append(f"### Largest NDCG@3 losses against {best}\n")
                for g, i in gaps:
                    lines.append(f"- loss {g:.3f}. {name}: {[title(c) for c in recs[name][i]['ranked']]}; "
                                 f"{best}: {[title(c) for c in recs[best][i]['ranked']]}")
                    lines.append("  " + _digest(world, lmap[i]).replace("\n", "\n  "))
                lines.append("")
        prow = [r for r in res["plan"] if r["system"] == name and not r["failures"]
                and r["needed_coverage"] is not None]
        prow.sort(key=lambda r: r["needed_coverage"])
        if prow and prow[0]["needed_coverage"] < 1:
            lines.append("### Weakest valid plans (needed coverage)\n")
            for r in prow[:3]:
                c = world.course_index[r["course"]]
                les = {l["id"]: l for l in c["lessons"]}
                fmt = lambda ids: [f"{les[x]['title']} ({les[x]['duration']}s)" for x in ids if x in les]
                lines.append(f"- {title(r['course'])} ({r['role']}, budget {r['budget']}), coverage "
                             f"{r['needed_coverage']:.2f}: plan {fmt(r['plan'] if isinstance(r['plan'], list) else [])}; "
                             f"truth-aware plan {fmt(r['oracle'])}; warnings {r['warn_detail']}")
                lines.append("  " + _digest(world, lmap[r["learner"]]).replace("\n", "\n  "))
            lines.append("")
    return "\n".join(lines) + "\n"
