"""Original course covers and the star field behind the lunar photograph."""
from math import sin, cos, pi
from pathlib import Path
import random
import subprocess

ART = Path(__file__).resolve().parents[1] / "web/art"
ART.mkdir(parents=True, exist_ok=True)


def gradient(name, *stops, angle=0):
    stops = "".join(f'<stop offset="{i/(len(stops)-1):.2f}" stop-color="{v}"/>' for i,v in enumerate(stops))
    return f'<linearGradient id="{name}" gradientTransform="rotate({angle} .5 .5)">{stops}</linearGradient>'


def path(d, fill="none", stroke="none", width=1, extra=""):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}" {extra}/>'


def circle(x,y,r,c,extra=""):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}" fill="{c}" {extra}/>'


def save(name, defs, shapes, w=800, h=320):
    content = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
               f'width="{w}" height="{h}"><defs>{defs}</defs>\n'
               f'<rect width="{w}" height="{h}" fill="url(#bg)"/>\n'
               + "\n".join(shapes) + "</svg>\n")
    (ART/f"{name}.svg").write_text(content)


def stars(w, h, n, seed=17):
    rand = random.Random(seed)
    out = []
    for _ in range(n):
        x, y = rand.random()*w, rand.random()*h
        r = rand.uniform(.45,2.2)
        out.append(circle(x,y,r,rand.choice(["#a6d5ff","#fef9ed","#dfc6fc"]),
                          f'opacity="{rand.uniform(.2,.9):.2f}"'))
    for _ in range(n//28):
        x,y=rand.randrange(w),rand.randrange(h)
        out.append(path(f'M{x} {y-10}q0 10 10 10q-10 0 -10 10q0-10 -10-10q10 0 10-10','#ffefcf'))
    return out


def night():
    defs = gradient("bg","#0c1434","#283675","#8a8ddd",angle=77)+gradient("planet","#ffe0b4","#ed99a1","#704891",angle=67)
    defs += '<clipPath id="disc"><circle r="99"/></clipPath>'
    sky = stars(800,310,178)+['<g transform="translate(435 148) rotate(-19)">']
    for r in (171,176,210,221):
        sky.append(f'<ellipse rx="{r}" ry="{r*.224:.1f}" fill="none" stroke="#fbe2cc" stroke-width="{13 if r==176 else 2}" opacity=".83"/>')
    sky += [circle(0,0,99,"url(#planet)"),'<g clip-path="url(#disc)">']
    for y,width,col in ((-64,3,"#ffdea5"),(-53,12,"#fff7c3"),(-32,7,"#ffdca9"),(8,2,"#ffe59f"),(19,14,"#f6b1a4"),(48,7,"#e57d99"),(69,14,"#7b497e")):
        sky.append(path(f"M-126 {y-15}Q0 {y+20} 126 {y-15}",stroke=col,width=width,extra='opacity=".46"'))
    sky += ['</g>']
    for r in (157,167,175,188,195,204,210,221):
        sky.append(path(f'M-{r} 0a{r} {r*.224:.1f} 0 0 0 {2*r} 0',stroke="#fee2bd" if r!=175 else "#fff2d5",width=10 if r in (175,188) else 2))
    sky += ['</g>',circle(130,178,27,'url(#planet)'),circle(679,58,12,"#ece0ff"),
            path("M0 299L122 246L186 279L227 260L335 302L455 292L590 273L637 295L777 221L805 222V325H0Z","#464b94"),
            path("M0 285L79 254L134 279L248 305L313 295L416 317L572 302L620 309L800 266V322H0Z","#182657")]
    save("sky",defs,sky)

    defs = gradient("bg","#121934","#202e64","#3e5e9c",angle=25)
    sky = stars(1600,650,425,74)
    save("stars",defs,sky,1600,650)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-ss","21","-i",
                    str(ART.parents[1]/".local/moon.mp4"),"-frames:v","1","-vf","crop=720:720",
                    "-q:v","1",str(ART/"moon.jpg")],check=True)


def maps():
    defs = gradient("bg","#b1ebd4","#7ac8b7","#56b19c",angle=58)
    art = []
    for i in range(0,800,48):
        art.append(path(f"M{i} 0v320",stroke="#ddfff1",extra='opacity=".4"'))
    for j in range(0,320,48):
        art.append(path(f"M0 {j}h800",stroke="#ddfff1",extra='opacity=".4"'))
    for cx, cy, base, n in ((62,322,26,12),(353,71,24,15),(757,260,20,13)):
        for j in reversed(range(n)):
            pts=[]
            for i in range(97):
                a=i*pi/48
                r=(base+15*j)*(1+.12*sin(3*a+.3*j)+.08*sin(5*a+cx)+.04*sin(8*a+.2*j))
                x=cx+r*1.1*cos(a)+.45*r*sin(a)
                y=cy+r*.72*sin(a)
                pts.append(f'{x:.1f},{y:.1f}')
            art.append(path("M"+" ".join(pts)+"Z",["#afe4b6","#91d6ad","#70bf9a","#4da987","#298778","#136861"][(n-1-j)*6//n] if (n-j)%2 else "none","#196b64",1.3,'opacity=".85"'))
    route = "M-10 196Q66 210 130 128C170 70 211 108 232 153S269 244 326 248S393 170 439 172S496 246 547 179S609 89 682 91S739 72 818 36"
    art += [path(route,stroke="#fff5cf",width=13),path(route,stroke="#ef5335",width=6,extra='stroke-dasharray="13 7"')]
    for x,y in ((130,128),(326,248),(439,172),(682,91)):
        art.append(circle(x,y,12,"#fcfcde",'stroke="#f2452a" stroke-width="6"'))
    art += ['<g transform="translate(536 92)">',path("M0 98C-5 84-49 38-49 0a49 49 0 0 1 98 0C49 38 5 84 0 98Z","#fa5a35","#fff0d7",5),
            circle(0,0,17,"#fff1d8"),"</g>"]
    save("maps",defs,art)


def prism():
    defs = gradient("bg","#13122f","#36255e","#132246",angle=40)
    defs += gradient("glass","#eee9ff","#b9defe","#a33ec5","#c8adff",angle=68)
    defs += gradient("shine","#f8e7ff","#5189ff","#f4bbfb",angle=24)
    art=stars(800,320,54,62)
    art += [path("M-5 259L368 154 368 160 -5 274Z","#fffdf4"),
            path("M217 267L368 39L518 269L412 297Z","url(#glass)","#ffe9ff",3,'fill-opacity=".37"'),
            path("M368 39L412 297L518 269Z","url(#shine)",extra='opacity=".4"'),
            path("M217 267L412 297L518 269Z","#baa9ff",extra='opacity=".65"'),
            path("M217 267L368 39L518 269Z","none","#f6f1ff",3),
            path("M368 39L412 297M217 267L518 269","none","#fff2ff",2),
            path("M280 176L435 141L454 171L279 185Z","#faf1ff",extra='opacity=".8"')]
    for i,color in enumerate(["#ff5e74","#ff9d52","#ffd76a","#94ffbe","#2eddec","#7490ff","#ca89ff"]):
        x1,y1,x2,y2=434+i*3,140+i*4.5,437+i*3,144.9+i*4.5
        art.append(path(f"M{x1:.1f} {y1:.1f}L803 {-57+52*i}V{-4+52*i}L{x2:.1f} {y2:.1f}Z",color))
    art.append(circle(280,181,9,"#fff9e2"))
    save("optics",defs,art)


def camera():
    defs = gradient("bg","#ffe9b4","#ffa664","#f47749",angle=24)+gradient("glass","#131942","#8855c8","#ff6673",angle=40)
    art = [path("M0 270L800 87V321H0Z","#df6541"),'<g transform="translate(400 166) rotate(-8)">',
           path("M-190 -98H-84L-59 -131H59L84 -98H190Q211 -98 211 -77V101Q211 122 189 122H-190Q-211 122-211 101V-77Q-211-98-190-98Z","#ffde91"),
           path("M-211 -39H211V96Q211 122 189 122H-190Q-211 122-211 101Z","#322337"),
           circle(0,1,121,"#2b2037",'stroke="#ffd991" stroke-width="10"'),
           circle(0,1,99,"#271e38",'stroke="#785078" stroke-width="3"'),
           circle(0,1,77,"url(#glass)")]
    for i in range(7):
        art.append(path("M0-76Q46-75 65-33L22 33L32-20Z","#26233f","#8b6fac",1.8,f'transform="rotate({i*360/7})"'))
    art.extend([circle(-13,-29,15,"#fff3b8",'opacity=".7"'),circle(154,-66,13,"#ff5e35"),'</g>'])
    save("camera",defs,art)


def weather():
    defs=gradient("bg","#285eae","#68b8ea","#ffd59c",angle=80)
    art = [circle(520,124,91,"#ffdf73")]
    for x,y,scale,c in ((160,194,1.1,"#c3e6ff"),(669,140,.98,"#d4e8ff"),(340,156,1.08,"#fffbec")):
        art += [f'<g transform="translate({x} {y}) scale({scale})">',
                path("M-114 18a40 40 0 0 1 33-53a74 74 0 0 1 139-21a52 52 0 0 1 75 33a39 39 0 0 1-2 76h-218a34 34 0 0 1-27-35Z",c),'</g>']
    art.extend([path("M0 296L126 212L207 265L400 185L549 235L660 194L800 288V320H0Z","#4885ac"),
                path("M0 257L104 240L320 299L517 250L595 268L800 207V320H0Z","#235985"),
                path("M0 291Q88 258 199 299T477 302T800 226V320H0Z","#213b66")])
    save("weather",defs,art)


def data():
    defs=gradient("bg","#eee6fe","#c4aaff",angle=40)
    art=[]
    for j in range(0,320,40):
        art.append(path(f"M0 {j}H800",stroke="#b09bd7"))
    for i,(h,c) in enumerate(zip([62,109,87,165,137,190],["#7756ce","#5140b3","#a36bde","#573cb2","#7250dc","#4035a3"])):
        x=130+i*93
        y=279-h
        art.extend([path(f"M{x} {y}v{h}h65v-{h}Z",c),
                    path(f"M{x} {y}l24-15h65l-24 15Z","#9879f0"),
                    path(f"M{x+65} {y}l24-15v{h}l-24 15Z","#312784")])
    art.append(path("M90 179L261 92L351 114L467 43L558 64L723 19",stroke="#ff6649",width=8))
    for x,y in ((90,179),(261,92),(351,114),(467,43),(558,64),(723,19)):
        art.append(circle(x,y,9,"#fffbf5",'stroke="#ff6649" stroke-width="6"'))
    save("data",defs,art)


if __name__=="__main__":
    night()
    maps()
    prism()
    camera()
    weather()
    data()
