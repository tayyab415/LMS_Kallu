"""Render the external slide from the verified counts. Run from the repo root."""
from pathlib import Path
import json
from tempfile import TemporaryDirectory
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
import fitz
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as Face
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

out = Path('pitch/orbit-next-lesson.pdf')
report = json.loads(Path(__file__).with_name('recount.json').read_text())
results = report['scores']
a, b = results['sequence'], results['transition']
first = report['groups']['first']['sequence']
pct = lambda row: row['hit3'] * 100 / row['n']
ink, slate, violet, soft, green = '#151c36', '#48556f', '#493dcf', '#eeedff', '#006a51'
c = Canvas(str(out), pagesize=(1280,720), invariant=1)
c.setTitle('Orbit | What will a learner open next?')
c.setAuthor('Orbit')
with TemporaryDirectory() as d:
    for name, weight in [('body',400), ('mid',550), ('bold',700)]:
        font = instantiateVariableFont(TTFont('web/fonts/GoogleSans.woff2'), {'wght':weight})
        path = Path(d)/(name+'.ttf')
        for record in font['name'].names:
            if record.nameID in (4, 6):
                record.string = ('OrbitSlide-' + name).encode(record.getEncoding())
        font.flavor = None
        font.save(path)
        pdfmetrics.registerFont(Face(name, str(path)))


def label(x, y, text, size, color=ink, font='body', right=False):
    assert 0 < x < 1280 and 0 < y < 720
    w = pdfmetrics.stringWidth(text, font, size)
    assert (x-w if right else x)>0 and (x if right else x+w)<1280, text
    c.setFont(font, size)
    c.setFillColor(HexColor(color))
    (c.drawRightString if right else c.drawString)(x,720-y,text)


def box(x, y, width, height, radius, fill):
    c.setFillColor(HexColor(fill))
    c.roundRect(x,720-y-height,width,height,radius,stroke=0,fill=1)


c.saveState()
c.translate(82,657)
c.rotate(36)
c.setStrokeColor(HexColor(violet))
c.setLineWidth(4.2)
c.circle(0,0,14)
c.setLineWidth(2.7)
c.ellipse(-23,-6,23,6)
c.restoreState()
label(112,73,'Orbit',30,ink,'bold')
label(1218,70,'PERSONALISED LEARNING     /     NEXT LESSON',16,slate,'mid',True)
box(62,100,1156,1,0,'#dce1ed')
label(62,173,'What will a learner open next?',56,ink,'bold')
label(64,218,'Orbit suggests where to pick up across your courses. You can see why and turn personalisation off.',19,slate)
box(62,259,496,293,26,soft)
label(92,308,'NEXT ACTIVITY IN THE TOP THREE',17,violet,'bold')
label(87,418,f'{pct(a):.1f}%',118,violet,'bold')
label(92,474,f"Orbit matched {a['hit3']:,} of {a['n']:,} actions",23,ink,'mid')
label(92,509,'across 97 possible course activities.',23,slate)
label(615,296,'Three suggestions per prediction',26,ink,'bold')
for i, (title, data, color) in enumerate([('Orbit',a,violet),('Based on the last activity alone',b,'#687990')]):
    y=348+80*i
    label(616,y,title,21,ink,'mid')
    label(1216,y,f'{pct(data):.1f}%',23,ink,'bold',True)
    box(616,y+14,600,18,9,'#eef1f6')
    box(616,y+14,6*pct(data),18,9,color)
label(616,510,f'{pct(a)-pct(b):.1f} percentage points higher',26,green,'bold')
label(616,544,f'For first visits to an activity, Orbit matched {pct(first):.1f}%.',20,slate)
box(62,588,1156,1,0,'#dce1ed')
label(63,624,f"Offline test on the last {a['n']:,} actions from {report['learners']:,} learners, including repeat visits. The test measured activity choices.",17,slate)
label(63,657,'Source',16,slate,'mid')
label(131,657,'Stanford SNAP   /   MOOC User Action Dataset',16,violet,'mid')
c.linkURL('https://snap.stanford.edu/data/act-mooc.html',(130,55,485,81),relative=0)
label(1216,657,'Orbit offline evaluation   ·   21 Dec 2026',16,slate,'mid',True)
c.showPage()
c.save()
with fitz.open(out) as doc:
    doc[0].get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(str(out.with_suffix('.png')))
    doc[0].get_pixmap(matrix=fitz.Matrix(.72,.72)).save('.local/nextstep/slide.png')
