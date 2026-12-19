"""Check all 3 beats of a lesson side by side. No server, learner data or network."""
import argparse
from PIL import Image

from learning.learner import COURSES,ROOT
from .illustrations import panel


def sheet(course,lesson,t):
    img=Image.new("RGB",(3*354,3*326),"#ffffff")
    for row,chapter in enumerate(lesson["chapters"]):
        for beat in range(3):
            frame=panel(course,lesson["id"],row,chapter["title"],beat,t)
            img.paste(frame.resize((352,324),Image.Resampling.LANCZOS),(1+354*beat,1+326*row))
    return img


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course",choices=COURSES)
    parser.add_argument("--at",type=float,default=1)
    args=parser.parse_args()
    dest=ROOT/".local/boards"
    dest.mkdir(parents=True,exist_ok=True)
    for l in COURSES[args.course]["lessons"]:
        output=dest/(l["id"]+f"-{args.at:g}.png")
        sheet(args.course,l,args.at).save(output)
        print(output)
