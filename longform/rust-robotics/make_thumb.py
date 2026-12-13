"""16:9 thumbnail (clean style): title + the four reasons."""
import os
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1280, 720; FD = "/usr/share/fonts/truetype/dejavu/"
B = lambda s: ImageFont.truetype(FD + "DejaVuSans-Bold.ttf", s); MB = lambda s: ImageFont.truetype(FD + "DejaVuSansMono-Bold.ttf", s)
img = Image.new("RGB", (W, H), (14, 16, 21)); d = ImageDraw.Draw(img)
OR, WH, GR = (222, 105, 50), (240, 242, 245), (150, 158, 170)
tag = "RUST  ·  ROBOTICS"; tw = d.textlength(tag, font=B(30))
d.rounded_rectangle((50, 50, 50 + tw + 52, 104), 27, fill=OR); d.text((76, 58), tag, font=B(30), fill=(14, 16, 21))
d.text((44, 140), "WHY RUST", font=MB(118), fill=OR)
d.text((50, 290), "for robots?", font=B(92), fill=WH)
d.text((52, 430), "safety · speed · timing", font=B(40), fill=GR)
items = [("Memory safe", (110, 200, 140)), ("No data races", (110, 165, 245)), ("No GC pauses", (240, 130, 75)), ("Chip → robot", (185, 140, 240))]
x0, y0 = 760, 150
for i, (t, c) in enumerate(items):
    y = y0 + i * 110
    d.rounded_rectangle((x0, y, 1230, y + 86), 18, fill=(24, 27, 34), outline=c, width=4)
    d.text((x0 + 30, y + 22), "✓ " + t, font=B(38), fill=c)
d.text((52, 560), "+ how it fits ROS 2", font=B(40), fill=GR)
img.save(os.path.join(HERE, "thumbnail_16x9.jpg"), quality=92); print("ok")
