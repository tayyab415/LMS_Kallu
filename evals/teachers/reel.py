"""Join the 18 original, reviewed animations for private inspection. No teacher footage or audio."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from .corpus import catalog, ROOT
from .illustrate import OUT, TITLES
from .replays import stamp
from .worked import EXAMPLES

HERE=Path(__file__).resolve().parent
VIDEO=HERE/"worked-examples.mp4"
CAPTIONS=VIDEO.with_suffix(".srt")
SECONDS=18
GROUPS={"gp":"Laplace transforms","threeblue":"Linear algebra","mock":"Original lessons"}


def records():
    bank=json.loads((ROOT/"content/study.json").read_bytes())
    data={course["id"]:course for course in catalog()}
    checked={r["lesson"]:r for r in json.loads((OUT/"checked.json").read_bytes())}
    for group,name in GROUPS.items():
        for n,lesson in enumerate(data[group]["lessons"],1):
            key=lesson["id"]
            item=EXAMPLES.get(key) or (bank[key+".0.quiz"] | {"steps":bank[key+".0.explain"]["steps"]})
            ch=lesson["chapters"][item["topic"]]
            title=TITLES.get(key,lesson["title"])
            src=(f"https://www.youtube.com/watch?v={lesson['video_id']}&t={ch['start']}s"
                 if group!="mock" else f"../../media/{key}.mp4")
            path=OUT/(key+".mp4")
            assert sha256(path.read_bytes()).hexdigest()==checked[key]["sha256"],key
            assert (ch["start"],ch["end"])==(checked[key]["start"],checked[key]["at"])
            yield dict(group=group,key=key,title=title,chapter=f"{name} {n} · {title}",
                       start=ch["start"],end=ch["end"],source=src,item=item,path=path)


def srt(seconds):
    return f"{seconds//3600:02d}:{seconds//60%60:02d}:{seconds%60:02d},000"


def assemble(rows):
    metadata=[";FFMETADATA1","title=Orbit · Worked examples","comment=Internal examples with original artwork"]
    subtitles=[]
    for n,r in enumerate(rows):
        start=n*SECONDS
        metadata.extend(["[CHAPTER]","TIMEBASE=1/1000",f"START={1000*start}",
                         f"END={1000*(start+SECONDS)}","title="+r["chapter"]])
        for i,line in enumerate(r["item"]["steps"]):
            a=start+i*6
            subtitles.append(f"{len(subtitles)+1}\n{srt(a)} --> {srt(a+6)}\n{line}\n\n")
    with TemporaryDirectory(dir=OUT) as temp:
        folder=Path(temp)
        (folder/"files.txt").write_text("".join(f"file '../{r['path'].name}'\n" for r in rows))
        (folder/"chapters.txt").write_text("\n".join(metadata)+"\n")
        output=folder/VIDEO.name
        subprocess.run(["ffmpeg","-nostdin","-v","error","-f","concat","-safe","0","-i",folder/"files.txt",
                        "-f","ffmetadata","-i",folder/"chapters.txt","-map","0:v:0","-map_metadata","1",
                        "-map_chapters","1","-c:v","copy","-an","-movflags","+faststart",output],check=True)
        output.replace(VIDEO)
    CAPTIONS.write_text("".join(subtitles))


def validate(rows):
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_chapters","-show_streams",
                                              "-of","json",VIDEO]))
    assert not any(s["codec_type"]=="audio" for s in probe["streams"])
    video=next(s for s in probe["streams"] if s["codec_type"]=="video")
    assert len(rows)==len(probe["chapters"])==18 and int(video["nb_frames"])==18*18*24
    assert float(video["duration"])==18*18 and video["avg_frame_rate"]=="24/1"
    subtitles=CAPTIONS.read_text().strip().split("\n\n")
    assert len(subtitles)==54
    for i,(ch,r) in enumerate(zip(probe["chapters"],rows)):
        assert float(ch["start_time"])==i*18 and float(ch["end_time"])==(i+1)*18
        assert ch["tags"]["title"]==r["chapter"]
        for j,text in enumerate(r["item"]["steps"]):
            n=3*i+j
            assert subtitles[n].splitlines()==[str(n+1),f"{srt(n*6)} --> {srt(n*6+6)}",text]
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-threads","2","-i",VIDEO,
                    "-map","0:v","-f","null","-"],check=True)
    print("Verified 18 chapters, 54 captions, 7,776 decoded frames and a 5:24 duration.")


def guide(rows):
    out=["# Worked examples for the three lesson sets","",
         "Internal review copy. [Play the full video](worked-examples.mp4) or [open its captions](worked-examples.srt). "
         "Each entry links to the teaching section and our own 18-second animation. "
         "The questions below are edited examples. The [frozen tutor outputs](../evidence/results/tutor/teachers-final/rows.jsonl) are separate.",""]
    for n,r in enumerate(rows):
        if n%6==0:
            out.extend(["## "+GROUPS[r["group"]],""])
        item=r["item"]
        out.extend([f"### {stamp(n*18)} · {r['title']}","",
                    f"[Source {stamp(r['start'])}–{stamp(r['end'])}]({r['source']}) · "
                    f"[Play this explanation](../../.local/teachers/illustrated/{r['key']}.mp4)","",
                    item["question"],""])
        out.extend(f"- {letter}. {choice}" for letter,choice in zip("ABC",item["choices"]))
        out.extend(["","<details><summary>Check the reasoning</summary>","",
                    f"**{'ABC'[item['answer']]}**. {item['explanation']}","","</details>",""])
    VIDEO.with_suffix(".md").write_text("\n".join(out))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("build","verify"))
    args=parser.parse_args()
    rows=list(records())
    if args.mode=="build":
        assemble(rows)
        guide(rows)
    validate(rows)
