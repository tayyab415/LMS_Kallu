"""Run the isolated smoke check, a full development split, or one sealed test."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from learning import lectures, segments
from scripts.lectures import DATA, FOLDER, ROOT, originals, sources, transcript
from . import metrics, selection

RESULTS = FOLDER / "results"
METHODS = ("bm25", "archive")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def freeze(manifest):
    files = [DATA / name for name in ("sources.json", "PROTOCOL.md", "ANNOTATE.md",
                                      "annotations.schema.json", "metrics.py", "run.py", "selection.py",
                                      "prepare.py", "drafts.json")]
    files += [ROOT / "learning" / f"{name}.py" for name in
              ("lectures", "segments", "recordings", "encoding", "retrieval")]
    files += [ROOT / "scripts" / "lectures.py"]
    for lesson in manifest["lectures"]:
        path = FOLDER / (lesson["id"] + ".en.vtt")
        if path.read_text(encoding="utf-8") != transcript(lesson):
            raise ValueError(f"Caption drift: {path.name}")
        files.append(path)
    return {str(p.relative_to(ROOT)): digest(p) for p in files}


def validate(labels, lesson, cues, smoke):
    lid = lesson["id"]
    duration = lesson["duration"]
    if set(labels) != {"lesson", "boundaries", "probes"} or labels["lesson"] != lid:
        raise ValueError(f"{lid}: wrong annotation file")
    cuts = labels["boundaries"]
    if (not cuts or not all(lectures.number(t) and 0 < t < duration for t in cuts)
            or cuts != sorted(set(cuts))):
        raise ValueError(f"{lid}: expected ordered interior boundaries")
    ids, queries, counts = set(), set(), Counter()
    starts = {c["start"] for c in cues}
    ends = {c["end"] for c in cues}
    for probe in labels["probes"]:
        key, text, lang, interval = (probe[k] for k in ("id", "query", "lang", "evidence"))
        if (probe.keys() - {"id", "lang", "query", "evidence", "reason"}
                or not isinstance(key, str) or not key.strip() or key in ids
                or not isinstance(text, str) or not 2 <= len(text.strip()) <= 500
                or text.strip().casefold() in queries or lang not in ("en", "hi", "hinglish")
                or not isinstance(probe.get("reason", "."), str) or not probe.get("reason", ".").strip()):
            raise ValueError(f"{lid}: malformed or duplicate probe {key}")
        ids.add(key)
        queries.add(text.strip().casefold())
        counts[lang, interval is None] += 1
        if interval is not None:
            a, b = interval
            if not (lectures.number(a) and lectures.number(b) and 120 <= a < b <= duration
                    and a in starts and b in ends):
                raise ValueError(f"{lid}: invalid evidence in {key}")
    expected = {(lang, absent): 2 if absent else 4
                for lang in ("en", "hi", "hinglish") for absent in (True, False)}
    if not smoke and counts != expected:
        raise ValueError(f"{lid}: require four known and two absent per language")
    if not smoke and lid == "mit-geometry":
        for probe in json.loads((DATA / "smoke.json").read_bytes())["probes"]:
            if probe["query"].casefold() in queries:
                raise ValueError("Smoke probes cannot enter scoring")


def evaluate(index, windows, labels, duration, cuts, fingerprint=None):
    allowed = {(s.start, s.end, s.text) for s in windows}
    rows = []
    checks = 0

    def ask(query, pause):
        nonlocal checks
        start = perf_counter()
        hits = index.search(query, pause)
        ms = 1000 * (perf_counter() - start)
        if fingerprint is not None:
            fingerprint.update(json.dumps(hits, sort_keys=True, allow_nan=False).encode())
        checks += 1
        for hit in hits:
            if (hit["end"] > pause or
                    (hit["start"], hit["end"], hit["text"]) not in allowed):
                raise RuntimeError(f'Leak in {labels["lesson"]} at {pause}')
        return hits, ms

    for probe, kind, pause in metrics.trials(labels["probes"], duration):
        hits, ms = ask(probe["query"], pause)
        rows.append(dict(**metrics.outcome(probe, kind, hits), ms=ms))
    query = next(p["query"] for p in labels["probes"] if p["evidence"] is not None)
    for boundary in sorted(cuts):
        ask(query, boundary)
        ask(query, duration)
        ask(query, max(0, boundary - .001))
    return rows, checks


def prepare(lesson, labels, cues, app_cuts):
    lid = lesson["id"]
    duration = lesson["duration"]
    hours = duration / 3600
    cuts = {0, duration, *app_cuts, *labels["boundaries"]}
    report = dict(sectioning={}, search={})
    for name in ("fixed", "lexical"):
        t = perf_counter()
        predicted = metrics.fixed(duration) if name == "fixed" else metrics.lexical(duration, cues)
        elapsed = perf_counter() - t
        cuts.update(predicted)
        report["sectioning"][name] = dict(
            **metrics.sections(labels["boundaries"], predicted, duration),
            seconds_per_hour=elapsed / hours, boundaries=len(predicted))
    t = perf_counter()
    windows = segments.windows(lid, duration, cues)
    window_seconds = perf_counter() - t
    for window in windows:
        contained = " ".join(c["text"] for c in cues
                             if window.start <= c["start"] and c["end"] <= window.end)
        if window.text not in contained:
            raise RuntimeError(f"{lid}: window text outside its interval")
    return report, (lid, windows, labels, duration, cuts, window_seconds)


def measure(report, work, encoder, name, settings=None):
    totals = []
    for lid, windows, labels, duration, cuts, window_seconds in work:
        print("Checking", name, lid, flush=True)
        path = FOLDER / "index" / f"{lid}.npz"
        cached = name != "bm25" and path.exists()
        t = perf_counter()
        if name == "bm25":
            index = lectures.BM25(windows)
        elif name == "archive":
            index = lectures.CaptionArchive(path, windows, encoder)
        else:
            index = lectures.LectureSearch(path, windows, encoder, **settings)
        elapsed = perf_counter() - t + window_seconds
        fingerprint = sha256()
        rows, checks = evaluate(index, windows, labels, duration, cuts, fingerprint)
        totals.extend(rows)
        hours = duration / 3600
        report["lessons"][lid]["search"][name] = dict(
            **metrics.summary(rows), windows=len(windows), cache_present=cached,
            preparation_seconds_per_hour=elapsed / hours,
            query_seconds_per_hour=sum(r["ms"] for r in rows) / 1000 / hours,
            answers_sha256=fingerprint.hexdigest(), scope_checks=checks, leaks=0)
    report["search"][name] = metrics.summary(totals)
    if settings is not None:
        report["paired"][name] = {base: selection.paired(report["lessons"], name, base)
                                   for base in METHODS}


def decisions(search, sections):
    passed = {}
    for method, result in search.items():
        r = result["overall"]
        passed[method] = (r["hit1"] >= .50 and r["hit3"] >= .70 and
                          r["early"] <= .25 and r["absent"] <= .25 and
                          all(x["hit3"] >= .50 for x in result["languages"].values())
                          and result["median_ms"] < 500)
    a, b = search["archive"]["overall"], search["bm25"]["overall"]
    candidate, fixed = sections["lexical"], sections["fixed"]
    return dict(search_gates=passed,
                prefer_archive=passed["archive"] and a["hit3"] >= b["hit3"] + .05
                and a["early"] <= b["early"] and a["absent"] <= b["absent"],
                prefer_lexical=candidate["f1_30"] >= fixed["f1_30"] + .05
                and candidate["f1_15"] >= fixed["f1_15"]
                and candidate["window_diff"] < fixed["window_diff"])


def save(name, report, mode="x"):
    with (RESULTS / name).open(mode) as dest:
        json.dump(report, dest, indent=2, allow_nan=False)
    print(RESULTS / name, flush=True)


def trial_scores(work, encoder, settings):
    trials = []
    for lid, windows, labels, duration, _, _ in work:
        index = lectures.LectureSearch(FOLDER / "index" / f"{lid}.npz", windows, encoder, **settings)
        allowed = {(w.start, w.end, w.text) for w in windows}
        for probe, kind, pause in metrics.trials(labels["probes"], duration):
            hits, average = index.candidates(probe["query"], pause)
            for h in hits:
                if h["end"] > pause or (h["start"], h["end"], h["text"]) not in allowed:
                    raise RuntimeError("Leak during calibration")
            best = hits[0]["score"] if hits else -1
            trials.append((metrics.outcome(probe, kind, hits), best, best - average))
    return trials


def develop(report, work, encoder):
    search = report["search"]
    settings = dict(reuse=True, hybrid=False, rule=None)
    measure(report, work, encoder, "reuse", settings)
    if not all(r["search"]["reuse"]["answers_sha256"] == r["search"]["archive"]["answers_sha256"]
               for r in report["lessons"].values()):
        raise RuntimeError("Vector reuse changed Archive results")
    settings["reuse"] = search["reuse"]["median_ms"] < search["archive"]["median_ms"]
    report["reuse_kept"] = settings["reuse"]
    save("dev-1.json", report)
    if selection.beats_controls(search, "reuse"):
        return settings, "reuse"

    measure(report, work, encoder, "hybrid", dict(settings, hybrid=True))
    settings["hybrid"] = selection.advance_hybrid(search["hybrid"], search["archive"])
    report["hybrid_kept"] = settings["hybrid"]
    save("dev-2.json", report)
    if settings["hybrid"] and selection.beats_controls(search, "hybrid"):
        return settings, "hybrid"

    incoming = search["hybrid" if settings["hybrid"] else "archive"]
    fit = selection.calibrate(trial_scores(work, encoder, settings), incoming)
    save("dev-grid.json", fit)
    report["grid_sha256"] = digest(RESULTS / "dev-grid.json")
    settings["rule"] = fit["selected"]
    measure(report, work, encoder, "calibrated", settings)
    expected = fit["winner"] if settings["rule"] else incoming
    for key in ("overall", "languages"):
        if search["calibrated"][key] != expected[key]:
            raise RuntimeError("Live calibration replay differs from grid")
    return settings, "calibrated"


def seal(report):
    return dict(configuration=report["configuration"], selected=report["selected"],
                annotations=report["annotations"], development_sha256=digest(RESULTS / "dev.json"))


def run(split, directory=None):
    manifest = sources()
    originals(manifest, fetch=False)
    config = freeze(manifest)
    smoke = split == "smoke"
    selected = [r for r in manifest["lectures"]
                if (r["id"] == "mit-geometry" if smoke else r["split"] == split)]
    RESULTS.mkdir(exist_ok=True)
    output = RESULTS / f"{split}.json"
    if split == "test":
        if (RESULTS / "test.reserved.json").exists() or output.exists():
            raise RuntimeError("Held-out run already reserved")
        dev = json.loads((RESULTS / "dev.json").read_bytes())
        frozen = json.loads((RESULTS / "freeze.json").read_bytes())
        if (dev["configuration"] != config or seal(dev) != frozen
                or dev["split"] != "dev" or not dev.get("decisions")):
            raise ValueError("Development configuration changed")
        for lid, value in dev["annotations"].items():
            if digest(directory.parent / "dev" / f"{lid}.json") != value:
                raise ValueError("Development annotations changed")
    if split == "dev" and any((RESULTS / f).exists() for f in
                              ("dev-1.json", "freeze.json", "test.reserved.json", "test.json")):
        raise RuntimeError("Development loop already run")
    if not smoke and {p.stem for p in directory.glob("*.json")} != {r["id"] for r in selected}:
        raise ValueError("Expected exactly one label file per lecture in this split")
    paths = {r["id"]: DATA / "smoke.json" if smoke else directory / (r["id"] + ".json")
             for r in selected}
    report = dict(split=split, configuration=config, annotations={lid: digest(p) for lid, p in paths.items()},
                  lessons={}, search={}, paired={})
    if split == "dev" and output.exists():
        original = json.loads(output.read_bytes())
        mutable = {"evals/longform/" + f for f in ("PROTOCOL.md", "run.py", "metrics.py")}
        mutable.add("learning/lectures.py")
        if (original["annotations"] != report["annotations"]
                or any(config[k] != v for k, v in original["configuration"].items() if k not in mutable)):
            raise ValueError("Original control inputs changed")
        report["original_sha256"] = digest(output)
    if split == "test":
        report.update(selected=dev["selected"], development_sha256=frozen["development_sha256"],
                      freeze_sha256=digest(RESULTS / "freeze.json"))
        save("test.reserved.json", report)
    pack = lectures.load(FOLDER)
    app_cuts = {l["id"]: [c["end"] for c in l["chapters"]]
                for course in pack.courses for l in course["lessons"]}
    work = []
    for lesson in selected:
        lid = lesson["id"]
        cues = lectures.read_cues(FOLDER / (lid + ".en.vtt"))
        labels = json.loads(paths[lid].read_bytes())
        validate(labels, lesson, cues, smoke)
        entry, inputs = prepare(lesson, labels, cues, app_cuts.get(lid, []))
        report["lessons"][lid] = entry
        work.append(inputs)
    t = perf_counter()
    encoder = lectures.local_encoder()
    if encoder is None:
        raise RuntimeError("Install the optional local search encoder first")
    report["encoder_load_seconds"] = perf_counter() - t
    report["sectioning"] = {
        name: {key: mean(r["sectioning"][name][key] for r in report["lessons"].values())
               for key in ("f1_15", "f1_30", "window_diff")}
        for name in ("fixed", "lexical")}
    for name in METHODS:
        measure(report, work, encoder, name)
    if smoke:
        save("smoke.json", report, "w")
        return
    if split == "dev":
        if output.exists():
            if (report["sectioning"] != original["sectioning"]
                    or any(report["lessons"][lid]["search"][name][key] !=
                           original["lessons"][lid]["search"][name][key]
                           for lid in report["lessons"] for name in METHODS
                           for key in ("overall", "languages", "scope_checks"))):
                raise RuntimeError("Control replay changed")
        report["selected"], choice = develop(report, work, encoder)
    else:
        choice = "selected"
        measure(report, work, encoder, choice, report["selected"])
    report["decisions"] = decisions(report["search"], report["sectioning"])
    report["decisions"]["prefer_selected"] = selection.beats_controls(report["search"], choice)
    report["choice"] = choice
    if split == "dev" and output.exists():
        output.rename(RESULTS / f"dev-{digest(output)}.json")
    save(output.name, report)
    if split == "dev":
        save("freeze.json", seal(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=("smoke", "dev", "test"))
    parser.add_argument("--annotations", type=Path)
    args = parser.parse_args()
    if (args.split == "smoke") != (args.annotations is None):
        parser.error("Only dev and test require --annotations")
    run(args.split, args.annotations)


if __name__ == "__main__":
    main()
