"""Pedal artwork: the original face plate, on a black chassis that extends below it, in a new hue.

Usage: python3 art/make_artwork.py <Comfortaa-Light.ttf>   (mod-ui ships it in html/fonts/comforta)
Needs Pillow and numpy.
"""
import pathlib
import sys
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
HERE = pathlib.Path(__file__).resolve().parent
src, dst, font = str(HERE / "original"), str(HERE.parent / "resources/modgui"), sys.argv[1]
HUE = 30 / 360          # amber; the original accents are blue, about 217 degrees
GREY_S = .09
KNOB_S, KNOB_V = .39, .95  # small-knob highlight: as muted as before, brighter

def rehue(im, sat=lambda s: s, val=lambda s, v: v):
    """Every pixel takes HUE, so greys turn faintly warm and the accents turn amber."""
    a = np.asarray(im.convert("RGBA")).astype(float) / 255; rgb = a[..., :3]
    v = rgb.max(-1); s = np.where(v > 0, (v - rgb.min(-1)) / np.maximum(v, 1e-6), 0)
    # Greys get one even tint, and their brightness from all three channels: the source image's
    # compression noise is in its colour, and would show up as blocks.
    accent = np.clip((s - .2) / .2, 0, 1) * np.clip((v - .08) / .08, 0, 1)
    v = v * accent + np.minimum(rgb @ (.299, .587, .114) * 1.07, 1) * (1 - accent); s = s * accent + GREY_S * (1 - accent)
    v, s = np.clip(val(s, v), 0, 1), np.clip(sat(s), 0, 1)
    h = HUE * 6; x = h if h < 1 else 2 - h
    out = np.stack([v, v * (1 - s * (1 - x)), v * (1 - s), a[..., 3]], -1)
    return Image.fromarray((out * 255).round().astype("uint8"), "RGBA")

def feather(size, box, r):
    m = Image.new("L", size, 0); ImageDraw.Draw(m).rectangle(box, fill=255); return m.filter(ImageFilter.GaussianBlur(r))

B = Image.open(src + "/background.png").convert("RGBA"); W, H0 = B.size; H = 792
# Title: remove the old lettering, engrave the new one. Only the letters' own pixels are replaced:
# the shading is carried across from above and below, and the grain comes from the plate beside it, unscaled.
face = B.copy()
TX0, TX1, TOP, BOT = 160, 965, 74, 136
rgb = np.asarray(B.convert("RGB")).astype(float)
def shade(y0, y1):
    line = Image.fromarray(rgb[y0:y1, TX0 - 60:TX1 + 60].mean(0, keepdims=True).round().astype("uint8"), "RGB").resize((TX1 - TX0 + 120, 40))
    return np.asarray(line.filter(ImageFilter.GaussianBlur(12))).astype(float)[20, 60:-60]
u = np.linspace(0, 1, BOT - TOP)[:, None, None]
smooth = shade(TOP - 14, TOP) * (1 - u) + shade(BOT, BOT + 14) * u
def grain(y0, y1):
    strip = Image.fromarray(rgb[y0:y1, TX0:TX1].astype("uint8"), "RGB")
    return np.asarray(strip).astype(float) - np.asarray(strip.filter(ImageFilter.GaussianBlur(5))).astype(float)
above, below = grain(51, TOP), grain(BOT, 156)
fill = np.vstack([above[::-1], np.roll(below, 211, 1), np.roll(above, 397, 1)])[:BOT - TOP]
old = rgb[TOP:BOT, TX0:TX1]; letters = Image.fromarray(((np.abs(old - smooth).max(-1) > 9) * 255).astype("uint8"))
letters = letters.filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.2))
face.paste(Image.fromarray(np.clip(smooth + fill, 0, 255).round().astype("uint8"), "RGB"), (TX0, TOP), letters)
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

# Switches. The bevel, rim and ball gap belong to the plate they are set into, so they are the same
# number of pixels whatever the size of the switch. Measured from the original bypass switch.
BEVEL, RIM, GAP = 5, 2.8, 2.1
def switch(size, pad, canvas, colour):
    """size: the pill with its rim; pad: its left and top; all in CSS pixels. colour None means off."""
    k, q = 2, 4; s = k * q; w, h = canvas[0] * s, canvas[1] * s
    x0, y0, x1, y1 = pad[0] * s, pad[1] * s, (pad[0] + size[0]) * s, (pad[1] + size[1]) * s
    def pill(inset):
        m = Image.new("L", (w, h), 0); i = inset * s
        ImageDraw.Draw(m).rounded_rectangle((x0 + i, y0 + i, x1 - i - 1, y1 - i - 1), (y1 - y0) / 2 - i, fill=255); return m
    def soft(m, d, r):
        return np.asarray(ImageChops.offset(m, int(d * s), int(d * s)).filter(ImageFilter.GaussianBlur(r * s))) / 255.
    body, inner = pill(0), pill(RIM); B1, I1 = np.asarray(body) / 255., np.asarray(inner) / 255.
    r = size[1] / 2 - RIM - GAP; cy = pad[1] + size[1] / 2; cx = pad[0] + (size[0] - size[1] / 2 if colour else size[1] / 2)
    ball = Image.new("L", (w, h), 0); ImageDraw.Draw(ball).ellipse(((cx - r) * s, (cy - r) * s, (cx + r) * s - 1, (cy + r) * s - 1), fill=255); O1 = np.asarray(ball) / 255.
    rgb, alpha = np.zeros((h, w, 3)), np.zeros((h, w))
    def lay(c, a):
        nonlocal rgb, alpha
        out = a + alpha * (1 - a); c = np.broadcast_to(np.asarray(c, float), rgb.shape)
        rgb = (c * a[..., None] + rgb * (alpha * (1 - a))[..., None]) / np.maximum(out, 1e-6)[..., None]; alpha = out
    lay((255,) * 3, np.clip(soft(body, -BEVEL / 2, 1.2) - B1, 0, 1) * .12)
    lay((0,) * 3, np.clip(soft(body, BEVEL / 2, 1.2) - B1, 0, 1) * .22)
    lay((26, 28, 30), np.clip(B1 - I1, 0, 1))
    if colour:
        lay(colour, I1)
    else:
        lay((0,) * 3, I1 * (1 - soft(inner, BEVEL / 2, 1.2)) * .25)
        lay((255,) * 3, I1 * (1 - soft(inner, -BEVEL / 2, 1.2)) * .12)
    lay((0,) * 3, np.clip(soft(ball, 1.2, .8), 0, 1) * I1 * .7)
    yy, xx = np.mgrid[0:h, 0:w]; t = np.clip((((xx / s - cx) + (yy / s - cy)) / (2 * r) + .75) / 1.2, 0, 1); t = 1 - (1 - t) ** 2
    lay(np.array((108, 112, 115.)) * (1 - t)[..., None] + np.array((25, 27, 29.)) * t[..., None], O1)
    im = Image.fromarray(np.dstack([rgb, alpha * 255]).round().astype("uint8"), "RGBA")
    return rehue(im.convert("RGBa").resize((canvas[0] * k, canvas[1] * k), Image.LANCZOS).convert("RGBA"))
BIG, SMALL = ((72.8, 37), (5, 7), (82, 47)), ((34, 20), (6, 6), (46, 32))
for n, geometry, colour in (("bypass_on", BIG, (77, 135, 229)), ("bypass_off", BIG, None), ("size-full", SMALL, (137, 170, 224)), ("size-lite", SMALL, None)):
    switch(*geometry, colour).save(f"{dst}/{n}.png")

# Laid over the end of the model row to shorten the name window, so the switch gets the icon's margins.
SHORTEN = 43
row = Image.open(dst + "/background.png"); end = row.crop((945, 446, 992, 518)); plain = row.crop((992, 446, 992 + SHORTEN, 518))
row.paste(plain, (992 - SHORTEN, 446)); row.paste(end, (945 - SHORTEN, 446))
row.crop((897, 446, 997, 518)).save(dst + "/row-end.png")
