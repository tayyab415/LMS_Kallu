"""Build timeline from narration audio, render frames with PIL, encode with ffmpeg.
python3 render.py --stills   -> PNG stills per scene in build/stills
python3 render.py            -> final mp4 + srt + script.md"""
import subprocess, sys, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from lines import SCENES, sub
from gfx import *
from scenes import DRAW

HERE = Path(__file__).parent
OUT = HERE.parent
AUD = HERE / "audio"
FAST = HERE / "audio_fast"
FAST.mkdir(exist_ok=True)
SR = 24000
FPS = 30
TEMPO = 1.1
LEAD, GAP, TAIL = 0.5, 0.3, 0.8


def fast_wav(src):
    dst = FAST / src.name
    if not dst.exists():
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-filter:a", f"atempo={TEMPO}",
                        "-ar", str(SR), "-ac", "1", "-sample_fmt", "s16", str(dst)], check=True)
    with wave.open(str(dst)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)


def timeline():
    scenes, pcm, t = [], [], 0.0
    for sc in SCENES:
        start = t
        cues, ends = [], []
        lt = LEAD
        pcm.append(np.zeros(int(LEAD * SR), np.int16))
        for i, ln in enumerate(sc["lines"]):
            a = fast_wav(AUD / f"{sc['id']}_{i:02d}.wav")
            cues.append(lt)
            d = len(a) / SR
            ends.append(lt + d)
            pcm.append(a)
            g = GAP if i < len(sc["lines"]) - 1 else TAIL
            pcm.append(np.zeros(int(g * SR), np.int16))
            lt += d + g
        # snap scene length to whole frames, pad audio to match
        T = round(lt * FPS) / FPS
        have = sum(len(p) for p in pcm) - int(start * SR)
        need = int(round(T * SR))
        if need > have:
            pcm.append(np.zeros(need - have, np.int16))
        elif need < have:
            pcm[-1] = pcm[-1][:len(pcm[-1]) - (have - need)]
        scenes.append(dict(sc=sc, start=start, T=T, cues=cues, ends=ends))
        t = start + T
    return scenes, np.concatenate(pcm), t


def wrap(text, size, maxw):
    f = font(size, "m")
    words, lines, cur = text.split(), [], ""
    for w in words:
        nxt = (cur + " " + w).strip()
        if f.getlength(nxt) <= maxw:
            cur = nxt
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def draw_sub(g, text):
    size = 42
    lines = wrap(text, size, 1640)
    while len(lines) > 2:
        size -= 3
        lines = wrap(text, size, 1700)
    lh = size * 1.3
    hgt = lh * len(lines) + 34
    y1 = 1052
    y0 = y1 - hgt
    maxw = max(font(size, "m").getlength(l) for l in lines)
    with fade(g, 1, BG):
        g.rect((960 - maxw / 2 - 36, y0, 960 + maxw / 2 + 36, y1), fill=(34, 40, 50), r=18)
    for i, l in enumerate(lines):
        g.d.text((960, y0 + 17 + lh * i + lh / 2), l, font=font(size, "m"), fill=(255, 255, 255), anchor="mm")


def header(g, si, sc):
    part = "Part 1 · The product" if si < 6 else "Part 2 · The market"
    g.text((70, 62), part, 26, MUTED, "m", "lm")
    g.text((70, 100), sc["title"], 34, INK, "b", "lm")
    for k in range(len(SCENES)):
        x = 1840 - (len(SCENES) - 1 - k) * 26
        g.circle(x, 70, 7 if k == si else 5, fill=TEAL if k <= si else LINE)


def frame(scenes, si, tl):
    s = scenes[si]
    img = Image.new("RGB", (W, H), BG)
    g = Ctx(img, ImageDraw.Draw(img))
    # scene fade in/out
    a = min(1.0, tl / 0.35, (s["T"] - tl) / 0.35)
    with fade(g, max(0.0, a)):
        header(g, si, s["sc"])
        DRAW[s["sc"]["id"]](g, tl, s["cues"], s["T"])
    # subtitle for the line being spoken (hold through the gap after it)
    for i, (c0, c1) in enumerate(zip(s["cues"], s["ends"])):
        nxt = s["cues"][i + 1] if i + 1 < len(s["cues"]) else c1 + 0.3
        if c0 - 0.05 <= tl < nxt - 0.02:
            draw_sub(g, sub(s["sc"]["lines"][i]))
    return img


def fmt(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s_, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s_:02d},{ms:03d}"


def write_srt(scenes, path):
    out, n = [], 1
    for s in scenes:
        for i, (c0, c1) in enumerate(zip(s["cues"], s["ends"])):
            nxt = s["cues"][i + 1] if i + 1 < len(s["cues"]) else c1 + 0.3
            out.append(f"{n}\n{fmt(s['start'] + c0)} --> {fmt(s['start'] + nxt - 0.02)}\n{sub(s['sc']['lines'][i])}\n")
            n += 1
    path.write_text("\n".join(out), encoding="utf-8")


def write_script(scenes, path):
    L = ["# Audit explainer: narration by scene", "",
         "Voice: Sarvam Bulbul `bulbul:v4-flash`, speaker `simran_en_narration`, sped up 10% in post. "
         "Each line below is the subtitle text; where the spoken text differs (numbers, acronyms), it is shown after \"Spoken:\".", ""]
    for k, s in enumerate(scenes):
        L.append(f"## {k + 1}. {s['sc']['title']} ({fmt(s['start'])[3:8]}, {s['T']:.0f} s)")
        L.append("")
        for ln in s["sc"]["lines"]:
            L.append(f"- {sub(ln)}")
            if ln[1] is not None and ln[1].strip('"') != ln[0]:
                L.append(f"  - Spoken: {ln[0]}")
        L.append("")
    path.write_text("\n".join(L), encoding="utf-8")


def main():
    scenes, pcm, total = timeline()
    print(f"total {total:.1f}s")
    for s in scenes:
        print(f"  {s['sc']['id']} start {s['start']:6.1f} len {s['T']:5.1f}  {s['sc']['title']}")
    if "--stills" in sys.argv:
        d = HERE / "stills"
        d.mkdir(exist_ok=True)
        only = sys.argv[sys.argv.index("--stills") + 1:] or [s["sc"]["id"] for s in scenes]
        for si, s in enumerate(scenes):
            if s["sc"]["id"] not in only:
                continue
            ts = [s["ends"][-1] - 0.1] + [(s["cues"][i] + s["ends"][i]) / 2 for i in range(len(s["cues"]))]
            for j, tl in enumerate(ts):
                frame(scenes, si, tl).save(d / f"{s['sc']['id']}_{j}.png")
        return
    wav = HERE / "narration.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    mp4 = OUT / "audit-explainer.mp4"
    nframes = int(round(total * FPS))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", str(wav), "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p", "-tune", "stillimage",
           "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", "-shortest", str(mp4)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    si = 0
    for f in range(nframes):
        t = f / FPS
        while si + 1 < len(scenes) and t >= scenes[si + 1]["start"]:
            si += 1
        p.stdin.write(frame(scenes, si, t - scenes[si]["start"]).tobytes())
        if f % 900 == 0:
            print("frame", f, "/", nframes, flush=True)
    p.stdin.close()
    p.wait()
    write_srt(scenes, OUT / "audit-explainer.srt")
    write_script(scenes, OUT / "script.md")
    print("done", mp4)


if __name__ == "__main__":
    main()
