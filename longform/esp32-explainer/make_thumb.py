# 1280x720 thumbnail: ESP32 chip, big title, the model lineup, the fox.
from PIL import Image, ImageDraw
import compose as C
W, H = 1920, 1080
im = Image.new("RGB", (W, H), C.BG); d = ImageDraw.Draw(im)
for x in range(0, W, 60): d.line((x, 0, x, H), fill=(18, 21, 29))
for y in range(0, H, 60): d.line((0, y, W, y), fill=(18, 21, 29))
C.waves(d, 640, 470, 0.35, C.TEAL, 1.0, r0=260, spread=220, start=-50, end=50, n=3)
C.chip(d, 640, 470, 400, "ESP32", 1.0, glow=C.ORANGE)
C.text(d, (1000, 170), "ESP32", C.font(C.FK, 250), C.TXT)
C.text(d, (1010, 455), "EXPLAINED", C.font(C.FK, 120), C.ORANGE)
x = 1010
for m, col in (("S3", C.ORANGE), ("C3", C.TEAL), ("C6", C.TEAL), ("H2", C.GREEN), ("P4", C.PURPLE)):
    d.rounded_rectangle((x, 640, x + 150, 740), 22, fill=C.PANEL, outline=col, width=5); C.text(d, (x + 75, 690), m, C.font(C.FK, 54), col, "mm"); x += 170
C.text(d, (1010, 800), "every model · pros & cons", C.font(C.FB, 44), C.DIM)
fx = C.FOX.sprite(0.4, "teach", 0.0, 360, face="happy").transpose(Image.FLIP_LEFT_RIGHT); im.paste(fx, (30, H - fx.size[1] + 20), fx)
im.resize((1280, 720), Image.LANCZOS).save("thumbnail_16x9.jpg", quality=92); print("thumb ok")
