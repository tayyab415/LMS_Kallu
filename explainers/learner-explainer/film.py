"""Internal movie. Read the checks in README.md before regenerating speech or frames."""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import wave

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
from .story import CAPTIONS, CUES, HERE, VOICE

ROOT = HERE.parents[1]
WORK = ROOT / ".local/walk"
SHOTS = WORK/"screens"
RESULTS = ROOT / "evals/evidence/results"
FONT = str(ROOT/"content/display.ttf")
WIDTH, HEIGHT, FPS, RATE = 1920, 1080, 30, 24000
SAMPLES = RATE//FPS
WHITE, GRAY, DIM = "#f7f8ff", "#c4cdea", "#8697c5"
LINE, PANEL, NAVY = "#40507b", "#192645", "#0b1124"
IRIS, GOLD, MINT, ROSE = "#b5b0ff", "#ffd184", "#85edcf", "#ff9f98"
FPS_BETWEEN = 10
load = lambda p: json.loads(p.read_bytes())
RESULT = load(RESULTS/"replay-final.json")
OTHER = load(RESULTS/"challenger-final.json")
SIZE = RESULT["info"]["queries"]
APP_RATES = [(s,t,d["metrics"][k]["hit@3"]["mean"]) for s,t,d,k in [
    ("Original","History",RESULT,"initial[history_only]"),
    ("Revised","History",RESULT,"product[history_only]"),
    ("Opening rule","History + schedule",RESULT,"history_discipline_new_runs"),
    ("Research model","Richer catalogue + history",OTHER,"lightfm[hybrid_beta1]")]]
assert SIZE == OTHER["info"]["queries"] == 11866
assert [round(p*100) for _,_,p in APP_RATES] == [4,11,25,29]
MISS = next(r["output"] for r in map(json.loads,(RESULTS/"tutor/teachers-final/rows.jsonl").read_text().splitlines())
            if r["id"]=="gp.6.2.quiz")
assert MISS["choices"] == ["0","−3/5","3/5"] and MISS["answer"]==2
cv2.setNumThreads(1)


def normal(s):
    for word,value in {"won't":"will not", "doesn't":"does not", "three":"3", "four":"4", "six":"6", "thirteen":"13",
                       "eleven":"11", "twenty five":"25", "twenty nine":"29", "enrolments":"enrollments"}.items():
        s = re.sub(r"\b"+word+r"\b",value,s.lower())
    return re.findall("[a-z0-9]+",s)


def check_speech(key, text, ledger):
    row = ledger[key]
    assert row["text"] == text and row["sha256"] == hashlib.sha256((VOICE/(key+".wav")).read_bytes()).hexdigest()
    assert normal(row["heard"]) == normal(text), (key, row["heard"], text)
    with wave.open(str(VOICE/(key+".wav")), "rb") as f:
        assert f.getframerate()==RATE and f.getnchannels()==1 and f.getsampwidth()==2
        audio=np.frombuffer(f.readframes(f.getnframes()),dtype="<i2")
    # Keep a 40 ms pad around real speech. Large provider delays make the captions drift.
    signal=np.flatnonzero(np.abs(audio.astype(float))>280)
    assert signal.size
    return audio[max(0,signal[0]-960):signal[-1]+960].tobytes()


def stamp(frame):
    ms=round(frame*1000/FPS)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def prepare():
    ledger=load(VOICE/"speech.json")
    cursor,scenes,srt=0,[],[]
    with wave.open(str(WORK/"voice.wav"),"wb") as dest:
        dest.setparams((1,2,RATE,0,"NONE","NONE"))
        for i,(k,text,source) in enumerate(CUES):
            assert (ROOT/source).is_file(), source
            speech=check_speech(k,text,ledger)
            lead=7 if i==0 else 3
            spoken=math.ceil(len(speech)/(2*SAMPLES))
            end=cursor+lead+spoken
            duration=lead+spoken+FPS_BETWEEN+(19 if i==len(CUES)-1 else 0)
            caption=CAPTIONS.get(k,text)
            scenes.append(dict(id=k,start=cursor,voice=cursor+lead,stop=end,frames=duration,caption=caption))
            srt.append(f"{i+1}\n{stamp(cursor+lead)} --> {stamp(end+3)}\n"+"\n".join(wrap(caption,1710,46,500))+"\n")
            dest.writeframes(bytes(lead*SAMPLES*2)+speech+bytes((duration-lead)*SAMPLES*2-len(speech)))
            cursor+=duration
    (HERE/"orbit.srt").write_text("\n".join(srt))
    (HERE/"timing.json").write_text(json.dumps(dict(fps=FPS,frames=cursor,scenes=scenes),indent=2)+"\n")
    return scenes,cursor


@lru_cache(None)
def font(size,weight=500):
    f=ImageFont.truetype(FONT,size)
    f.set_variation_by_axes([weight])
    return f


@lru_cache(None)
def mathfont(size):
    for path in [os.environ.get("ORBIT_MATH_FONT"),"/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
        if path and Path(path).is_file():return ImageFont.truetype(path,size)
    raise SystemExit("Set ORBIT_MATH_FONT to a font with maths symbols.")


@lru_cache(None)
def wrap(s,width,size,weight):
    f=font(size,weight)
    if f.getlength(s)<=width:return [s]
    words=s.split()
    pairs=[(" ".join(words[:i])," ".join(words[i:])) for i in range(1,len(words))]
    a,b=min(pairs,key=lambda p: max(f.getlength(p[0]),f.getlength(p[1])))
    assert max(f.getlength(a),f.getlength(b))<=width,(s,size)
    return [a,b]


def smooth(t):
    v=max(0,min(1,t))
    return v*v*(3-2*v)


@lru_cache(None)
def sky():
    y,x=np.ogrid[0:HEIGHT,0:WIDTH]
    field=np.zeros((HEIGHT,WIDTH,3),dtype=np.float32)
    field[:]=[10,16,34]
    for cx,cy,rgb in [(1370,220,(26,32,76)),(120,830,(8,26,39)),(1910,950,(19,14,47))]:
        field+=np.exp(-(((x-cx)/700)**2+((y-cy)/630)**2))[:,:,None]*rgb
    rng=np.random.default_rng(2026)
    field+=rng.normal(0,.55,(HEIGHT,WIDTH,1))
    im=Image.fromarray(np.uint8(field))
    draw=ImageDraw.Draw(im)
    for _ in range(610):
        x,y=map(int,rng.random(2)*[WIDTH,HEIGHT])
        r=int(rng.choice([0,1,1,1,2]))
        draw.ellipse([x-r,y-r,x+r,y+r],fill=("#323e69","#344164","#455478")[r])
    draw.rectangle((0,894,WIDTH,HEIGHT),fill="#090e1e")
    draw.line([(0,894),(WIDTH,894)],fill="#273252",width=2)
    return im


@lru_cache(maxsize=42)
def tile(name,w,h,crop=None):
    path=ROOT/"web/art/moon.jpg" if name=="moon" else SHOTS/(name+".png")
    img=Image.open(path).convert("RGB")
    if crop:img=img.crop(crop)
    img=ImageOps.contain(img,(w,h),Image.Resampling.LANCZOS)
    mask=Image.new("L",img.size,0)
    d=ImageDraw.Draw(mask)
    d.rounded_rectangle([0,0,img.width-1,img.height-1],radius=round(img.width*.026) if name=="continue" else min(30,img.height//8),fill=255)
    if name=="moon":
        mask=Image.new("L",img.size,0)
        ImageDraw.Draw(mask).ellipse([3,3,img.width-3,img.height-3],fill=255)
    return img,mask


class Movie:
    def __init__(self):
        self.cap = cv2.VideoCapture(str(SHOTS/"explain.mp4"))
        self.movie = cv2.VideoCapture(str(ROOT/"media/phases.mp4"))

    def text(self,x,y,s,size=48,c=WHITE,b=500,align="lm",maxw=1850):
        f=mathfont(size) if any(ch in s for ch in "π√≈") else font(size,b)
        assert f.getlength(s)<=maxw,(s,size,maxw)
        self.d.text((x,y),s,font=f,anchor=align,fill=c)

    def label(self,x,y,s,size=44,c=WHITE,b=500,maxw=1770):
        self.text(x,y,s,size,c,b,"mm",maxw)

    def panel(self,x,y,w,h,color=PANEL,border=LINE,r=32):
        self.d.rounded_rectangle([x,y,x+w,y+h],r,fill=color,outline=border,width=2)

    def dot(self,x,y,r,c):
        self.d.ellipse((round(x-r),round(y-r),round(x+r),round(y+r)),fill=c)

    def screen(self,name,cx,cy,w,h,crop=None,entrance=0):
        img,mask=tile(name,w,h,crop)
        y=cy+round((1-smooth((self.t-entrance)/.38))*36)
        self.im.paste(img,(round(cx-img.width/2),round(y-img.height/2)),mask)

    def movie_frame(self, cap, sec, cx,cy,w,h):
        target=round(sec*cap.get(cv2.CAP_PROP_FPS))
        pos=int(cap.get(cv2.CAP_PROP_POS_FRAMES))
        if target<pos-1 or target>pos+5 or not hasattr(self,"last") or self.last[0] is not cap:
            cap.set(cv2.CAP_PROP_POS_FRAMES,target)
            pos=target
        while pos<=target:
            ok,img=cap.read()
            assert ok
            self.last=cap,img
            pos+=1
        f=cv2.resize(self.last[1],(w,h),interpolation=cv2.INTER_CUBIC)
        self.im.paste(Image.fromarray(cv2.cvtColor(f,cv2.COLOR_BGR2RGB)),(cx-w//2,cy-h//2))

    def heading(self,s,sub=None):
        self.label(960,165,s,67,WHITE,650)
        if sub:self.label(960,250,sub,38,GRAY)

    def arrow(self,x1,x2,y,c=MINT):
        end=1 if x2>x1 else -1
        self.d.line((x1,y,x2,y),fill=c,width=6)
        self.d.polygon([(x2,y),(x2-23*end,y-14),(x2-23*end,y+14)],fill=c)

    def tick(self,x,y,c=MINT):
        self.d.line([(x-16,y-1),(x-4,y+11),(x+18,y-13)],fill=c,width=8,joint="curve")

    def mark(self,x,y,c=ROSE):
        self.d.line([(x-13,y-13),(x+13,y+13)],fill=c,width=7)
        self.d.line([(x+13,y-13),(x-13,y+13)],fill=c,width=7)

    def orbit(self,cx,cy,R):
        # A tilted orbit. Its moving point crosses behind the Moon on the far arc.
        def at(a):
            x=R*math.cos(a)
            y=R*.28*math.sin(a)
            return (cx+.88*x+.475*y,cy-.475*x+.88*y)
        a=math.pi*.15+self.t*1.1
        for half in (0,1):
            if half==1:self.screen("moon",cx,cy,int(R*1.28),int(R*1.28))
            self.d.line([at(i*math.pi/175+math.pi*(1-half)) for i in range(176)],fill=IRIS,width=5)
            if (math.sin(a)>0)==bool(half):
                x,y=at(a)
                self.dot(x,y,18,GOLD)
                self.d.ellipse([x-27,y-27,x+27,y+27],outline=GOLD,width=2)

    def learner(self,k):
        t=self.t
        if k=="brief":
            self.orbit(1380,470,450)
            self.text(133,303,"Orbit",132,WHITE,700)
            self.text(140,467,"An AI-based LMS",82,IRIS,580)
            self.text(145,592,"One learner’s next step",50,GRAY)
        elif k=="asha":
            self.label(960,246,"Asha’s three courses",78,WHITE,650)
            for i in range(3):
                left=824*i if i<2 else 1648
                self.screen("courses",385+575*i,550,545,453,(left,0,min(left+784,2432),542),i*.22)
        elif k=="resume":
            self.screen("continue",960,474,1550,685)
            if t>1.36:
                f=smooth((t-1.36)/.52)
                self.d.rounded_rectangle([257,604,258+375*f,727],56,outline=GOLD,width=5)
                self.dot(616+13*math.sin(t*3),717,11,GOLD)
        elif k=="plan":
            self.screen("time",504,477,715,735)
            self.arrow(895,1015,498)
            self.screen("path",1410,498,725,354,entrance=.35)
            self.label(1410,289,"A shorter route",54,MINT,640)
        elif k=="check":
            self.heading("The entry check is optional")
            self.screen("time",644,525,914,520,(0,498,1020,1024))
            for i,(name,sub) in enumerate([("Try three questions","Skip familiar lessons"),("Skip the check","Start the video")]):
                cy=400+269*i
                self.panel(1192,cy-94,588,188)
                self.text(1235,cy-26,name,41,[IRIS,MINT][i],620)
                self.text(1235,cy+39,sub,35,GRAY)
        elif k=="pause":
            self.screen("player",960,397,1074,604)
            self.screen("pause",960,782,1580,125)
            center = 1190 if self.u<.62 else 1544
            if t>1.0:self.dot(center,862,8+4*math.sin(t*6),MINT)
        elif k=="boundary":
            self.text(129,225,"Paused at 0:13",71,WHITE,650)
            titles=["A sunlit sphere","Our changing view","Reading the pattern"]
            for i,label in enumerate(titles):
                y=377+i*137
                self.panel(130,y-52,828,108,"#163b42" if not i else PANEL,MINT if not i else LINE,24)
                self.text(172,y,"0:"+str(i*10).zfill(2),37,GRAY)
                self.text(310,y,label,46,WHITE if i==0 else GRAY,550)
                if i==0:self.tick(890,y)
                else:self.label(890,y,"···",52,DIM)
            self.screen("topics",1390,490,722,602,entrance=.24)
        elif k=="moon":
            self.text(118,355,"A thin crescent",72,WHITE,600)
            self.text(118,465,"Where is the rest",61,GRAY)
            self.text(118,539,"of the Moon?",61,GRAY)
            self.moon(1370,480,300)
        elif k=="mistake":
            self.movie_frame(self.movie,4.1+self.u*4.4,639,482,1016,572)
            self.screen("question",1503,479,547,766)
            self.label(637,820,"Replay with the question open",42,IRIS,530)
        elif k=="light":
            self.movie_frame(self.cap,2.0+self.u*9.6,960,479,1344,756)
        elif k=="view":
            self.heading("One Moon, two views")
            # Sun at left. From Earth on the right, the visible lit area is small.
            self.dot(240,516,104,GOLD)
            for i in range(14):
                a=2*math.pi*i/14+t*.10
                self.d.line([(240+r*math.cos(a),516+r*math.sin(a)) for r in [122,147]],fill=GOLD,width=7)
            for i in range(3):self.arrow(425,599,444+72*i,GOLD)
            self.dot(772,516,135,"#384665")
            self.d.pieslice((637,381,907,651),90,270,fill="#ece7d9")
            self.dot(1072,387,69,"#6683ff")
            self.d.arc([1012,330,1145,455],111,229,fill=MINT,width=26)
            self.d.line((915,470,990,432),fill=GRAY,width=4)
            self.label(1070,277,"Earth",38,GRAY)
            self.label(769,764,"Half lit",42,GOLD,600)
            self.moon(1533,510,183)
            self.label(1530,764,"What Asha sees",42,WHITE,600)
        elif k=="recheck":
            self.text(133,224,"A different question",66,WHITE,640)
            for i,x in enumerate([354,782]):
                self.dot(x,488,143,"#101a32")
                self.dot(x,488,130,"#d5d6e3")
                self.dot(x-39,488,127,"#101a32")
                if i:
                    self.d.pieslice([x-130,358,x+130,618],85,275,fill="#48587f")
                    self.d.chord([x-80,358,x+80,618],-90,90,fill="#48587f")
                    self.d.ellipse([x-130,358,x+130,618],outline=GRAY,width=3)
                self.label(x,702,["A curved object","A whole sphere"][i],43,GRAY,500)
            if t>2.48:self.tick(782,789)
            self.screen("recheck",1462,479,522,772)
        elif k=="profile":
            self.heading("What changed after the check?")
            self.screen("summary",960,532,1350,565)
            if t>1.15:
                self.d.rounded_rectangle([711,544,1590,646],24,outline="#197a64",width=5)
        elif k=="skip":
            self.heading("Moving the playhead", "What counts is the time that actually played.")
            left,right,cy=238,1682,492
            head=left+(right-left)*(.4333+.5667*smooth((t-.26)/1.36))
            self.panel(left,cy-16,right-left,32,"#2d3a5d",None,14)
            self.panel(left,cy-16,(right-left)*13/30,32,MINT,None,14)
            self.dot(head,cy,23,WHITE)
            self.label(head,cy-86,"0:"+str(round((head-left)*30/(right-left))).zfill(2),45,WHITE,600)
            self.label(548,616,"13 seconds watched",46,MINT,620)
            self.label(1276,616,"17 seconds left",46,GRAY)
            self.label(960,774,"No extra watch credit",42,IRIS)
        else:
            raise ValueError(k)

    def moon(self,x,y,r):
        # Crop the Moon in the actual lesson's first section, before the 10 s boundary.
        img,mask=moon_image(r)
        self.im.paste(img,(x-r,y-r),mask)

    def lab(self,k):
        t=self.t
        if k=="lab":
            self.heading("Three ways of teaching")
            for i, (name,desc) in enumerate([("Orbit","Original films"),("Dr Gajendra Purohit","Laplace transforms"),("3Blue1Brown","Linear algebra")]):
                x=378+582*i
                y=470
                self.panel(x-266,273,532,518)
                if not i:self.moon(x,y-4,126)
                elif i==1:
                    self.panel(x-203,y-107,406,214,"#173e42","#4d8f89",14)
                    self.label(x,y-42,"sin(at)",47,WHITE)
                    self.label(x,y+41,"a / (s² + a²)",44,MINT)
                else:
                    for j in range(-3,4):
                        self.d.line((x-145,y+j*45,x+145,y+j*45),fill=LINE,width=2)
                        self.d.line((x+j*45,y-130,x+j*45,y+130),fill=LINE,width=2)
                    p=smooth((t-.42)/1.46)
                    self.d.line((x-80,y+61,x-80+192*p,y+61-152*p),fill=GOLD,width=8)
                    self.dot(x-80+192*p,y+61-152*p,12,GOLD)
                self.label(x,663,name,44,WHITE,630,512)
                self.label(x,734,"6  ·  "+desc,32,GRAY,500,490)
        elif k=="error":
            self.heading("A wrong step in the generated question")
            self.text(158,348,"The question assumed",44,GRAY)
            self.text(158,457,"sin(2 × π/6) = 0",69,ROSE,600)
            if t>1.12:
                self.text(158,591,"The actual value",44,GRAY)
                self.text(158,690,"sin(π/3) = √3 / 2",67,MINT,600)
            for i,choice in enumerate(MISS["choices"]):
                y=348+144*i
                self.panel(1110,y-56,604,113)
                self.text(1171,y,chr(65+i),41,DIM,600)
                self.label(1408,y,choice,55,WHITE,600)
                if t>1.26+.26*i:self.mark(1644,y)
            self.label(1408,784,"Correct result ≈ 0.254",40,MINT,540)
        elif k=="practice":
            self.heading("Which answer changes the profile?")
            for i,(name,body,c) in enumerate([("Reviewed question","Updates the topic",MINT),("Extra AI example","Practice only",IRIS)]):
                x,y=546+i*830,525
                self.panel(x-379,282,758,491)
                for j in range(3):
                    yy=375+47*j
                    self.d.rounded_rectangle([x-119,yy,x+119,yy+26],10,fill=c if j==1 else "#35446b")
                self.label(x,590,name,54,WHITE,630,730)
                self.label(x,688,body,43,c,560)
        elif k=="rank":
            self.heading("Did a later choice appear in the top three?", "An example of how a match is counted")
            self.screen("picks",960,539,1536,385)
            if self.u>.46:
                self.d.rounded_rectangle((703,346,1217,733),27,outline=MINT,width=6)
                self.label(960,800,"Chose Weather patterns later",43,MINT,580)
                self.tick(620,800)
        elif k=="learning":
            self.heading("The next test needs a learner")
            for i,(x,label,sub) in enumerate([(386,"Today","Watch a lesson"),(960,"Later","Try a new problem"),(1534,"On their own","Check the reasoning")]):
                a=smooth((t-i*1.1)/.7)
                y=464+round(44*(1-a))
                self.dot(x,y,119,PANEL)
                if i==0:self.d.polygon([(x-30,y-58),(x-30,y+58),(x+61,y)],fill=IRIS)
                if i==1:
                    self.d.ellipse([x-68,y-68,x+68,y+68],outline=GOLD,width=7)
                    self.d.line([(x,y-44),(x,y),(x+39,y+18)],fill=GOLD,width=7)
                if i==2:
                    self.d.line([(x-51,y+3),(x-9,y+45),(x+65,y-43)],fill=MINT,width=15,joint="curve")
                self.label(x,666,label,51,WHITE,620)
                self.label(x,748,sub,40,GRAY)
                if i<2 and self.t>i*1.1+.7:self.arrow(x+172,x+394,465,LINE)
        else:self.chart(k)

    def chart(self,k):
        self.heading("A match in the top three", f"Canvas Network    /    {SIZE:,} course-choice cases    /    2015 Q2–Q3")
        n=["before","after","control","research"].index(k)
        for i,(s,sub,p) in enumerate(APP_RATES):
            if i>n:break
            y=365+132*i
            c=[DIM,MINT,GOLD,IRIS][i]
            self.text(164,y-5,s,42,WHITE,600)
            self.text(164,y+43,sub,29,GRAY)
            w=round(p/.32*1007*(1 if i<n else smooth(self.t/1.02)))
            self.panel(742,y-12,1007,56,"#1b2745",None,16)
            if w>=3:self.panel(742,y-12,w,56,c,None,min(w//2,16))
            self.text(700,y+16,f"{100*p:.1f}%",48,c,600,"rm")

    def draw(self,scene,i,total):
        self.im=sky().copy()
        self.d=ImageDraw.Draw(self.im)
        self.t=i/FPS
        self.u=i/scene["frames"]
        k=scene["id"]
        part=next(i for i,c in enumerate(CUES) if c[0]==k)
        tag,section=(("01","Learner view") if part<14 else ("02","Tutor checks") if part<17 else ("03","Course suggestions"))
        self.text(94,62,"ORBIT",28,IRIS,700)
        self.d.line([(218,45),(218,76)],fill=LINE,width=3)
        self.text(248,62,tag+"   "+section,29,GRAY)
        self.text(1822,62,"Internal walkthrough",29,DIM,520,"rm")
        if part<14:self.learner(k)
        else:self.lab(k)
        if scene["voice"]<=i+scene["start"]<scene["stop"]+3:
            lines=wrap(scene["caption"],1710,46,500)
            for j,line in enumerate(lines):
                self.label(960,979+59*j-29*(len(lines)-1),line,46,WHITE)
        self.d.rectangle((0,1072,WIDTH*(scene["start"]+i+1)/total,1080),fill=IRIS)
        return self.im


@lru_cache(None)
def moon_image(r):
    cap=cv2.VideoCapture(str(ROOT/"media/phases.mp4"))
    cap.set(cv2.CAP_PROP_POS_MSEC,8810)
    ok,im=cap.read()
    assert ok
    cap.release()
    # NASA footage, already credited in the learner and the walkthrough notes.
    img=Image.fromarray(cv2.cvtColor(im,cv2.COLOR_BGR2RGB)).crop((384,155,768,539))
    img=img.resize((2*r,2*r),Image.Resampling.LANCZOS)
    mask=Image.new("L",img.size,0)
    ImageDraw.Draw(mask).ellipse([0,0,img.width-1,img.height-1],fill=255)
    return img,mask


def sheet(scenes,total):
    movie=Movie()
    for offset in range(0,len(scenes),8):
        overview=Image.new("RGB",(1000,1128),"#151729")
        for n,scene in enumerate(scenes[offset:offset+8]):
            f=movie.draw(scene,round(scene["frames"]*.69),total)
            overview.paste(f.resize((498,280),Image.Resampling.LANCZOS),(n%2*500,n//2*282))
        overview.save(WORK/f"shots-{offset//8+1}.jpg",quality=92)


def render(scenes,total):
    movie=Movie()
    out=WORK/"orbit-render.mp4"
    command=["ffmpeg","-v","error","-y","-nostdin","-f","rawvideo","-pixel_format","rgb24","-video_size",
             "1920x1080","-framerate",str(FPS),"-i","pipe:0","-i",str(WORK/"voice.wav"),
             "-c:v","libx264","-threads","3","-preset","veryfast","-crf","18","-maxrate","4900k","-bufsize","9800k",
             "-vf","scale=out_color_matrix=bt709,format=yuv420p","-colorspace","bt709","-color_primaries","bt709",
             "-color_trc","bt709","-g","60","-c:a","aac","-b:a","128k","-ar","48000",
             "-af",f"loudnorm=I=-16:TP=-1.5:LRA=9,aresample=48000,atrim=end_sample={total*48000//FPS},asetpts=N/SR/TB",
             "-t",f"{total/FPS:.6f}",
             "-movflags","+faststart","-metadata","title=Orbit | A learner walkthrough",
             "-metadata","comment=Internal. Moon imagery from NASA SVS 5587. Course data from Canvas Network, Instructure, Inc. CC BY 4.0. doi:10.7910/DVN/1XORAL",
             str(out)]
    with subprocess.Popen(command,stdin=subprocess.PIPE) as encoder:
        for scene in scenes:
            print(scene["id"],scene["frames"],flush=True)
            for i in range(scene["frames"]):
                encoder.stdin.write(movie.draw(scene,i,total).tobytes())
        encoder.stdin.close()
        if encoder.wait():raise RuntimeError("Encoder failed")
    out.replace(HERE/"orbit.mp4")
    verify(scenes,total)


def verify(scenes,total):
    movie=HERE/"orbit.mp4"
    meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-of","json","-show_streams",str(movie)]))
    v,a=meta["streams"]
    assert (v["width"],v["height"],int(v["nb_frames"]),v["codec_name"],a["codec_name"])==(1920,1080,total,"h264","aac")
    assert abs(float(a["duration"])-total/FPS)<.06
    assert movie.read_bytes().find(b"moov") < movie.read_bytes().find(b"mdat")
    def pcm(f):
        b=subprocess.check_output(["ffmpeg","-v","error","-i",str(f),"-vn","-ac","1","-ar","8000","-f","s16le","-"])
        return np.frombuffer(b,dtype="<i2").astype(float)
    voice=pcm(WORK/"voice.wav")
    decoded=pcm(movie)
    sync=[]
    for scene in scenes:
        start=round(scene["voice"]*8000/FPS)
        end=round(scene["stop"]*8000/FPS)
        ref=voice[start:end]
        a=max(0,start-1200)
        actual=decoded[a:end+1200]
        corr=cv2.matchTemplate(actual.astype("float32"),ref.astype("float32"),cv2.TM_CCORR_NORMED).ravel()
        delay=round((np.argmax(corr)+a-start)/8,1)
        assert abs(delay)<100 and corr.max()>.90,(scene["id"],delay,corr.max())
        sync.append(dict(id=scene["id"],offset_ms=delay,similarity=round(float(corr.max()),4)))
    report=dict(sha256=hashlib.sha256(movie.read_bytes()).hexdigest(),duration=total/FPS,
                frames=total,bytes=movie.stat().st_size,cues=len(scenes),sync=sync)
    (HERE/"checks.json").write_text(json.dumps(report,indent=2)+"\n")
    print("Matched all cues within",max(abs(s["offset_ms"]) for s in sync),"ms")
    print({k:v for k,v in report.items() if k!="sync"})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("sheet","render","verify"))
    args=parser.parse_args()
    scenes,total=prepare()
    print(len(scenes),"beats",round(total/FPS,2),"seconds")
    {"sheet":sheet,"render":render,"verify":verify}[args.mode](scenes,total)
