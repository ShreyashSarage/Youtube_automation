# 1280x720 thumbnail: Raspberry Pi 5 board, big title, the lineup, the fox.
from PIL import Image, ImageDraw
import compose as C
W, H = 1920, 1080
im = Image.new("RGB", (W, H), C.BG); d = ImageDraw.Draw(im)
for x in range(0, W, 60): d.line((x, 0, x, H), fill=(18, 21, 29))
for y in range(0, H, 60): d.line((0, y, W, y), fill=(18, 21, 29))
C.pi5(d, 170, 180, 9.0, 1.0, rp1_glow=C.GOLD)
C.text(d, (990, 160), "RASPBERRY", C.font(C.FK, 132), C.TXT)
C.text(d, (985, 300), "PI", C.font(C.FK, 210), C.TXT)
C.text(d, (1300, 400), "EXPLAINED", C.font(C.FK, 92), C.RED, "lm")
x = 1010
for m, col in (("Pi 5", C.RED), ("Pi 4", C.ORANGE), ("Zero 2 W", C.GREEN), ("Pico", C.TEAL)):
    w = C.font(C.FK, 52).getlength(m) + 50
    d.rounded_rectangle((x, 600, x + w, 690), 22, fill=C.PANEL, outline=col, width=5); C.text(d, (x + w / 2, 645), m, C.font(C.FK, 52), col, "mm"); x += w + 20
C.text(d, (1010, 760), "every model · 2012 → today", C.font(C.FB, 46), C.DIM)
fx = C.FOX.sprite(0.4, "teach", 0.0, 380, face="happy"); im.paste(fx, (520, H - fx.size[1] + 20), fx)
im.resize((1280, 720), Image.LANCZOS).save("thumbnail_16x9.jpg", quality=92); print("thumb ok")
