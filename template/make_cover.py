#!/usr/bin/env python3
"""Cover (thumbnail) for a short: a still from the animation plus a big title.
Usage: python3 make_cover.py <scene_module> <time_s> <out.jpg> "LINE ONE|WITH *GOLD* WORDS|LINE THREE" "FOOTER"
Keeps text inside the centre 4:5 area, which survives YouTube's crops."""
import sys, importlib
from PIL import ImageDraw, ImageFont
mod = importlib.import_module(sys.argv[1]); T = float(sys.argv[2]); out = sys.argv[3]
lines = sys.argv[4].split("|"); footer = sys.argv[5] if len(sys.argv) > 5 else ""
mod.CAPTIONS = []
POP = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
if mod.W > mod.H:   # 16:9 long video: picture on the right, title block on the left over a dark fade, 1920x1080
    from PIL import Image
    img = mod.frame(T).resize((1920, 1080)).convert("RGB")
    cx, cy, zm = getattr(mod, "COVER_VIEW", (960, 540, 1.0))   # point of interest, moved to the right-hand side
    if zm != 1.0 or cx != 1400:
        big = img.resize((int(1920 * zm), int(1080 * zm)), Image.LANCZOS)
        img = Image.new("RGB", (1920, 1080), big.getpixel((5, 5))); img.paste(big, (int(1400 - cx * zm), int(540 - cy * zm)))
    shade = Image.new("L", (1920, 1080)); sd = ImageDraw.Draw(shade)
    for x in range(1920):
        sd.line([(x, 0), (x, 1080)], fill=int(215 * max(0.0, min(1.0, (1150 - x) / 500))))
    img = Image.composite(Image.new("RGB", (1920, 1080), (4, 7, 20)), img, shade); d = ImageDraw.Draw(img)
    size = 150
    while max(ImageFont.truetype(POP, size).getlength(l.replace("*", "")) for l in lines) > 1000: size -= 4
    f = ImageFont.truetype(POP, size); y = 540 - (len(lines) - 1) * size * 1.12 / 2 - (40 if footer else 0)
    for l in lines:
        x = 100
        for w in l.split(" "):
            gold = w.startswith("*"); w = w.strip("*")
            d.text((x, y), w, font=f, fill=(255, 196, 92) if gold else (255, 255, 255), anchor="lm", stroke_width=8, stroke_fill=(2, 3, 10))
            x += f.getlength(w) + f.getlength(" ")
        y += int(size * 1.12)
    if footer:
        f2 = ImageFont.truetype(POP, 44); x = 104
        for c in footer:
            d.text((x, y + 20), c, font=f2, fill=(110, 225, 255), anchor="lm", stroke_width=4, stroke_fill=(2, 3, 10)); x += f2.getlength(c) + 6
    img.save(out, quality=90); sys.exit(0)
img = mod.frame(T).resize((1080, 1920)); d = ImageDraw.Draw(img)
size = 128
while max(ImageFont.truetype(POP, size).getlength(l.replace("*", "")) for l in lines) > 960: size -= 4
f = ImageFont.truetype(POP, size); y = 400
for l in lines:
    words = l.split(" "); sp = f.getlength(" ")
    x = 540 - (sum(f.getlength(w.strip("*")) for w in words) + sp * (len(words) - 1)) / 2
    for w in words:
        gold = w.startswith("*"); w = w.strip("*")
        d.text((x, y), w, font=f, fill=(255, 196, 92) if gold else (255, 255, 255), anchor="lm", stroke_width=8, stroke_fill=(2, 3, 10))
        x += f.getlength(w) + sp
    y += int(size * 1.16)
if footer:
    f2 = ImageFont.truetype(POP, 54); x = 540 - (sum(f2.getlength(c) + 8 for c in footer)) / 2
    for c in footer:
        d.text((x, 1500), c, font=f2, fill=(110, 225, 255), anchor="lm", stroke_width=5, stroke_fill=(2, 3, 10)); x += f2.getlength(c) + 8
img.save(out, quality=90)
