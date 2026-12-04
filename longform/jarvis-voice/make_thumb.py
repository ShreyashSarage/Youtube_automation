"""16:9 thumbnail (clean style): title + the real Jarvis conversation from captures/cap.json."""
import json, os
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1280, 720; FD = "/usr/share/fonts/truetype/dejavu/"
B = lambda s: ImageFont.truetype(FD + "DejaVuSans-Bold.ttf", s); M = lambda s: ImageFont.truetype(FD + "DejaVuSansMono.ttf", s)
img = Image.new("RGB", (W, H), (14, 16, 21)); d = ImageDraw.Draw(img)
OR, WH, GR, BL, GN = (222, 105, 50), (240, 242, 245), (150, 158, 170), (110, 165, 245), (110, 200, 140)
tag = "RUST  ·  STEP BY STEP"; tw = d.textlength(tag, font=B(30))
d.rounded_rectangle((50, 50, 50 + tw + 48, 104), 27, fill=OR); d.text((74, 59), tag, font=B(30), fill=(14, 16, 21))
d.text((46, 140), "BUILD", font=B(120), fill=WH)
d.text((46, 270), "JARVIS", font=B(150), fill=OR)
d.text((50, 450), "voice AI in Rust", font=B(52), fill=WH)
d.text((52, 540), "offline · Whisper + Ollama", font=B(34), fill=GR)
# the real conversation, verbatim from the captured run
run = json.load(open(os.path.join(HERE, "captures/cap.json")))["run"]["out"].split("\n")
pairs = [l for l in run if l.startswith(("You said:", "Jarvis:"))]
pick = [pairs[0], pairs[1], pairs[-2], pairs[-1]]
x0, y0, x1 = 700, 140, 1240; lh = 40
lines = []
for l in pick:
    who, txt = l.split(": ", 1); who = "You" if who.startswith("You") else "Jarvis"
    words, cur = txt.split(), ""
    first = True
    for w in words:
        if len(cur) + len(w) > 24: lines.append((who if first else "", cur)); cur, first = w, False
        else: cur = (cur + " " + w).strip()
    lines.append((who if first else "", cur)); lines.append(("", ""))
lines = lines[:-1]
h = 40 + lh * len(lines)
d.rounded_rectangle((x0, y0, x1, y0 + h), 16, fill=(24, 27, 34), outline=OR, width=3)
for i, (who, t) in enumerate(lines):
    y = y0 + 22 + i * lh
    col = BL if (who == "You" or (not who and i and lines[i - 1][0] in ("You",) )) else GN
    if who: d.text((x0 + 22, y), who + ":", font=B(24), fill=BL if who == "You" else GN)
    d.text((x0 + 150, y), t, font=M(24), fill=WH)
img.save(os.path.join(HERE, "thumbnail_16x9.jpg"), quality=92); print("ok", h)
