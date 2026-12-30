# 1280x720 thumbnail: Arduino UNO, big title, the families, the fox.
from PIL import Image, ImageDraw
import compose as C
W, H = 1920, 1080
im = Image.new("RGB", (W, H), C.BG); d = ImageDraw.Draw(im)
for x in range(0, W, 60): d.line((x, 0, x, H), fill=(18, 21, 29))
for y in range(0, H, 60): d.line((0, y, W, y), fill=(18, 21, 29))
C.uno(d, 150, 200, 11.0, 1.0, led=1.0)
C.text(d, (1000, 170), "ARDUINO", C.font(C.FK, 150), C.TXT)
C.text(d, (1005, 360), "EXPLAINED", C.font(C.FK, 104), C.ACOL)
x = 1010
for m, col in (("UNO", C.ACOL), ("Nano", C.GREEN), ("Mega", C.ORANGE), ("GIGA", C.RED)):
    w = C.font(C.FK, 54).getlength(m) + 50
    d.rounded_rectangle((x, 560, x + w, 650), 22, fill=C.PANEL, outline=col, width=5); C.text(d, (x + w / 2, 605), m, C.font(C.FK, 54), col, "mm"); x += w + 20
C.text(d, (1010, 730), "every board family + how it works", C.font(C.FB, 42), C.DIM)
d.rounded_rectangle((1010, 800, 1440, 900), 24, fill=(44, 38, 18), outline=C.GOLD, width=5); C.text(d, (1225, 850), "why 1023?", C.font(C.FK, 60), C.GOLD, "mm")
fx = C.FOX.sprite(0.4, "teach", 0.0, 380, face="happy"); im.paste(fx, (560, H - fx.size[1] + 20), fx)
im.resize((1280, 720), Image.LANCZOS).save("thumbnail_16x9.jpg", quality=92); print("thumb ok")
