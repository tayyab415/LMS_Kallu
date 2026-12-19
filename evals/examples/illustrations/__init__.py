"""Original illustrated examples. The narration and drawn quantities are paired by topic."""
from functools import lru_cache
from importlib import import_module
from PIL import Image, ImageDraw

from .pen import INK, WHITE, MUTED, MINT, text

W,H=704,648
COLOURS={"sky":"#20395C","maps":"#154442","camera":"#4C3440","optics":"#332C58",
         "data":"#383461","weather":"#254766"}


@lru_cache(maxsize=6)
def backdrop(course):
    # Scale a tiny colour field once. The same background sits under every frame.
    im=Image.new("RGB",(2,2),INK)
    im.putpixel((1,0),tuple(bytes.fromhex(COLOURS[course][1:])))
    return im.resize((W,H),Image.Resampling.BILINEAR)


def panel(course,lid,topic,title,beat,t):
    """Each beat lasts six seconds. t is already eased and includes start/end rests."""
    im=backdrop(course).copy()
    d=ImageDraw.Draw(im,"RGBA")
    text(d,36,64,title,31,WHITE,"lm",bold=True)
    text(d,668,64,f"{beat+1} / 3",24,MUTED,"rm")
    d.line((36,103,668,103),fill=(255,255,255,34),width=2)
    import_module("."+course,__name__).draw_scene(d,lid,topic,beat,t)
    return im
