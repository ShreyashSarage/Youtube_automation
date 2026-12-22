"""16:9 thumbnail for Rattle vs Rust, brown and beige, with Bolt. The terminal line is the real release-build output."""
import os, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "../../pipeline")); import mascot
W, H = 1280, 720; FD = "/usr/share/fonts/truetype/dejavu/"
B = lambda s: ImageFont.truetype(FD + "DejaVuSans-Bold.ttf", s); MB = lambda s: ImageFont.truetype(FD + "DejaVuSansMono-Bold.ttf", s)
BG, PANEL, TAN, BEIGE, RUST, DIM = (30, 21, 15), (52, 38, 28), (214, 150, 86), (240, 226, 200), (226, 99, 43), (190, 165, 135)
img = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(img)
tag = "ANTHROPIC'S NEW LANGUAGE"; tw = d.textlength(tag, font=B(28))
d.rounded_rectangle((50, 46, 50 + tw + 52, 98), 26, fill=TAN); d.text((76, 55), tag, font=B(28), fill=BG)
d.text((44, 122), "RUST", font=B(132), fill=RUST)
d.text((44, 262), "vs RATTLE", font=B(116), fill=BEIGE)
d.rounded_rectangle((50, 440, 740, 640), 18, fill=PANEL, outline=TAN, width=3)
d.text((76, 462), "$ cargo run --release", font=MB(30), fill=DIM)
d.text((76, 508), "200 + 100 = 44", font=MB(52), fill=BEIGE)
d.text((76, 584), "Rattle: no proof, no binary", font=MB(28), fill=TAN)
mascot.paste(img, 1.2, "talk", 800, 140, size=480, face="surprised")
img.convert("RGB").save(os.path.join(HERE, "thumbnail_16x9.jpg"), quality=92); print("ok")
