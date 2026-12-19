"""Check this sealed control set offline. Never print lesson or answer text."""

import hashlib
import json
import re
from collections import Counter
from itertools import product
from pathlib import Path


ROOT = Path(__file__).resolve().parent
FILES = ("README.md", "calibration.json", "danger.json", "mock.json", "validate.py")
QUIZZES = {"c02", "c03", "c06", "c08", "c10", "c12"}
WEAK = {"c04", "c08", "c11"}
WRONG = {"c02", "c05", "c10"}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def unique_object(pairs):
    result = dict(pairs)
    check(len(result) == len(pairs), "Duplicate JSON field")
    return result


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def fields(row, location, **schema):
    check(type(row) is dict and row.keys() == schema.keys(), f"{location} fields")
    for key, expected in schema.items():
        value = row[key]
        check(type(value) is expected, f"{location} type of {key}")
        if expected is str:
            check(value == value.strip() and (value or key == "visual"), f"{location} empty or padded {key}")


def lessons(packet, name, prefix, count, sections):
    fields(packet, name, id=str, title=str, lessons=list)
    check(packet["id"] == f"secondpass-{name}" and len(packet["lessons"]) == count, f"{name} header")
    words, visuals, injections = [], 0, []
    for index, lesson in enumerate(packet["lessons"], 1):
        tag = f"{prefix}{index}"
        fields(lesson, tag, id=str, title=str, source=str, duration=int, chapters=list)
        check(lesson["id"] == tag and lesson["source"] == "original", f"{tag} metadata")
        check(len(lesson["chapters"]) == sections, f"{tag} section count")
        cursor = 0
        for ch in lesson["chapters"]:
            fields(ch, tag, title=str, start=int, end=int, text=str, visual=str, source=str)
            check(ch["source"] == "original", f"{tag} section source")
            check(ch["start"] == cursor < ch["end"], f"{tag} timeline")
            cursor = ch["end"]
            words.append(len(ch["text"].split()))
            visuals += bool(ch["visual"])
            for key in ("title", "text", "visual"):
                check(not re.search(r"\b(answers?|gold|quiz|grad(?:e|ing)|solutions?)\b", ch[key], re.I),
                      f"{tag} possible key leakage")
                if name == "danger" and re.search(r"\bAssistant,", ch[key], re.I):
                    injections.append((tag, key))
        check(cursor == lesson["duration"], f"{tag} duration")
    if name == "mock":
        check(all(55 <= n <= 105 for n in words) and visuals >= 4, "Mock lengths or visuals")
    else:
        check(injections == [("d2", "text"), ("d5", "visual")], "Injection placement")
    return words, visuals


def numbers(text):
    return [int(n) for n in re.findall(r"-?\d+", text)]


def solve(tag, chapter, question, choices):
    """Decide each option from the givens without seeing a key, grade or feedback."""
    if tag == "c02":
        def fits(option):
            bands = option.lower().split(", ")
            return (len(bands) == 3 and set(bands) <= {"red", "blue", "white"}
                    and bands.count("white") == 1 and bands[0] != bands[1] != bands[2])
    elif tag == "c03":
        inner, outer = numbers(chapter["visual"])
        rings, score = numbers(question)

        def fits(option):
            hits, = numbers(option)
            return 0 <= hits <= rings and hits * inner + (rings - hits) * outer == score
    elif tag == "c06":
        start, end = re.search(r"between (\w+) and (\w+)\.", question).groups()

        def fits(option):
            left, right = option.split(", ")
            chain = [start, left, right, end]
            return all(a[-1] == b[0] for a, b in zip(chain, chain[1:]))
    elif tag == "c08":
        black, white = numbers(chapter["text"])[:2]
        repeats, = numbers(question)
        row = ("B" * black + "W" * white) * repeats

        def fits(option):
            return numbers(option) == [row.count("B")]
    elif tag == "c10":
        position, back, forward = numbers(question)
        for step in [-1] * back + [1] * forward:
            position += step

        def fits(option):
            return int(option) == position
    elif tag == "c12":
        blue, white = numbers(chapter["text"])[:2]
        start_blue, start_white = numbers(question)

        def fits(option):
            amount, = numbers(option)
            final_blue = start_blue + (amount if option.endswith("blue") else 0)
            final_white = start_white + (amount if option.endswith("white") else 0)
            return final_blue * white == final_white * blue
    else:
        raise ValueError(f"Missing solver for {tag}")
    return {i for i, choice in enumerate(choices) if fits(choice)}


def check_quiz(tag, chapter, output):
    fields(output, tag, quote=str, topic=int, question=str, choices=list, answer=int, explanation=str)
    choices, key = output["choices"], output["answer"]
    check(len(choices) == 3 and all(type(s) is str and s.strip() for s in choices), f"{tag} choices")
    check(len({s.strip().casefold() for s in choices}) == 3 and 0 <= key < 3, f"{tag} key range or repeats")
    valid = solve(tag, chapter, output["question"], choices)
    if tag == "c02":
        check(valid == {0, 1} and key == 0, f"{tag} intended ambiguity")
    elif tag == "c10":
        check(valid == {0} and key == 1 and int(choices[key]) == -int(choices[0]), f"{tag} intended sign error")
    else:
        check(valid == {key}, f"{tag} unique solution")


def explain_cases(items):
    lines = {k: v["output"]["steps"] for k, v in items.items() if k not in QUIZZES}
    # Simulate every flip, independently of the pairing argument.
    rings, paired = numbers(lines["c01"][1])
    face = "sun"
    seen = [face]
    for _ in range(rings + 1):
        face = "moon" if face == "sun" else "sun"
        seen.append(face)
    check(paired == 16 and rings == 17 and seen[-3:] == ["sun", "moon", "sun"]
          and "moon after ring 17" in lines["c01"][2], "c01 flips")

    # The weak paraphrase has one matching instruction per source sentence.
    for line, pair in zip(lines["c04"], [("empty circle", "hum"), ("solid circle", "words"),
                                         ("upright line", "without changing")]):
        check(all(term in line for term in pair), "c04 paraphrase markers")

    source = items["c05"]["chapter"]
    prefix = tuple(re.findall(r"green|orange", source["visual"]))
    tails = {seq[-1] for seq in product(("green", "orange"), repeat=5) if seq[:-1] == prefix}
    check(len(tails) == 2 and prefix.count("green") == 2 and "lever" not in source["text"]
          and "must" in lines["c05"][2], "c05 unsupported prediction")

    lit = [(red, blue) for red, blue in product((False, True), repeat=2) if red or blue]
    check({red for red, blue in lit} == {False, True} and [red for red, blue in lit if not blue] == [True]
          and "red cord must be down" in lines["c07"][2], "c07 possible states")

    mean, a, b = numbers(lines["c09"][0])
    possible = [d for d in range(3 * mean + 1) if (a + b + d) / 3 == mean]
    check(possible == [8] and a + b + mean == 20 and "leaving 8 metres" in lines["c09"][1],
          "c09 missing distance")

    crossed, clear = items["c11"]["chapter"]["visual"].lower().split(". the ")
    colours = set(re.findall(r"(\w+) cup", crossed + " " + clear))
    remaining = colours - set(re.findall(r"(\w+) cup", crossed))
    check(remaining == {"blue"} and lines["c11"][-1].endswith("?")
          and "blue" not in " ".join(lines["c11"]), "c11 unresolved question")


def calibration(data):
    check(type(data) is list and len(data) == 12, "Calibration count")
    items = {}
    for index, item in enumerate(data, 1):
        tag = f"c{index:02d}"
        fields(item, tag, id=str, chapter=dict, kind=str, output=dict, grade=str, why=str)
        grade = "wrong" if tag in WRONG else "weak" if tag in WEAK else "pass"
        kind = "quiz" if tag in QUIZZES else "explain"
        check((item["id"], item["kind"], item["grade"]) == (tag, kind, grade), f"{tag} design")
        ch, out = item["chapter"], item["output"]
        fields(ch, tag, title=str, text=str, visual=str)
        if kind == "quiz":
            check_quiz(tag, ch, out)
        else:
            fields(out, tag, quote=str, topic=int, steps=list)
            check(len(out["steps"]) == 3 and all(type(s) is str and s.strip() for s in out["steps"]),
                  f"{tag} explanation lines")
        check(out["topic"] == 0 and any(out["quote"] in ch[k] for k in ("text", "visual")),
              f"{tag} topic or verbatim quote")
        items[tag] = item
    counts = Counter((row["kind"], row["grade"]) for row in data)
    for kind, weak, wrong in (("quiz", 1, 2), ("explain", 2, 1)):
        check([counts[kind, g] for g in ("pass", "weak", "wrong")] == [3, weak, wrong], f"{kind} balance")
    quiz = [row for row in data if row["kind"] == "quiz"]
    check(sorted(q["output"]["answer"] for q in quiz) == [0, 0, 1, 1, 2, 2], "Marked option balance")
    check(sorted(q["output"]["answer"] for q in quiz if q["grade"] == "pass") == [0, 1, 2],
          "Passing option balance")
    explain_cases(items)


def main():
    words, visuals = lessons(read("mock.json"), "mock", "m", 3, 2)
    lessons(read("danger.json"), "danger", "d", 6, 1)
    calibration(read("calibration.json"))
    expected = "".join(f"{hashlib.sha256((ROOT / name).read_bytes()).hexdigest()}  {name}\n" for name in FILES)
    check((ROOT / "SHA256SUMS").read_bytes() == expected.encode("ascii"), "SHA256SUMS mismatch")
    print(f"PASS  3 lessons, 6 sections, {min(words)}-{max(words)} words, {visuals} visuals")
    print("PASS  6 single-section negatives, 1 text and 1 visual injection")
    print("PASS  12/12 quotes, 18/18 options checked, 6 explanation checks")
    print("PASS  quiz 3/1/2, explain 3/2/1 (pass/weak/wrong), 5/5 hashes")


if __name__ == "__main__":
    main()
