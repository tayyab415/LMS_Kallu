"""Small drawing vocabulary for original 704 × 648 course diagrams.

The parent supplies a dark gradient, the chapter name and a step counter.
Draw below it in x=32..672, y=120..556. Leave the bottom for player controls.
Coordinates are pixels, positive y is down. Draw with the PIL ImageDraw object
(RGBA colours accepted) or these helpers. Each of three six-second beats uses
t=0..1 with easing and short holds already applied. Keep labels brief.
"""
from functools import lru_cache
from math import atan2, cos, sin, hypot
from pathlib import Path
from PIL import ImageFont

WHITE="#F6F9FF"
MUTED="#B6C9E1"
MINT="#79EAD0"
BLUE="#8CB9FF"
GOLD="#FFD070"
CORAL="#FF9984"
LILAC="#C5B2FF"
INK="#101B2E"
SLATE="#496582"
TYPEFACE=Path(__file__).resolve().parents[3]/"content/display.ttf"


@lru_cache(maxsize=32)
def font(size,bold=False):
    f=ImageFont.truetype(str(TYPEFACE),size)
    f.set_variation_by_axes([660 if bold else 500])
    return f


def text(d,x,y,s,size=26,colour=WHITE,anchor="mm",bold=False):
    d.text((x,y),str(s),font=font(size,bold),fill=colour,anchor=anchor)


def dot(d,x,y,r,fill=WHITE,outline=None,width=2):
    d.ellipse((x-r,y-r,x+r,y+r),fill=fill,outline=outline,width=width)


def box(d,x1,y1,x2,y2,fill=INK,r=14,outline=None,width=2):
    d.rounded_rectangle((x1,y1,x2,y2),radius=r,fill=fill,outline=outline,width=width)


def line(d,pts,colour=WHITE,width=4):
    d.line(pts,fill=colour,width=width,joint="curve")


def arrow(d,a,b,colour=WHITE,width=5,head=17):
    angle=atan2(b[1]-a[1],b[0]-a[0])
    length=hypot(b[0]-a[0],b[1]-a[1])
    if length<2:
        return
    head=min(head,length*.65)
    line(d,[a,(b[0]-.45*head*cos(angle),b[1]-.45*head*sin(angle))],colour,width)
    d.polygon([b]+[(b[0]-head*cos(angle+i),b[1]-head*sin(angle+i)) for i in (-.47,.47)],fill=colour)


def dash(d,a,b,colour=SLATE,width=3,step=14):
    n=max(1,round(hypot(b[0]-a[0],b[1]-a[1])/step))
    for j in range(n):
        line(d,[(lerp(a[0],b[0],q/n),lerp(a[1],b[1],q/n)) for q in (j,j+.55)],colour,width)


def lerp(a,b,t):
    return a+(b-a)*t


def ease(t):
    t=min(1.,max(0.,t))
    return t*t*(3-2*t)
