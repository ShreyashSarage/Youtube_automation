"""Bolt: the channel's small robot mascot (original design: screen-face head, antenna bulb, round body).

    sprite(t, state="idle", talk=0.0, size=220, accent=(222, 105, 50), face=None) -> RGBA (size x size*1.25)

Faces (any pose can take any face; default = the pose's own):
  normal, happy (^ ^), angry (slanted brows), stars (sparkle eyes), sleepy (half lids + z),
  surprised (big round eyes, O mouth), wink, sad

States (all loop-safe, driven only by t):
  idle       gentle bob + blink every ~3.2 s
  talk       idle + mouth opens with `talk` (0..1, voice loudness) and the antenna bulb glows
  wave       right arm swings up and waves (hello / goodbye)
  point      left arm points left at the content, eyes look left
  think      eyes look up, a "?" bubble pops (compiler errors, riddles)
  celebrate  small hops, both arms up, happy ^ ^ eyes (it compiled / it ran)
  shrug      both hands out, "really?!" (the surprising hook)
Drawn 4x larger and downscaled, so edges stay smooth at any size.
"""
import math
from PIL import Image, ImageDraw, ImageFont

SS = 4
BODY = (52, 58, 72); BODY_HI = (70, 78, 96); EDGE = (24, 27, 34); SCREEN = (14, 18, 24)
EYE = (120, 230, 255); WHITE = (240, 242, 245)
STATES = ("idle", "talk", "wave", "point", "think", "celebrate", "shrug", "teach")
FACES = ("normal", "happy", "angry", "stars", "sleepy", "surprised", "wink", "sad")
DEFAULT_FACE = {"celebrate": "happy", "wave": "wink", "shrug": "surprised"}


def _ease(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)


def _arm(d, sx, sy, ang, L, w, col):
    ex, ey = sx + L * math.cos(ang), sy + L * math.sin(ang)
    d.line((sx, sy, ex, ey), fill=col, width=w)
    r = w * 0.9; d.ellipse((ex - r, ey - r, ex + r, ey + r), fill=col)
    return ex, ey


TEACH_SHOULDER, TEACH_LEN = (27, 78), 21  # in % of sprite width, for the pointer drawn by render.py
def teach_angle(t): return -128 + 7 * math.sin(t * 1.7) + 4 * math.sin(t * 4.3)


def sprite(t, state="idle", talk=0.0, size=220, accent=(222, 105, 50), face=None):
    face = face or DEFAULT_FACE.get(state, "normal")
    U = size * SS / 100.0                      # 1 unit = 1% of width
    Wc, Hc = int(100 * U), int(125 * U)
    img = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    bob = math.sin(t * 2.4) * 1.6 * U
    hop = 0.0
    if state == "celebrate": hop = -abs(math.sin(t * 6.0)) * 9 * U
    oy = bob + hop
    # shadow (stays on the ground)
    sw = 30 * U * (1 - 0.25 * (-hop) / (9 * U + 1e-6))
    d.ellipse((50 * U - sw, 117 * U, 50 * U + sw, 122 * U), fill=(0, 0, 0, 90))
    # arms behind the body
    lw = int(5.5 * U)
    sl, sr = (27 * U, 78 * U + oy), (73 * U, 78 * U + oy)
    if state == "wave":
        aL = math.radians(110); aR = math.radians(-60 + 22 * math.sin(t * 9))
    elif state == "point":
        aL = math.radians(180 + 8 * math.sin(t * 3)); aR = math.radians(75)
    elif state == "teach":  # left arm up at the board, right hand gestures with the voice
        aL = math.radians(teach_angle(t)); aR = math.radians(55 - 30 * talk + 10 * math.sin(t * 3.1))
    elif state == "celebrate":
        aL = math.radians(-125 + 10 * math.sin(t * 12)); aR = math.radians(-55 - 10 * math.sin(t * 12))
    elif state == "shrug":
        k = 4 * math.sin(t * 5); aL = math.radians(160 + k); aR = math.radians(20 - k)
    else:
        sw_ = 6 * math.sin(t * 2.4); aL = math.radians(105 + sw_); aR = math.radians(75 - sw_)
    _arm(d, *sl, aL, 21 * U, lw, BODY_HI); _arm(d, *sr, aR, 21 * U, lw, BODY_HI)
    # legs
    for x in (40, 60):
        d.rounded_rectangle((x * U - 4 * U, 100 * U + oy, x * U + 4 * U, 112 * U + oy), int(2 * U), fill=BODY)
        d.rounded_rectangle((x * U - 7 * U, 109 * U + oy, x * U + 7 * U, 115 * U + oy), int(3 * U), fill=EDGE)
    # body + chest light
    d.rounded_rectangle((27 * U, 66 * U + oy, 73 * U, 104 * U + oy), int(12 * U), fill=BODY, outline=EDGE, width=int(1.5 * U))
    glow = 0.55 + 0.45 * (talk if state in ("talk", "teach") else 0.5 + 0.5 * math.sin(t * 3))
    c = tuple(int(v * glow + 30 * (1 - glow)) for v in accent)
    d.rounded_rectangle((42 * U, 78 * U + oy, 58 * U, 88 * U + oy), int(3 * U), fill=c)
    # neck
    d.rectangle((45 * U, 60 * U + oy, 55 * U, 68 * U + oy), fill=EDGE)
    # head
    tilt = 2.5 * U * math.sin(t * 1.3) if state in ("idle", "talk", "teach") else (3 * U if state == "think" else 0)
    hx0, hy0, hx1, hy1 = 14 * U + tilt, 14 * U + oy, 86 * U + tilt, 62 * U + oy
    # antenna
    ax = 50 * U + tilt; d.line((ax, hy0, ax, hy0 - 9 * U), fill=EDGE, width=int(2 * U))
    bulb = 0.35 + 0.65 * (talk if state in ("talk", "teach") else (1.0 if state == "celebrate" else 0.5 + 0.5 * math.sin(t * 4)))
    bc = tuple(int(v * bulb + 40 * (1 - bulb)) for v in accent); br = 4.2 * U
    d.ellipse((ax - br, hy0 - 9 * U - br, ax + br, hy0 - 9 * U + br), fill=bc)
    d.rounded_rectangle((hx0, hy0, hx1, hy1), int(14 * U), fill=BODY_HI, outline=EDGE, width=int(1.5 * U))
    for ex in (hx0, hx1):  # ear bolts
        d.rounded_rectangle((ex - 3 * U, 32 * U + oy, ex + 3 * U, 44 * U + oy), int(2 * U), fill=EDGE)
    sx0, sy0, sx1, sy1 = hx0 + 7 * U, hy0 + 7 * U, hx1 - 7 * U, hy1 - 7 * U
    d.rounded_rectangle((sx0, sy0, sx1, sy1), int(9 * U), fill=SCREEN)
    # face
    lx, ly = {"point": (-6, 0), "think": (4, -5)}.get(state, (0, 0))
    cx, cy = (sx0 + sx1) / 2 + lx * U, (sy0 + sy1) / 2 - 3 * U + ly * U
    ph = t % 3.2; blink = 1.0 - (max(0.0, 1 - abs(ph - 3.05) / 0.12) if face in ("normal", "angry", "sad") else 0)
    ew = int(2.6 * U)
    for side, ex in ((-1, cx - 13 * U), (1, cx + 13 * U)):
        if face == "happy" or (face == "wink" and side == -1):
            d.line((ex - 6 * U, cy + 3 * U, ex, cy - 3 * U, ex + 6 * U, cy + 3 * U), fill=EYE, width=ew, joint="curve")
        elif face == "stars":
            r1, r2 = 7.5 * U * (0.9 + 0.1 * math.sin(t * 8)), 2.6 * U
            pts = [(ex + (r1 if k % 2 == 0 else r2) * math.cos(math.pi / 4 * k - math.pi / 2),
                    cy + (r1 if k % 2 == 0 else r2) * math.sin(math.pi / 4 * k - math.pi / 2)) for k in range(8)]
            d.polygon(pts, fill=EYE)
        elif face == "surprised":
            r = 6 * U; d.ellipse((ex - r, cy - r, ex + r, cy + r), outline=EYE, width=ew)
            r = 2.2 * U; d.ellipse((ex - r, cy - r, ex + r, cy + r), fill=EYE)
        elif face == "sleepy":
            d.chord((ex - 5 * U, cy - 4 * U, ex + 5 * U, cy + 6 * U), 0, 180, fill=EYE)
            d.line((ex - 6 * U, cy + 1 * U, ex + 6 * U, cy + 1 * U), fill=EYE, width=int(1.6 * U))
        else:
            h = max(0.8 * U, (5.5 if face in ("angry", "sad") else 7) * U * blink)
            d.rounded_rectangle((ex - 4.5 * U, cy - h, ex + 4.5 * U, cy + h), int(3 * U), fill=EYE)
            if face in ("angry", "sad"):  # brows
                s_ = -side if face == "angry" else side
                d.line((ex - 6 * U, cy - 10 * U - 2.5 * U * s_, ex + 6 * U, cy - 10 * U + 2.5 * U * s_), fill=EYE, width=int(2 * U))
    my = cy + 12 * U
    if state in ("talk", "teach") and face in ("normal", "angry", "stars", "sad"):
        o = 1.2 * U + 5.5 * U * max(0.0, min(1.0, talk))
        d.rounded_rectangle((cx - 7 * U, my - o / 2, cx + 7 * U, my + o / 2), int(2 * U), fill=EYE)
    elif face == "surprised":
        r = 3.2 * U + 0.8 * U * math.sin(t * 6); d.ellipse((cx - r, my - r, cx + r, my + r), outline=EYE, width=int(2 * U))
    elif face in ("happy", "stars", "wink"):
        d.pieslice((cx - 8 * U, my - 7 * U, cx + 8 * U, my + 6 * U), 0, 180, fill=EYE)
    elif face in ("angry", "sad"):
        d.arc((cx - 7 * U, my - 1 * U, cx + 7 * U, my + 8 * U), 200, 340, fill=EYE, width=int(2 * U))
    elif face == "sleepy":
        d.line((cx - 4 * U, my, cx + 4 * U, my), fill=EYE, width=int(2 * U))
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", int(9 * U))
        for k in range(2):
            q = (t * 0.6 + k * 0.5) % 1.0
            d.text((84 * U + q * 8 * U, 14 * U + oy - q * 12 * U), "z", font=f, fill=EYE + (int(255 * (1 - q)),), anchor="mm")
    elif state == "think":
        d.line((cx - 3 * U, my, cx + 6 * U, my - 1.5 * U), fill=EYE, width=int(2 * U))
    else:
        d.arc((cx - 7 * U, my - 6 * U, cx + 7 * U, my + 3 * U), 20, 160, fill=EYE, width=int(2 * U))
    # thought bubble
    if state == "think":
        p = _ease((t % 2.4) / 0.4)
        if p > 0:
            r = 10 * U * p; bx, by = 89 * U, 12 * U + oy
            d.ellipse((86 * U, 30 * U + oy, 91 * U, 35 * U + oy), fill=WHITE)
            d.ellipse((bx - r, by - r, bx + r, by + r), fill=WHITE)
            if p > 0.8:
                f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", int(15 * U))
                d.text((bx, by), "?", font=f, fill=(30, 34, 44), anchor="mm")
    # celebration sparks
    if state == "celebrate":
        for k in range(5):
            a = t * 2 + k * 1.256; rr = 44 * U + 4 * U * math.sin(t * 5 + k)
            px, py = 50 * U + rr * math.cos(a), 45 * U + oy + rr * 0.8 * math.sin(a)
            s_ = 2.2 * U; d.ellipse((px - s_, py - s_, px + s_, py + s_), fill=accent + (220,))
    return img.resize((size, int(size * 1.25)), Image.LANCZOS)


def paste(base, t, state, x, y, size=220, talk=0.0, accent=(222, 105, 50), face=None):
    """Paste the robot with its top-left at (x, y) onto an RGB/RGBA image."""
    sp = sprite(t, state, talk, size, accent, face); base.paste(sp, (int(x), int(y)), sp)


def tag(base, text, x, y, accent=(222, 105, 50), size=40, crossed=False, dark=False):
    """A rounded label (callout) centred at (x, y), e.g. next to Bolt's pointing hand."""
    d = ImageDraw.Draw(base); f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)
    w = d.textlength(text, font=f); px, py = size * 0.6, size * 0.38
    box = (x - w / 2 - px, y - size / 2 - py, x + w / 2 + px, y + size / 2 + py)
    d.rounded_rectangle(box, int(size * 0.45), fill=(30, 34, 44) if dark else accent)
    d.text((x, y), text, font=f, fill=WHITE, anchor="mm")
    if crossed: d.line((box[0] - 10, y + 2, box[2] + 10, y - 2), fill=(230, 70, 70), width=max(4, size // 8))
