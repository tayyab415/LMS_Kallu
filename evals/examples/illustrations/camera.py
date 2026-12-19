"""Camera scenes: exposure time, aperture and framing. Quantities match the narrated examples."""
from math import cos, pi, sin, sqrt

from .pen import WHITE, MUTED, MINT, BLUE, GOLD, CORAL, LILAC, INK, SLATE, dot, box, line, text, dash, arrow, lerp

STONE="#D9D1C3"
SKIN="#F0CFAE"
RULER="#E8D6A2"
DIM=(255,255,255,40)


def _rgba(c,a=1.):
    c=c.lstrip("#")
    return tuple(int(c[i:i+2],16) for i in (0,2,4))+(round(255*a),)


def _mix(a,b,k):
    k=min(1.,max(0.,k))
    a,b=_rgba(a),_rgba(b)
    return tuple(round(lerp(a[i],b[i],k)) for i in range(3))


def _ph(t,a,b):
    return min(1.,max(0.,(t-a)/(b-a)))


# Shared props ---------------------------------------------------------------

def _camera(d,x,y,letter=None,stand=False,s=1.):
    """Side view pointing right, centred on the body."""
    if stand:
        for dx in (-26,0,26):
            line(d,[(x,y+20*s),(x+dx,y+86*s)],SLATE,4)
    box(d,x-32*s,y-14*s,x-8*s,y-6*s,fill=MUTED,r=3)
    box(d,x-36*s,y-22*s+12*s,x+26*s,y+22*s,fill=MUTED,r=8)
    box(d,x+26*s,y-12*s,x+46*s,y+16*s,fill=SLATE,r=4)
    if letter:
        text(d,x-6*s,y+6*s,letter,27,INK,bold=True)


def _ruler(d,x0,y,pc,h=58,numbers=True,width=2):
    box(d,x0-16*pc/50,y,x0+10*pc+16*pc/50,y+h,fill=RULER,r=max(2,round(6*pc/50)))
    for i in range(21):
        x=x0+i*pc/2
        line(d,[(x,y),(x,y+(h*.32 if i%2==0 else h*.18))],INK,width)
        if numbers and i%2==0:
            text(d,x,y+h-17,i//2,25,INK)


def _glow(d,x,y,r=8,colour=GOLD,a=1.):
    dot(d,x,y,r*2.7,_rgba(colour,.13*a))
    dot(d,x,y,r*1.7,_rgba(colour,.3*a))
    dot(d,x,y,r,_rgba("#FFF4D2",a))


def _marble(d,x,y,r=18,spin=0.,a=1.):
    dot(d,x,y,r,_rgba(LILAC,a))
    line(d,[(x+r*.85*cos(spin),y+r*.85*sin(spin)),(x-r*.85*cos(spin),y-r*.85*sin(spin))],_rgba("#7C64C8",a),max(2,round(r/5)))
    dot(d,x-r*.35,y-r*.38,r*.24,_rgba(WHITE,.85*a))


def _iris(d,cx,cy,R,r,light=GOLD,n=9,a=1.):
    """A round opening of radius r with blade edges tangent to it."""
    r=max(2.,min(r,R-2))
    dot(d,cx,cy,R+7,_rgba("#1A2233",a),outline=_rgba(MUTED,.8*a),width=2)
    dot(d,cx,cy,R,_rgba("#3B4760",a))
    dot(d,cx,cy,r,_rgba(light,a))
    run=sqrt(R*R-r*r)
    for i in range(n):
        q=2*pi*i/n+.3
        tx,ty=cx+r*cos(q),cy+r*sin(q)
        line(d,[(tx,ty),(tx-run*sin(q),ty+run*cos(q))],_rgba("#69799A",a),2)


def _lamp(d,x,y,b):
    for i in range(10):
        q=2*pi*i/10
        r1,r2=30,36+22*b
        line(d,[(x+r1*cos(q),y+r1*sin(q)),(x+r2*cos(q),y+r2*sin(q))],_rgba(GOLD,.2+.8*b),4)
    dot(d,x,y,44+18*b,_rgba(GOLD,.12*b))
    dot(d,x,y,22,_mix("#5E5848","#FFE7A0",b))
    box(d,x-10,y+18,x+10,y+34,fill=SLATE,r=3)


def _clock(d,x,y,p,r=24,colour=WHITE):
    dot(d,x,y,r,_rgba(INK,.8),outline=colour,width=3)
    box(d,x-5,y-r-9,x+5,y-r-2,fill=colour,r=2)
    if p>0:
        d.pieslice((x-r+5,y-r+5,x+r-5,y+r-5),-90,-90+360*p,fill=_rgba(colour,.45))
    q=-pi/2+2*pi*p
    line(d,[(x,y),(x+(r-6)*cos(q),y+(r-6)*sin(q))],colour,3)


def _badge(d,x,y,s,colour=MUTED):
    dot(d,x,y,18,None,outline=colour,width=3)
    text(d,x,y+1,s,25,colour,bold=True)


# Lesson: shutter ------------------------------------------------------------

def _shutter_time(d,b,t):
    X0,PX,ya,yb=154,60,258,382
    now=6*t if b<2 else 6
    rows=(("A",ya,5,1,1 if b==0 else .45 if b==1 else 1),("B",yb,0,2,0 if b==0 else 1))
    line(d,[(X0,466),(X0+6*PX,466)],MUTED,3)
    for s in range(7):
        x=X0+s*PX
        line(d,[(x,460),(x,472)],MUTED,3)
        text(d,x,494,f"{s} s" if s==6 else s,25,MUTED)
    _glow(d,610,192,7)
    for name,y,start,length,a in rows:
        if a==0:
            box(d,X0,y-25,X0+6*PX,y+25,fill=None,outline=DIM,r=8)
            for k in range(2):
                box(d,560+56*k,y-22,604+56*k,y+22,fill=None,outline=DIM,r=6)
            continue
        _camera(d,80,y,name)
        if start:
            x2=X0+start*PX
            box(d,X0,y-25,x2,y+25,fill=_rgba(SLATE,.35*a),r=8)
            hx=(X0+x2)/2
            d.polygon([(hx-12,y-15),(hx+12,y-15),(hx,y),(hx+12,y+15),(hx-12,y+15),(hx,y)],fill=_rgba(MUTED,.7*a))
        e0,e1=X0+start*PX,X0+(start+length)*PX
        box(d,e0,y-25,e1,y+25,fill=None,outline=_rgba(GOLD,a),r=8,width=3)
        got=min(length,max(0.,now-start))
        if got>0:
            box(d,e0,y-25,e0+got*PX,y+25,fill=_rgba(GOLD,.85*a),r=8)
        for k in range(2):
            x=560+56*k
            box(d,x,y-22,x+44,y+22,fill=None,outline=_rgba(GOLD,.55*a) if k<length else DIM,r=6,width=2)
            f=min(1.,max(0.,got-k))
            if f>0:
                box(d,x,y+22-44*f,x+44,y+22,fill=_rgba(GOLD,.9*a),r=6)
    if b<2:
        x=X0+now*PX
        line(d,[(x,214),(x,466)],WHITE,3)
        dot(d,x,466,7,WHITE)
    else:
        for (y,s,colour,k) in ((yb,2,MINT,_ph(t,0,.4)),(ya,6,WHITE,_ph(t,.35,.75))):
            if k:
                x=X0+s*PX
                dash(d,(x,y-34),(x,lerp(y-34,466,k)),colour,3,10)
                dot(d,x,y-34,9*k,colour)
        k=_ph(t,.7,1)
        if k:
            box(d,552,yb-30,668,yb+30,fill=None,outline=_rgba(MINT,k),r=10,width=3)


def _shutter_blur(d,b,t):
    X0,PC,Y=102,50,420
    _camera(d,84,176,stand=True)
    open_=0 if b==0 else t if b==1 else 1
    box(d,160,168,650,184,fill=_rgba(WHITE,.12),r=8)
    if open_:
        box(d,160,168,160+490*open_,184,fill=GOLD,r=8)
    _ruler(d,X0,Y,PC)
    y=382
    px=lambda cm:X0+cm*PC
    if b==0:
        _glow(d,px(2),y,9+2*sin(4*pi*t))
        return
    if b==1:
        reach=min(t,.5)*2
        pos=2+5*(1-abs(1-2*t))
    else:
        reach,pos=1,2
    if reach>0:
        line(d,[(px(2),y),(px(2+5*reach),y)],_rgba(GOLD,.55),14)
    _glow(d,px(pos),y,9)
    if b==2:
        k1,k2,k3=_ph(t,0,.4),_ph(t,.3,.7),_ph(t,.65,1)
        if k1: arrow(d,(px(2),330),(px(lerp(2,7,k1)),330),WHITE,4,15)
        if k2: arrow(d,(px(7),352),(px(lerp(7,2,k2)),352),MUTED,4,15)
        if k3:
            for x in (px(2),px(7)):
                line(d,[(x,268),(x,294)],_rgba(GOLD,k3),3)
            line(d,[(px(2),281),(px(7),281)],_rgba(GOLD,k3),3)
            text(d,px(4.5),254,"5 cm",29,_rgba(GOLD,k3),bold=True)


def _thumb(d,x,y,cm,k=1.):
    box(d,x,y,x+230,y+136,fill=_rgba("#0B1322",k),outline=_rgba(MUTED,.7*k),r=8)
    _ruler(d,x+15,y+88,20,h=26,numbers=False,width=1) if k>.98 else None
    _marble(d,x+15+20*cm,y+76,9,a=k)


def _shutter_freeze(d,b,t):
    X0,PC,Y,y=102,50,420,398
    px=lambda cm:X0+cm*PC
    _camera(d,84,176,stand=True)
    _ruler(d,X0,Y,PC)
    if b==2:
        for x,cm in ((172,2),(422,8)):
            _thumb(d,x,138,cm)
        _marble(d,px(2),y,a=.45)
        _marble(d,px(8),y)
        k=_ph(t,.1,.7)
        if k: arrow(d,(px(2)+24,y),(px(lerp(2,8,k))-22,y),MINT,5,18)
        k=_ph(t,.6,1)
        if k: text(d,px(5),356,"6 cm",29,_rgba(MINT,k),bold=True)
        return
    pos=10*t
    for j in range(1,4):
        line(d,[(px(pos)-22-16*j,y-8+8*(j-2)),(px(pos)-34-16*j,y-8+8*(j-2))],_rgba(MUTED,.5),3)
    _marble(d,px(pos),y,spin=pos*PC/18)
    if b==1:
        for x,cm in ((172,2),(422,8)):
            if pos>=cm:
                _thumb(d,x,138,cm,min(1.,(pos-cm)/.6))
            else:
                box(d,x,138,x+230,274,fill=None,outline=DIM,r=8)
            f=1-abs(pos-cm)/.6
            if f>0:
                dot(d,px(cm),y,30+16*(1-f),None,_rgba(WHITE,f),4)


# Lesson: aperture -----------------------------------------------------------

def _photo(d,x,y,k):
    box(d,x-78,y-50,x+78,y+50,fill=_mix("#121822","#EFE6CF",k),outline=_rgba(MUTED,.6),r=6)
    ink=_mix("#0A0E14","#8A6A4A",k)
    d.ellipse((x-22,y-26,x+22,y+30),fill=ink)
    d.rectangle((x-9,y-40,x+9,y-20),fill=ink)
    line(d,[(x-70,y+38),(x+70,y+38)],_mix("#0A0E14","#B8A888",k),3)


def _aperture_wide(d,b,t):
    cols=(200,504)
    if b==0:
        lamps,rs=(.35,lerp(.35,1,t)),(20,lerp(20,48,t))
    elif b==1:
        lamps,rs=(.35,1),(20,48)
    else:
        lamps,rs=(.7,.7),(20,lerp(20,48,t))
    clock=t if b==1 else 1 if b==2 else 0
    for i,x in enumerate(cols):
        _badge(d,x-112,172,i+1)
        _lamp(d,x,172,lamps[i])
        _iris(d,x,318,58,rs[i])
        if b:
            _clock(d,x-104,318,clock)
        lit=lamps[i]*(rs[i]/48)**2
        if b==1:
            lit*=clock
        _photo(d,x,486,.1+.88*lit)
    if b==1:
        k=_ph(t,0,.25)
        for y in ((172,268) if k else ()):
            dot(d,606,y,18,_rgba(MINT,.2*k),_rgba(MINT,k),3)
            text(d,606,y,"+",30,_rgba(MINT,k),bold=True)
    if b==2:
        text(d,317,172,"=",40,MINT,bold=True)


MM=6  # pixels per millimetre for the 60 mm lens


def _aperture_number(d,b,t):
    B0,BY,IY=172,184,372
    spots={3:(160,0,GOLD),4:(352,1,MINT),6:(544,5,BLUE)}
    order={0:(3,),1:(3,6),2:(3,6,4)}[b]
    moving={0:3,1:6,2:4}[b]
    text(d,352,142,"60 mm",28,WHITE,bold=True)
    box(d,B0,BY-9,B0+60*MM,BY+9,fill=_rgba(WHITE,.18),outline=MUTED,r=4)
    for n,(cx,piece,colour) in spots.items():
        done=n in order and n!=moving
        live=n==moving
        k1=_ph(t,0,.3) if live else 1
        k2=_ph(t,.3,.68) if live else 1
        k3=_ph(t,.6,1) if live else 1
        r=0
        if done or live:
            w=60/n*MM
            for j in range(1,n):
                x=B0+j*w
                line(d,[(x,BY-16),(x,BY+16)],_rgba(colour,(k1 if live else .5)),3)
            r=w/2*k3
        _iris(d,cx,IY,74,r,colour,a=1 if (done or live) else .45)
        if done or live:
            w=60/n*MM
            x1=B0+piece*w
            if live and k2<1:
                if k1>=1:
                    yy=lerp(BY,IY,k2)
                    xa=lerp(x1,cx-w/2,k2)
                    line(d,[(xa,yy),(xa+w,yy)],colour,8)
            else:
                line(d,[(cx-w/2,IY),(cx+w/2,IY)],INK,4)
                for x in (cx-w/2,cx+w/2):
                    dot(d,x,IY,4,INK)
            a=k3 if live else 1
            if a:
                text(d,cx,476,f"f/{n}",30,_rgba(colour,a),bold=True)
                if b:
                    text(d,cx,516,f"{60//n} mm",26,_rgba(WHITE,a))


def _statue(d,x,y):
    box(d,x-48,y+70,x+48,y+170,fill=_mix(STONE,"#7A7468",.35),r=4)
    box(d,x-60,y+60,x+60,y+76,fill=STONE,r=4)
    d.polygon([(x-52,y+60),(x-40,y+22),(x+40,y+22),(x+52,y+60)],fill=STONE)
    d.rectangle((x-12,y-4,x+12,y+26),fill=STONE)
    d.ellipse((x-28,y-62,x+28,y+4),fill=STONE)


def _aperture_trade(d,b,t):
    cols=((330,26,6),(520,26/sqrt(2),3))
    BOT,U=535,27
    _statue(d,120,365)
    lv=lambda n:BOT-n*U+3
    if b:
        dash(d,(276,lv(12)-2),(580,lv(12)-2),_rgba(WHITE,.6),3,12)
        text(d,264,lv(12),12,26,WHITE,"rm",bold=True)
    fills=(12*t if b==0 else 12,0 if b==0 else 3*t if b==1 else 3+9*t)
    for i,(x,r,rate) in enumerate(cols):
        a=.5 if (b and i==0) else 1
        _iris(d,x,164,34,r,a=a)
        f=fills[i]
        for u in range(12):
            y=BOT-(u+1)*U+3
            box(d,x-40,y,x+40,y+U-4,fill=None,outline=DIM,r=4)
            p=min(1.,max(0.,f-u))
            if p>0:
                box(d,x-40,y+(U-4)*(1-p),x+40,y+U-4,fill=_rgba(GOLD,.9*a),r=4)
    if b==0:
        if t>.92: text(d,384,lv(12)+10,"2 s",27,GOLD,"lm",bold=True)
    else:
        text(d,384,lv(12)+10,"2 s",27,_rgba(GOLD,.5),"lm",bold=True)
    marks=((3,"1 s"),) if b==1 else ((3,"1 s"),(9,"3 s"),(12,"4 s")) if b==2 else ()
    for n,s in marks:
        if fills[1]>=n-.01:
            text(d,574,lv(n)+10,s,27,MINT if n>3 or b==1 else _rgba(MINT,.55),"lm",bold=True)


# Lesson: framing ------------------------------------------------------------

def _profile(d,x,y,s,scale=1.):
    """Head and shoulders facing right when s=1; s runs to -1 for a mirror image."""
    k=scale
    P=lambda px,py:(x+px*k*s,y+py*k)
    d.polygon([P(-52,72),P(-36,36),P(40,36),P(54,72)],fill=SKIN)
    d.polygon([P(-12,6),P(14,6),P(16,40),P(-14,40)],fill=SKIN)
    rx=34*k*abs(s)
    d.ellipse((x-rx,y-36*k-34*k,x+rx,y-36*k+34*k),fill=SKIN)
    d.polygon([P(26,-44),P(44,-22),P(28,-18)],fill=SKIN)
    box_=(x-rx-2*k*abs(s),y-72*k,x+rx,y-2*k)
    if s>=0: d.pieslice(box_,165,320,fill="#5A3A2E")
    else: d.pieslice((x-rx,y-72*k,x+rx+2*k*abs(s),y-2*k),220,375,fill="#5A3A2E")
    dot(d,x+16*k*s,y-40*k,4*k,INK)


def _framing_face(d,b,t):
    box(d,52,184,652,476,fill="#1B2336",outline=_rgba(WHITE,.25),r=10)
    L,R=(82,214,232,446),(472,214,622,446)
    for f in (L,R):
        box(d,*f,fill="#3B5578",r=6)
    tx=(262,442)
    flip=_ph(t,0,.45) if b==2 else 0
    sR=cos(pi*flip)
    for w,y,h in ((180,286,22),(130,328,14),(150,356,14)):
        box(d,352-w/2,y-h/2,352+w/2,y+h/2,fill=WHITE if h>14 else MUTED,r=5)
    _profile(d,157,360,1,1.05)
    _profile(d,547,360,sR if abs(sR)>.04 else .04,1.05)
    ey=322
    nl,nr=157+54,547+54
    if b==0:
        for x0 in (nl,nr):
            arrow(d,(x0,ey),(x0+lerp(8,44,t),ey),WHITE,4,14)
        return
    if b==1:
        k=_ph(t,0,.5)
        arrow(d,(nl,ey),(lerp(nl,tx[0]-6,k),ey),MINT,5,18)
        arrow(d,(nr,ey),(lerp(nr,670,k),ey),CORAL,5,18)
        g=_ph(t,.45,.8)
        if g: box(d,tx[0]-8,262,tx[1]+8,376,fill=None,outline=_rgba(MINT,g),r=10,width=3)
        return
    arrow(d,(nl,ey),(tx[0]-6,ey),MINT,5,18)
    k=_ph(t,.5,.9)
    if flip<.4:
        arrow(d,(nr,ey),(670,ey),_rgba(CORAL,1-flip/.4),5,18)
    if k:
        arrow(d,(547-54,ey),(lerp(547-54,tx[1]+6,k),ey),MINT,5,18)
    box(d,tx[0]-8,262,tx[1]+8,376,fill=None,outline=_rgba(MINT,.45+.55*k),r=10,width=3)


def _skater(d,x,y,s,colour):
    P=lambda px,py:(x+px*s,y+py)
    line(d,[P(-14,4),P(26,4)],"#3A3F4A",4)
    line(d,[P(-64,-14),P(-38,-20)],"#3A3F4A",4)
    line(d,[P(4,-56),P(16,-30),P(8,0)],colour,11)
    line(d,[P(4,-56),P(-28,-38),P(-50,-22)],colour,11)
    line(d,[P(4,-56),P(20,-98)],colour,15)
    line(d,[P(18,-90),P(-16,-74),P(-36,-80)],colour,8)
    line(d,[P(18,-90),P(42,-86),P(56,-94)],colour,8)
    dot(d,*P(26,-114),12,SKIN)


def _rink(d):
    box(d,52,190,652,474,fill="#CFE0EC",r=8)
    d.rectangle((52,190,652,282),fill="#26324C")
    for i in range(9):
        for j in range(3):
            dot(d,80+66*i+(j%2)*30,214+24*j,7,_rgba(MUTED,.25))
    d.rectangle((52,282,652,330),fill="#F2F5F8")
    d.rectangle((52,304,652,310),fill="#D8584A")
    line(d,[(52,330),(652,330)],"#9CB2C4",3)


def _framing_lead(d,b,t):
    _rink(d)
    cL,cR="#7A2E4A",444
    if b==0:
        xl,xr,sl,sr=lerp(150,214,t),lerp(554,490,t),1,-1
    elif b==1:
        xl,xr,sl,sr=214,490,1,-1
    else:
        turn=_ph(t,0,.3)
        c=cos(pi*turn)
        sl,sr=(c if abs(c)>.05 else .05),(-c if abs(c)>.05 else -.05)
        m=_ph(t,.3,1)
        xl,xr=lerp(214,132,m),lerp(490,572,m)
    if b==1:
        k=_ph(t,0,.4)
        d.rectangle((xl+60,340,xr-60,466),fill=_rgba(MINT,.35*k))
        a=_ph(t,.3,.8)
        if a:
            arrow(d,(xl+64,400),(lerp(xl+64,350,a),400),_rgba("#127A64",1),5,18)
            arrow(d,(xr-64,400),(lerp(xr-64,354,a),400),_rgba("#127A64",1),5,18)
    if b==2:
        k=_ph(t,.4,.9)
        if k:
            d.rectangle((xl+70,340,xr-70,466),fill=_rgba(CORAL,.32*k))
    if b==0:
        for x,s in ((xl,1),(xr,-1)):
            for j in range(3):
                line(d,[(x-s*(70+14*j),380+18*j),(x-s*(100+14*j),380+18*j)],_rgba(SLATE,.8),3)
    _skater(d,xl,cR,sl,"#2C3E6B")
    _skater(d,xr,cR,sr,cL)


PW,PH,CUT=300,210,75


def _ferry_photo(d,ox,oy,sc,l=0,top=0,r=PW,bot=PH):
    P=lambda x,y:(ox+(x-l)*sc,oy+(y-top)*sc)
    sky_b=110
    d.rectangle((*P(l,top),*P(r,min(sky_b,bot))),fill="#8EB9DE")
    d.rectangle((*P(l,max(top,sky_b)),*P(r,bot)),fill="#2F6E93")
    for y in (150,172,194):
        for x in range(l+12,r-12,46):
            line(d,[P(x,y),P(x+18,y)],_rgba("#7FB4D0",.6),max(1,round(2*sc)))
    for (x,y) in ((44,92),(66,86)):
        line(d,[P(x-7,y-4),P(x,y),P(x+7,y-4)],"#34506A",max(2,round(2*sc)))
    for j,dy in enumerate((122,134,144)):
        line(d,[P(66,dy+4),P(20-10*j,dy+10)],_rgba(WHITE,.75),max(2,round(2*sc)))
    d.polygon([P(62,116),P(205,116),P(190,140),P(78,140)],fill="#1E2A3A")
    d.rectangle((*P(64,120),*P(203,124)),fill="#D8584A")
    d.rectangle((*P(88,96),*P(172,116)),fill="#F4F1E8")
    d.rectangle((*P(146,82),*P(160,96)),fill="#E4B540")
    for x in range(94,166,13):
        d.rectangle((*P(x,101),*P(x+7,108)),fill="#34506A")


def _framing_crop(d,b,t):
    if b==0:
        sc,ox,oy=1.5,127,170
        _ferry_photo(d,ox,oy,sc)
        k=t
        if k:
            d.rectangle((ox,oy,ox+PW*sc,oy+CUT*sc*k),fill=_rgba(GOLD,.22))
            d.rectangle((ox+(PW-CUT*k)*sc,oy,ox+PW*sc,oy+PH*sc),fill=_rgba(CORAL,.22))
            dash(d,(ox,oy+CUT*sc),(ox+lerp(0,PW*sc,k),oy+CUT*sc),GOLD,4,14)
            dash(d,(ox+(PW-CUT)*sc,oy),(ox+(PW-CUT)*sc,oy+lerp(0,PH*sc,k)),CORAL,4,14)
        box(d,ox,oy,ox+PW*sc,oy+PH*sc,fill=None,outline=_rgba(WHITE,.6),r=2)
        return
    # Left editor trims the sky; right editor trims the water ahead.
    k=t if b==1 else 1
    lx,rx,y0=71,407,232
    yL=y0+CUT
    _ferry_photo(d,lx,yL,1,top=CUT)
    _ferry_photo(d,rx,y0,1,r=PW-CUT)
    if k<1:
        # Each trimmed strip wipes away towards the edge it was cut from.
        a,h=1-k,CUT*(1-k)
        d.rectangle((lx,yL-h,lx+PW,yL),fill=_rgba("#8EB9DE",a),outline=_rgba(GOLD,a),width=3)
        x=rx+PW-CUT
        d.rectangle((x,y0,x+h,y0+110),fill=_rgba("#8EB9DE",a))
        d.rectangle((x,y0+110,x+h,y0+PH),fill=_rgba("#2F6E93",a))
        d.rectangle((x,y0,x+h,y0+PH),fill=None,outline=_rgba(CORAL,a),width=3)
    box(d,lx,yL,lx+PW,y0+PH,fill=None,outline=_rgba(WHITE,.6),r=2)
    box(d,rx,y0,rx+PW-CUT,y0+PH,fill=None,outline=_rgba(WHITE,.6),r=2)
    if b==2:
        k=_ph(t,.1,.6)
        if k:
            arrow(d,(lx+214,yL+128-CUT),(lerp(lx+214,lx+PW-12,k),yL+128-CUT),MINT,5,16)
            arrow(d,(rx+214,y0+128),(lerp(rx+214,rx+PW-CUT+40,k),y0+128),CORAL,5,16)
        g=_ph(t,.55,1)
        if g:
            line(d,[(rx+PW-CUT,y0-8),(rx+PW-CUT,y0+PH+8)],_rgba(CORAL,g),5)


def draw_scene(d,lid,topic,beat,t):
    scenes={"shutter":(_shutter_time,_shutter_blur,_shutter_freeze),
            "aperture":(_aperture_wide,_aperture_number,_aperture_trade),
            "framing":(_framing_face,_framing_lead,_framing_crop)}
    scenes[lid][topic](d,beat,t)
