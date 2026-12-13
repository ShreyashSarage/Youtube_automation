"""16:9 thumbnail (clean style): Rust #9 on TIOBE + the question."""
import os
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1280, 720; FD = "/usr/share/fonts/truetype/dejavu/"
B = lambda s: ImageFont.truetype(FD + "DejaVuSans-Bold.ttf", s); MB = lambda s: ImageFont.truetype(FD + "DejaVuSansMono-Bold.ttf", s)
img = Image.new("RGB", (W, H), (14, 16, 21)); d = ImageDraw.Draw(img)
OR, WH, GR = (222, 105, 50), (240, 242, 245), (150, 158, 170)
tag = "TIOBE  ·  DEC 2026"; tw = d.textlength(tag, font=B(30))
d.rounded_rectangle((50, 50, 50 + tw + 52, 104), 27, fill=OR); d.text((76, 58), tag, font=B(30), fill=(14, 16, 21))
d.text((44, 130), "RUST", font=MB(140), fill=OR)
d.text((50, 300), "is Top 10", font=B(84), fill=WH)
d.text((52, 430), "Learn it in 2027?", font=B(52), fill=GR)
rows = [("7", "R", 2.08), ("8", "SQL", 1.77), ("9", "Rust", 1.69), ("10", "PHP", 1.65)]
x0, y0 = 700, 160
for i, (r, l, v) in enumerate(rows):
    y = y0 + i * 105; hl = l == "Rust"; col = OR if hl else (90, 100, 120)
    d.rounded_rectangle((x0, y, 1235, y + 82), 16, fill=(24, 27, 34), outline=col, width=4 if hl else 2)
    d.text((x0 + 24, y + 18), f"#{r}", font=B(38), fill=col if hl else GR)
    d.text((x0 + 120, y + 18), l, font=B(38), fill=WH if hl else GR)
    d.text((1215 - d.textlength(f"{v:.2f}%", font=B(34)), y + 21), f"{v:.2f}%", font=B(34), fill=col if hl else GR)
d.text((52, 540), "the 1.69% puzzle", font=B(40), fill=OR)
img.save(os.path.join(HERE, "thumbnail_16x9.jpg"), quality=92); print("ok")
