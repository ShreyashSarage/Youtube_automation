"""Fox astronaut: the channel mascot from Dec 22 (the owner's own image, pipeline/assets/fox_src.png,
background removed into pipeline/assets/fox_cut.png).

    sprite(t, state="idle", talk=0.0, size=220, accent=..., face=None, mask=0.0, fly=0.0) -> RGBA (size x size*1.25)

Same interface as mascot.py / mascot_suit.py, so render.py can swap it in with spec "mascot": "fox".
The painted open mouth is erased once and redrawn every frame: closed smile when silent, opening with the
voice loudness (`talk`, 0..1), so the lips follow the narration. He blinks every few seconds, bobs gently,
hops on "celebrate", and his raised paw (image right) is the hand that holds the pointer in the "teach" pose.
FACES_RIGHT tells render.py the pointing paw is on the image's right side (so flip him on the board's right).
"""
import math, os
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
SS = 3
BOX = (71, 45, 272, 323)              # fox bbox in the source image
MUZZLE = (236, 231, 226); MOUTH = (40, 14, 16); TONGUE = (214, 52, 70); LID = (226, 112, 34); LASH = (40, 22, 14)
EYES = ((147, 155, 12), (214, 158, 13))   # source px: centre x, y, radius
MOUTH_L, MOUTH_R, MOUTH_Y = (164, 181), (198, 181), 181
FACES_RIGHT = True
STATES = ("idle", "talk", "wave", "point", "think", "celebrate", "shrug", "teach")
FACES = ("normal", "happy", "angry", "stars", "sleepy", "surprised", "wink", "sad")

# canvas: 100 x 125 units; the fox fills ~118 units of height, centred
_S = 118 / (BOX[3] - BOX[1]); _OX = (100 - (BOX[2] - BOX[0]) * _S) / 2; _OY = 3.0
def _u(x, y): return (x - BOX[0]) * _S + _OX, (y - BOX[1]) * _S + _OY

# pointer paw (source ~ (258, 213)); render.py: hand = TEACH_SHOULDER + TEACH_LEN * dir(teach_angle)
TEACH_SHOULDER, TEACH_LEN = _u(258, 211), 0
def teach_angle(t): return -58 + 6 * math.sin(t * 1.7) + 3 * math.sin(t * 4.3)

_BASE = {}
def _base(size):
    """Fox cutout at SS x size with the painted mouth erased (cached per size)."""
    if size in _BASE: return _BASE[size]
    U = size * SS / 100.0; Wc, Hc = int(100 * U), int(125 * U)
    src = Image.open(os.path.join(HERE, "assets", "fox_cut.png")).convert("RGBA").crop(BOX)
    fw, fh = int((BOX[2] - BOX[0]) * _S * U), int((BOX[3] - BOX[1]) * _S * U)
    src = src.resize((fw, fh), Image.LANCZOS)
    can = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0)); can.paste(src, (int(_OX * U), int(_OY * U)), src)
    # erase the painted mouth with soft muzzle colour
    m = Image.new("L", (Wc, Hc)); d = ImageDraw.Draw(m)
    (x0, y0), (x1, y1) = _u(161, 177.5), _u(201, 197)
    d.ellipse((x0 * U, y0 * U, x1 * U, y1 * U), fill=255); m = m.filter(ImageFilter.GaussianBlur(1.2 * U))
    fill = Image.new("RGBA", (Wc, Hc), MUZZLE + (255,)); alpha = can.getchannel("A")
    can = Image.composite(fill, can, m); can.putalpha(alpha)
    _BASE[size] = (can, U); return _BASE[size]

def _mouth(d, U, talk, face):
    (lx, ly), (rx, ry) = _u(*MOUTH_L), _u(*MOUTH_R); cx = (lx + rx) / 2
    nx, ny = _u(181, 174.5)
    d.line((nx * U, ny * U, cx * U, (ly + 0.4) * U), fill=MOUTH, width=max(2, int(0.55 * U)))  # philtrum under the nose
    if face == "sad":
        d.arc(((lx + 2) * U, (ly + 0.5) * U, (rx - 2) * U, (ly + 5) * U), 200, 340, fill=MOUTH, width=int(0.8 * U)); return
    o = max(0.12, min(1.0, talk)) if face != "surprised" else 0.8
    depth = 1.2 + 6.2 * o; w = (rx - lx) * (0.82 + 0.18 * o)
    x0, x1 = cx - w / 2, cx + w / 2
    pts = [(x0 * U, (ly - 0.3 * o) * U)]
    for i in range(1, 12):  # upper lip: gentle smile curve
        f = i / 12; pts.append(((x0 + w * f) * U, (ly + 0.9 * math.sin(math.pi * f)) * U))
    pts.append((x1 * U, (ly - 0.3 * o) * U))
    for i in range(11, 0, -1):  # lower lip: opens with the voice
        f = i / 12; pts.append(((x0 + w * f) * U, (ly + 0.9 + depth * math.sin(math.pi * f) ** 0.8) * U))
    d.polygon(pts, fill=MOUTH)
    if o > 0.3:  # tongue
        tw, th = w * 0.34, depth * 0.42
        d.ellipse(((cx - tw) * U, (ly + 0.9 + depth - th * 1.6) * U, (cx + tw) * U, (ly + 0.9 + depth - 0.3) * U), fill=TONGUE)

def _blink(t):
    p = (t + 0.6) % 3.7
    return 1.0 - abs(p - 0.09) / 0.09 if p < 0.18 else 0.0

def _close_eyes(img, U, k, face):
    """Blink: cover each eye from the top with real fur copied from just above it, then a curved lash line."""
    for i, (ex, ey, r) in enumerate(EYES):
        kk = 1.0 if (face == "wink" and i == 1) else (0.5 if face == "sleepy" else k)
        if kk <= 0.02: continue
        (cx, cy) = _u(ex, ey); rr = (r + 2.2) * _S
        box = (int((cx - rr) * U), int((cy - rr) * U), int((cx + rr) * U), int((cy + rr) * U))
        dy = int(2.1 * rr * U); fur = img.crop((box[0], box[1] - dy, box[2], box[3] - dy)).filter(ImageFilter.GaussianBlur(2.6 * U))  # smooth fur, no brows
        m = Image.new("L", fur.size); dm = ImageDraw.Draw(m); h = fur.size[1]; bot = h * kk
        dm.ellipse((0, 0, fur.size[0], h), fill=255); dm.rectangle((0, bot, fur.size[0], h), fill=0)
        img.paste(fur, box[:2], m.filter(ImageFilter.GaussianBlur(0.6 * U)))
        if kk > 0.55:
            d = ImageDraw.Draw(img); yb = box[1] + bot - 0.4 * rr * U
            d.arc((box[0] + 0.15 * rr * U, yb - 0.5 * rr * U, box[2] - 0.15 * rr * U, yb + 0.5 * rr * U), 10, 170, fill=LASH, width=max(2, int(0.75 * U)))

def sprite(t, state="idle", talk=0.0, size=220, accent=None, face=None, mask=0.0, fly=0.0):
    face = face or ("happy" if state == "celebrate" else "normal")
    if state not in ("talk", "teach"): talk = 0.0
    base, U = _base(size); img = base.copy()
    _close_eyes(img, U, _blink(t), face)
    _mouth(ImageDraw.Draw(img), U, talk, face)
    # body motion: bob, a little sway with speech, hop on celebrate, bounce on surprise/shrug
    hop = abs(math.sin(t * 6.0)) * 8 if state == "celebrate" else 0.0
    bob = math.sin(t * 2.4) * 1.2 + (0.8 * talk if state in ("talk", "teach") else 0) - hop
    ang = 2.0 * math.sin(t * 1.3) + (1.5 * math.sin(t * 9) * talk if state in ("talk", "teach") else 0)
    if state == "shrug": ang += 4 * math.sin(t * 5)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sh = ImageDraw.Draw(out); sw = 26 * U * (1 - 0.3 * hop / 8)  # ground shadow
    sh.ellipse((50 * U - sw, 119 * U, 50 * U + sw, 123.5 * U), fill=(0, 0, 0, 90))
    body = img.rotate(ang, resample=Image.BICUBIC, center=(50 * U, 118 * U))
    out.alpha_composite(body, (0, int(bob * U)))
    return out.resize((size, int(size * 1.25)), Image.LANCZOS)

def paste(base, t, state, x, y, size=220, talk=0.0, accent=None, face=None, mask=0.0, fly=0.0):
    sp = sprite(t, state, talk, size, accent, face); base.paste(sp, (int(x), int(y)), sp)
