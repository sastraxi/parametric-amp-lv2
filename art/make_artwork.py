"""Pedal artwork: the original face plate, on a black chassis that extends below it, in a new hue.

Usage: python3 art/make_artwork.py <Comfortaa-Light.ttf>   (mod-ui ships it in html/fonts/comforta)
Needs Pillow and numpy.
"""
import pathlib
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = pathlib.Path(__file__).resolve().parent
src, dst, font = str(HERE / "original"), str(HERE.parent / "resources/modgui"), sys.argv[1]
HUE = 30 / 360          # amber; the original accents are blue, about 217 degrees
KNOB_S, KNOB_V = .39, .95  # small-knob highlight: as muted as before, brighter

def rehue(im, sat=lambda s: s, val=lambda s, v: v):
    """Every pixel takes HUE, so greys turn faintly warm and the accents turn amber."""
    a = np.asarray(im.convert("RGBA")).astype(float) / 255; rgb = a[..., :3]
    v = rgb.max(-1); s = np.where(v > 0, (v - rgb.min(-1)) / np.maximum(v, 1e-6), 0)
    v, s = np.clip(val(s, v), 0, 1), np.clip(sat(s), 0, 1)
    h = HUE * 6; x = h if h < 1 else 2 - h
    out = np.stack([v, v * (1 - s * (1 - x)), v * (1 - s), a[..., 3]], -1)
    return Image.fromarray((out * 255).round().astype("uint8"), "RGBA")

def feather(size, box, r):
    m = Image.new("L", size, 0); ImageDraw.Draw(m).rectangle(box, fill=255); return m.filter(ImageFilter.GaussianBlur(r))

B = Image.open(src + "/background.png").convert("RGBA"); W, H0 = B.size; H = 792
# Title: cover the old lettering with face texture, engrave the new one.
face = B.copy()
t = B.crop((170, 175, 960, 235)).resize((830, 84)); face.paste(t, (146, 64), feather((830, 84), (10, 8, 820, 76), 3))
f = ImageFont.truetype(font, 46); txt = " ".join("PARAMETRIC AMP").replace("   ", "     ")
d = ImageDraw.Draw(face); x = (W - d.textlength(txt, font=f)) / 2
d.text((x, 78), txt, font=f, fill=(5, 5, 6)); d.text((x + 1, 80), txt, font=f, fill=(205, 207, 212))
# The plate ends in a straight edge below the model row: square off the art's rounded corners.
CUT = 520
strip = B.crop((0, 442, W, 458)); flip = strip.transpose(Image.FLIP_TOP_BOTTOM)
for i, y in enumerate(range(458, CUT, 16)):
    for x0, x1 in ((0, 38), (1085, W)): face.paste((strip if i % 2 else flip).crop((x0, 0, x1, 16)), (x0, y))
fa = np.asarray(face.getchannel("A")).copy(); fa[CUT:] = 0
face.putalpha(Image.fromarray(fa))
# Chassis: the black of the notches, with their grain.
notch = B.crop((325, 8, 795, 34)); tile = Image.new("RGBA", (W, H))
for j, y in enumerate(range(0, H, 26)):
    for i, x in enumerate(range(0, W, 470)):
        n = notch.transpose(Image.FLIP_LEFT_RIGHT) if i % 2 else notch
        tile.paste(n.transpose(Image.FLIP_TOP_BOTTOM) if j % 2 else n, (x, y))
S = 4; m = Image.new("L", (W * S, H * S), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, W * S - 1, H * S - 1), 78 * S, fill=255)
mask = m.resize((W, H), Image.LANCZOS); out = tile; out.putalpha(mask)
rim = Image.new("L", (W * S, H * S), 0); ImageDraw.Draw(rim).rounded_rectangle((3 * S, 3 * S, W * S - 3 * S, H * S - 3 * S), 75 * S, outline=255, width=2 * S)
glow = Image.new("RGBA", (W, H), (120, 122, 128, 255)); glow.putalpha(rim.resize((W, H), Image.LANCZOS).point(lambda v: v * 38 // 100))
glow.paste((0, 0, 0, 0), (0, 0, W, 430)); out = Image.alpha_composite(out, glow)
# The plate throws a short shadow on the chassis; its lower lip catches the light.
sh = Image.new("RGBA", (W, H)); sh.paste((0, 0, 0, 200), (0, 8), face.getchannel("A")); out = Image.alpha_composite(out, sh.filter(ImageFilter.GaussianBlur(6)))
top = Image.new("RGBA", (W, H)); top.paste(face, (0, 0)); out = Image.alpha_composite(out, top)
al = face.getchannel("A"); lip = np.clip(np.asarray(al).astype(int) - np.asarray(al.transform(al.size, Image.AFFINE, (1, 0, 0, 0, 1, 1.5), Image.BILINEAR)).astype(int), 0, 255).astype("uint8")
l = Image.new("L", (W, H), 0); l.paste(Image.fromarray(lip).point(lambda v: v * 34 // 100), (0, 0)); l.paste(0, (0, 0, W, 440))
hi = Image.new("RGBA", (W, H), (150, 152, 158, 255)); hi.putalpha(l); out = Image.alpha_composite(out, hi); 
a = np.minimum(np.asarray(out.getchannel("A")), np.asarray(mask)); out.putalpha(Image.fromarray(a))
rehue(out).save(dst + "/background.png")
# Small well: only the light the big one catches, so it sits on black.
c = np.asarray(B.crop((62, 226, 232, 396)).convert("L").filter(ImageFilter.GaussianBlur(1))).astype(float)
yy, xx = np.mgrid[0:170, 0:170]; r = np.hypot(xx - 85, yy - 85)
al = np.clip((c - 32) * 3.2, 0, 85) * np.clip((80 - r) / 20, 0, 1)
w = np.dstack([np.full((170, 170, 3), 190.), al]).astype("uint8")
rehue(Image.fromarray(w, "RGBA").resize((104, 104), Image.LANCZOS)).save(dst + "/well-small.png")
K = Image.open(src + "/knob.png")
rehue(K).save(dst + "/knob.png")
rehue(K, lambda s: np.where(s > .3, s * KNOB_S / .66, s * .6), lambda s, v: np.where(s > .3, v * KNOB_V / .9, v * .95)).save(dst + "/knob-small.png")
for n in ("bypass_on", "bypass_off"): rehue(Image.open(f"{src}/{n}.png")).save(f"{dst}/{n}.png")

# Full/Lite switch: a black recess lit like the plate's, the bypass switch's cap, the small knobs' highlight.
def size_switch(on, w=60, h=32, q=8):
    def pill(inset, dy=0):
        m = Image.new("L", (w * q, h * q), 0)
        ImageDraw.Draw(m).rounded_rectangle((inset * q, (inset + dy) * q, (w - inset) * q - 1, (h - inset + dy) * q - 1), h * q // 2, fill=255)
        return m.resize((w, h), Image.LANCZOS)
    im = Image.new("RGBA", (w, h))
    def lay(colour, mask):
        layer = Image.new("RGBA", (w, h), colour); layer.putalpha(mask); im.alpha_composite(layer)
    lay((92, 94, 100, 255), pill(1, 1)); lay((0, 0, 0, 255), pill(1))
    if on: lay((137, 170, 224, 255), pill(4))
    d = h - 8; cap = Image.open(src + "/bypass_on.png").convert("RGBA").crop((48, 10, 76, 38)).resize((d, d), Image.LANCZOS)
    cap = cap.convert("RGB").getchannel("R").convert("RGBA")  # red alone drops the coloured rim
    m = Image.new("L", (d * q, d * q), 0); ImageDraw.Draw(m).ellipse((0, 0, d * q - 1, d * q - 1), fill=255); cap.putalpha(m.resize((d, d), Image.LANCZOS))
    if not on: cap = Image.merge("RGBA", (*Image.eval(cap.convert("RGB"), lambda v: min(255, int(v * 1.25))).split(), cap.getchannel("A")))
    im.alpha_composite(cap, (w - d - 4 if on else 4, 4))
    return im
for n, on in (("size-full", True), ("size-lite", False)): rehue(size_switch(on)).save(f"{dst}/{n}.png")

# Laid over the end of the model row to shorten the name window, so the switch gets the icon's margins.
SHORTEN = 34
row = Image.open(dst + "/background.png"); end = row.crop((945, 446, 992, 518)); plain = row.crop((992, 446, 992 + SHORTEN, 518))
row.paste(plain, (992 - SHORTEN, 446)); row.paste(end, (945 - SHORTEN, 446))
row.crop((897, 446, 997, 518)).save(dst + "/row-end.png")
