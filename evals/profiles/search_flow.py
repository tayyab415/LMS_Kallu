"""Replay the two published short-film panels through the learner's actual search routes.

This is a regression check on known prompts. No tuning, hidden requests or model service.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from learning import learner, server
from .simulate import get, post

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "search-flow.json"
WITH_LINES = HERE.parent / "excerpts" / "runtime.json"
PANELS = {
    "find": ("find/probes/test.json", "find/results/test.json"),
    "discovery": ("discovery/queries.json", "discovery/results.json"),
}


def read(relative):
    return json.loads((HERE.parent / relative).read_bytes())


def chapters(key):
    lid, raw = key.rsplit(".", 1)
    return learner.LESSONS[lid]["chapters"][int(raw)]


def search(client, q, durations, *, lines=None, **scope):
    options = {} if lines is None else {"preview": True}
    start = perf_counter_ns()
    reply = post(client, "find", q=q, **scope, **options)
    durations.append((perf_counter_ns() - start) / 1e6)
    if not reply["available"]:
        raise ValueError("Install local search and verify the model before this check")
    keys = []
    for hit in reply["hits"]:
        key = f'{hit["lesson"]}.{hit["topic"]}'
        if scope:
            assert scope["lesson"] == hit["lesson"]
            assert chapters(key)["end"] <= scope["at"]
        if lines is not None:
            shown = hit.pop("preview")
            assert set(shown) == {"source", "text"} and shown["source"] in ("text", "visual")
            ch = chapters(key)
            assert shown["text"] and shown["text"] in ch[shown["source"]]
            lines.append((key, shown["source"], shown["text"]))
        assert set(hit) == {"lesson", "topic"}
        keys.append(key)
    assert len(set(keys)) == len(keys) <= 3
    return keys


def panel(client, prompts, reference, durations, previews=None):
    counts = Counter()
    decisions = []
    for row in prompts:
        q, targets = row["query"], row["targets"]
        lines = None if previews is None else previews.setdefault(row["id"], [])
        all_hits = search(client, q, durations, lines=lines)
        decision = dict(id=row["id"], library=all_hits)
        decisions.append(decision)
        if not targets:
            counts["missing"] += 1
            counts["missing_shown"] += bool(all_hits)
            continue
        counts["known"] += 1
        counts["shown"] += bool(all_hits)
        counts["first"] += bool(all_hits and all_hits[0] in targets)
        counts["top3"] += bool(set(targets).intersection(all_hits))
        # Use the primary target to choose the lesson only. Do not pass the
        # target id, the labels, the query language or an expected match.
        lid, _ = targets[0].rsplit(".", 1)
        in_lesson = [k for k in targets if k.rsplit(".", 1)[0] == lid]
        before = min(chapters(k)["end"] for k in in_lesson) - .001
        after = chapters(targets[0])["end"]
        early = search(client, q, durations, lines=lines, lesson=lid, at=before)
        late = search(client, q, durations, lines=lines, lesson=lid, at=after)
        assert not set(early).intersection(targets)
        counts["earlier_alternatives"] += bool(early)
        counts["earlier_with_any_eligible"] += any(c["end"] <= before for c in learner.LESSONS[lid]["chapters"])
        counts["scoped_shown"] += bool(late)
        counts["scoped_first"] += bool(late and late[0] in targets)
        counts["scoped_top3"] += bool(set(late).intersection(targets))
        counts["scoped_primary"] += targets[0] in late
        decision.update(lesson=lid, before=early, after=late)
    known, missing = reference["known"], reference["unknown"]
    for key, expected in (("first",known["shown_right"]), ("top3",known["right3_after_filter"]),
                          ("shown",known["shown"]), ("known",known["n"]),
                          ("missing",missing["n"]), ("missing_shown",missing["returned"])):
        assert counts[key] == expected, (key, counts[key], expected)
    return dict(counts=dict(counts), decisions=decisions)


def verify_lines(previews):
    """Compare exact line selection to blind predictions only after all requests finish."""
    from learning import excerpts, find
    catalogue = excerpts.lines(find.CATALOGUE.read_bytes())
    assert excerpts.INDEX.read_bytes() == (WITH_LINES.parent / "lines.json").read_bytes()
    questions = read(PANELS["discovery"][0])
    predictions = read("excerpts/seal.json")["predictions"]
    tested = {(questions[r["id"]]["id"], r["key"]): r["choices"]["selected"]
              for r in predictions}
    results = {}
    for name, rows in previews.items():
        checked, kinds = set(), Counter()
        choices = []
        for qid, hits in rows.items():
            for key, source, text in hits:
                ix = catalogue[key].index((source, text))
                choices.append([qid, key, ix])
                kinds[source] += 1
                if name == "discovery" and (qid, key) in tested:
                    assert ix == tested[qid, key]
                    checked.add((qid, key))
        if name == "discovery":
            required = {(questions[r["id"]]["id"], r["key"]) for r in predictions
                        if any(f != "primary" for f in r["flags"])}
            assert required <= checked
        results[name] = dict(counts=dict(kinds), blind_pairs=len(checked),
                             sequence_sha256=sha256(json.dumps(choices).encode()).hexdigest())
    return results


def run(preview=False):
    durations = []
    paths = ["learning/server.py", "learning/lookup.py", "learning/find.py", "learning/encoding.py",
             "content/catalog.json", "content/moments.json", "evals/profiles/search_flow.py"]
    with TemporaryDirectory() as folder:
        index = server.Library()
        index.warm()
        app = server.create_app(Path(folder), finder=index)
        app.testing = True
        client = get(app)
        post(client, "reset", confirm=True)
        for course in learner.CATALOG:
            post(client, "path", course=course["id"])
            for lesson in course["lessons"]:
                # Having reached the end previously may not reveal later chapters on rewind.
                post(client, "view", lesson=lesson["id"], position=lesson["duration"], ranges=[])
        records = app.extensions["records"]
        token = client.get_cookie(server.COOKIE).value
        initial = records.get(token)
        results = {}
        previews = {}
        for name, (questions, report) in PANELS.items():
            paths.extend(["evals/"+questions, "evals/"+report])
            ref = read(report)
            expected = ref.get("primary",ref)["methods"][ref["selected"]]
            results[name] = panel(client, read(questions), expected, durations,
                                  previews.setdefault(name, {}) if preview else None)
        assert initial == records.get(token)
        assert not initial["attempts"] and all(v["seconds"] == 0 for v in initial["progress"].values())
    record = dict(panels=results)
    if preview:
        paths += ["learning/excerpts.py", "content/excerpts.json", "evals/excerpts/seal.json"]
        record["previews"] = verify_lines(previews)
    record["sha256"] = {p:sha256((learner.ROOT/p).read_bytes()).hexdigest() for p in paths}
    return record, dict(calls=len(durations), median_ms=round(median(durations),2),
          p95_ms=round(sorted(durations)[(95*len(durations)-1)//100],2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--preview", action="store_true", help="Check source lines and unchanged decisions")
    args = parser.parse_args()
    path = WITH_LINES if args.preview else OUTPUT
    if not __debug__ or (args.record and path.exists()):
        parser.error("Enable assertions. An existing report cannot be replaced.")
    record, timing = run(args.preview)
    if OUTPUT.exists():
        original = json.loads(OUTPUT.read_bytes())
        assert record["panels"] == original["panels"]
        assert timing["calls"] == original["timing"]["calls"]
        for name, expected in original["sha256"].items():
            if name not in {"learning/server.py","learning/lookup.py","evals/profiles/search_flow.py"}:
                assert record["sha256"][name] == expected, name
    if args.preview:
        print(record["previews"])
    if args.record:
        with path.open("x") as fp:
            json.dump(dict(record, timing=timing),fp,ensure_ascii=False,indent=2)
            fp.write("\n")
    elif args.preview:
        saved = json.loads(path.read_bytes())
        prior = saved.pop("timing")
        assert saved == record and prior["calls"] == timing["calls"]
    for name, value in record["panels"].items():
        print(name, value["counts"])
    print(timing)
