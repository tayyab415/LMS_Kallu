"""Light paths in original worked examples. Angles are in screen coordinates."""
from math import asin, cos, pi, radians, sin, sqrt, tan

from .pen import WHITE, MINT, BLUE, GOLD, CORAL, MUTED, INK, SLATE, dot, box, line, text, dash, arrow, lerp, ease

VIOLET="#C297FF"
RED="#FF5D54"
GREEN="#4BDC8E"
CYAN="#5CEBFC"


def _point(p,r,a):
    return p[0]+r*cos(radians(a)),p[1]+r*sin(radians(a))


def _arc(d,p,r,a,b,colour,width=4):
    pts=[_point(p,r,lerp(a,b,i/48)) for i in range(49)]
    line(d,pts,colour,width)


def _glass(d):
    line(d,[(78,425),(626,425)],BLUE,7)
    for i in range(104,625,28):
        line(d,[(i,431),(i-16,451)],SLATE,3)
    return (352,425)


def _normal(d,b,t):
    c=_glass(d)
    a=-96+(6*t if b==2 else 0)
    dash(d,c,_point(c,265,-90),SLATE)
    if b==2:dash(d,c,_point(c,265,-96),SLATE)
    line(d,[c,_point(c,265,a)],MINT,6)
    _arc(d,c,119,-180,a,GOLD)
    text(d,178,341,f"{round(180+a)}°",33,GOLD,bold=True)
    if b:
        _arc(d,c,119,a,0,CORAL)
        text(d,522,341,f"{round(-a)}°",33,CORAL,bold=True)
    dot(d,*c,8,WHITE)
    if b==1:text(d,352,516,"180° − 84° = 96°",31,WHITE)
    if b==2:text(d,352,516,"Turn 6° clockwise",29,WHITE)


def _fold(d,b,t):
    c=_glass(d)
    a=32
    left,right=(_point(c,286,-90+s*a) for s in (-1,1))
    fold=0 if b==0 else t if b==1 else 1
    dash(d,c,(352,140),WHITE)
    if b==0:
        _arc(d,c,123,-122,-90,MINT)
        _arc(d,c,123,-90,-58,GOLD)
        text(d,299,245,"32°",24,MINT)
        text(d,405,245,"32°",24,GOLD)
    # Projection of a paper flap at angle pi*fold to the table.
    x=352-261*cos(pi*fold)
    if b:
        d.polygon([(352,151),(x,151),(x,422),(352,422)],fill=(149,228,213,32),outline=SLATE,width=2)
        dash(d,c,left,SLATE)
    arrow(d,c,right,GOLD,7)
    moving=(352+(left[0]-352)*cos(pi*fold),left[1])
    dash(d,moving,c,MINT,5,21)
    dot(d,*c,7,WHITE)
    text(d,352,515,("Measure from the normal","Fold along the crease","Check for overlap")[b],28,WHITE)


def _closing(d,b,t):
    c=_glass(d)
    angle=25 if not b else 25-4*t if b==1 else 21
    dash(d,c,_point(c,271,-90),WHITE,3)
    for s in (-1,1):
        a=-90+s*angle
        if b:dash(d,c,_point(c,288,-90+s*25),SLATE)
        pt=_point(c,288,a)
        colour=GOLD if s==1 else MINT
        start,end=(c,pt) if s==1 else (pt,c)
        arrow(d,start,end,colour)
        _arc(d,c,151,-90,a,colour)
        text(d,352+s*193,239,f"{round(angle)}°",30,colour,bold=True)
    dot(d,*c,7,WHITE)
    text(d,352,517,"50° − 8° = 42°" if b==2 else f"{round(angle)}° + {round(angle)}°",30)


def _extend(pt,x,a):
    return x,pt[1]+(x-pt[0])*tan(a)


def _slab(d,b,t):
    box(d,256,136,448,476,"#243D64",6,BLUE,3)
    a=(61,453)
    p=_extend(a,256,radians(-28))
    q=_extend(p,448,radians(-18))
    r=_extend(q,640,radians(-28))
    for x,y in (p,q):
        dash(d,(x-85,y),(x+85,y),SLATE,2)
    dash(d,p,_extend(p,442,radians(-28)),MUTED,2)
    line(d,[a,p],GOLD,6)
    if not b:
        line(d,[p,(lerp(p[0],q[0],t),lerp(p[1],q[1],t))],GOLD,6)
    else:
        line(d,[p,q],GOLD,6)
        fraction=t if b==1 else 1
        arrow(d,q,(lerp(q[0],r[0],fraction),lerp(q[1],r[1],fraction)),GOLD,6)
    if b==2:dash(d,q,_extend(q,636,radians(-18)),MUTED,2)
    dot(d,*p,7,WHITE)
    if b:dot(d,*q,7,WHITE)
    text(d,176,300,"10°",30,GOLD,bold=True)
    if b==2:text(d,541,305,"10°",30,GOLD,bold=True)
    text(d,352,525,("Clockwise","Straight through glass","Equal opposite turns")[b],28)


def _prism(d,cx,top,h,alpha):
    span=h*tan(alpha)
    points=[(cx-span,top+h),(cx,top),(cx+span,top+h)]
    d.polygon(points,fill=(140,185,255,45),outline=BLUE,width=3)


def _trace(start,angle,cx,top,alpha,n):
    # Intersect the ray with each sloped face. Snell's law fixes both bends.
    def intersect(pt,a,side):
        m=tan(a)
        k=side*tan(alpha)
        x=(cx+k*(pt[1]-top-m*pt[0]))/(1-k*m)
        return _extend(pt,x,a)
    enter=intersect(start,angle,-1)
    internal=alpha+asin(sin(angle-alpha)/n)
    leave=intersect(enter,internal,1)
    outgoing=-alpha+asin(n*sin(internal+alpha))
    return enter,leave,outgoing


def _spread(d,b,t):
    cx,y,h,half=260,145,280,radians(22.5)
    start=(48,261)
    _prism(d,cx,y,h,half)
    a,p,ang=_trace(start,0,cx,y,half,1.48)
    screen=457 if b<2 else lerp(457,587,t)
    line(d,[(screen,201),(screen,485)],MUTED,5)
    end=_extend(p,screen,ang)
    line(d,[start,a,p,end],RED,8)
    if b<2:
        dash(d,a,p,VIOLET,7,18)
        dash(d,p,end,VIOLET,7,18)
        dot(d,*end,10,VIOLET,RED,3)
        text(d,539,271,"Sketch",23,MUTED)
        text(d,352,524,["Same bend?","One mark"][b],28)
    else:
        a,q,alpha=_trace(start,0,cx,y,half,1.62)
        second=_extend(q,screen,alpha)
        line(d,[a,q,second],VIOLET,5)
        for pt,c in [(end,RED),(second,VIOLET)]:
            dot(d,*pt,8,c)
        text(d,352,524,"Move the screen farther away",27)


def _single(d,b,t):
    origin=(45,235)
    half=radians(13)
    path=[origin]
    angle=0
    for x,y,h in [(202,126,266),(407,147,266)]:
        _prism(d,x,y,h,half)
        a,q,angle=_trace(path[-1],angle,x,y,half,1.5)
        path.extend([a,q])
    path.append(_extend(path[-1],635,angle))
    line(d,[(635,219),(635,509)],MUTED,5)
    # Start, cross the gap between prisms, then emerge.
    xi=[path[0][0],path[2][0],path[4][0],635]
    end=lerp(xi[b],xi[b+1],t)
    for a,q in zip(path,path[1:]):
        if end<a[0]:break
        z=min(1,(end-a[0])/(q[0]-a[0]))
        line(d,[a,(lerp(a[0],q[0],z),lerp(a[1],q[1],z))],RED,6)
    if b==2 and t>.98:
        dot(d,*path[-1],12,RED,WHITE,2)
    text(d,352,539,("One wavelength","One colour between prisms","One spot")[b],27)


def _yellow(d,b,t):
    # Exact intersection of equal circular beams.
    radius,half,y=120,72,329
    gap=sqrt(radius**2-half**2)
    def lens(x):
        points=[]
        for i in range(101):
            dy=gap*(2*i/100-1)
            points.append((sqrt(radius**2-dy*dy)-half,y+dy))
        return [(x+a,b) for a,b in points]+[(x-a,b) for a,b in reversed(points)]
    box(d,37,153,667,490,"#D8E4EE",18)
    x=240+218*(0 if b==0 else ease((t-.18)/.82) if b==1 else 1)
    dot(d,x-half,y,radius,"#FF6662")
    dot(d,x+half,y,radius,"#3CD68D")
    d.polygon(lens(x),fill="#FFEB55")
    if b:
        pts=lens(240)
        line(d,pts+[pts[0]],INK,4)
    text(d,352,542,("Red and green","Trace the overlap","The yellow moved")[b],26)


def _balance(d,b,t):
    # Each circle at left stands for a source reaching the same point on the wall.
    green=0 if not b else t if b==1 else 1
    lights=[(178,RED),(470,BLUE)]
    lights+=([(324,GREEN)] if not green else [(324-48*green,GREEN),(324+48*green,GREEN)])
    for y,c in lights:
        r=24 if c!=GREEN or not green else 17
        line(d,[(144,y),(488,324)],c,5 if r==24 else 3)
        dot(d,124,y,r,c,WHITE,2)
        if c==GREEN and green>.7:text(d,70,y,"½",27,MINT)
    dot(d,499,324,106,(245,251,255,32))
    dot(d,499,324,90,WHITE)
    text(d,499,324,"White",30,INK,bold=True)
    text(d,352,540,("Three lamps","Split the green light","½ + ½ = 1")[b],28,MINT)


def _wall(d,b,t):
    # A third lamp is still on, aimed away from the wall.
    box(d,55,148,646,474,"#243950",12,SLATE)
    line(d,[(56,221),(646,221)],SLATE,3)
    text(d,592,188,"Ceiling",24,MUTED)
    text(d,592,423,"Wall",24,MUTED)
    for y,c in ((268,RED),(353,GREEN),(433,BLUE)):
        start=(151,y)
        aim=(409,lerp(362,185,t) if not b else 185) if c==RED else (409,362)
        line(d,[start,aim],c,6)
        dot(d,*start,18,c,WHITE,2)
    if not b and t<1:
        # Both rays stay on the wall as the red lamp is redirected.
        dot(d,409,362,77,CYAN)
        y=lerp(362,185,t)
        ry=lerp(77,22,t)
        d.ellipse((332,y-ry,486,y+ry),fill=RED)
        for dx in range(-76,77):
            h=sqrt(1-(dx/77)**2)
            lower,upper=362-77*h,y+ry*h
            if lower<=upper:line(d,[(409+dx,lower),(409+dx,upper)],WHITE,1)
    else:
        d.ellipse((332,163,486,207),fill=RED)
        dot(d,409,362,77,CYAN)
    if b:text(d,409,362,"Cyan",28,INK,bold=True)
    if b==2:text(d,352,527,"Three lamps still on",28,MINT)


def draw_scene(d,lid,topic,beat,t):
    scenes={"mirror":(_normal,_fold,_closing),"prism":(_slab,_spread,_single),
            "mixing":(_yellow,_balance,_wall)}
    scenes[lid][topic](d,beat,t)
