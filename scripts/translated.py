"""Write the list of checked translations, content/translated.json.

A Hindi question is read by position against its English one, so the app serves a translation
only as the exact pair on this list. Run this after a translation or its English item has been
rebuilt, and only once each changed translation has been checked against its English: the
choices in the same order, the same answer, a note under the choice it describes.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from learning import learner, teacher

if __name__ == "__main__":
    found = teacher.translations()
    path = learner.ROOT / "content" / "translated.json"
    path.write_text(json.dumps(found, indent=0, sort_keys=True) + "\n")
    print(len(found), "translations listed in", path.name)
