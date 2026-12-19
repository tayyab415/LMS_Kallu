"""Worked sky examples. Distances and orbits are schematic."""
from math import cos, sin, sqrt, pi
from .pen import WHITE, BLUE, MINT, GOLD, CORAL, SLATE, INK, MUTED, dot, box, line, arrow, dash, text, lerp

LIT="#F7EFD9"
DARK="#233651"


def _star(d,x,y,size=7,colour=GOLD):
    r=size
    dot(d,x,y,2*r,(255,215,140,28))
    d.polygon([(x,y-r*1.7),(x+.32*r,y-.28*r),(x+r*1.5,y),(x+.32*r,y+.28*r),
               (x,y+r*1.7),(x-.32*r,y+.28*r),(x-r*1.5,y),(x-.32*r,y-.28*r)],fill=colour)
    dot(d,x,y,r*.4,WHITE)


def _moon(d,x,y,r,fraction,light_on_right=True):
    """A sphere under distant light. Project the terminator onto the visible disc."""
    s=1 if light_on_right else -1
    dot(d,x,y,r,DARK)
    extent=[sqrt(max(0,r*r-i*i)) for i in range(-r,r+1)]
    edge=[(x+s*a,y+i-r) for i,a in enumerate(extent)]
    boundary=[(x+s*(1-2*fraction)*a,y+i-r) for i,a in enumerate(extent)]
    d.polygon(edge+boundary[::-1],fill=LIT)
    dot(d,x,y,r,None,"#9FB4CA",2)


def _turn(d,beat,t):
    turn=(.5*t if beat==0 else .5+.5*t if beat==1 else 1)
    for i,cx in enumerate((192,512)):
        x=cx-(84*turn if i==0 else 0)
        text(d,cx,165,["Your view","Fixed camera"][i],27,[MINT,BLUE][i],bold=True)
        box(d,cx-147,209,cx+147,432,"#223B58",16,SLATE)
        line(d,[(cx-145,388),(cx+145,388)],SLATE,3)
        # Door and knob. Only its position inside the turning view changes.
        box(d,x-47,247,x+47,389,"#4E7583",3,MINT,4)
        box(d,x-30,263,x+30,316,"#234460",4)
        dot(d,x+30,340,6,GOLD)
        for dx in (-119,119):
            line(d,[(cx+dx,222),(cx+dx,239)],WHITE,3)
            line(d,[(cx+dx,222),(cx+dx*.86,222)],WHITE,3)
    if beat==1:
        arrow(d,(235,486),(235-130*turn,486),MINT)
        dot(d,512,486,7,BLUE)
    if beat==2:
        cx,cy=192,530
        d.arc((cx-74,cy-74,cx+74,cy+74),270,270+65*t,fill=SLATE,width=3)
        dot(d,cx,cy,8,MINT)
        a=-pi*.5+t*1.13
        arrow(d,(cx,cy),(cx+74*cos(a),cy+74*sin(a)),MINT)
        # The tripod continues to point in the same direction.
        dot(d,512,530,8,BLUE)
        arrow(d,(512,530),(512,456),BLUE)


def _pattern(d,beat,t):
    for i,(cx,cy) in enumerate(((190,312),(514,312))):
        text(d,cx,156,["Earlier","Later"][i],26,MUTED)
        ang=-.84*i if beat else -.84*i*t
        box(d,cx-148,201,cx+148,425,"#13253F",16,SLATE)
        pts=[]
        for x,y in [(-84,-18),(84,18)]:
            pt=(cx+x*cos(ang)-y*sin(ang),cy+x*sin(ang)+y*cos(ang))
            pts.append(pt)
            _star(d,*pt,11)
        if beat:dash(d,*pts,BLUE)
    # A transparent strip with two registration marks, moved as a rigid body.
    u=0 if beat<2 else t
    a=-.84*u
    cx,cy=190+324*u,312-80*sin(pi*u)
    def p(x,y):
        return cx+x*cos(a)-y*sin(a),cy+x*sin(a)+y*cos(a)
    if beat or t>.66:
        q=[p(-110,-46),p(110,0),p(110,46),p(-110,0)]
        d.polygon(q,fill=(121,234,208,45),outline=MINT,width=2)
        for x,y in ((-84,-18),(84,18)):
            dot(d,*p(x,y),20,None,MINT,3)
    text(d,352,502,["Mark both positions","Same gap, different tilt","The marks still line up"][beat],28,MINT)


def _trail(d,beat,t):
    def p(f):
        a=-2.55+1.96*f
        return 352+327*cos(a),559+327*sin(a)
    extent=t if beat<2 else 1
    path=[p(i/150) for i in range(151)]
    line(d,path,"#334961",2)
    if beat:
        for start,end in [(0,.40),(.60,1)]:
            part=path[round(150*start):round(150*min(extent,end))+1]
            if len(part)>1:line(d,part,MINT,6)
    if beat<2 and not .4<t<.6:
        _star(d,*p(t),10)
    if beat==0:
        # The cloud crosses the sightline during the middle of the exposure.
        y=232+250*(t-.5)
        if .28<t<.82:
            for x,offset,r in ((302,12,32),(352,-5,46),(395,11,33)):
                dot(d,x,y+offset,r,"#89A9C6")
            box(d,286,y+6,409,y+44,"#89A9C6",12)
    if beat==2:
        for x in (303,401):
            dash(d,(x,258),(x,340),GOLD)
        arrow(d,(352,320),(305,320),GOLD,4,12)
        arrow(d,(352,320),(399,320),GOLD,4,12)
        text(d,352,381,"Hidden",26,GOLD)
    text(d,352,501,["One open shutter","Light reaches the camera","A break in the trail"][beat],28,WHITE)


def _occultation(d,beat,t):
    f=[t*.33,.33+t*.33,.66+.34*t][beat]
    y=138+386*f
    x=305
    dash(d,(x,134),(x,530),SLATE)
    _star(d,x,y,9)
    _moon(d,352,333,132,.16)
    if beat==1:
        text(d,135,332,"Hidden",25,GOLD)
        dash(d,(193,333),(273,333),GOLD)
    if beat==2 and t>.60:
        text(d,395,512,"Visible again",26,GOLD,"lm")


def _observers(d,beat,t):
    for y in (191,227,263):
        arrow(d,(638,y),(lerp(620,450,t) if not beat else 450,y),GOLD,4,16)
    text(d,548,308,"Light",24,GOLD)
    _moon(d,330,227,59,.5)
    for i,s in enumerate((-1,1)):
        x,y=330+s*129,227-s*96
        dash(d,(330+50*s,227-37*s),(x,y),BLUE)
        dot(d,x,y,10,MINT)
        text(d,x+29*s,y,"AB"[i],24,WHITE)
        if beat:
            x2=(193,502)[i]
            if beat==1:
                dash(d,(x,y+14),(x2,348),MINT if t>i*.48 else SLATE,2)
            _moon(d,x2,421,68,(.1,.9)[i],i==0)
            text(d,x2,534,("View A","View B")[i],25,MINT)
    if beat==0:
        text(d,352,440,"One ball, two observers",30,MINT)
    elif beat==2:
        line(d,[(352,373),(352,455)],SLATE,3)


def _album(d,beat,t):
    reverse=beat==1
    progress=1-t if reverse else t
    for i,f in enumerate((.80,.71,.61,.50)):
        x=118+i*156
        _moon(d,x,316,60,f,False)
        active=round(progress*3)==i
        if active:dot(d,x,316,68,None,MINT,4)
        text(d,x,423,"Night "+str(i+1),23,MINT if active else WHITE)
    title="Read backwards" if reverse else "In date order"
    text(d,352,176,title,27,MUTED)
    if beat==2 and t>.65:text(d,352,510,"Waning",31,MINT,bold=True)
    elif reverse:arrow(d,(564,502),(139,502),MINT)
    else:arrow(d,(139,502),(564,502),MINT)


def _shadow(d,beat,t):
    shift=0 if beat==0 else t if beat==1 else 1-.5*t
    x=40+102*shift
    box(d,x,415,x+508,524,"#eee8d5",10)
    dot(d,x+53,482,12,"#4A6DAC")
    dot(d,x+68,472,5,"#4A6DAC")
    # Edge rays from a point source, with the ball between it and the paper.
    d.polygon([(352,168),(235,458),(469,458)],fill=(255,211,105,43))
    for s in (-1,1):
        line(d,[(352,168),(352+s*117,458)],GOLD,3)
    dot(d,352,168,24,GOLD)
    dot(d,352,293,46,BLUE)
    d.ellipse((239,438,465,491),fill="#283955")
    text(d,352,464,"Shadow",23,WHITE)
    text(d,423,168,"Lamp",24,GOLD,"lm")
    if beat==1:arrow(d,(x+60,388),(x+138,388),MINT)
    if beat==2:
        arrow(d,(x+138,388),(x+60,388),MINT)
        text(d,x+85,478,"Ink",22,INK,"lm")


def _partial(d,beat,t):
    # Darken only the part of the lunar disc covered by the shadow.
    y,r=325,91
    centre=lerp(166,217,t) if beat==0 else lerp(217,296,t) if beat==1 else lerp(296,351,t)
    dot(d,492,y,180,"#10192B",SLATE,2)
    dot(d,centre,y,r,LIT)
    for dy in range(-r,r+1):
        a=sqrt(r*r-dy*dy)
        edge=492-sqrt(180**2-dy*dy)
        if centre+a>edge:
            line(d,[(max(centre-a,edge),y+dy),(centre+a,y+dy)],"#965950",1)
    dot(d,centre,y,r,None,WHITE,2)
    text(d,551,328,"Earth’s shadow",23,MUTED)
    text(d,centre,484,"Full Moon",25,WHITE)
    arrow(d,(centre-48,185),(centre+48,185),GOLD)


def _path(d,beat,t):
    # A ruler in the drawing uses 37 px per millimetre.
    x=lerp(105,287,t) if beat==0 else 287
    y=295
    edge=y+74
    box(d,52,edge,655,521,"#0A1529",0)
    line(d,[(52,edge),(655,edge)],CORAL,3)
    dash(d,(52,y),(655,y),BLUE)
    if beat:
        _moon(d,x,y,111,1)
        # The edge cuts the disc 2 mm below its centre.
        d.polygon([(x+i,y+sqrt(111**2-i*i)) for i in range(-82,83)],fill="#BD7964")
        line(d,[(x-82,edge),(x+82,edge)],CORAL,3)
        line(d,[(x,y),(x,y+111)],INK,4)
        text(d,x-16,y+40,"3 mm",23,INK,"rm")
    dot(d,x,y,7,INK if beat else MINT)
    for j in range(4):
        line(d,[(463,y+j*37),(482,y+j*37)],MUTED,3)
    line(d,[(472,y),(472,y+111)],MUTED,3)
    text(d,510,y+35,"2 mm",25,BLUE,"lm")
    if beat==2:
        text(d,510,edge+21,"1 mm",25,GOLD,"lm")
        dash(d,(x,y+111),(469,y+111),GOLD)
    text(d,352,465,"Earth’s shadow",26,CORAL)


def draw_scene(d,lid,topic,beat,t):
    scenes={"rotation":(_turn,_pattern,_trail),"phases":(_occultation,_observers,_album),
            "eclipse":(_shadow,_partial,_path)}
    scenes[lid][topic](d,beat,t)
