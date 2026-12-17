"""16:9 thumbnail from the real medians (captures/cap.json via script.py), with Bolt."""
import os, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import script as S
sys.path.insert(0, os.path.join(HERE, "../../pipeline")); import mascot
W, H = 1280, 720; FD = "/usr/share/fonts/truetype/dejavu/"
B = lambda s: ImageFont.truetype(FD + "DejaVuSans-Bold.ttf", s); MB = lambda s: ImageFont.truetype(FD + "DejaVuSansMono-Bold.ttf", s)
OR, WH, GR, BL = (222, 105, 50), (240, 242, 245), (150, 158, 170), (70, 120, 200)
img = Image.new("RGB", (W, H), (14, 16, 21)); d = ImageDraw.Draw(img)
tag = "REAL BENCHMARK"; tw = d.textlength(tag, font=B(30))
d.rounded_rectangle((50, 46, 50 + tw + 52, 100), 27, fill=OR); d.text((76, 54), tag, font=B(30), fill=(14, 16, 21))
d.text((44, 120), "uv vs pip", font=MB(104), fill=WH)
d.text((44, 250), f"{S.X_WARM:.0f}x", font=B(190), fill=OR)
d.text((52, 470), "faster?", font=B(80), fill=WH)
px, py, pw = 52, 590, 700
for i, (lab, v, col) in enumerate([("pip", S.M["pip warm"], BL), ("uv", S.M["uv warm"], OR)]):
    yy = py + i * 56; d.text((px, yy), lab, font=MB(34), fill=GR)
    bw = max(10, 430 * v / S.M["pip warm"]); d.rounded_rectangle((px + 90, yy + 6, px + 90 + bw, yy + 40), 8, fill=col)
    d.text((px + 90 + bw + 16, yy + 2), f"{v:.2f} s", font=MB(32), fill=WH)
mascot.paste(img, 1.2, "shrug", 790, 130, size=500, face="surprised")
img.convert("RGB").save(os.path.join(HERE, "thumbnail_16x9.jpg"), quality=92); print("ok")
