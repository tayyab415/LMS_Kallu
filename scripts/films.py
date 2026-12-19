"""Build the original motion lessons and transcripts. No network or API calls.

Run after scripts.narrate. Only 'phases' uses the unlabelled NASA source film.
"""
import argparse
import hashlib
import json
import math
import random
import subprocess as sp
import wave
from functools import lru_cache
from pathlib import Path
from math import sin, cos, pi

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

from content.coursebook import COURSES

ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT/".local"
OUT = ROOT/"media"
W, H, FPS = 1152, 648, 24
MOON_SHA = "dd857917389faba3afb716bf536da41a9cf555226f6109dfac89a75bbeda01f2"
WHITE, GOLD, GREEN, BLUE, RED = "#f6f8fb", "#ffcd6d", "#75eacd", "#93bfff", "#ff9579"
PALETTE = {"sky":("#0a1023","#203968",BLUE),"maps":("#092b30","#0c514d",GREEN),
           "optics":("#131329","#302442","#ffc2a5"),"camera":("#2b1b13","#623723",GOLD),
           "weather":("#132338","#20466a",BLUE),"data":("#221e3a","#403562","#c9bdff")}

def font_path():
    here = TMP/"font.ttf"
    if not here.exists():
        font = TTFont(str(ROOT/"web/fonts/GoogleSans.woff2"))
        font.flavor = None
        font.save(str(here))
    return here

@lru_cache(None)
def font(size, bold=False):
    f = ImageFont.truetype(str(font_path()),size)
    f.set_variation_by_axes([650 if bold else 480])
    return f


def txt(d, point, text, size=25, fill=WHITE, anchor="mm", bold=False):
    d.text(point, text, fill=fill, font=font(size,bold), anchor=anchor)


def line(d, pts, fill=WHITE, w=4):
    d.line(pts, fill, width=w, joint="curve")


def dot(d, center, radius=8, fill=WHITE, stroke=None, w=2):
    x,y = center
    d.ellipse((x-radius,y-radius,x+radius,y+radius),fill=fill,outline=stroke,width=w)


def arrow(d,p,q,fill=WHITE,w=5):
    line(d,[p,q],fill,w)
    a = math.atan2(q[1]-p[1],q[0]-p[0])
    d.polygon([q]+[(q[0]-19*cos(a+t),q[1]-19*sin(a+t)) for t in (-0.5,0.5)],fill)


def dashed(d,p,q,fill="#90a5c4",w=3,n=14):
    def interp(t):return (p[0]+(q[0]-p[0])*t,p[1]+(q[1]-p[1])*t)
    for i in range(n):line(d,[interp(i/n),interp((i+.6)/n)],fill,w)


def ramp(x):
    t=max(0,min(1,x))
    return t*t*(3-2*t)


def arcpt(x,y,r,t):
    return (x+r*cos(t),y+r*sin(t))


@lru_cache(8)
def field(subject):
    a,b,accent=PALETTE[subject]
    def rgb(s):return np.array(list(bytes.fromhex(s[1:])),float)
    y,x = np.ogrid[:H,:W]
    k = np.exp(-(((x-.7*W)/570)**2+((y-.33*H)/410)**2))[:,:,None]
    arr=rgb(a)*(1-k)+rgb(b)*k
    im=Image.fromarray(np.clip(arr+np.random.default_rng(7).normal(0,1.2,(H,W,1)),0,255).astype("uint8"))
    d=ImageDraw.Draw(im)
    if subject=="sky":
        rng=random.Random(132)
        for _ in range(270):
            dot(d,(rng.randint(1,W),rng.randint(1,H)),rng.choice([.5,1,1.5]),rng.choice(["#475d80","#627595","#a3b0ca"]))
    elif subject in ("data","maps"):
        for i in range(26,W,42):
            for j in range(25,H,42): dot(d,(i,j),.8,"#426062" if subject=="maps" else "#4c4566")
    return im


def draw_sky(d,key,j,t):
    if key=="rotation":
        rng=random.Random(67)
        x,y=605,342
        extent=(.27*t if j==0 else 1.35*t if j==1 else 2.3*t)
        for _ in range(51):
            r=rng.uniform(25,438)
            a=rng.uniform(0,2*pi)
            pts=[arcpt(x,y,r,a-extent*m/39) for m in range(40)]
            if min(p[1] for p in pts)<132 or max(p[1] for p in pts)>536: continue
            if j: line(d,pts,rng.choice(["#88bdfd","#7198cb","#bfcafd"]),2)
            dot(d,pts[-1] if j else pts[0],rng.choice((2,3,5)),WHITE)
        dot(d,(x,y),9,GOLD)
        if not j:
            a=-.5-2.5*t
            d.polygon([(x,y),arcpt(x,y,172,a-.3),arcpt(x,y,172,a+.3)],"#3a536e")
            arrow(d,(x,y),arcpt(x,y,190,a),GOLD)
            dot(d,(x,y),12,GOLD)
        return
    # Sun, Earth and shadow are a schematic, not to scale.
    dot(d,(170,335),78,GOLD)
    for i in range(12):line(d,[arcpt(170,335,91,i*pi/6),arcpt(170,335,106,i*pi/6)],GOLD,3)
    d.polygon([(500,278),(1090,310),(1090,360),(500,392)],"#080e1a")
    for s in (-1,1):dashed(d,(177,335+s*78),(1090,335+s*25),"#ad9256")
    dot(d,(501,335),57,"#4984d5")
    d.pieslice((444,278,558,392),-90,90,"#22375b")
    txt(d,(170,475),"Sun");txt(d,(500,440),"Earth")
    if j:
        p,q=((730,180),(900,491)) if j==1 else ((655,182),(1030,270))
        dashed(d,p,q,"#98b2c6")
        x,y=p[0]+(q[0]-p[0])*t,p[1]+(q[1]-p[1])*t
        dot(d,(x,y),19,"#ba7360" if abs(y-335)<37 else "#efe9db")
        txt(d,(x+33,y),"Moon",22,WHITE,"lm")
    else:txt(d,(822,335),"Shadow",24,WHITE)


def draw_maps(d,key,j,t):
    if key=="scale":
        for i in range(2 if not j else 4):
            x=254+208*i
            if i<(1 if not j else 3): line(d,[(x,479),(x+208,479)],WHITE if i%2==0 else GREEN,10)
            line(d,[(x,462),(x,496)],WHITE,3)
            txt(d,(x,521),str(2*i)+" km",21)
        p=(254,298);q=(878,298)
        if j==2:
            dashed(d,p,q)
            path=[p,(422,170),(663,388),q]
        else:
            path=[p,q]
        line(d,path,"#5c8887",16)
        for k,(a,b) in enumerate(zip(path,path[1:])):
            f=ramp(t*(len(path)-1)-k)
            line(d,[a,(a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f)],GOLD,9)
            dot(d,a,8)
        dot(d,q,8)
        if j<2:
            for i in range(1,4 if j else 2):
                x=254+i*208
                dot(d,(x,298),8)
                txt(d,(x-104,247),"2 km",27,GOLD)
        return
    if key=="contours":
        for k in range(6):
            pts=[]
            for i in range(181):
                a=i*pi/90
                f=1+.07*sin(3*a+.5)+.032*cos(5*a)
                pts.append((522+k*38+(383-55*k)*f*cos(a),341+(194-28*k)*f*sin(a)))
            col=GREEN if k!=2 else GOLD
            line(d,pts,"#6db6ad",3)
            if j==0 and k==2:
                line(d,pts[:max(2,int(len(pts)*t))],GOLD,6)
                dot(d,pts[int(180*t)],9,GOLD)
            if j==1 and 1<=k<=3:
                x,y=pts[90]
                d.rounded_rectangle((x-32,y-18,x+34,y+17),8,"#103e3e")
                txt(d,(x,y),str(10+10*k)+" m",22,col)
        if j==2:
            arrow(d,(164,330),(164+405*t,330),GOLD)
            arrow(d,(926,330),(926-106*t,330),RED)
            txt(d,(223,275),"Gentler",25,GOLD)
            txt(d,(985,278),"Steeper",25,RED)
        return
    x,y=575,339
    a=(pi/2*ramp(t*1.5)) if j<2 else -pi/2*ramp((1-t)*1.3)
    dot(d,(x,y),152,None,"#7caaa8")
    for k,name in enumerate(["N","E","S","W"]):
        angle=a+(k-1)*pi/2
        txt(d,arcpt(x,y,193,angle),name,27,GOLD if k==0 else WHITE,bold=True)
        if k==0:arrow(d,(x,y),arcpt(x,y,142,angle),GOLD,7)
        if k==1 and j==1:arrow(d,(x,y),arcpt(x,y,142,angle),GREEN,7)
    if j==2:
        dashed(d,arcpt(x,y,250,pi),arcpt(x,y,250,0),GOLD)
        for k in [0,1]:
            p=arcpt(x,y,125,a+k*pi)
            line(d,[(x,y),p],GREEN,6);dot(d,p,13,WHITE)
    dot(d,(x,y),8,WHITE)


def draw_optics(im,d,key,j,t):
    if key=="mirror":
        line(d,[(207,474),(945,474)],"#8eb8ff",11)
        dashed(d,(576,474),(576,135))
        txt(d,(597,149),"Normal",23,BLUE,"lm")
        if j==0:
            line(d,[(576,430),(620,430),(620,474)],GOLD,4)
            txt(d,(650,411),"90°",28,GOLD)
        if j>0:
            angle=30 if j==1 else round(43-32*t)
            a=math.radians(angle)
            p=(576,474)
            q=arcpt(*p,342,-pi/2-a)
            r=arcpt(*p,342,-pi/2+a)
            arrow(d,q,p,GOLD,7);arrow(d,p,r,GREEN,7)
            for s in (-1,1):
                line(d,[arcpt(*p,118,-pi/2+s*a*k/36) for k in range(37)],WHITE,3)
                if j==1:txt(d,(576+s*47,316),f"{angle}°",21)
    elif key=="prism":
        d.polygon([(365,488),(572,150),(775,488)],"#363950",outline="#aac6ef",width=4)
        line(d,[(146,311),(473,311)],RED if j==2 else WHITE,8)
        line(d,[(473,311),(694,355)],"#fffade" if j!=2 else RED,6)
        rainbow=["#ff6261","#ff9d41","#fada51","#6cdc85","#48c6ff","#719aff","#ae88ff"]
        for i,color in enumerate(rainbow if j==1 else ([RED] if j==2 else [WHITE])):
            line(d,[(694,355),(694+335*ramp(t*1.65),355+(68+i*20)*ramp(t*1.65))],color,6)
        if j==1:txt(d,(960,381),"Red",22,RED);txt(d,(994,552),"Violet",22,"#caafff")
    else:
        from PIL import ImageChops
        for k,((x,y),color) in enumerate(zip([(484,295),(668,295),(576,429)],[(255,20,12),(14,255,36),(25,55,255)])):
            if k==2 and not j:continue
            r=133*(1-ramp(t*1.7) if k==0 and j==2 else 1)
            layer=Image.new("RGB",(385,385));lcd=ImageDraw.Draw(layer)
            dot(lcd,(192,192),r,color)
            xc=int(x+([79,-79,0][k])*(1-ramp(t*1.5))*(-1))
            rect=(xc-192,y-192,xc+193,y+193)
            im.paste(ImageChops.add(im.crop(rect),layer),rect)


def draw_camera(d,key,j,t):
    if (key=="shutter" and j==0) or key=="aperture":
        def iris(x,r,opening):
            dot(d,(x,333),r+9,"#271e20","#947761",3)
            for k in range(9):
                a=k*2*pi/9
                line(d,[arcpt(x,333,r,a),arcpt(x,333,opening,a+.88)],"#b5906e",3)
            dot(d,(x,333),opening,GOLD)
        if j==1:
            iris(353,134,86);iris(798,134,43)
            txt(d,(353,520),"f/4");txt(d,(798,520),"f/8")
        else:
            iris(576,174,31+97*(t if j==0 else 1-t))
            if j==2:line(d,[(450,548),(458+240*t,548)],GOLD,7)
    elif key=="shutter":
        length=math.floor(160*(t if j==1 else 1-t))
        x=320+t*545
        for k in range(length,0,-2):
            dot(d,(x-k,322),47,(int(228-1.05*k),int(181-.84*k),int(87-.37*k)))
        dot(d,(x,322),47,GOLD)
        line(d,[(182,417),(968,417)],"#b29889",3)
    else:
        right=927 if j<2 else round(927-335*t)
        d.rounded_rectangle((224,145,right,521),14,"#523325",outline=WHITE,width=4)
        x,y=390+115*t,338
        dot(d,(x,y),45,GOLD)
        if j<2:arrow(d,(x+67,y),(right-58,y),WHITE,4)
        else:line(d,[(right,145),(right,521)],RED,5)


def draw_weather(d,key,j,t):
    if key=="winds":
        for a,name in enumerate(["N","E","S","W"]):txt(d,arcpt(576,336,188,(a-1)*pi/2),name,26,bold=True)
        if j==0:arrow(d,(576,189),(576,212+257*t),GOLD,7)
        elif j==1:
            line(d,[(486,209),(486,469)],WHITE,5)
            pts=[(487+i,245+11*sin(.037*i-14*t)) for i in range(212)]
            d.polygon(pts+[(x,y+86) for x,y in pts[::-1]],GOLD)
        else:
            arrow(d,(430,336),(723,336),WHITE,6);dot(d,(724-294*t,336),12,GOLD)
    elif key=="clouds":
        rng=random.Random(3)
        if j==0:
            dot(d,(572,449-200*t),45+80*t,"#608aa4",WHITE,3)
            line(d,[(215,510),(937,510)],GREEN,5)
        else:
            for k in range(130):
                x=rng.gauss(576,115);y=rng.gauss(310,49)
                if k < 130*t or j==2: dot(d,(x,y),5 if j==1 else 8+15*t,WHITE if j==2 else BLUE)
    else:
        d.polygon([(104,501),(369,394),(569,192),(834,441),(1050,501)],"#528b86")
        d.polygon([(569,192),(834,441),(1050,501),(578,501)],"#996b48")
        for x,y in [(310,254),(369,219),(420,243)]:dot(d,(x,y),54,"#ccdef4")
        if j==0:arrow(d,(146,409),(172+220*t,397-124*t),GREEN,6)
        if j==1:
            for i in range(22):
                x=269+8*i;y=268+((i*17+t*244)%90)
                line(d,[(x,y),(x-4,y+14)],BLUE,4)
        if j==2:
            arrow(d,(661,192),(684+246*t,209+185*t),GOLD,5)
            dot(d,(945,227),49,GOLD)


def draw_data(d,key,j,t):
    base=486
    line(d,[(251,181),(251,base),(941,base)],"#a59fc3",3)
    if key=="trend":
        pts=[(302,390),(485,233),(667,317),(867,179)]
        for n,(x,y) in enumerate(pts):
            txt(d,(x,519),"Day "+str(n+1),22)
            if j:
                y=390+(y-390)*t
                if n: line(d,[prev,(x,y)],GREEN,5)
                prev=(x,y)
                dot(d,(x,y),9,WHITE)
                if n in (0,3):txt(d,(x,y-30),"10" if n==0 else "18",23)
        return
    start=80 if key=="baseline" and j==1 else 0
    amounts=(([10,20] if j==0 else [90,100]) if key=="baseline" else ([6,8] if j==0 else [60,40]))
    txt(d,(222,base),str(start),24,WHITE,"rm")
    for i,amount in enumerate(amounts):
        x=459+i*283
        h=(amount-start)/(max(amounts)-start)*277*ramp(t*1.7)
        col=(GREEN,GOLD)[i]
        d.rounded_rectangle((x-69,base-max(2,h),x+69,base),min(9,h/2),col)
        txt(d,(x,base-h-34),str(amount)+("%" if key=="rates" and j else ""),34,WHITE,bold=True)
        txt(d,(x,520),["A","B"][i],23)


def frame(course,lesson,j,t):
    key=lesson["id"]
    im=field(course["id"]).copy()
    d=ImageDraw.Draw(im)
    accent=PALETTE[course["id"]][2]
    txt(d,(60,60),lesson["chapters"][j]["title"],37,WHITE,"lm",True)
    txt(d,(1092,60),f"{j+1} / 3",24,accent,"rm")
    line(d,[(60,102),(1092,102)],"#607185",1)
    if key=="phases":
        # Keep background stars out of the unlit part of the lunar disc.
        dot(d,(576,346),182,"#070d1b")
    else:
        functions={"sky":draw_sky,"maps":draw_maps,"weather":draw_weather,
                   "camera":draw_camera,"data":draw_data}
        if course["id"]=="optics":draw_optics(im,d,key,j,t)
        else:functions[course["id"]](d,key,j,t)
    return im


def stamp(s):
    return f"00:{int(s//60):02}:{s%60:06.3f}"


def write_track(lesson):
    parts=["WEBVTT\n"]
    for ch in lesson["chapters"]:
        words=ch["text"].split()
        n=math.ceil(len(words)/10)
        a=ch["start"]
        for i in range(n):
            b=ch["start"]+(ch["end"]-ch["start"])*(i+1)/n
            parts.append(f"{stamp(a)} --> {stamp(b)}\n"+" ".join(words[round(i*len(words)/n):round((i+1)*len(words)/n)])+"\n")
            a=b
    (OUT/(lesson["id"]+".vtt")).write_text("\n".join(parts))


def timeline(lesson,ledger):
    pos=0
    with wave.open(str(TMP/(lesson["id"]+".wav")),"wb") as track:
        track.setparams((1,2,24000,0,"NONE","not compressed"))
        for i,ch in enumerate(lesson["chapters"]):
            key=f"{lesson['id']}-{i}"
            audio=TMP/f"voice/{key}.wav"
            assert ledger[key]["text"]==ch["text"] and hashlib.sha256(audio.read_bytes()).hexdigest()==ledger[key]["sha256"]
            with wave.open(str(audio)) as r:
                frames=r.readframes(r.getnframes())
                seconds=max(8,math.ceil(len(frames)/48000+1.35))
                track.writeframes(b"\x00"*19200+frames+b"\x00"*(seconds*48000-len(frames)-19200))
            ch.update(start=pos,end=pos+seconds)
            pos+=seconds
    lesson["duration"]=pos
    write_track(lesson)


def render(course,lesson):
    name=lesson["id"]
    target=OUT/f"{name}.mp4"
    cmd=["ffmpeg","-nostdin","-v","error","-y","-f","rawvideo","-pixel_format","rgb24",
         "-video_size",f"{W}x{H}","-framerate",str(FPS),"-i","pipe:0","-i",str(TMP/f"{name}.wav")]
    if name=="phases":
        moon=TMP/"moon.mp4"
        assert hashlib.sha256(moon.read_bytes()).hexdigest()==MOON_SHA
        cmd+=["-i",str(moon)]
        g=[]
        for i,(start,sec) in enumerate([(1,10),(14,10),(25,17)]):
            ch=lesson["chapters"][i]
            g.append(f"[2:v]trim=start={start}:duration={sec},setpts=(PTS-STARTPTS)*{(ch['end']-ch['start'])/sec},fps={FPS},scale=760:428,setsar=1,format=gbrp[m{i}]")
        g+=["[m0][m1][m2]concat=n=3:v=1:a=0,tpad=stop_mode=clone:stop_duration=1,pad=1152:648:196:132:black[moon]",
            "[0:v]format=gbrp[bg]","[bg][moon]blend=all_mode=screen:shortest=1[out]"]
        cmd+=["-filter_complex",";".join(g),"-map","[out]","-map","1:a"]
    cmd+=["-c:v","libx264","-crf","21","-preset","veryfast","-threads","3","-pix_fmt","yuv420p",
          "-g",str(FPS),"-c:a","aac","-b:a","80k","-movflags","+faststart","-t",str(lesson["duration"]),str(target)]
    process=sp.Popen(cmd,stdin=sp.PIPE)
    try:
        for j,ch in enumerate(lesson["chapters"]):
            n=(ch["end"]-ch["start"])*FPS
            for i in range(n):
                process.stdin.write(frame(course,lesson,j,ramp(i/(n*.91))).tobytes())
    finally:
        process.stdin.close()
        if process.wait():
            raise RuntimeError(f"Could not encode {name}")
    print(name,lesson["duration"],target.stat().st_size,flush=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--only",nargs="*")
    p.add_argument("--catalog-only",action="store_true")
    args=p.parse_args()
    OUT.mkdir(exist_ok=True)
    ledger=json.loads((TMP/"voice/speech.json").read_text())
    for c in COURSES:
        for l in c["lessons"]:timeline(l,ledger)
    (ROOT/"content/catalog.json").write_text(json.dumps(COURSES,ensure_ascii=False,indent=2)+"\n")
    if not args.catalog_only:
        for c in COURSES:
            for l in c["lessons"]:
                if not args.only or l["id"] in args.only:render(c,l)


if __name__=="__main__":main()
