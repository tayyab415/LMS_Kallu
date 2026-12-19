"""Index local WebVTT files or read one search phrase per line on standard input."""
import argparse
import json
from pathlib import Path
import sys

from learning import recordings
from learning.encoding import Encoder, REVISION, ROOT


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index",type=Path,default=ROOT/".local/recordings/library.npz")
    actions=parser.add_subparsers(dest="action",required=True)
    build=actions.add_parser("build",help="Replace the snapshot with this full list of captions")
    build.add_argument("webvtt",type=Path,nargs="+")
    search=actions.add_parser("search",help="Return up to three results, or an empty list")
    search.add_argument("--lesson",help="Recording ID (the caption file name without .vtt)")
    search.add_argument("--until",type=float,help="Only evidence ending at or before this second")
    search.add_argument("--evidence",action="store_true",help="Include the raw caption evidence")
    args=parser.parse_args()
    if args.action=="build":
        if args.index.resolve() in {f.resolve() for f in args.webvtt}:
            parser.error("Choose an index path separate from the inputs")
        items=recordings.read_vtt(args.webvtt)
        print(json.dumps(recordings.build(args.index,items,Encoder(),REVISION)))
        return
    if args.until is not None and not args.lesson:
        parser.error("--until requires --lesson")
    archive=recordings.Archive(args.index)
    for query in sys.stdin:
        if not query.strip():
            continue
        results=[]
        for hit in archive.search(query,lesson=args.lesson,until=args.until):
            seg=hit.passage
            record=dict(lesson=seg.lesson,seek=seg.at,start=hit.start,end=hit.end)
            if args.evidence:
                record["text"]=seg.text
            results.append(record)
        print(json.dumps(results,ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()
