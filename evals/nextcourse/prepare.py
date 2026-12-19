"""Stream OULAD's click log out of the pinned archive into a compact local cache.

Never extracts the 454 MB studentVle.csv to disk. Writes one file per split so
that development runs cannot load final-split events by accident:

  .local/nextcourse/cache/dev.npz     presentations 2013B, 2013J, 2014B
  .local/nextcourse/cache/final.npz   presentations 2014J (sealed)

Each file holds distinct (presentation, student, site, day) rows with summed
clicks, the planned schedule of every VLE item and every registration window.
Only module, presentation, integer IDs, days and click counts are kept.
Demographics (studentInfo.csv) and assessment scores are never read.

Prints row counts for the development split only.
"""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import numpy as np

from .fetch import LOCAL, PINNED_SHA256, RAW_DIR, ZIP_NAME, fetch, inner_zip, sha256

CACHE = LOCAL / "cache"
FINAL_PRESENTATIONS = ("2014J",)
SPLIT_OF = lambda pres: "final" if pres in FINAL_PRESENTATIONS else "dev"  # noqa: E731


def _int(x, default=None):
    x = (x or "").strip()
    if x in ("", "?"):
        return default
    return int(float(x))


DAY_OFFSET = 64  # OULAD days start at -25; shift to non-negative


def _pack(pid, student, site, day):
    if not (0 <= pid < 64 and 0 <= student < 1 << 23 and 0 <= site < 1 << 22 and -64 <= day < 448):
        raise ValueError(f"value outside packing range: {(pid, student, site, day)}")
    return (((pid << 23 | student) << 22 | site) << 9) | (day + DAY_OFFSET)


def _unpack(k):
    k = np.asarray(k, dtype=np.int64)
    day = (k & 511) - DAY_OFFSET
    site = (k >> 9) & ((1 << 22) - 1)
    student = (k >> 31) & ((1 << 23) - 1)
    pid = k >> 54
    return pid, student, site, day


def _members(z):
    return {i.filename.rsplit("/", 1)[-1]: i.filename for i in z.infolist()}


def prepare() -> dict:
    archive = RAW_DIR / ZIP_NAME
    if not archive.exists():
        fetch()
    if sha256(archive) != PINNED_SHA256:
        raise SystemExit("archive digest does not match the pinned SHA-256; refetch")
    z = inner_zip(archive)
    names = _members(z)
    pres_ids: dict[tuple[str, str], int] = {}
    items = {"dev": [], "final": []}
    for r in csv.DictReader(io.TextIOWrapper(z.open(names["vle.csv"]), encoding="utf-8")):
        key = (r["code_module"], r["code_presentation"])
        pid = pres_ids.setdefault(key, len(pres_ids))
        items[SPLIT_OF(key[1])].append((pid, int(r["id_site"]), r["activity_type"],
                                        _int(r["week_from"], -1), _int(r["week_to"], -1)))
    lengths = {}
    for r in csv.DictReader(io.TextIOWrapper(z.open(names["courses.csv"]), encoding="utf-8")):
        key = (r["code_module"], r["code_presentation"])
        pres_ids.setdefault(key, len(pres_ids))
        lengths[pres_ids[key]] = int(r["module_presentation_length"])
    regs = {"dev": [], "final": []}
    for r in csv.DictReader(io.TextIOWrapper(z.open(names["studentRegistration.csv"]), encoding="utf-8")):
        key = (r["code_module"], r["code_presentation"])
        regs[SPLIT_OF(key[1])].append((pres_ids[key], int(r["id_student"]),
                                       _int(r["date_registration"], -10**6),
                                       _int(r["date_unregistration"], 10**6)))
    # Pack (pid, student, site, day) into one int64 and aggregate with numpy.
    # 10.6M rows fit in ~170 MB here; a dict of tuples would need over 1 GB.
    keys = {"dev": [], "final": []}
    vals = {"dev": [], "final": []}
    buf = {"dev": ([], []), "final": ([], [])}

    def flush(split):
        k, v = buf[split]
        if k:
            keys[split].append(np.array(k, dtype=np.int64))
            vals[split].append(np.array(v, dtype=np.int64))
            buf[split] = ([], [])

    with z.open(names["studentVle.csv"]) as raw:
        for r in csv.reader(io.TextIOWrapper(raw, encoding="utf-8")):
            if r[0] == "code_module":
                continue
            key = (r[0], r[1])
            split = SPLIT_OF(key[1])
            k, v = buf[split]
            k.append(_pack(pres_ids[key], int(r[2]), int(r[3]), int(r[4])))
            v.append(int(r[5]))
            if len(k) >= 500_000:
                flush(split)
    acc = {}
    for split in ("dev", "final"):
        flush(split)
        kk = np.concatenate(keys[split]) if keys[split] else np.zeros(0, np.int64)
        vv = np.concatenate(vals[split]) if vals[split] else np.zeros(0, np.int64)
        uniq, inv = np.unique(kk, return_inverse=True)
        acc[split] = (uniq, np.bincount(inv, weights=vv, minlength=len(uniq)).astype(np.int64))
        del kk, vv, inv
    CACHE.mkdir(parents=True, exist_ok=True)
    pres_table = [{"pid": v, "module": k[0], "presentation": k[1], "length": lengths.get(v),
                   "split": SPLIT_OF(k[1])} for k, v in sorted(pres_ids.items(), key=lambda kv: kv[1])]
    summary = {}
    for split in ("dev", "final"):
        uniq, clicks = acc[split]
        pid, student, site, day = _unpack(uniq)
        order = np.lexsort((site, student, day, pid))
        ev = np.stack([pid, student, site, day], axis=1)[order].astype(np.int32)
        clicks = np.minimum(clicks[order], np.iinfo(np.int32).max).astype(np.int32)
        it = items[split]
        rg = regs[split]
        np.savez_compressed(
            CACHE / f"{split}.npz",
            ev_pid=ev[:, 0], ev_student=ev[:, 1], ev_site=ev[:, 2], ev_day=ev[:, 3].astype(np.int16),
            ev_clicks=clicks,
            item_pid=np.array([x[0] for x in it], np.int32), item_site=np.array([x[1] for x in it], np.int32),
            item_type=np.array([x[2] for x in it]), item_week_from=np.array([x[3] for x in it], np.int16),
            item_week_to=np.array([x[4] for x in it], np.int16),
            reg_pid=np.array([x[0] for x in rg], np.int32), reg_student=np.array([x[1] for x in rg], np.int32),
            reg_from=np.array([x[2] for x in rg], np.int32), reg_to=np.array([x[3] for x in rg], np.int32),
        )
        summary[split] = {"rows": int(len(ev)), "items": len(it), "registrations": len(rg)}
    (CACHE / "presentations.json").write_text(json.dumps(pres_table, indent=1) + "\n")
    (CACHE / "source.json").write_text(json.dumps({"archive_sha256": PINNED_SHA256}) + "\n")
    print(json.dumps({"dev": summary["dev"], "final": "written, not profiled"}))
    return summary


if __name__ == "__main__":
    prepare()
