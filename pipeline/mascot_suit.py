"""OXIDE: the channel's armoured-suit hero (original design: crest-fin helmet with a hinged faceplate and a single
chevron visor slit, broad V-shaped chest, hexagonal Rust-orange core, angular pauldrons, boot thrusters).
Same API, poses and faces as mascot.py (Bolt) plus two extras:

    sprite(t, state="idle", talk=0.0, size=220, accent=..., face=None, mask=0.0, fly=0.0) -> RGBA (size x size*1.25)

  mask  0 = faceplate closed (only the glowing visor slit shows), 1 = faceplate hinged up, face screen visible.
        The renderer drives it from the voice: it opens while OXIDE talks and closes when he stops.
  fly   0..1 boot-thruster strength (the renderer sets it while OXIDE flies to a new spot on screen).
Drawn 4x larger and downscaled, so edges stay smooth at any size.
"""
import math
from PIL import Image, ImageDraw, ImageFont

SS = 4
PLATE = (60, 68, 86); PLATE_HI = (92, 104, 128); PLATE_LO = (42, 48, 62); EDGE = (18, 21, 28); SCREEN = (8, 12, 18)
TRIM = (70, 190, 210); CORE = (247, 118, 34); EYE = (120, 230, 255); WHITE = (240, 242, 245)
STATES = ("idle", "talk", "wave", "point", "think", "celebrate", "shrug", "teach")
FACES = ("normal", "happy", "angry", "stars", "sleepy", "surprised", "wink", "sad")
DEFAULT_FACE = {"celebrate": "happy", "wave": "wink", "shrug": "surprised"}
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _ease(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)


def _limb(d, sx, sy, ang, L, w, col, U):
    ex, ey = sx + L * math.cos(ang), sy + L * math.sin(ang)
    d.line((sx, sy, ex, ey), fill=EDGE, width=int(w + 2 * U)); d.line((sx, sy, ex, ey), fill=col, width=int(w))
    return ex, ey


def _face(d, face, state, t, cx, cy, U, talk):
    """Eyes + mouth on the face screen, scale U (same expressions as Bolt, drawn smaller)."""
    ph = t % 3.2; blink = 1.0 - (max(0.0, 1 - abs(ph - 3.05) / 0.12) if face in ("normal", "angry", "sad") else 0)
    ew = max(1, int(1.8 * U)); sp = 8.5 * U
    for side, ex in ((-1, cx - sp), (1, cx + sp)):
        if face == "happy" or (face == "wink" and side == -1):
            d.line((ex - 4 * U, cy + 2 * U, ex, cy - 2 * U, ex + 4 * U, cy + 2 * U), fill=EYE, width=ew, joint="curve")
        elif face == "stars":
            r1, r2 = 5 * U * (0.9 + 0.1 * math.sin(t * 8)), 1.8 * U
            d.polygon([(ex + (r1 if k % 2 == 0 else r2) * math.cos(math.pi / 4 * k - math.pi / 2),
                        cy + (r1 if k % 2 == 0 else r2) * math.sin(math.pi / 4 * k - math.pi / 2)) for k in range(8)], fill=EYE)
        elif face == "surprised":
            r = 4 * U; d.ellipse((ex - r, cy - r, ex + r, cy + r), outline=EYE, width=ew)
            r = 1.5 * U; d.ellipse((ex - r, cy - r, ex + r, cy + r), fill=EYE)
        elif face == "sleepy":
            d.chord((ex - 3.5 * U, cy - 3 * U, ex + 3.5 * U, cy + 4 * U), 0, 180, fill=EYE)
        else:
            h = max(0.6 * U, (3.6 if face in ("angry", "sad") else 4.6) * U * blink)
            d.rounded_rectangle((ex - 3 * U, cy - h, ex + 3 * U, cy + h), int(2 * U), fill=EYE)
            if face in ("angry", "sad"):
                s_ = -side if face == "angry" else side
                d.line((ex - 4 * U, cy - 7 * U - 1.8 * U * s_, ex + 4 * U, cy - 7 * U + 1.8 * U * s_), fill=EYE, width=ew)
    my = cy + 8 * U
    if state in ("talk", "teach") and face in ("normal", "angry", "stars", "sad"):
        o = 0.8 * U + 4 * U * max(0.0, min(1.0, talk))
        d.rounded_rectangle((cx - 5 * U, my - o / 2, cx + 5 * U, my + o / 2), int(1.5 * U), fill=EYE)
    elif face == "surprised":
        r = 2.2 * U; d.ellipse((cx - r, my - r, cx + r, my + r), outline=EYE, width=ew)
    elif face in ("happy", "stars", "wink"):
        d.pieslice((cx - 5.5 * U, my - 5 * U, cx + 5.5 * U, my + 4 * U), 0, 180, fill=EYE)
    elif face in ("angry", "sad"):
        d.arc((cx - 5 * U, my - 1 * U, cx + 5 * U, my + 6 * U), 200, 340, fill=EYE, width=ew)
    elif state == "think" or face == "sleepy":
        d.line((cx - 3 * U, my, cx + 4 * U, my - 1 * U), fill=EYE, width=ew)
    else:
        d.arc((cx - 5 * U, my - 4 * U, cx + 5 * U, my + 2 * U), 20, 160, fill=EYE, width=ew)


TEACH_SHOULDER, TEACH_LEN = (25, 60), 26  # in % of sprite width, for the pointer drawn by render.py
def teach_angle(t): return -128 + 7 * math.sin(t * 1.7) + 4 * math.sin(t * 4.3)


def sprite(t, state="idle", talk=0.0, size=220, accent=CORE, face=None, mask=0.0, fly=0.0):
    face = face or DEFAULT_FACE.get(state, "normal")
    U = size * SS / 100.0
    Wc, Hc = int(100 * U), int(125 * U)
    img = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    fly = max(fly, 0.8 if state == "celebrate" else 0.0)
    oy = math.sin(t * 2.4) * 1.4 * U - fly * (5 + 2 * math.sin(t * 7)) * U
    # ground shadow (shrinks while hovering)
    sw = 26 * U * (1 - 0.35 * fly)
    d.ellipse((50 * U - sw, 119 * U, 50 * U + sw, 123 * U), fill=(0, 0, 0, int(90 * (1 - 0.5 * fly))))
    # boot thrusters
    if fly > 0.05:
        for x in (41, 59):
            fl = (7 + 4 * abs(math.sin(t * 23 + x))) * U * fly
            d.polygon([(x * U - 3.5 * U, 116 * U + oy), (x * U + 3.5 * U, 116 * U + oy), (x * U, 116 * U + oy + fl)], fill=EYE + (210,))
            d.polygon([(x * U - 1.6 * U, 116 * U + oy), (x * U + 1.6 * U, 116 * U + oy), (x * U, 116 * U + oy + fl * 0.6)], fill=(235, 250, 255, 230))
    # ---- arms (behind the torso) ----
    lw = 7.5 * U
    sl, sr = (25 * U, 60 * U + oy), (75 * U, 60 * U + oy)
    if state == "wave":
        aL = math.radians(108); aR = math.radians(-62 + 22 * math.sin(t * 9))
    elif state == "point":
        aL = math.radians(180 + 6 * math.sin(t * 3)); aR = math.radians(78)
    elif state == "teach":  # left gauntlet up at the board, right hand gestures with the voice
        aL = math.radians(teach_angle(t)); aR = math.radians(52 - 30 * talk + 10 * math.sin(t * 3.1))
    elif state == "celebrate":
        aL = math.radians(-120 + 8 * math.sin(t * 12)); aR = math.radians(-60 - 8 * math.sin(t * 12))
    elif state == "shrug":
        k = 4 * math.sin(t * 5); aL = math.radians(158 + k); aR = math.radians(22 - k)
    else:  # hero stance: arms slightly out from the body
        sw_ = 4 * math.sin(t * 2.4); aL = math.radians(108 + sw_); aR = math.radians(72 - sw_)
    for (sx, sy), a in ((sl, aL), (sr, aR)):
        ex, ey = _limb(d, sx, sy, a, 26 * U, lw, PLATE, U)
        g = 5.6 * U  # gauntlet with a palm light
        d.rounded_rectangle((ex - g, ey - g, ex + g, ey + g), int(2.2 * U), fill=PLATE_HI, outline=EDGE, width=int(1 * U))
        d.ellipse((ex - 1.8 * U, ey - 1.8 * U, ex + 1.8 * U, ey + 1.8 * U), fill=EYE)
    # ---- legs: thighs, knee guards, shins, boots ----
    for x, s in ((41, -1), (59, 1)):
        d.polygon([(x * U - 6 * U, 90 * U + oy), (x * U + 6 * U, 90 * U + oy), (x * U + 5 * U, 102 * U + oy), (x * U - 5 * U, 102 * U + oy)], fill=PLATE, outline=EDGE)
        d.rounded_rectangle((x * U - 4.5 * U, 100 * U + oy, x * U + 4.5 * U, 105 * U + oy), int(2 * U), fill=PLATE_HI, outline=EDGE)
        d.polygon([(x * U - 5 * U, 104 * U + oy), (x * U + 5 * U, 104 * U + oy), (x * U + 4 * U, 113 * U + oy), (x * U - 4 * U, 113 * U + oy)], fill=PLATE, outline=EDGE)
        d.line((x * U - 2.5 * U, 108 * U + oy, x * U + 2.5 * U, 108 * U + oy), fill=TRIM, width=int(1.1 * U))
        d.polygon([(x * U - 6.5 * U, 112 * U + oy), (x * U + 6.5 * U + s * 1.5 * U, 112 * U + oy), (x * U + 7 * U + s * 2 * U, 117 * U + oy), (x * U - 7 * U + s * 0.5 * U, 117 * U + oy)], fill=EDGE)
    # ---- torso: broad V chest tapering to the waist ----
    d.polygon([(20 * U, 56 * U + oy), (80 * U, 56 * U + oy), (66 * U, 82 * U + oy), (62 * U, 92 * U + oy), (38 * U, 92 * U + oy), (34 * U, 82 * U + oy)],
              fill=PLATE, outline=EDGE)
    d.polygon([(26 * U, 58 * U + oy), (74 * U, 58 * U + oy), (64 * U, 76 * U + oy), (36 * U, 76 * U + oy)], fill=PLATE_HI)  # chest plates
    d.line((50 * U, 58 * U + oy, 50 * U, 76 * U + oy), fill=PLATE, width=int(1.2 * U))
    for k in range(3):  # abdomen plates
        y = (79 + 4.2 * k) * U + oy; w_ = 11 - k
        d.rounded_rectangle((50 * U - w_ * U, y, 50 * U + w_ * U, y + 3.2 * U), int(1.2 * U), fill=PLATE_LO, outline=EDGE)
    for s in (-1, 1):  # trim lines down the chest
        d.line((50 * U + s * 22 * U, 59 * U + oy, 50 * U + s * 14 * U, 75 * U + oy), fill=TRIM, width=int(1.3 * U))
    # chest core: glowing hexagon
    glow = 0.55 + 0.45 * (talk if state in ("talk", "teach") else 0.5 + 0.5 * math.sin(t * 3))
    c = tuple(int(v * glow + 30 * (1 - glow)) for v in accent)
    ccx, ccy = 50 * U, 67 * U + oy
    for rr, col in ((10 * U, c + (60,)), (7.2 * U, EDGE + (255,)), (5.8 * U, c + (255,))):
        d.polygon([(ccx + rr * math.cos(math.pi / 3 * k + math.pi / 6), ccy + rr * math.sin(math.pi / 3 * k + math.pi / 6)) for k in range(6)], fill=col)
    d.ellipse((ccx - 2 * U, ccy - 2 * U, ccx + 2 * U, ccy + 2 * U), fill=(255, 236, 210))
    # pauldrons: angular, layered
    for s in (-1, 1):
        x0 = 50 * U + s * 22 * U; x1 = 50 * U + s * 36 * U
        d.polygon([(x0, 52 * U + oy), (x1, 54 * U + oy), (x1 + s * 2 * U, 64 * U + oy), (x0 + s * 2 * U, 62 * U + oy)], fill=PLATE_HI, outline=EDGE)
        d.line((x0 + s * 2 * U, 57 * U + oy, x1 - s * 1 * U, 58.5 * U + oy), fill=TRIM, width=int(1.2 * U))
    # neck
    d.rectangle((45 * U, 48 * U + oy, 55 * U, 57 * U + oy), fill=EDGE)
    # ---- helmet ----
    tilt = 2.0 * U * math.sin(t * 1.3) if state in ("idle", "talk", "teach") else (2.5 * U if state == "think" else 0)
    hx = 50 * U + tilt; top = 8 * U + oy
    helm = [(hx - 17 * U, top + 10 * U), (hx - 10 * U, top + 1 * U), (hx + 10 * U, top + 1 * U), (hx + 17 * U, top + 10 * U),
            (hx + 17 * U, top + 32 * U), (hx + 10 * U, top + 42 * U), (hx - 10 * U, top + 42 * U), (hx - 17 * U, top + 32 * U)]
    d.polygon(helm, fill=PLATE_HI, outline=EDGE)
    # crest fin with a light that glows while talking
    d.polygon([(hx - 3.5 * U, top + 2 * U), (hx + 3.5 * U, top + 2 * U), (hx + 1.5 * U, top - 7 * U), (hx - 1.5 * U, top - 7 * U)], fill=PLATE, outline=EDGE)
    bulb = 0.35 + 0.65 * (talk if state in ("talk", "teach") else (1.0 if state == "celebrate" else 0.5 + 0.5 * math.sin(t * 4)))
    d.rounded_rectangle((hx - 1 * U, top - 5 * U, hx + 1 * U, top + 1 * U), int(0.8 * U), fill=tuple(int(v * bulb + 40 * (1 - bulb)) for v in accent))
    for s in (-1, 1):  # side vents
        x = hx + s * 15.5 * U
        for k in range(3): d.line((x - 1.2 * U, top + (19 + 3.5 * k) * U, x + 1.2 * U, top + (19 + 3.5 * k) * U), fill=EDGE, width=int(1 * U))
    # face screen (revealed when the faceplate opens)
    fx0, fy0, fx1, fy1 = hx - 12 * U, top + 10 * U, hx + 12 * U, top + 38 * U
    d.rounded_rectangle((fx0, fy0, fx1, fy1), int(5 * U), fill=SCREEN, outline=TRIM, width=int(1 * U))
    lx, ly = {"point": (-3, 0), "think": (2, -3)}.get(state, (0, 0))
    _face(d, face, state, t, (fx0 + fx1) / 2 + lx * U, fy0 + 11 * U + ly * U, U * 0.95, talk)
    # faceplate: hinges up from its top edge as `mask` goes 0 -> 1
    m = _ease(mask); ph = (fy1 + 1.5 * U - (fy0 - 1.5 * U)) * (1 - 0.88 * m); py0 = fy0 - 1.5 * U - 6 * U * m
    if ph > 1.5 * U:
        sh = lambda y: py0 + (y - (fy0 - 1.5 * U)) * ph / (fy1 + 1.5 * U - (fy0 - 1.5 * U))
        plate = [(fx0 - 2 * U, sh(fy0 - 1.5 * U)), (fx1 + 2 * U, sh(fy0 - 1.5 * U)), (fx1 + 2 * U, sh(fy0 + 18 * U)),
                 (hx + 6 * U, sh(fy1 + 1.5 * U)), (hx - 6 * U, sh(fy1 + 1.5 * U)), (fx0 - 2 * U, sh(fy0 + 18 * U))]
        d.polygon(plate, fill=PLATE if m < 0.5 else PLATE_LO, outline=EDGE)
        # single chevron visor slit (glows; dims as the plate lifts)
        vy = sh(fy0 + 9 * U); vh = max(0.6 * U, 2.6 * U * ph / (fy1 - fy0 + 3 * U))
        lit = EYE if face not in ("angry",) else (255, 120, 90)
        d.polygon([(fx0 + 0.5 * U, vy - vh), (hx, vy + vh * 0.6), (fx1 - 0.5 * U, vy - vh), (fx1 - 0.5 * U, vy + vh), (hx, vy + vh * 2.4), (fx0 + 0.5 * U, vy + vh)],
                  fill=lit + (int(255 * (1 - 0.6 * m)),))
        d.line((hx, sh(fy0 + 13 * U), hx, sh(fy1 - 2 * U)), fill=EDGE, width=max(1, int(0.9 * U)))  # centre seam
    # thought bubble
    if state == "think":
        p = _ease((t % 2.4) / 0.4)
        if p > 0:
            r = 9 * U * p; bx, by = 80 * U, 10 * U + oy
            d.ellipse((72 * U, 26 * U + oy, 76 * U, 30 * U + oy), fill=WHITE)
            d.ellipse((bx - r, by - r, bx + r, by + r), fill=WHITE)
            if p > 0.8: d.text((bx, by), "?", font=ImageFont.truetype(FONT, int(13 * U)), fill=(30, 34, 44), anchor="mm")
    if state == "celebrate":
        for k in range(5):
            a = t * 2 + k * 1.256; rr = 44 * U + 4 * U * math.sin(t * 5 + k)
            px, py = 50 * U + rr * math.cos(a), 45 * U + oy + rr * 0.8 * math.sin(a)
            s_ = 2.2 * U; d.ellipse((px - s_, py - s_, px + s_, py + s_), fill=accent + (220,))
    return img.resize((size, int(size * 1.25)), Image.LANCZOS)


def paste(base, t, state, x, y, size=220, talk=0.0, accent=CORE, face=None, mask=0.0, fly=0.0):
    sp = sprite(t, state, talk, size, accent, face, mask, fly); base.paste(sp, (int(x), int(y)), sp)


def head_top(size):
    """Pixel offset of the helmet crest from the sprite's top-left (for drawing the thought trail)."""
    return size * 0.0, size * 0.04
