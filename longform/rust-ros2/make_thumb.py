"""16:9 thumbnail (clean style): title + the real robot output from captures/cap.json."""
import json, os
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1280, 720; FD = "/usr/share/fonts/truetype/dejavu/"
B = lambda s: ImageFont.truetype(FD + "DejaVuSans-Bold.ttf", s); M = lambda s: ImageFont.truetype(FD + "DejaVuSansMono.ttf", s)
MB = lambda s: ImageFont.truetype(FD + "DejaVuSansMono-Bold.ttf", s)
img = Image.new("RGB", (W, H), (14, 16, 21)); d = ImageDraw.Draw(img)
OR, WH, GR, GN, BL = (222, 105, 50), (240, 242, 245), (150, 158, 170), (110, 200, 140), (110, 165, 245)
tag = "RUST  ·  ROBOTICS"; tw = d.textlength(tag, font=B(30))
d.rounded_rectangle((50, 50, 50 + tw + 52, 104), 27, fill=OR); d.text((76, 58), tag, font=B(30), fill=(14, 16, 21))
d.text((44, 130), "RUST", font=MB(150), fill=OR)
d.text((50, 310), "+ ROS 2", font=B(96), fill=WH)
d.text((52, 450), "why it fits robots", font=B(40), fill=GR)
d.text((52, 510), "+ a real demo", font=B(40), fill=GR)
cap = json.load(open(os.path.join(HERE, "captures/cap.json")))
tele = cap["teleop"]["out"].split("\n")[:3]; robot = cap["robot"]["out"].split("\n")[1:4]
x0, y0, x1 = 600, 120, 1245; lh = 40
def box(y, title, lines, col):
    h = 66 + lh * len(lines)
    d.rounded_rectangle((x0, y, x1, y + h), 16, fill=(24, 27, 34), outline=col, width=3)
    d.text((x0 + 22, y + 14), title, font=B(24), fill=col)
    for i, l in enumerate(lines): d.text((x0 + 22, y + 56 + i * lh), l, font=M(20), fill=(232, 234, 238))
    return y + h
y = box(y0, "teleop  →  /cmd_vel", [l.replace("teleop: ", "") for l in tele], BL)
box(y + 40, "robot  (Rust node)", [l.replace("robot: ", "") for l in robot], GN)
img.save(os.path.join(HERE, "thumbnail_16x9.jpg"), quality=92); print("ok")
