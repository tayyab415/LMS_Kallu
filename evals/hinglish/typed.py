"""Add a second typed form of every question, spelled the way people have typed the words.

The romanized release used first (ai4bharat/IndicQA-romanized) spells many Hindi words as
English lookalikes: "key" for की, "kiss" for किस, "they" for थे. Encoders read those as English.
This file re-types each question word by word from spellings people produced:

1. sentences: Dakshina's 10,000 Hindi Wikipedia sentences typed in Latin letters by native
   speakers, aligned word by word (Google, CC BY-SA 4.0).
2. word list: Dakshina's lexicon of attested spellings with counts.
3. Aksharantar (ai4bharat/Aksharantar, hin.zip): collected spellings (AK-Freq, CC BY), then
   Wikidata names, then pairs mined from text (CC0). Its "Existing" source is skipped: it holds
   pairs such as थी = "whas".
4. A word found nowhere keeps the first release's spelling when the two questions line up
   word for word, else our own rule.

Each word occurrence draws one spelling from the first source that has the word, in proportion
to how often people typed it that way (seeded). Nothing here reads a passage or a label.

Writes `human` into .local/hinglish/queries.jsonl. Run:
python3 -m evals.hinglish.typed
"""
import collections
import json
import random
import re
from pathlib import Path

from learning import hinglish

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / ".local/hinglish"
PAIRS = OUT / "raw/aksharantar/hin"
DAKSHINA = OUT / "raw/dakshina/dakshina_dataset_v1.0/hi"
SEED = 20261221
LATER = [("collected", {"AK-Freq"}), ("names", {"Wikidata"}), ("mined", {"Samanantar", "IndicCorp"})]
DEVANAGARI = re.compile("[%s-%s%s-%s]+" % tuple(map(chr, (0x900, 0x963, 0x970, 0x97f))))


def table():
    """Sources in order of trust; each maps a Devanagari word to spelling counts."""
    sentences, listed = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for line in open(DAKSHINA / "romanized/hi.romanized.rejoined.aligned.cased_nopunct.tsv", encoding="utf8"):
        parts = line.rstrip("\n").split("\t")
        if len(parts) == 2 and DEVANAGARI.fullmatch(parts[0]) and re.fullmatch("[A-Za-z]+", parts[1]):
            sentences[parts[0]][parts[1].lower()] += 1
    for part in ("train", "dev", "test"):
        for line in open(DAKSHINA / f"lexicons/hi.translit.sampled.{part}.tsv", encoding="utf8"):
            word, spelling, count = line.rstrip("\n").split("\t")
            if re.fullmatch("[a-z]+", spelling):
                listed[word][spelling] += int(count)
    later = [collections.defaultdict(collections.Counter) for _ in LATER]
    for part in ("train", "valid", "test"):
        for line in open(PAIRS / f"hin_{part}.json", encoding="utf8"):
            r = json.loads(line)
            spelling = r["english word"].strip().lower()
            if not re.fullmatch("[a-z]+", spelling):
                continue
            for tier, (_, sources) in zip(later, LATER):
                if r["source"] in sources:
                    tier[r["native word"].strip()][spelling] = 1
    return [("sentences", sentences), ("word list", listed)] + [(n, t) for (n, _), t in zip(LATER, later)]


def main():
    tiers = table()
    path = OUT / "queries.jsonl"
    queries = [json.loads(l) for l in path.read_text().splitlines()]
    used = collections.Counter()
    for q in queries:
        rng = random.Random(f"{SEED}:{q['id']}")
        native = DEVANAGARI.findall(q["native"])
        first = re.findall("[A-Za-z]+", q["roman"])
        aligned = len(native) == len(first)
        spot = iter(range(len(native)))

        def spell(match):
            word, i = match.group(0), next(spot)
            for name, tier in tiers:
                if word in tier:
                    used[name] += 1
                    spellings = sorted(tier[word])
                    return rng.choices(spellings, [tier[word][x] for x in spellings])[0]
            if aligned:
                used["first release"] += 1
                return first[i].lower()
            used["rule"] += 1
            return hinglish.spell(word).lower()

        q["human"] = DEVANAGARI.sub(spell, q["native"])
    path.write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in queries))
    total = sum(used.values())
    info = json.loads((OUT / "build.json").read_text())
    info["human_spelling_sources"] = {k: round(v / total, 4) for k, v in used.most_common()}
    info["human_spelling_words"] = total
    (OUT / "build.json").write_text(json.dumps(info, indent=1))
    print(info["human_spelling_sources"], total)
    for q in queries[:8]:
        print(q["native"], "|", q["human"])


if __name__ == "__main__":
    main()
