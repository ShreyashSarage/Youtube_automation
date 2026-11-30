"""16:9 thumbnail (clean style): title + real code from project/src/bin/counter.rs."""
import os, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1280, 720; FD = "/usr/share/fonts/truetype/dejavu/"
B = lambda s: ImageFont.truetype(FD + "DejaVuSans-Bold.ttf", s); M = lambda s: ImageFont.truetype(FD + "DejaVuSansMono.ttf", s)
MB = lambda s: ImageFont.truetype(FD + "DejaVuSansMono-Bold.ttf", s)
img = Image.new("RGB", (W, H), (14, 16, 21)); d = ImageDraw.Draw(img)
OR, WH, GR = (222, 105, 50), (240, 242, 245), (150, 158, 170)
tw = d.textlength("RUST  ·  ZED", font=B(34)); d.rounded_rectangle((50, 50, 50 + tw + 52, 108), 29, fill=OR); d.text((76, 59), "RUST  ·  ZED", font=B(34), fill=(14, 16, 21))
d.text((44, 135), "GPUI", font=MB(190), fill=OR)
d.text((50, 360), "UI ON THE", font=B(76), fill=WH); d.text((50, 450), "GPU", font=B(76), fill=WH)
d.text((52, 590), "explained + real code", font=B(34), fill=GR)
src = open(os.path.join(HERE, "project/src/bin/counter.rs")).read().split("\n")
code = [l[16:] for l in src[28:40]]  # the +1 button and its click handler, verbatim
x0, y0, x1 = 575, 90, 1245; lh = 42; h = 70 + lh * len(code)
d.rounded_rectangle((x0, y0, x1, y0 + h), 16, fill=(24, 27, 34), outline=OR, width=3)
d.text((x0 + 22, y0 + 14), "counter.rs", font=B(24), fill=OR)
KW = {".on_click", "this.count", "cx.notify();"}
for i, l in enumerate(code):
    col = (220, 220, 170) if l.strip().startswith(".") else (232, 234, 238)
    if "notify" in l or "count +=" in l: col = (110, 200, 140)
    if l.strip().startswith(("div()", ".child(", ".on_click")): col = (110, 165, 245)
    d.text((x0 + 22, y0 + 58 + i * lh), l.split(" //")[0], font=M(23), fill=col)
img.save(os.path.join(HERE, "thumbnail_16x9.jpg"), quality=92); print("ok")
