"""Render the external slide from the recounted test scores. Run from the repo root.

Replaces the 21 Dec slide of the same name, which showed the first ranker alone.
"""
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

out = Path('pitch/orbit-activity-results.pdf')
report = json.loads(Path(__file__).with_name('test.json').read_text())
a, before = report['methods']['session'], report['methods']['first']
published = report['published']
# The slide says the whole range across learners sits above the published figures.
assert report['whole_interval_above_published'] and a['interval']['mrr']['lo'] > published['mrr']
assert a['interval']['recall10']['lo'] > published['recall10']
def pct(row):
    return row['hit3'] * 100 / row['n']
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
label(64,218,'Orbit notes how long a learner has been away, then suggests where to pick up. You can see why and turn it off.',19,slate)
box(62,259,496,293,26,soft)
label(92,308,'NEXT ACTIVITY IN THE TOP THREE',17,violet,'bold')
label(87,418,f'{pct(a):.1f}%',118,violet,'bold')
label(92,474,f"Orbit matched {a['hit3']:,} of {a['n']:,} actions",23,ink,'mid')
label(92,509,'across 97 possible course activities.',23,slate)
label(610,296,'How Orbit compares',26,ink,'bold')
label(610,334,f"Higher is better. Orbit’s rank score was {before['mrr']:.4f} before this change.",18,slate)
label(1022,388,'Orbit',19,violet,'bold',True)
label(1212,388,'Published result',19,slate,'mid',True)
for i,(metric,value,ref) in enumerate([
    ('Mean reciprocal rank',f"{a['mrr']:.4f}",f"{published['mrr']:.3f}"),
    ('Top-ten matches',f"{100*a['hit10']/a['n']:.2f}%",f"{100*published['recall10']:.1f}%")
]):
    y=437+65*i
    box(610,y-32,605,1,0,'#dce1ed')
    label(610,y,metric,20,ink,'mid')
    label(1022,y,value,23,violet,'bold',True)
    label(1212,y,ref,22,slate,'mid',True)
label(610,547,'Rank score gives 1 point for first place, 1/2 for second, 1/3 for third.',17,slate)
box(62,588,1156,1,0,'#dce1ed')
label(63,622,f"Offline replay of {report['learners']:,} learners’ activity, including repeats. This is Orbit’s third measurement on the same test period.",17,slate)
label(63,649,'The study and Orbit used the same public data and split proportions. Prediction timing may differ. Learning gains were not tested.',17,slate)
label(63,687,'Stanford MOOC data',16,violet,'mid')
c.linkURL('https://snap.stanford.edu/data/act-mooc.html',(62,25,221,54),relative=0)
label(249,687,'Published comparison   /   Sun et al., Table 4',16,violet,'mid')
c.linkURL('https://arxiv.org/pdf/2401.01243#page=19',(245,25,590,54),relative=0)
label(1216,687,'Orbit offline evaluation   ·   28 Dec 2026',16,slate,'mid',True)
c.showPage()
c.save()
with fitz.open(out) as doc:
    doc[0].get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(str(out.with_suffix('.png')))
