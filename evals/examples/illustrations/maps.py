"""Worked map examples. Map sheets turn about their centre; sketches are not to scale."""
from functools import lru_cache
from math import cos, sin, radians, pi, atan2
from .pen import (WHITE, MUTED, MINT, BLUE, GOLD, CORAL, SLATE, INK,
                  dot, box, line, arrow, dash, text, lerp, ease)

PAPER=(232,244,236,26)
EDGE=(232,244,236,120)
LAKE="#5E9FE0"
LAND="#3F7C68"


def rgba(colour,a):
    h=colour.lstrip("#")
    return tuple(int(h[i:i+2],16) for i in (0,2,4))+(int(a),)


def frame(c,a):
    """Local map coordinates to screen. Positive angles turn clockwise on screen."""
    r=radians(a)
    cs,sn=cos(r),sin(r)
    return lambda x,y:(c[0]+x*cs-y*sn,c[1]+x*sn+y*cs)


def phase(t,a,b):
    return ease((t-a)/(b-a))


# ---------- map symbols, drawn in local coordinates so they turn with the sheet

def sheet(d,P,h):
    d.polygon([P(-h,-h),P(h,-h),P(h,h),P(-h,h)],fill=PAPER,outline=EDGE,width=3)


def lake(d,P,x,y,rx,ry):
    pts=[P(x+rx*cos(k*pi/20),y+ry*sin(k*pi/20)) for k in range(40)]
    d.polygon(pts,fill=LAKE,outline="#A9D0FF",width=2)


def house(d,P,x,y,s,colour):
    d.polygon([P(x+s*a,y+s*b) for a,b in ((-1,.8),(1,.8),(1,-.35),(0,-1.25),(-1,-.35))],fill=colour)


def village(d,P,x,y,colour=GOLD):
    for dx,dy in ((-15,5),(15,5),(0,-9)):
        house(d,P,x+dx,y+dy,10,colour)


def temple(d,P,x,y,s=1,colour=GOLD):
    d.polygon([P(x+s*a,y+s*b) for a,b in ((-16,14),(16,14),(16,0),(-16,0))],fill=colour)
    d.polygon([P(x+s*a,y+s*b) for a,b in ((-12,0),(12,0),(0,-24))],fill=colour)


def tank(d,P,x,y,s=1):
    d.polygon([P(x+s*a,y+s*b) for a,b in ((-22,-14),(22,-14),(22,14),(-22,14))],fill=LAKE,outline="#A9D0FF",width=3)


def school(d,P,x,y,s=1,colour=CORAL):
    d.polygon([P(x+s*a,y+s*b) for a,b in ((-18,14),(18,14),(18,-4),(-18,-4))],fill=colour)
    d.polygon([P(x+s*a,y+s*b) for a,b in ((-21,-4),(21,-4),(0,-16))],fill=colour)
    line(d,[P(x+s*12,y-s*4),P(x+s*12,y-s*30)],colour,3)
    d.polygon([P(x+s*a,y+s*b) for a,b in ((12,-30),(26,-25),(12,-20))],fill=colour)


def needle(d,P,x,y,half,colour=WHITE,label="N",width=5,size=26):
    """An arrow pointing local north from (x,y). The letter stays upright."""
    arrow(d,P(x,y+half),P(x,y-half),colour,width,17)
    lx,ly=P(x,y-half-24)
    text(d,lx,ly,label,size,colour,bold=True)


def east(d,P,x,y,half,colour=GOLD,label="E",width=6,size=26):
    arrow(d,P(x-half,y),P(x+half,y),colour,width,19)
    lx,ly=P(x+half+24,y)
    text(d,lx,ly,label,size,colour,bold=True)


def you(d,x,y):
    dot(d,x,y,13,(255,255,255,40))
    dot(d,x,y,7,WHITE)


def turn_icon(d,cx,cy,r,colour,frac=1.):
    """A clockwise arc with its head at the leading end."""
    if frac<=.02:
        return
    start=200
    end=start+290*frac
    d.arc((cx-r,cy-r,cx+r,cy+r),start,end,fill=colour,width=5)
    e=radians(end)
    tip=(cx+r*cos(e),cy+r*sin(e))
    back=(tip[0]+10*sin(e),tip[1]-10*cos(e))
    arrow(d,back,(tip[0]-4*sin(e),tip[1]+4*cos(e)),colour,5,16)


def ring(d,x,y,r,colour,width=3):
    d.ellipse((x-r,y-r,x+r,y+r),outline=colour,width=width)


def tag(d,x,y,s,colour=WHITE,size=25,fill=INK):
    """A contour label: a small box that interrupts the line beneath it."""
    w=12+.56*size*len(s)
    box(d,x-w/2,y-17,x+w/2,y+17,fill,9)
    text(d,x,y,s,size,colour,bold=True)


# ---------- bearing

def bearing_north(d,beat,t):
    c=(352,338)
    angle=0 if beat==0 else 90*t if beat==1 else 90
    P=frame(c,angle)
    sheet(d,P,145)
    lake(d,P,0,52,58,32)
    village(d,P,0,-72)
    glow=t if beat==2 else 0
    if beat==0:
        span=ease(t)
        if span>.02:
            dash(d,P(0,16),P(0,lerp(16,-50,span)),GOLD,4,12)
    else:
        arrow(d,P(0,16),P(0,-48),rgba(GOLD,140+115*glow),4+round(2*glow),16)
    needle(d,P,105,-63,34,GOLD if glow>.5 else WHITE,width=5+round(2*glow))
    if beat==1:
        turn_icon(d,110,200,34,MINT)


def bearing_east(d,beat,t):
    if beat==1:
        centres=(140,352,564)
        for k,cx in enumerate(centres):
            show=phase(t,.05+.28*k,.25+.28*k)
            if k and show<=0:
                continue
            P=frame((cx,330),90*k)
            sheet(d,P,82)
            needle(d,P,-48,-18,20,rgba(WHITE,255*max(show,k==0)),width=4,size=25)
            east(d,P,8,14,34,rgba(GOLD,255*max(show,k==0)))
            if k:
                x=(centres[k-1]+cx)/2
                arrow(d,(x-14,330),(x+14,330),rgba(MINT,255*show),4,14)
        return
    if beat==0:
        angle=90*phase(t,.05,.45)+90*phase(t,.55,.95)
    else:
        angle=180
    c=(352,338)
    P=frame(c,angle)
    sheet(d,P,145)
    village(d,P,82,0)
    needle(d,P,-90,-70,30,WHITE,width=4,size=25)
    east(d,P,-90,-12,30,GOLD,width=5,size=25)
    you(d,*c)
    if beat==2:
        reach=ease(t)
        if reach>.02:
            arrow(d,c,P(lerp(16,58,reach),0),MINT,5,16)
    if beat==0:
        turn_icon(d,96,196,32,MINT)
        for k in range(2):
            on=angle>=90*(k+1)-1
            dot(d,148+24*k,196,7,MINT if on else None,MINT,2)


def bearing_landmarks(d,beat,t):
    # Ground as you see it: temple ahead-left, tank ahead-right, school to your left.
    text(d,188,140,"ground",25,MUTED)
    text(d,516,140,"map",25,MUTED)
    box(d,40,162,336,540,(121,234,208,14),18,(121,234,208,60))
    G=frame((188,330),0)
    gt,gk,gs=(-75,-95),(75,-95),(-88,45)
    turn=180+180*t if beat==2 else 180
    M=frame((516,350),turn)
    sheet(d,M,108)
    mt,mk,ms=(-55,-50),(55,-50),(-66,30)
    draw=ease(t) if beat==0 else 1
    for P,a,b,inset in ((G,gt,gk,30),(M,mt,mk,26)):
        if draw>.02:
            p,q=P(a[0]+inset,a[1]),P(b[0]-inset,b[1])
            line(d,[p,(lerp(p[0],q[0],draw),lerp(p[1],q[1],draw))],GOLD,4)
    temple(d,G,*gt,1.2)
    tank(d,G,*gk,1.1)
    school(d,G,*gs,1.15)
    temple(d,M,*mt,.9)
    tank(d,M,*mk,.85)
    school(d,M,*ms,.9)
    you(d,188,488)
    arrow(d,(188,474),(188,436),WHITE,4,14)
    if beat>=1:
        pulse=ease(t) if beat==1 else 1
        bad=beat==1 or t<.6
        colour=CORAL if bad else MINT
        a=255*pulse
        ring(d,*G(*gs),34,rgba(colour,a))
        ring(d,*M(*ms),30,rgba(colour,a))
    if beat==2 and t>.75:
        k=ease((t-.75)/.25)
        for P,pts in ((G,(gt,gk)),(M,(mt,mk))):
            for x,y in pts:
                ring(d,*P(x,y-4),30,rgba(MINT,255*k))


# ---------- contours

def loop_point(th,wob=1.):
    cx,cy,rx,ry=352,296,232,128
    f=1+wob*(.11*sin(3*th+.4)+.06*cos(5*th))
    return (cx+rx*f*cos(th),cy+ry*f*sin(th))


@lru_cache(maxsize=4)
def loop(n=180):
    return [loop_point(2*pi*k/n) for k in range(n+1)]


def contour_equal(d,beat,t):
    pts=loop()
    n=len(pts)-1
    shown=ease(t) if beat==0 else 1
    m=max(2,round(n*shown))
    line(d,pts[:m],"#D9C9A0",4)
    a,b=loop_point(pi),loop_point(2*pi)
    if beat==1:
        steps=max(2,round(90*ease(t)))
        trail=[loop_point(pi+pi*k/90) for k in range(steps+1)]
        line(d,trail,GOLD,7)
        dot(d,*trail[-1],10,GOLD)
        # A side view of that walk: distance along, height up. It stays level.
        line(d,[(150,512),(560,512)],SLATE,2)
        line(d,[(150,512),(150,468)],SLATE,2)
        text(d,140,490,"height",25,MUTED,"rm")
        dash(d,(150,486),(560,486),rgba(SLATE,160),2,12)
        line(d,[(150,486),(150+410*ease(t),486)],GOLD,5)
    if shown>.5 or beat:
        k=ease((shown-.5)*2) if beat==0 else 1
        tag(d,*a,"250 m",rgba(WHITE,255*k))
        tag(d,*b,"260 m",rgba(WHITE,255*k))
    if beat==2:
        k=ease(t)
        for p in (a,b):
            ring(d,*p,58,rgba(CORAL,255*k),4)
        text(d,352,300,"?",44,rgba(CORAL,255*k),bold=True)


LEVELS=(20,30,40,50)


def level_y(i,x):
    return 472-82*i+13*sin(x/58+1.3*i)


def climb_point(s):
    x=lerp(250,390,s)+38*sin(pi*s)
    y=lerp(level_y(0,250),level_y(3,390),s)
    return (x,y)


@lru_cache(maxsize=1)
def crossings():
    out=[]
    prev=None
    for k in range(401):
        s=k/400
        x,y=climb_point(s)
        signs=[y-level_y(i,x) for i in range(4)]
        if prev:
            for i in range(4):
                if abs(signs[i])<1e-6 or (signs[i]<0)!=(prev[i]<0):
                    if not out or out[-1][0]!=i:
                        out.append((i,(x,y)))
        if k==0:
            out.append((0,(x,y)))
        prev=signs
    return [p for _,p in out][:4]


def contour_interval(d,beat,t):
    for i,v in enumerate(LEVELS):
        pts=[(x,level_y(i,x)) for x in range(70,481,6)]
        line(d,pts,"#D9C9A0",4)
        tag(d,112,level_y(i,112),str(v))
    s=ease(t) if beat==0 else 1
    steps=max(2,round(60*s))
    path=[climb_point(k/60) for k in range(steps+1)]
    line(d,path,GOLD,6)
    dot(d,*path[-1],9,GOLD)
    hits=crossings()
    if beat>=1:
        for k,p in enumerate(hits):
            on=ease((t-.08*k)/.2) if beat==1 else 1
            if on>0:
                dot(d,*p,13,rgba(WHITE,255*on))
                dot(d,*p,6,INK)
        x=545
        ys=[p[1] for p in hits]
        for k in range(3):
            on=ease((t-.45-.15*k)/.18) if beat==1 else 1
            if on<=0:
                continue
            y1,y2=ys[k]-4,ys[k+1]+4
            c=rgba(GOLD,255*on)
            line(d,[(x-10,y1),(x,y1),(x,y2),(x-10,y2)],c,4)
            text(d,x+16,(y1+y2)/2,"10",25,c,"lm",bold=True)
    if beat==2:
        k=ease(t)
        top,bottom=hits[-1][1],hits[0][1]
        x=626
        y=lerp(bottom,top,k)
        box(d,x-9,min(y,bottom),x+9,bottom,MINT,5)
        if k>.85:
            text(d,x,top-30,"30 m",27,MINT,bold=True)


def crowd(d,x0,labels,top,bottom,walker=None,lit=3):
    xs=[x0+40*i for i in range(3)]
    for i,x in enumerate(xs):
        pts=[(x+9*sin(y/34+i),y) for y in range(top,bottom+1,6)]
        line(d,pts,"#D9C9A0",4)
        c=GOLD if i<lit else WHITE
        tag(d,x+9*sin((top+26)/34+i),top+26,labels[i],c)
    return xs


def profile(d,xs,heights,y0,colour,grow=1.,unit=5):
    pts=[(x,y0+(60-h)*unit) for x,h in zip(xs,heights)]
    if grow<=0:
        return
    seg=grow*(len(pts)-1)
    k=int(seg)
    shown=pts[:k+1]
    if k<len(pts)-1:
        f=seg-k
        shown.append((lerp(pts[k][0],pts[k+1][0],f),lerp(pts[k][1],pts[k+1][1],f)))
    line(d,shown,colour,6)
    for p in pts[:k+1]:
        dot(d,*p,7,colour)


def contour_crowd(d,beat,t):
    if beat<2:
        walk=ease(t) if beat==0 else 1
        wx=lerp(110,590,walk)
        xs=[300+40*i for i in range(3)]
        lit=sum(wx>=x for x in xs)
        crowd(d,300,("60","50","40"),146,336,lit=lit)
        line(d,[(110,262),(wx,262)],rgba(WHITE,90),3)
        dot(d,wx,262,10,GOLD)
        if beat==1:
            k=ease(t)
            line(d,[(110,512),(590,512)],SLATE,2)
            line(d,[(110,512),(110,382)],SLATE,2)
            for x in xs:
                dash(d,(x,350),(x,500),rgba(SLATE,200),2,12)
            profile(d,xs,(60,50,40),402,CORAL,k)
            arrow(d,(260,536),(420,536),MUTED,3,12)
        return
    # Same crowding, labels read the other way.
    k=ease(t)
    for x0,labels,heights,colour,show in ((90,("60","50","40"),(60,50,40),CORAL,1),
                                         (430,("40","50","60"),(40,50,60),MINT,k)):
        if show<=0:
            continue
        a=255*show
        xs=[x0+40*i for i in range(3)]
        for i,x in enumerate(xs):
            pts=[(x+9*sin(y/34+i),y) for y in range(150,301,6)]
            line(d,pts,rgba("#D9C9A0",a),4)
            tag(d,x+9*sin(176/34+i),176,labels[i],rgba(WHITE,a))
        line(d,[(x0-50,512),(x0+130,512)],rgba(SLATE,a),2)
        for x in xs:
            dash(d,(x,316),(x,500),rgba(SLATE,a*.7),2,12)
        profile(d,xs,heights,402,rgba(colour,a),1)
        arrow(d,(x0-20,536),(x0+100,536),rgba(MUTED,a),3,12)


# ---------- scale

CM=120
X0=112


def ruler(d,x0,y,a=255):
    box(d,x0-14,y,x0+4*CM+14,y+60,rgba("#E8F4EC",a*.16),8,rgba("#E8F4EC",a*.6))
    for k in range(9):
        x=x0+k*CM/2
        line(d,[(x,y),(x,y+(22 if k%2==0 else 12))],rgba(WHITE,a),3 if k%2==0 else 2)
        if k%2==0:
            text(d,x,y+42,str(k//2),25,rgba(WHITE,a))
    text(d,x0+4*CM+30,y+30,"cm",25,rgba(MUTED,a),"lm")


def scale_bar(d,x1,x2,y,colour=WHITE,h=26,split=1,fill2=INK):
    box(d,x1,y-h/2,x2,y+h/2,fill2,3,colour,3)
    w=(x2-x1)/split
    for k in range(0,split,2):
        box(d,x1+k*w,y-h/2,x1+(k+1)*w,y+h/2,colour,3)


def scale_ruler(d,beat,t):
    y=262
    scale_bar(d,X0,X0+4*CM,y)
    text(d,X0-16,y,"0",25,MUTED,"rm")
    text(d,X0+4*CM+16,y,"2 km",25,WHITE,"lm",bold=True)
    slide=ease(t) if beat==0 else 1
    ruler(d,lerp(X0-150,X0,slide),306,255*slide)
    if beat==1:
        for k in range(4):
            on=ease((t-.1-.18*k)/.2)
            if on<=0:
                continue
            x1=X0+k*CM
            c=rgba(GOLD if k%2==0 else MINT,255*on)
            box(d,x1+4,y-13,x1+CM-4,y+13,c,3)
            text(d,x1+CM/2,214,"0.5",25,c,bold=True)
            line(d,[(x1+8,236),(x1+CM-8,236)],c,3)
    if beat==2:
        first=ease(t/.42)
        second=ease((t-.58)/.36)
        span=3*first+second
        if span>.02:
            x2=X0+span*CM
            line(d,[(X0,206),(x2,206)],GOLD,6)
            line(d,[(X0,194),(X0,218)],GOLD,4)
            line(d,[(x2,194),(x2,218)],GOLD,4)
            dash(d,(x2,218),(x2,300),rgba(GOLD,180),2,10)
            if first>.95 and second<.05:
                text(d,X0+3*CM,168,"1.5 km",27,GOLD,bold=True)
            if second>.95:
                text(d,X0+4*CM,168,"2 km",27,GOLD,bold=True)


KM=100
R0=110


def scale_join(d,beat,t):
    road=300
    line(d,[(R0-20,road),(R0+5*KM+20,road)],"#9FB4CA",10)
    for k in range(6):
        line(d,[(R0+k*KM,road+10),(R0+k*KM,road+22)],MUTED,2)
    placements=((0,214),(1,250),(3,214))
    for k,(start,y) in enumerate(placements):
        on=ease((t-.05-.3*k)/.25) if beat==0 else 1
        if on<=0:
            continue
        x1=R0+start*KM
        dx=lerp(-60,0,on)
        a=255*on
        scale_bar(d,x1+dx,x1+2*KM+dx,y,rgba(WHITE,a),22,2,rgba(INK,a))
        dash(d,(x1+dx,y+12),(x1+dx,road-6),rgba(SLATE,a),2,9)
    if beat>=1:
        k=ease(t) if beat==1 else 1
        d.rectangle((R0+KM,190,R0+2*KM,road-8),fill=rgba(CORAL,70*k),outline=rgba(CORAL,255*k),width=3)
        text(d,R0+1.5*KM,166,"×2",27,rgba(CORAL,255*k),bold=True)
    if beat==2:
        k=ease(t/.4)
        x2=lerp(R0,R0+5*KM,k)
        y=346
        line(d,[(R0,y),(x2,y)],MINT,4)
        line(d,[(R0,y-10),(R0,y+10)],MINT,4)
        line(d,[(x2,y-10),(x2,y+10)],MINT,4)
        if k>.95:
            text(d,R0+2.5*KM,376,"5 km",27,MINT,bold=True)
        # Laid end to end, the next bar starts where the last one stops.
        y=470
        for j,(a,b) in enumerate(((0,2),(2,4),(4,5))):
            on=ease((t-.45-.17*j)/.15)
            if on<=0:
                continue
            x1=R0+a*KM
            scale_bar(d,x1,R0+b*KM,y,rgba(MINT,255*on),22,b-a,rgba(INK,255*on))
            if j:
                dot(d,x1,y,7,rgba(GOLD,255*on))


PATH=((100,300),(212,172),(360,256),(474,164),(612,300))
RECORDS=(3,4,2,3)
PX=40
B0=100


def scale_bend(d,beat,t):
    text(d,664,140,"not to scale",25,MUTED,"rm")
    grow=ease(t)*4 if beat==0 else 4
    for k in range(4):
        f=min(1,max(0,grow-k))
        if f<=0:
            break
        a,b=PATH[k],PATH[k+1]
        line(d,[a,(lerp(a[0],b[0],f),lerp(a[1],b[1],f))],GOLD,6)
        if f>.6:
            mx,my=(a[0]+b[0])/2,(a[1]+b[1])/2
            ang=atan2(b[1]-a[1],b[0]-a[0])
            nx,ny=sin(ang),-cos(ang)
            text(d,mx+30*nx,my+30*ny,str(RECORDS[k]),27,GOLD,bold=True)
    for p in PATH[:int(grow)+1]:
        dot(d,*p,7,WHITE)
    if beat==0:
        return
    k=ease(t/.45) if beat==1 else 1
    if k>.02:
        a,b=PATH[0],PATH[-1]
        dash(d,a,(lerp(a[0],b[0],k),b[1]),BLUE,4,14)
        if k>.95:
            text(d,356,326,"13",27,BLUE,bold=True)
    # The records and the straight line, each as its own bar.
    y1,y2=420,486
    x=B0
    tones=(GOLD,"#E3B65C")
    for j,v in enumerate(RECORDS):
        on=ease((t-.4-.12*j)/.12) if beat==1 else 1
        if on<=0:
            break
        w=v*PX*on
        box(d,x,y1-18,x+w,y1+18,rgba(tones[j%2],255),3)
        if on>.8:
            text(d,x+w/2,y1,str(v),25,INK,bold=True)
        x+=v*PX
    done=beat==2 or t>.9
    if done:
        text(d,B0-14,y1,"12",27,GOLD,"rm",bold=True)
    on=ease((t-.4)/.4) if beat==1 else 1
    if on>0:
        box(d,B0,y2-18,B0+13*PX*on,y2+18,BLUE,3)
        if on>.95:
            text(d,B0-14,y2,"13",27,BLUE,"rm",bold=True)
    if beat==2:
        k=ease(t)
        xg=B0+12*PX
        d.rectangle((xg,y1-22,xg+PX,y1+22),outline=rgba(CORAL,255*k),width=4)
        dash(d,(xg,y1+22),(xg,y2-20),rgba(CORAL,255*k),3,8)
        dash(d,(xg+PX,y1+22),(xg+PX,y2-20),rgba(CORAL,255*k),3,8)
        text(d,xg+PX/2,y1-44,"?",36,rgba(CORAL,255*k),bold=True)


SCENES={
    ("bearing",0):bearing_north,("bearing",1):bearing_east,("bearing",2):bearing_landmarks,
    ("contours",0):contour_equal,("contours",1):contour_interval,("contours",2):contour_crowd,
    ("scale",0):scale_ruler,("scale",1):scale_join,("scale",2):scale_bend,
}


def draw_scene(d,lid,topic,beat,t):
    SCENES[(lid,topic)](d,beat,t)
