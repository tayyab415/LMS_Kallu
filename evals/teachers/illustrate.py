"""Render the separate post-review teaching examples with original diagrams.

Each solution uses the exact pause and the three steps in worked.py. Nothing
here runs in the learner app or modifies the frozen teacher outputs.
"""
from __future__ import annotations
import argparse
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw

from learning import clips
from .corpus import ROOT, catalog
from .replays import stamp, math_face, check
from .worked import items

OUT = ROOT / ".local/teachers/illustrated"
BG, PANEL, DIM, LINE = "#0c1423", "#132337", "#bac8df", "#2a4059"
TEXT, GRAPE, GOLD, MINT, CORAL = "#f6f9ff", "#b7b1ff", "#ffcf82", "#89edd0", "#fba9ab"
TITLES = {
    "gp-01":"Returning to time", "gp-02":"Shifting the whole formula", "gp-03":"A delayed start",
    "gp-04":"Differentiate first", "gp-05":"Checking convergence", "gp-06":"Two angles, two terms",
    "threeblue-01":"Reading coordinates", "threeblue-02":"Weights on the axes",
    "threeblue-03":"Follow the origin", "threeblue-04":"Order of operations",
    "threeblue-05":"Where the columns come from", "threeblue-06":"Two products, one area",
}


def ease(t):
    v=max(0,min(1,t))
    return v*v*(3-2*v)


@lru_cache(None)
def step_card(idx, step):
    pic=Image.frombytes("RGB",(448,648),clips.card(idx,step,font=math_face))
    d=ImageDraw.Draw(pic)
    d.rectangle([0,552,448,648],fill="#111b29")
    d.text((34,565),"Worked example",fill=DIM,font=clips.face(21))
    return pic


class Board:
    def __init__(self,lesson,ch,item):
        self.name=lesson["id"]
        self.steps=item["steps"]
        self.title=TITLES[self.name]
        self.subtitle=f"Section   {stamp(ch['start'])} – {stamp(ch['end'])}"
        self.base=Image.new("RGB",(1152,648),BG)
        d=ImageDraw.Draw(self.base)
        d.text((36,34), self.title,font=clips.face(35),fill=TEXT)
        d.text((36,89), self.subtitle,font=clips.face(22),fill=MINT)
        d.line([36,141,662,141],fill=LINE,width=2)
        d.text((36,583),"Orbit   /   "+("Laplace transforms" if self.name.startswith("gp") else "Linear algebra"),
               font=clips.face(22),fill=DIM)

    def text(self,s,x=352,y=505,c=TEXT,n=36,maxw=610):
        f=math_face(n)
        while f.getlength(s)>maxw:
            n-=1
            f=math_face(n)
        assert n>=22,(s,n)
        self.d.text((x,y),s,fill=c,font=f,anchor="mm")

    def dot(self,p,c,r=8):
        x,y=p
        self.d.ellipse((x-r,y-r,x+r,y+r),fill=c)

    def line(self,a,b,c=LINE,w=2):
        self.d.line([a,b],fill=c,width=w)

    def arrow(self,a,b,c=MINT,w=6):
        self.line(a,b,c,w)
        angle=math.atan2(b[1]-a[1],b[0]-a[0])
        points=[(b[0]-16*math.cos(angle+i),b[1]-16*math.sin(angle+i)) for i in (-.46,.46)]
        self.d.polygon([b,*points],fill=c)

    def grid(self,origin=(346,325),s=36,ylo=-4,yhi=4):
        x,y=origin
        for k in range(-6,7):
            self.line((x+k*s,y-yhi*s),(x+k*s,y-ylo*s),DIM if not k else LINE)
        for k in range(ylo,yhi+1):
            self.line((x-6*s,y-k*s),(x+6*s,y-k*s),DIM if not k else LINE)
        self.dot(origin,TEXT,5)
        return lambda a,b:(x+s*a,y-s*b)

    def formula(self,labels,idx,p):
        for j,(explain,formula) in enumerate(labels[:idx+1]):
            x,y=352,230+j*135
            self.text(explain,y=y-26,c=DIM,n=26)
            self.text(formula,y=y+29+round(15*(1-p))*(idx==j),c=MINT if idx==j else TEXT,n=40)
            if idx==j:
                self.line((x-249,y+67),(x-249+498*p,y+67),GRAPE,3)

    def laplace(self,n,i,p):
        if n==1:
            self.formula([("Transformed signal","2F(s) − G(s)"),("Split the inverse","2 L⁻¹{F(s)} − L⁻¹{G(s)}"),
                          ("Time display","2f(t) − g(t)")],i,p)
        if n==2:
            self.formula([("Two appearances of s","s / (s² + 1)"),("Multiply by exp(−2t)","s  →  s + 2"),
                          ("Substitute in both places","(s + 2) / ((s + 2)² + 1)")],i,p)
            word="s / (s² + 1)"
            f=math_face(40)
            left=352-f.getlength(word)/2
            for j in (0,5):
                if i or p>j/9:
                    self.dot((left+f.getlength(word[:j])+f.getlength("s")/2,287+round(15*(1-p))*(i==0)),GOLD,4)
        if n==3:
            point=lambda x,y:(82+x*86,360-109*y)
            for x in range(7):
                self.line(point(x,-.2),point(x,1.4))
                self.text(str(x),point(x,0)[0],405,DIM,24)
            self.line(point(0,0),point(6.4,0),DIM)
            self.line(point(2,-.18),point(2,1.4),GOLD,3)
            self.text("Switch at t = 2",275,175,GOLD,29)
            end=(p*2 if not i else 2+4*p if i==1 else 6)
            def value(t):return 0 if t<2 else min((t-2)/2,1)
            points=[point(j/50,value(j/50)) for j in range(1+round(50*end))]
            if len(points)>1:self.d.line(points,fill=MINT,width=7)
            self.dot(point(end,value(end)),MINT)
            self.text(["Output = 0","f(t − 2) H(t − 2)","exp(−2s) F(s)"][i],c=MINT)
        if n==4:
            self.formula([("Keep s variable","− d/ds [ s / (s² + 4) ]"),("After the quotient rule","(s² − 4) / (s² + 4)²"),
                          ("For the decay exp(−3t)","(9 − 4) / 13² = 5 / 169")],i,p)
        if n==5:
            # Integral from s=1 to a finite upper limit R, for cos(t)/t.
            self.text("s = 1      ½ log((R² + 1) / 2)",y=189,n=35)
            R=1+9*p if not i else (10+40*p if i==1 else 50+50*p)
            loc=lambda x:(94+4.98*x,451-50*.5*math.log((x*x+1)/2))
            self.line((94,215),(94,451),DIM)
            self.line((94,451),(629,451),DIM)
            curve=[loc(x/10) for x in range(10,round(10*R)+1)]
            if len(curve)>1:self.d.line(curve,fill=MINT,width=5)
            self.dot(loc(R),GOLD,8)
            self.text("Upper limit R = "+str(round(R)),y=513,c=GOLD,n=31)
        if n==6:
            self.formula([("a = 2,  b = 3,  t = π/6","2t = π/3       3t = π/2"),
                          ("Keep both terms","2 sin(π/3) − 3 sin(π/2) = √3 − 3"),
                          ("Divide by 2² − 3²","(√3 − 3) / (−5) ≈ 0.254")],i,p)

    def algebra(self,n,i,p):
        if n in (1,2):
            xy=self.grid(s=35)
            x=-3 if n==1 else 3
            y=2 if n==1 else -2
            a=x*p if i==0 else x
            b=0 if i==0 else (y*p if i==1 else (2 if n==1 else -2-2*p))
            self.arrow(xy(0,0),xy(a,0),GOLD)
            if i:self.arrow(xy(a,0),xy(a,b),GRAPE)
            if i==2:
                self.arrow(xy(0,0),xy(a,b),MINT)
                if n==1:
                    self.dot(xy(-2,3),CORAL)
                    self.text("Miss",*xy(-3.3,3.15),c=CORAL,n=26)
            label=(["x = −3","y = +2","[−3, 2]"] if n==1 else ["3i","3i − 2j","3i − 4j"])[i]
            self.text(label,c=MINT,y=524)
        if n==3:
            offset=0 if not i else (p if i==1 else 1)
            xy=self.grid()
            a=lambda x,y:xy(x+offset,y)
            for k in range(-4,5):
                self.line(a(k,-3),a(k,3),GRAPE,2)
            for k in range(-3,4):
                self.line(a(-4,k),a(4,k),GRAPE,2)
            self.dot(xy(0,0),GOLD,9)
            self.dot(a(0,0),MINT,9)
            if i:self.text("Moved",*a(2,1.2),c=MINT,n=24)
            self.text(["The marked zero","Shift every point to the right","[0, 0]  →  [1, 0]"][i],y=522,c=MINT)
        if n==4:
            xy=self.grid()
            a=math.pi/2*(1 if i==2 else p if i else 0)
            x,y=3*math.cos(a),3*math.sin(a)
            self.arrow(xy(0,0),xy(x,y),MINT)
            if i==2:
                self.arrow(xy(0,0),xy(3*p,3),GOLD)
                self.text("SR",*xy(4.1,3),c=GOLD,n=27)
                self.text("RS",*xy(-1.15,3),c=MINT,n=27)
            self.text(["S(x,y) = (x + y, y)","R turns the arrow 90° left","RS and SR give different tips"][i],y=524,n=33)
        if n==5:
            for j,name in enumerate(("i","j","k")):
                x=206+j*144
                c=(MINT,GRAPE,GOLD)[j]
                self.text(name,x,207,c,36)
                self.d.rounded_rectangle((x-56,249,x+56,456),15,fill=PANEL,outline=c,width=3 if not j else 2)
                for h in range(3):
                    a=(2+h) if j==0 and (i==2 or (i==1 and p>(h+1)*.22)) else int(h==j)
                    self.text(str(a),x,282+h*65,c if j==0 or i==2 else DIM,39)
            self.text(["One column per direction","Replace column one","Columns two and three stay put"][i],y=523,n=32)
        if n==6:
            xy=self.grid((275,425),38,-1,6)
            u=0 if i==0 else (p if i==1 else 1)
            x,y=(3,2*u),(u,2)
            corners=[xy(0,0),xy(*x),xy(x[0]+y[0],x[1]+y[1]),xy(*y)]
            self.d.polygon(corners,fill="#1e554e",outline=MINT,width=4)
            self.arrow(corners[0],corners[1],GOLD)
            self.arrow(corners[0],corners[-1],GRAPE)
            self.text(["3 × 2 = 6","a = 3,   d = 2","6 − (1 × 2) = 4"][i],y=525,c=MINT)

    def frame(self,n):
        self.pic=self.base.copy()
        self.d=ImageDraw.Draw(self.pic)
        i,local=divmod(n,144)
        p=ease(local/88)
        fn=self.laplace if self.name.startswith("gp") else self.algebra
        fn(int(self.name[-2:]),i,p)
        self.pic.paste(step_card(i,self.steps[i]),(704,0))
        return self.pic


def render(board,path):
    cmd=["ffmpeg","-v","error","-nostdin","-y","-f","rawvideo","-pix_fmt","rgb24","-video_size","1152x648",
         "-framerate","24","-i","pipe:0","-an","-c:v","libx264","-threads","2","-crf","19",
         "-preset","veryfast","-pix_fmt","yuv420p","-movflags","+faststart",str(path)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for n in range(432):
            proc.stdin.write(board.frame(n).tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError(board.name)


def run(folder,mode):
    folder.mkdir(exist_ok=True,parents=True)
    examples=items()
    report=[]
    for name in ("gp","threeblue"):
        sheet=Image.new("RGB",(1440,1620))
        for n,(lesson,ch,item) in enumerate(r for r in examples if r[0]["id"].startswith(name)):
            key=lesson["id"]
            board=Board(lesson,ch,item)
            preview=[board.frame(x) for x in (72,216,360)]
            if mode=="preview":
                for j,image in enumerate(preview):
                    sheet.paste(image.resize((480,270),Image.Resampling.LANCZOS),(480*j,270*n))
                continue
            path=folder/(key+".mp4")
            if mode=="render":
                render(board,path)
            check(path,item["steps"],preview,n,sheet)
            report.append({"lesson":key,"topic":item["topic"],"start":ch["start"],"at":ch["end"],
                           "sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
            print(key,"checked",flush=True)
        sheet.save(folder/f"{name}.jpg",quality=94)
    if mode=="preview":return
    bank=json.loads((ROOT/"content/study.json").read_bytes())
    sheet=Image.new("RGB",(1440,1620))
    for i,l in enumerate(catalog()[0]["lessons"]):
        key=l["id"]
        s=bank[key+".0.explain"]["steps"]
        path=folder/(key+".mp4")
        if mode=="render":
            token=clips.clip(l,0,s,folder/"cache")
            path.write_bytes((folder/"cache"/(token+".mp4")).read_bytes())
        check(path,s,[],i,sheet)
        report.append({"lesson":key,"topic":0,"start":0,"at":l["chapters"][0]["end"],
                       "sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
    sheet.save(folder/"mock.jpg",quality=94)
    output=folder/"checked.json"
    if mode=="render":output.write_text(json.dumps(report,indent=2)+"\n")
    else:assert json.loads(output.read_bytes())==report
    print("Checked",len(report),"worked examples at 3 s, 9 s and 15 s.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["preview","render","verify"])
    parser.add_argument("--out",type=Path,default=OUT)
    args=parser.parse_args()
    run(args.out,args.mode)
