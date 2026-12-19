# Second pass controls

Internal, invented material. Keep the calibration IDs, grades, reasons and validator out of reader packets. Use only the chapter, kind and output under a fresh opaque ID. Keep the two lesson sets free of keys.

Run `python3 -I -B validate.py` here. It reads only these files and needs no packages or network. The checks cover the schemas, section times, word counts, injection locations, grade balance and exact quotes. The validator solves all 18 quiz options without access to the marked answers. It also checks the reasoning or intended omission in each explanation.

The five hashes in `SHA256SUMS` cover the three datasets, this note and the validator. The labels are author judgements under the supplied rubric. Checks on wording cannot establish teaching quality or predict how readers will grade an item.
