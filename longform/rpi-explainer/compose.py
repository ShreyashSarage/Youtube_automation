# Raspberry Pi explainer: fully animated long video (1920x1080, 30 fps) with the fox narrator.
# Each segment of narration.json has a scene below; elements appear when the narration reaches the
# word that introduces them (KW needles). Every spec on screen is from the official
# Raspberry Pi documentation (github.com/raspberrypi/documentation: processors, sbcs, zero, power-supplies, RP1, microcontrollers).
# Usage: python3 compose.py [--still T ...] [--sheet]
import json, math, os, subprocess, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.abspath("../../pipeline"))
import mascot_fox as FOX
from timeline import load

W, H, FPS = 1920, 1080, 30
SEGS, TOTAL = load(); TALK = json.load(open("build/talk.json")); SEG = {s["id"]: s for s in SEGS}
BG, PANEL, PANEL2, LINE, TXT, DIM = (13, 15, 21), (24, 27, 36), (31, 35, 46), (52, 58, 74), (236, 238, 244), (150, 156, 172)
BLUE, ORANGE, GREEN, RED, PURPLE, TEAL, GOLD = (79, 134, 247), (240, 140, 60), (88, 196, 120), (232, 84, 84), (160, 122, 240), (60, 190, 200), (226, 186, 92)
FK = "/usr/share/fonts/opentype/inter/Inter-Black.otf"; FB = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FS = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"; FR = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
FE = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
CX0, CX1 = 70, 1480; CXM = (CX0 + CX1) // 2          # content area (the fox stands to the right)
_F, _E = {}, {}
def font(p, s):
    if (p, s) not in _F: _F[p, s] = ImageFont.truetype(p, int(s))
    return _F[p, s]
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(x): x = clamp(x); return x * x * (3 - 2 * x)
def eout(x): x = clamp(x); return 1 - (1 - x) ** 3
def mix(c, p, base=BG): return tuple(int(base[i] + (c[i] - base[i]) * clamp(p)) for i in range(3))
def emoji(ch, size):
    if (ch, size) not in _E:
        im = Image.new("RGBA", (160, 160)); ImageDraw.Draw(im).text((0, 0), ch, font=font(FE, 109), embedded_color=True)
        im = im.crop(im.getbbox()); r = size / max(im.size); _E[ch, size] = im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))), Image.LANCZOS)
    return _E[ch, size]
def put_emoji(img, ch, cx, cy, size, p=1.0):
    if p <= 0: return
    e = emoji(ch, size)
    if p < 1: e = e.copy(); e.putalpha(e.getchannel("A").point(lambda a: int(a * p)))
    img.paste(e, (int(cx - e.width / 2), int(cy - e.height / 2)), e)

# ---- word timing: when does the narration reach a needle? ----
def kw(sid, needle):
    s = SEG[sid]; say = s["say"]; i = say.lower().find(needle.lower())
    if i < 0: raise SystemExit(f"needle not found in {sid}: {needle!r}")
    words = say.split(); wts = np.cumsum([len(w) + 2 for w in words]); wts = wts / wts[-1]
    idx = len(say[:i].split()); frac = wts[idx - 1] if idx > 0 else 0.0
    return s["t0"] + frac * (s["t1"] - s["t0"])
def app(t, sid, needle, dur=0.5): return eout((t - kw(sid, needle)) / dur)

# ---- shared drawing helpers ----
def text(d, xy, s, f, col, anchor="la"): d.text(xy, s, font=f, fill=col, anchor=anchor)
def card(d, box, p, col=LINE, fill=PANEL, r=18, w=3):
    if p <= 0: return
    d.rounded_rectangle(box, r, fill=mix(fill, p), outline=mix(col, p), width=w)
def chip(d, cx, cy, sz, label="ESP32", p=1.0, glow=None, dim=0.0, sub=None):
    if p <= 0: return
    s = sz * (0.85 + 0.15 * p); h = s / 2; n = 9; pin = s * 0.06
    body = mix((34, 37, 46), p * (1 - 0.45 * dim)); gold = mix(GOLD, p * (1 - 0.5 * dim))
    for k in range(n):
        o = -h + s * (k + 1) / (n + 1)
        d.rectangle((cx + o - pin / 2, cy - h - pin * 1.6, cx + o + pin / 2, cy - h), fill=gold)
        d.rectangle((cx + o - pin / 2, cy + h, cx + o + pin / 2, cy + h + pin * 1.6), fill=gold)
        d.rectangle((cx - h - pin * 1.6, cy + o - pin / 2, cx - h, cy + o + pin / 2), fill=gold)
        d.rectangle((cx + h, cy + o - pin / 2, cx + h + pin * 1.6, cy + o + pin / 2), fill=gold)
    if glow: d.rounded_rectangle((cx - h - 14, cy - h - 14, cx + h + 14, cy + h + 14), int(s * 0.1), outline=mix(glow, p), width=4)
    d.rounded_rectangle((cx - h, cy - h, cx + h, cy + h), int(s * 0.07), fill=body, outline=mix((70, 76, 92), p), width=3)
    d.ellipse((cx - h + s * 0.08, cy - h + s * 0.08, cx - h + s * 0.14, cy - h + s * 0.14), fill=mix((70, 76, 92), p))
    text(d, (cx, cy - (s * 0.06 if sub else 0)), label, font(FK, s * 0.17), mix(TXT, p * (1 - 0.5 * dim)), "mm")
    if sub: text(d, (cx, cy + s * 0.14), sub, font(FS, s * 0.075), mix(DIM, p), "mm")
def waves(d, cx, cy, t, col, p=1.0, r0=60, n=3, spread=200, start=-35, end=35):
    for k in range(n):
        ph = ((t * 0.9 + k / n) % 1.0); r = r0 + ph * spread; a = p * (1 - ph)
        d.arc((cx - r, cy - r, cx + r, cy + r), start, end, fill=mix(col, a), width=6)
def flow_dots(d, pts, t, col, p=1.0, n=5, speed=0.5, r=7):
    """Dots travelling along a polyline."""
    if p <= 0: return
    L = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]; tot = sum(L)
    for k in range(n):
        u = ((t * speed + k / n) % 1.0) * tot
        for i, l in enumerate(L):
            if u <= l:
                x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * u / l; y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * u / l
                d.ellipse((x - r, y - r, x + r, y + r), fill=mix(col, p)); break
            u -= l
def wrap(d, s, f, w):
    out, cur = [], ""
    for word in s.split():
        if cur and d.textlength(cur + " " + word, font=f) > w: out.append(cur); cur = word
        else: cur = (cur + " " + word).strip()
    return out + [cur]


# ---- Raspberry Pi drawing helpers ----
PCB, PCB2, SILVER, BLACKP = (22, 110, 64), (30, 130, 78), (176, 182, 192), (26, 26, 30)
def pcb(d, box, p, r=22):
    if p <= 0: return
    x0, y0, x1, y1 = box; d.rounded_rectangle(box, r, fill=mix(PCB, p), outline=mix(PCB2, p), width=3)
    for (cx, cy) in ((x0 + 22, y0 + 22), (x1 - 22, y0 + 22), (x0 + 22, y1 - 22), (x1 - 22, y1 - 22)):
        d.ellipse((cx - 11, cy - 11, cx + 11, cy + 11), fill=mix(GOLD, p)); d.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=mix(BG, p))
def soc(d, cx, cy, s, label, p, sub=None, glow=None, col=(48, 50, 58)):
    if p <= 0: return
    h = s / 2
    if glow: d.rounded_rectangle((cx - h - 12, cy - h - 12, cx + h + 12, cy + h + 12), 14, outline=mix(glow, p), width=5)
    d.rounded_rectangle((cx - h, cy - h, cx + h, cy + h), 8, fill=mix(col, p), outline=mix((120, 124, 134), p), width=3)
    text(d, (cx, cy - (s * 0.09 if sub else 0)), label, font(FK, s * 0.17), mix(TXT, p), "mm")
    if sub: text(d, (cx, cy + s * 0.14), sub, font(FS, s * 0.09), mix(DIM, p), "mm")
def header40(d, x0, y0, pitch, p, hot=None, t=0.0):
    """2 x 20 GPIO header. hot = set of pin indices (0-39) to pulse."""
    PWR5, PWR3, GND = {1, 3}, {0, 16}, {5, 8, 13, 19, 24, 29, 33, 38}
    for i in range(40):
        r, c = i % 2, i // 2; x = x0 + c * pitch; y = y0 + (1 - r) * pitch
        col = RED if i in PWR5 else ORANGE if i in PWR3 else (90, 94, 104) if i in GND else GREEN
        if hot and i in hot: col = mix(GOLD, 0.6 + 0.4 * math.sin(t * 6 + i), col)
        d.rectangle((x - pitch * 0.42, y - pitch * 0.42, x + pitch * 0.42, y + pitch * 0.42), fill=mix(BLACKP, p))
        d.ellipse((x - pitch * 0.24, y - pitch * 0.24, x + pitch * 0.24, y + pitch * 0.24), fill=mix(col, p))
def pi5(d, X0, Y0, S, p, t=0.0, rp1_glow=None, labels=False):
    """Top view of a Raspberry Pi 5 (85 x 56 mm) at S px per mm; returns a dict of part centres."""
    W_, H_ = 85 * S, 56 * S; X1, Y1 = X0 + W_, Y0 + H_
    pcb(d, (X0, Y0, X1, Y1), p)
    if p <= 0: return {}
    m = lambda x, y: (X0 + x * S, Y0 + y * S)
    header40(d, X0 + 8 * S, Y0 + 3.2 * S, 2.54 * S * 0.98, p)
    pts = {}
    cx, cy = m(30, 30); soc(d, cx, cy, 15 * S, "BCM2712", p); pts["soc"] = (cx, cy)
    rx, ry = m(52, 34); soc(d, rx, ry, 9 * S, "RP1", p, glow=rp1_glow); pts["rp1"] = (rx, ry)
    d.rounded_rectangle((X0 + 13 * S, Y0 + 22 * S, X0 + 23 * S, Y0 + 38 * S), 4, fill=mix(BLACKP, p))
    pts["ram"] = m(18, 30); text(d, pts["ram"], "RAM", font(FB, 3 * S), mix(DIM, p), "mm")
    # right edge: USB 3 (blue), USB 2 (black), Ethernet (silver)
    ex = X1 + 2 * S
    for i, (lab, col, y) in enumerate((("eth", SILVER, 10), ("usb2", BLACKP, 29), ("usb3", (40, 90, 200), 46))):
        y0_ = Y0 + (y - 7) * S; d.rounded_rectangle((X1 - 18 * S, y0_, ex, y0_ + 14 * S), 4, fill=mix(SILVER if lab == "eth" else (150, 154, 164), p))
        if lab != "eth":
            for k in range(2): d.rectangle((X1 - 15 * S, y0_ + (2 + k * 6) * S, ex - 2 * S, y0_ + (5 + k * 6) * S), fill=mix(col, p))
        pts[lab] = (X1 - 8 * S, y0_ + 7 * S)
    # bottom edge: USB-C power, 2x micro HDMI, power button
    for lab, x, w in (("usbc", 11, 9), ("hdmi0", 26, 7), ("hdmi1", 39.5, 7)):
        d.rounded_rectangle((X0 + (x - w / 2) * S, Y1 - 6 * S, X0 + (x + w / 2) * S, Y1 + 1.5 * S), 3, fill=mix(SILVER, p)); pts[lab] = m(x, 53)
    d.ellipse((X0 + 1 * S, Y1 - 9 * S, X0 + 4.5 * S, Y1 - 5.5 * S), fill=mix((220, 220, 224), p)); pts["btn"] = m(2.7, 47.3)
    for k, lab in enumerate(("csi0", "csi1")):
        d.rectangle((X0 + (46 + k * 8) * S, Y1 - 9 * S, X0 + (52 + k * 8) * S, Y1 - 6.5 * S), fill=mix((230, 230, 232), p)); pts[lab] = m(49 + k * 8, 48)
    d.rectangle((X0 + 0.5 * S, Y0 + 20 * S, X0 + 3 * S, Y0 + 32 * S), fill=mix((230, 230, 232), p)); pts["pcie"] = m(1.7, 26)
    pts["gpio"] = m(32, 5.7); pts["sd"] = m(4, 30)
    return pts
def label_at(d, p, anchor, pos, lab, col=ORANGE, f=None):
    if p <= 0: return
    f = f or font(FB, 26); (ax, ay), (lx, ly) = anchor, pos; tw = d.textlength(lab, font=f)
    d.line((ax, ay, lx, ly), fill=mix(col, p), width=3); d.ellipse((ax - 6, ay - 6, ax + 6, ay + 6), fill=mix(col, p))
    d.rounded_rectangle((lx - tw / 2 - 14, ly - 22, lx + tw / 2 + 14, ly + 22), 11, fill=mix(PANEL, p), outline=mix(col, p), width=2)
    text(d, (lx, ly), lab, f, mix(TXT, p), "mm")

# ---- scenes ----
HEAD = {"intro": ("WELCOME", "Raspberry Pi, explained"), "what": ("BASICS", "What is a Raspberry Pi?"), "board": ("BASICS", "A tour of the Raspberry Pi 5"),
        "arch": ("ARCHITECTURE", "Inside the BCM2712"), "storage": ("ARCHITECTURE", "Where your files live"), "gpio": ("ARCHITECTURE", "The 40 GPIO pins"),
        "power": ("ARCHITECTURE", "Power"), "history": ("MODELS", "Every generation, 2012 → today"), "family": ("MODELS", "The Raspberry Pi family"),
        "family2": ("MODELS", "Compute Modules and Pico"), "table": ("MODELS", "Side by side"), "pick": ("MODELS", "Which one should you buy?"),
        "uses": ("USE CASES", "What people build with it"), "pros": ("PROS & CONS", "The pros"), "cons": ("PROS & CONS", "The cons"),
        "answer": ("THE RIDDLE", "Why does a fast chip need a helper?"), "outro": ("NEXT", "What's coming")}

def s_hook(img, d, t):
    s = SEG["hook"]; p0 = eout((t - s["t0"] + 0.3) / 0.8)
    t2, trid = kw("hook", "second chip"), kw("hook", "riddle"); glow = ease((t - t2) / 0.6)
    pts = pi5(d, 110, 220, 10.5, p0, t, rp1_glow=mix(GOLD, glow * (0.6 + 0.4 * math.sin(t * 5))) if glow > 0 else None)
    q = app(t, "hook", "credit card")
    if q > 0: text(d, (1250, 720), "85 × 56 mm, a full computer", font(FS, 30), mix(DIM, q), "mm")
    q = app(t, "hook", "four cores")
    if q > 0: label_at(d, q, pts["soc"], (1250, 330), "4 cores · 2.4 GHz", BLUE, font(FB, 34))
    if glow > 0:
        label_at(d, glow, pts["rp1"], (1250, 520), "a second chip?", GOLD, font(FB, 34))
        put_emoji(img, "🤔", 1250, 620, 80, glow)
    pr = eout((t - trid) / 0.6)
    if pr > 0:
        y = 900 - 40 * pr; card(d, (110, y - 55, 1460, y + 55), pr, PURPLE, (30, 24, 48)); put_emoji(img, "🧩", 165, y, 58, pr)
        text(d, (215, y), "Riddle: why would a processor this fast need a helper chip?", font(FB, 34), mix(TXT, pr), "lm")

def s_intro(img, d, t):
    p = eout((t - SEG["intro"]["t0"] + 0.3) / 0.7)
    pi5(d, 120, 300, 5.2, p)
    text(d, (620, 300), "Raspberry Pi", font(FK, 104), mix(TXT, p)); text(d, (625, 430), "explained", font(FB, 56), mix(RED, p))
    items = [("what it is", "🔎", "What it is"), ("inside", "🧠", "What's inside"), ("every generation", "📅", "Every generation"),
             ("families", "🧬", "The families"), ("people build", "🛠️", "What people build"), ("pros and cons", "⚖️", "Pros and cons")]
    for i, (nd, em, lab) in enumerate(items):
        q = app(t, "intro", nd); x = 110 + i * 225; y = 640
        card(d, (x, y + 20 * (1 - q), x + 210, y + 150 + 20 * (1 - q)), q, RED if i == 0 else LINE)
        put_emoji(img, em, x + 105, y + 50 + 20 * (1 - q), 50, q); text(d, (x + 105, y + 115 + 20 * (1 - q)), lab, font(FB, 23), mix(TXT, q), "mm")
    q = app(t, "intro", "official documentation")
    if q > 0: put_emoji(img, "📄", 130, 860, 40, q); text(d, (165, 860), "Every number: Raspberry Pi's official documentation", font(FS, 30), mix(GREEN, q), "lm")

def s_what(img, d, t):
    q1 = app(t, "what", "single board computer")
    text(d, (CX0, 205), "A single-board computer: a whole computer on one board", font(FB, 36), mix(TXT, q1))
    parts = [("system on a chip", "🧠", "System on a chip"), ("memory", "💾", "Memory"), ("input and output pins", "📍", "I/O pins"), ("ports", "🔌", "Ports")]
    for i, (nd, em, lab) in enumerate(parts):
        q = app(t, "what", nd); y = 290 + i * 100
        card(d, (CX0, y, CX0 + 360, y + 82), q); put_emoji(img, em, CX0 + 45, y + 41, 44, q); text(d, (CX0 + 90, y + 41), lab, font(FB, 28), mix(TXT, q), "lm")
    # OS stack
    qo = app(t, "what", "full operating system")
    if qo > 0:
        X = 560; card(d, (X, 640, X + 420, 720), qo, GREEN, (20, 40, 28)); text(d, (X + 210, 680), "Linux · Raspberry Pi OS", font(FB, 28), mix(TXT, qo), "mm")
        for i, (nd, lab) in enumerate((("desktop", "🖥️ Desktop"), ("web browser", "🌐 Browser"), ("thousands of apps", "🧩 Apps"))):
            q = app(t, "what", nd); x = X + i * 142
            card(d, (x, 540, x + 134, 620), q, BLUE); text(d, (x + 67, 580), lab.split(" ", 1)[1], font(FB, 24), mix(TXT, q), "mm"); put_emoji(img, lab.split(" ")[0], x + 67, 515, 40, q)
        text(d, (X + 210, 750), "the Pi runs a whole OS", font(FS, 26), mix(GREEN, qo), "mm")
    qe = app(t, "what", "E S P thirty two in my last")
    if qe > 0:
        X = 1060; card(d, (X, 540, X + 400, 720), qe, ORANGE, (44, 30, 18)); put_emoji(img, "📟", X + 60, 600, 56, qe)
        text(d, (X + 115, 590), "ESP32", font(FK, 36), mix(TXT, qe), "lm"); text(d, (X + 115, 640), "runs one program", font(FS, 26), mix(ORANGE, qe), "lm")
        text(d, (X + 200, 750), "a microcontroller", font(FS, 26), mix(ORANGE, qe), "mm")
    qa = app(t, "what", "just one app")
    if qa > 0: d.rounded_rectangle((560 + 284, 540, 560 + 418, 620), 16, outline=mix(GOLD, qa), width=5); text(d, (560 + 351, 470), "your code", font(FB, 22), mix(GOLD, qa), "mm")

def s_board(img, d, t):
    p0 = eout((t - SEG["board"]["t0"] + 0.3) / 0.6); X0, Y0, S = 300, 280, 10.5
    pts = pi5(d, X0, Y0, S, p0, t)
    if not pts: return
    q = app(t, "board", "eighty five")
    if q > 0: text(d, (X0 + 85 * S / 2, Y0 - 40), "85 mm", font(FB, 26), mix(DIM, q), "mm"); text(d, (X0 - 50, Y0 + 28 * S), "56", font(FB, 26), mix(DIM, q), "mm")
    L = [("blue U S B three", "usb3", (1330, 820), "2 × USB 3", BLUE), ("black U S B two", "usb2", (1330, 530), "2 × USB 2", DIM),
         ("gigabit Ethernet", "eth", (1330, 250), "Gigabit Ethernet", SILVER), ("micro H D M I", "hdmi0", (560, 900), "2 × micro-HDMI · two 4K60 screens", ORANGE),
         ("U S B C port", "usbc", (200, 840), "USB-C power", RED), ("power button", "btn", (130, 760), "power button", RED),
         ("cameras or displays", "csi1", (870, 830), "2 × camera/display", PURPLE), ("P C I express", "pcie", (130, 470), "PCIe", TEAL),
         ("forty G P I O", "gpio", (1080, 200), "40 GPIO pins", GREEN), ("micro S D card", "sd", (215, 380), "microSD (underneath)", GOLD)]
    for nd, key, pos, lab, col in L: label_at(d, app(t, "board", nd), pts[key], pos, lab, col)

ARCH = [("four Arm", "cpu", (90, 240, 700, 560), BLUE), ("L three", "l3", (90, 580, 700, 660), BLUE), ("VideoCore", "gpu", (740, 240, 1150, 460), PURPLE),
        ("two 4K screens", "disp", (740, 480, 1150, 660), PURPLE), ("L P D D R", "mem", (1190, 240, 1460, 660), GOLD)]
def s_arch(img, d, t):
    pf = eout((t - SEG["arch"]["t0"] + 0.2) / 0.6)
    d.rounded_rectangle((60, 200, 1480, 700), 26, outline=mix(LINE, pf), width=3); text(d, (80, 180), "BCM2712 · 16 nm", font(FB, 24), mix(DIM, pf))
    for nd, key, (x0, y0, x1, y1), col in ARCH:
        p = app(t, "arch", nd)
        if p <= 0: continue
        d.rounded_rectangle((x0, y0, x1, y1), 16, fill=mix((col[0] // 5 + 14, col[1] // 5 + 14, col[2] // 5 + 18), p), outline=mix(col, p), width=3)
        cx = (x0 + x1) / 2
        if key == "cpu":
            text(d, (cx, y0 + 34), "4 × Arm Cortex-A76 · up to 2.4 GHz", font(FK, 30), mix(TXT, p), "mm")
            ql2 = app(t, "arch", "L two")
            for k in range(4):
                bx = x0 + 22 + k * 147; act = 0.5 + 0.5 * abs(math.sin(t * (2.3 + k)))
                d.rounded_rectangle((bx, y0 + 80, bx + 135, y0 + 300), 12, fill=mix(PANEL2, p), outline=mix(BLUE, p), width=2)
                text(d, (bx + 67, y0 + 120), f"Core {k}", font(FB, 26), mix(TXT, p), "mm")
                d.rounded_rectangle((bx + 15, y0 + 150, bx + 120, y0 + 166), 8, fill=mix(PANEL, p)); d.rounded_rectangle((bx + 15, y0 + 150, bx + 15 + 105 * act, y0 + 166), 8, fill=mix(BLUE, p))
                if ql2 > 0:
                    d.rounded_rectangle((bx + 12, y0 + 200, bx + 123, y0 + 285), 10, fill=mix((30, 46, 80), ql2), outline=mix(TEAL, ql2), width=2)
                    text(d, (bx + 67, y0 + 228), "L2", font(FB, 24), mix(TEAL, ql2), "mm"); text(d, (bx + 67, y0 + 262), "512 KB", font(FS, 22), mix(TXT, ql2), "mm")
        elif key == "l3": text(d, (cx, (y0 + y1) / 2), "shared L3 cache · 2 MB", font(FB, 30), mix(TXT, p), "mm")
        elif key == "gpu":
            text(d, (cx, y0 + 50), "VideoCore VII GPU", font(FK, 32), mix(TXT, p), "mm"); text(d, (cx, y0 + 105), "OpenGL ES 3.1 · Vulkan 1.3", font(FS, 26), mix(PURPLE, p), "mm")
            put_emoji(img, "🎮", cx, y0 + 165, 50, p)
        elif key == "disp":
            text(d, (cx, y0 + 50), "Display pipeline", font(FK, 30), mix(TXT, p), "mm"); text(d, (cx, y0 + 100), "dual 4K at 60 Hz", font(FS, 26), mix(PURPLE, p), "mm")
            for k in range(2): d.rounded_rectangle((cx - 120 + k * 130, y0 + 125, cx - 10 + k * 130, y0 + 165), 6, fill=mix((40, 44, 60), p), outline=mix(PURPLE, p), width=2)
        elif key == "mem":
            text(d, (cx, y0 + 50), "Memory", font(FK, 32), mix(TXT, p), "mm"); text(d, (cx, y0 + 100), "LPDDR4X", font(FB, 28), mix(GOLD, p), "mm")
            qs = app(t, "arch", "sixteen gigabytes")
            text(d, (cx, y0 + 170), "up to 16 GB", font(FK, 34), mix(TXT, qs), "mm")
            qb = app(t, "arch", "seventeen gigabytes")
            text(d, (cx, y0 + 250), "17 GB/s", font(FK, 40), mix(GOLD, qb), "mm"); text(d, (cx, y0 + 295), "bandwidth", font(FS, 24), mix(DIM, qb), "mm")
            if qb > 0: flow_dots(d, [(x0, 680), (700, 680)], t, GOLD, qb, n=4, speed=1.2, r=7)
    q = app(t, "arch", "two to three times")
    if q > 0:
        d.rounded_rectangle((420, 735, 1120, 815), 40, fill=mix(GREEN, q)); text(d, (770, 775), "2–3× the performance of a Pi 4", font(FK, 38), mix((10, 30, 16), q, GREEN), "mm")
    text(d, (CX0, 860), "Source: Raspberry Pi documentation, BCM2712 processor page", font(FR, 22), mix(DIM, pf))

def s_storage(img, d, t):
    q = app(t, "storage", "micro S D card")
    if q > 0:
        x, y = 230, 470; d.polygon([(x - 80, y - 110), (x + 50, y - 110), (x + 80, y - 80), (x + 80, y + 110), (x - 80, y + 110)], fill=mix((40, 44, 56), q), outline=mix(GOLD, q))
        for k in range(8): d.rectangle((x - 60 + k * 16, y - 100, x - 50 + k * 16, y - 70), fill=mix(GOLD, q))
        text(d, (x, y + 10), "microSD", font(FK, 30), mix(TXT, q), "mm"); text(d, (x, y + 55), "OS + your files", font(FS, 22), mix(DIM, q), "mm")
    qs = app(t, "storage", "different computer")
    if qs > 0:
        sw = (t * 0.6) % 1; text(d, (230, 640), "swap card → swap computer", font(FB, 26), mix(GOLD, qs), "mm"); put_emoji(img, "🔁", 230, 700, 50, qs)
    qp = app(t, "storage", "connector adds")
    if qp > 0:
        pi5(d, 470, 330, 5.4, qp); text(d, (700, 300), "Pi 5", font(FB, 28), mix(TXT, qp), "mm")
        d.line([(470 + 1.7 * 5.4, 330 + 26 * 5.4), (470 - 30, 330 + 26 * 5.4), (470 - 30, 720), (920, 720)], fill=mix(TEAL, qp), width=6)
        text(d, (690, 750), "PCIe ribbon cable", font(FB, 26), mix(TEAL, qp), "mm"); flow_dots(d, [(470 - 30, 720), (920, 720)], t, TEAL, qp, n=3, speed=1.0, r=7)
    qn = app(t, "storage", "N V M E")
    if qn > 0:
        card(d, (930, 620, 1460, 820), qn, TEAL); text(d, (1195, 655), "M.2 HAT + NVMe SSD", font(FK, 32), mix(TXT, qn), "mm")
        d.rounded_rectangle((990, 690, 1400, 760), 8, fill=mix((30, 34, 40), qn), outline=mix(SILVER, qn), width=2)
        for k in range(4): d.rectangle((1020 + k * 90, 705, 1090 + k * 90, 745), fill=mix((60, 64, 74), qn))
        text(d, (1195, 790), "much faster than microSD", font(FS, 24), mix(TEAL, qn), "mm")
    qa = app(t, "storage", "A I accelerator")
    if qa > 0: card(d, (930, 420, 1460, 580), qa, PURPLE); put_emoji(img, "🧠", 1010, 500, 60, qa); text(d, (1070, 480), "or an AI accelerator", font(FB, 30), mix(TXT, qa), "lm"); text(d, (1070, 525), "on the same connector", font(FS, 24), mix(PURPLE, qa), "lm")

def s_gpio(img, d, t):
    p0 = eout((t - SEG["gpio"]["t0"] + 0.3) / 0.6); X0, Y0, P = 120, 260, 64
    hot = set()
    if t > kw("gpio", "general purpose pins"): hot = {i for i in range(40) if i not in {0, 1, 3, 5, 8, 13, 16, 19, 24, 29, 33, 38}}
    d.rounded_rectangle((X0 - 50, Y0 - 50, X0 + 19 * P + 50, Y0 + P + 50), 16, fill=mix(PCB, p0))
    header40(d, X0, Y0, P, p0, hot, t)
    leg = [("power pins", "5 V / 3.3 V power", RED), ("ground pins", "ground", (120, 124, 134)), ("general purpose pins", "GPIO: your code controls these", GREEN)]
    for i, (nd, lab, col) in enumerate(leg):
        q = app(t, "gpio", nd); x = X0 + i * 420; d.ellipse((x - 12, 440 - 12, x + 12, 440 + 12), fill=mix(col, q)); text(d, (x + 25, 440), lab, font(FB, 28), mix(TXT, q), "lm")
    funcs = [("blink L E Ds", "💡", "LEDs"), ("read buttons", "🔘", "buttons"), ("I two C", "🌡️", "sensors · I²C · SPI"), ("P W M", "⚙️", "motors · PWM")]
    for i, (nd, em, lab) in enumerate(funcs):
        q = app(t, "gpio", nd); x = CX0 + i * 355
        card(d, (x, 510, x + 335, 600), q); put_emoji(img, em, x + 45, 555, 44, q); text(d, (x + 85, 555), lab, font(FB, 25), mix(TXT, q), "lm")
    qw = app(t, "gpio", "three point three volts")
    if qw > 0:
        card(d, (CX0, 650, 1470, 820), qw, RED, (48, 20, 24)); put_emoji(img, "⚡", CX0 + 70, 735, 80, qw)
        text(d, (CX0 + 140, 700), "GPIO pins are 3.3 V and NOT 5 V tolerant", font(FK, 38), mix(TXT, qw), "lm")
        qd = app(t, "gpio", "permanently damage")
        text(d, (CX0 + 140, 765), "5 V on a GPIO pin can permanently damage the chip", font(FB, 28), mix(RED, qd), "lm")

POWER = [("Pi Zero uses", "Pi Zero", 100, GREEN), ("Pi three B", "Pi 3B", 400, GOLD), ("Pi four B", "Pi 4B", 600, ORANGE), ("Pi five, about eight", "Pi 5", 800, RED)]
def s_power(img, d, t):
    p0 = eout((t - SEG["power"]["t0"] + 0.3) / 0.6); X0, X1 = 330, 1100
    q = app(t, "power", "five point one volts")
    if q > 0: d.rounded_rectangle((CX0, 190, CX0 + 520, 250), 30, fill=mix((50, 36, 20), q)); text(d, (CX0 + 260, 220), "every Pi: 5.1 V supply", font(FB, 28), mix(ORANGE, q), "mm")
    text(d, (X0, 285), "typical bare-board current", font(FS, 24), mix(DIM, p0))
    for i, (nd, lab, mA, col) in enumerate(POWER):
        p = app(t, "power", nd, 0.9); y = 320 + i * 105
        if p <= 0: continue
        text(d, (X0 - 25, y + 40), lab, font(FB, 32), mix(TXT, p), "rm"); L = (X1 - X0) * mA / 800 * eout(p)
        d.rounded_rectangle((X0, y + 12, X0 + max(20, L), y + 68), 12, fill=mix(col, p)); text(d, (X0 + L + 18, y + 40), f"{mA} mA", font(FK, 32), mix(col, p), "lm")
    q = app(t, "power", "five amps")
    if q > 0:
        card(d, (1130, 290, 1470, 620), q, RED); put_emoji(img, "🔌", 1300, 350, 64, q)
        text(d, (1300, 430), "Pi 5 supply", font(FB, 28), mix(DIM, q), "mm"); text(d, (1300, 480), "5 A · 27 W", font(FK, 40), mix(TXT, q), "mm")
        q2 = app(t, "power", "weaker three amp")
        text(d, (1300, 545), "on a 3 A supply:", font(FS, 23), mix(ORANGE, q2), "mm"); text(d, (1300, 580), "USB limited to 600 mA", font(FB, 23), mix(ORANGE, q2), "mm")
    q = app(t, "power", "ten microamps")
    if q > 0:
        card(d, (CX0, 760, 1470, 850), q, TEAL); text(d, (CX0 + 30, 805), "ESP32 in deep sleep: 0.01 mA  ·  Raspberry Pi: a computer that stays on", font(FB, 28), mix(TXT, q), "lm")
    text(d, (CX0, 880), "Source: Raspberry Pi documentation, Power supply: typical power requirements", font(FR, 22), mix(DIM, p0))

GENS = [("In twenty twelve", "2012", "Pi 1 B", "1 core · 700 MHz", "256 MB"), ("B plus brought", "2014", "Pi 1 B+", "40-pin GPIO header", "512 MB"),
        ("Pi two went", "2015", "Pi 2 B", "4 cores · 900 MHz", "1 GB"), ("Pi three went", "2016", "Pi 3 B", "64-bit · Wi-Fi + Bluetooth", "1 GB"),
        ("three B plus pushed", "2018", "Pi 3 B+", "1.4 GHz", "1 GB"), ("twenty nineteen", "2019", "Pi 4 B", "USB 3 · two screens", "up to 8 GB"),
        ("twenty twenty three", "2023", "Pi 5", "2.4 GHz · RP1", "up to 16 GB")]
def s_history(img, d, t):
    p0 = eout((t - SEG["history"]["t0"] + 0.3) / 0.6); Y = 520; X0, X1 = 130, 1420
    d.line((X0, Y, X0 + (X1 - X0) * p0, Y), fill=mix(LINE, p0), width=6)
    last = max([i for i, g in enumerate(GENS) if t >= kw("history", g[0])], default=-1)
    for i, (nd, yr, name, a, b) in enumerate(GENS):
        p = app(t, "history", nd); x = X0 + i * (X1 - X0) / 6
        if p <= 0: continue
        cur = i == last; col = RED if cur else GREEN
        d.ellipse((x - 16, Y - 16, x + 16, Y + 16), fill=mix(col, p)); text(d, (x, Y + 50), yr, font(FK, 32), mix(col, p), "mm")
        up = i % 2 == 0; y0 = (Y - 290 if up else Y + 90) + (20 * (1 - p) if up else -20 * (1 - p)); y1 = y0 + 190
        if not up: y0 += 20; y1 += 20
        card(d, (x - 105, y0, x + 105, y1), p, col if cur else LINE, (40, 26, 30) if cur else PANEL)
        d.line((x, y1 if up else y0, x, Y - 16 if up else Y + 75), fill=mix(col, p * 0.7), width=3)
        text(d, (x, y0 + 40), name, font(FK, 30), mix(TXT, p), "mm")
        for k, l in enumerate(wrap(d, a, font(FS, 21), 190)): text(d, (x, y0 + 90 + k * 28), l, font(FS, 21), mix(DIM, p), "mm")
        text(d, (x, y1 - 30), b, font(FB, 24), mix(GOLD, p), "mm")

FAM = [("Model B", "🖥️", "Model B", ["full size", "Ethernet + more USB"], RED), ("Model A", "📦", "Model A", ["smaller, cheaper", "no Ethernet"], RED),
       ("Zero line", "🪶", "Zero 2 W", ["65 × 30 mm · 4 cores", "Wi-Fi + Bluetooth (W)"], GREEN), ("keyboard computers", "⌨️", "400 · 500 · 500+", ["a Pi inside a keyboard", "500+: 256 GB SSD"], BLUE)]
def s_family(img, d, t):
    for i, (nd, em, name, lines, col) in enumerate(FAM):
        p = app(t, "family", nd); x0 = CX0 + i * 352; y0 = 260 + 25 * (1 - p)
        if p <= 0: continue
        card(d, (x0, y0, x0 + 335, y0 + 420), p, col); put_emoji(img, em, x0 + 167, y0 + 95, 100, p)
        text(d, (x0 + 167, y0 + 210), name, font(FK, 34 if len(name) < 12 else 28), mix(TXT, p), "mm")
        for k, l in enumerate(lines): text(d, (x0 + 167, y0 + 275 + k * 44), l, font(FS, 25), mix(col if k == 0 else DIM, p), "mm")
    q = app(t, "family", "W means")
    if q > 0: text(d, (CX0 + 704 + 167, 740), "W = wireless", font(FB, 28), mix(GREEN, q), "mm")

def s_family2(img, d, t):
    p = app(t, "family2", "Compute Modules")
    if p > 0:
        card(d, (CX0, 230, CX0 + 680, 760), p, TEAL); put_emoji(img, "🏭", CX0 + 600, 300, 70, p); text(d, (CX0 + 35, 300), "Compute Module", font(FK, 48), mix(TXT, p), "lm")
        for i, (nd, l) in enumerate((("no big connectors", "a Pi without the big connectors"), ("plug into a product", "plugs into your own product board"),
                                     ("digital signage", "signage · thin clients · automation"), ("eMMC", "built-in eMMC storage"))):
            q = app(t, "family2", nd); y = 410 + i * 80
            if q > 0: d.ellipse((CX0 + 38, y - 9, CX0 + 56, y + 9), fill=mix(TEAL, q)); text(d, (CX0 + 75, y), l, font(FB, 29), mix(TXT, q), "lm")
    p = app(t, "family2", "the Pico")
    if p > 0:
        x0 = CX0 + 720; card(d, (x0, 230, x0 + 680, 760), p, ORANGE, (44, 30, 18)); put_emoji(img, "🔬", x0 + 600, 300, 70, p); text(d, (x0 + 35, 300), "Pico", font(FK, 48), mix(TXT, p), "lm")
        q = app(t, "family2", "not a computer")
        if q > 0: d.rounded_rectangle((x0 + 35, 350, x0 + 520, 400), 25, fill=mix((70, 40, 20), q)); text(d, (x0 + 277, 375), "a microcontroller, like the ESP32", font(FB, 24), mix(ORANGE, q), "mm")
        for i, (nd, name, l1, l2) in enumerate((("R P twenty forty", "RP2040", "2 × Cortex-M0+ · 133 MHz", "264 KB SRAM"), ("R P twenty three fifty", "RP2350", "2 × Arm M33 or RISC-V cores", "520 KB SRAM"))):
            q = app(t, "family2", nd); y = 440 + i * 150
            if q <= 0: continue
            d.rounded_rectangle((x0 + 30, y, x0 + 650, y + 130), 14, fill=mix(PANEL2, q), outline=mix(ORANGE, q), width=2)
            text(d, (x0 + 55, y + 35), name, font(FK, 32), mix(TXT, q), "lm"); text(d, (x0 + 55, y + 78), l1, font(FS, 25), mix(ORANGE, q), "lm"); text(d, (x0 + 55, y + 110), l2, font(FS, 23), mix(DIM, q), "lm")

TABLE = [("Pi 1 B", "2012", "1× ARM11", "700 MHz", "256–512 MB", "500 mA"), ("Pi 2 B", "2015", "4× Cortex-A7", "900 MHz", "1 GB", "350 mA"),
         ("Pi 3 B", "2016", "4× Cortex-A53", "1.2 GHz", "1 GB", "400 mA"), ("Pi 3 B+", "2018", "4× Cortex-A53", "1.4 GHz", "1 GB", "500 mA"),
         ("Pi 4 B", "2019", "4× Cortex-A72", "1.8 GHz", "1–8 GB", "600 mA"), ("Pi 5", "2023", "4× Cortex-A76", "2.4 GHz", "1–16 GB", "800 mA"),
         ("Zero", "2015", "1× ARM11", "1 GHz", "512 MB", "100 mA"), ("Zero 2 W", "2021", "4× Cortex-A53", "1 GHz", "512 MB", "350 mA")]
COLS = [("Model", 70, 200), ("Year", 270, 120), ("CPU", 390, 300), ("Clock", 690, 190), ("RAM", 880, 240), ("Typical current", 1120, 300)]
def s_table(img, d, t):
    t0 = SEG["table"]["t0"]; Y0, RH = 215, 66
    hl = {3: kw("table", "clock speed"), 4: kw("table", "the memory"), 5: kw("table", "power column")}
    last = max([k for k, v in hl.items() if t >= v], default=None, key=lambda k: hl[k])
    for ci, (name, x, w) in enumerate(COLS):
        on = last == ci; hp = eout((t - hl.get(ci, 1e9)) / 0.5)
        if on: d.rounded_rectangle((x - 6, Y0 - 8, x + w - 10, Y0 + RH * 9 + 4), 12, fill=mix((38, 34, 22), hp), outline=mix(GOLD, hp), width=3)
        text(d, (x + 8, Y0 + 30), name, font(FB, 24), mix(GOLD if on else DIM, eout((t - t0 + 0.3) / 0.5)), "lm")
    for r, row in enumerate(TABLE):
        p = eout((t - t0 - 0.25 * r) / 0.5); y = Y0 + RH * (r + 1)
        if p <= 0: continue
        if r % 2 == 0: d.rectangle((CX0 - 6, y, 1480, y + RH), fill=mix((20, 23, 31), p))
        for ci, (name, x, w) in enumerate(COLS):
            v = row[ci]; col = RED if (ci == 0 and row[0] == "Pi 5") else GREEN if ci == 0 and "Zero" in row[0] else TXT
            if ci == 1: col = DIM
            if ci == 2: col = BLUE
            text(d, (x + 8, y + RH / 2), v, font(FB if ci in (0, 3) else FS, 26), mix(col, p), "lm")
    q = app(t, "table", "sixty four times")
    if q > 0: d.rounded_rectangle((900, Y0 + RH * 9 + 25, 1470, Y0 + RH * 9 + 85), 30, fill=mix(GOLD, q)); text(d, (1185, Y0 + RH * 9 + 55), "256 MB → 16 GB = 64× more", font(FK, 30), mix((30, 24, 10), q, GOLD), "mm")
    text(d, (CX0, Y0 + RH * 9 + 55), "Pi 4 B: 1.5 GHz on early boards · current = typical bare board", font(FR, 21), mix(DIM, eout((t - t0) / 0.5)), "lm")
    text(d, (1470, 170), "Source: Raspberry Pi documentation", font(FR, 22), mix(DIM, eout((t - t0) / 0.5)), "ra")

PICK = [("learn Linux", "🎓", "Desktop · learn Linux and code", "Pi 5 or 500"), ("home server", "🏠", "Home server, anything that needs speed", "Pi 5"),
        ("tiny camera", "📷", "Tiny camera or wearable", "Zero 2 W"), ("product to sell", "🏭", "A product you'll sell", "Compute Module"),
        ("blink lights on a battery", "🔋", "Sensors + lights on a battery", "Pico or ESP32")]
def s_pick(img, d, t):
    for i, (nd, em, need, pick) in enumerate(PICK):
        p = app(t, "pick", nd); y = 230 + i * 120
        if p <= 0: continue
        card(d, (CX0, y, 1010, y + 100), p); put_emoji(img, em, CX0 + 50, y + 50, 48, p); text(d, (CX0 + 100, y + 50), need, font(FB, 29), mix(TXT, p), "lm")
        q = eout((t - kw("pick", nd) - 0.7) / 0.5)
        if q > 0:
            d.line((1010, y + 50, 1080, y + 50), fill=mix(RED, q), width=4); d.polygon([(1080, y + 38), (1100, y + 50), (1080, y + 62)], fill=mix(RED, q))
            d.rounded_rectangle((1110, y + 10, 1470, y + 90), 40, fill=mix((60, 22, 28), q), outline=mix(RED, q), width=3); text(d, (1290, y + 50), pick, font(FK, 30), mix(TXT, q), "mm")

USES = [("digital signage", "📺", "Digital signage"), ("thin clients", "💻", "Thin clients"), ("process automation", "🏭", "Process automation"),
        ("cameras", "📷", "Cameras"), ("A I accelerators", "🧠", "AI accelerators")]
REAL = [("home servers", "🗄️", "home servers"), ("ad blockers", "🛡️", "network ad blockers"), ("media centers", "🎬", "media centers"),
        ("retro gaming", "🕹️", "retro game consoles"), ("robots", "🤖", "robots with cameras"), ("security cameras", "📹", "AI security cameras"),
        ("weather dashboards", "🌦️", "weather dashboards"), ("first computer", "👩‍💻", "a first computer to learn coding")]
def s_uses(img, d, t):
    q0 = app(t, "uses", "documentation itself")
    if q0 > 0: text(d, (CX0, 200), "Mentioned in the official documentation:", font(FB, 28), mix(DIM, q0))
    for i, (nd, em, lab) in enumerate(USES):
        p = app(t, "uses", nd); x0 = CX0 + i * 282
        if p <= 0: continue
        card(d, (x0, 250, x0 + 265, 400), p); put_emoji(img, em, x0 + 132, 300, 56, p); text(d, (x0 + 132, 365), lab, font(FB, 24), mix(TXT, p), "mm")
    q0 = app(t, "uses", "In practice")
    if q0 > 0: text(d, (CX0, 450), "In practice:", font(FB, 28), mix(RED, q0))
    for i, (nd, em, lab) in enumerate(REAL):
        p = app(t, "uses", nd); r, c = divmod(i, 2); x0 = CX0 + c * 705; y0 = 495 + r * 88
        if p <= 0: continue
        d.rounded_rectangle((x0, y0, x0 + 685, y0 + 72), 36, fill=mix((48, 24, 28), p), outline=mix(RED, p), width=2)
        put_emoji(img, em, x0 + 45, y0 + 36, 42, p); text(d, (x0 + 85, y0 + 36), lab, font(FB, 28), mix(TXT, p), "lm")

PROS = [("real computer", "A real computer", "full Linux, a desktop, thousands of free apps"), ("fast enough", "Fast", "2–3× faster than the Pi 4"),
        ("touch the real world", "GPIO pins", "your code can touch the real world"), ("model for every job", "A model for every job", "from the tiny Zero to the Compute Module"),
        ("boot from a fast", "Fast storage", "Pi 5 can boot from an NVMe SSD"), ("huge and official", "Great documentation", "huge, and official")]
CONS = [("needs real power", "Needs real power", "Pi 5 wants a 5 A supply, or USB gets limited"), ("gets warm", "Gets warm", "the Pi 5 has a dedicated fan header"),
        ("no analog inputs", "3.3 V GPIO, no analog inputs", "many sensors need an extra ADC chip"), ("shut it down properly", "It runs an OS", "shut it down properly · no µA sleep"),
        ("only H E V C", "Limited video decode", "Pi 5: only HEVC in hardware, H.264 in software")]
def s_pros(img, d, t): checklist(img, d, t, "pros", PROS, "✅", GREEN)
def s_cons(img, d, t): checklist(img, d, t, "cons", CONS, "⚠️", ORANGE)

def s_answer(img, d, t):
    p0 = eout((t - SEG["answer"]["t0"] + 0.3) / 0.6)
    # BCM2712 on the left
    card(d, (80, 300, 470, 700), p0, BLUE, (22, 30, 50)); text(d, (275, 340), "BCM2712", font(FK, 40), mix(TXT, p0), "mm")
    text(d, (275, 385), "main chip · computing", font(FS, 24), mix(BLUE, p0), "mm")
    for k in range(4):
        bx = 110 + (k % 2) * 175; by = 430 + (k // 2) * 125; act = 0.4 + 0.6 * abs(math.sin(t * (2 + k)))
        d.rounded_rectangle((bx, by, bx + 155, by + 105), 10, fill=mix(PANEL2, p0), outline=mix(BLUE, p0), width=2); text(d, (bx + 77, by + 38), "A76", font(FB, 26), mix(TXT, p0), "mm")
        d.rounded_rectangle((bx + 15, by + 68, bx + 140, by + 82), 7, fill=mix(PANEL, p0)); d.rounded_rectangle((bx + 15, by + 68, bx + 15 + 125 * act, by + 82), 7, fill=mix(BLUE, p0))
    q = app(t, "answer", "R P one, an I O controller")
    if q > 0:
        card(d, (690, 380, 960, 620), q, GOLD, (44, 38, 18)); text(d, (825, 455), "RP1", font(FK, 64), mix(TXT, q), "mm"); text(d, (825, 520), "I/O controller", font(FB, 24), mix(GOLD, q), "mm")
        text(d, (825, 560), "designed by Raspberry Pi", font(FS, 19), mix(DIM, q), "mm")
    qp = app(t, "answer", "four lane")
    if qp > 0:
        for k in range(4):
            y = 455 + k * 30; d.line((470, y, 690, y), fill=mix(TEAL, qp), width=5); flow_dots(d, [(470, y), (690, y)], t + k * 0.21, TEAL, qp, n=2, speed=1.1, r=6)
        text(d, (580, 420), "PCIe ×4", font(FB, 26), mix(TEAL, qp), "mm")
    IO = [("U S B ports", "USB 3 + USB 2", BLUE), ("Ethernet", "Ethernet", SILVER), ("G P I O pins", "GPIO pins", GREEN), ("camera and display", "camera + display", PURPLE)]
    for i, (nd, lab, col) in enumerate(IO):
        q = app(t, "answer", nd); y = 330 + i * 95
        if q <= 0: continue
        d.line((960, 500, 1110, y + 35), fill=mix(col, q), width=3); flow_dots(d, [(960, 500), (1110, y + 35)], t + i * 0.3, col, q, n=1, speed=0.8, r=6)
        card(d, (1110, y, 1460, y + 70), q, col); text(d, (1285, y + 35), lab, font(FB, 27), mix(TXT, q), "mm")
    for i, (nd, lab, em) in enumerate((("First, it moves", "I/O moves off the expensive main chip", "1️⃣"), ("both U S B three ports", "both USB 3 ports at full speed at once", "2️⃣"))):
        q = app(t, "answer", nd); y = 740 + i * 70
        if q <= 0: continue
        put_emoji(img, em, 120, y + 25, 44, q); text(d, (160, y + 25), lab, font(FB, 32), mix(TXT, q), "lm")
    text(d, (1470, 170), "Source: Raspberry Pi documentation, RP1 I/O controller", font(FR, 22), mix(DIM, app(t, "answer", "documentation gives")), "ra")

def s_outro(img, d, t):
    t1 = kw("outro", "build real projects")
    for i, (em, lab) in enumerate((("🗄️", "Home server"), ("📷", "AI camera"), ("🤖", "Robot brain"), ("🌦️", "Weather dashboard"))):
        p = eout((t - t1 - 0.35 * i) / 0.5); x0 = CX0 + i * 352
        if p <= 0: continue
        card(d, (x0, 230 + 20 * (1 - p), x0 + 330, 450 + 20 * (1 - p)), p, RED); put_emoji(img, em, x0 + 165, 310 + 20 * (1 - p), 80, p)
        text(d, (x0 + 165, 405 + 20 * (1 - p)), lab, font(FB, 30), mix(TXT, p), "mm")
    q = app(t, "outro", "wired up")
    if q > 0: text(d, (CXM, 510), "wired up · coded · tested on real hardware", font(FS, 30), mix(RED, q), "mm")
    q = app(t, "outro", "Which Raspberry Pi")
    if q > 0: card(d, (CXM - 470, 580, CXM + 470, 690), q, PURPLE, (30, 24, 48)); put_emoji(img, "💬", CXM - 410, 635, 50, q); text(d, (CXM + 30, 635), "Which Raspberry Pi do you own?", font(FK, 40), mix(TXT, q), "mm")
    q = app(t, "outro", "subscribe")
    if q > 0:
        pulse = 1 + 0.04 * math.sin(t * 6); w2, h2 = 190 * pulse, 42 * pulse
        d.rounded_rectangle((CXM - w2, 780 - h2, CXM + w2, 780 + h2), 14, fill=mix((204, 32, 32), q)); text(d, (CXM, 780), "SUBSCRIBE", font(FK, 36), mix((255, 255, 255), q, (204, 32, 32)), "mm")

def checklist(img, d, t, sid, items, em, col):
    for i, (nd, a, b) in enumerate(items):
        p = app(t, sid, nd); y = 205 + i * 112
        if p <= 0: continue
        dx = 40 * (1 - p); card(d, (CX0 + dx, y, 1460 + dx, y + 96), p, col)
        put_emoji(img, em, CX0 + dx + 50, y + 48, 46, p)
        text(d, (CX0 + dx + 100, y + 30), a, font(FB, 32), mix(TXT, p), "lm"); text(d, (CX0 + dx + 100, y + 70), b, font(FS, 25), mix(col, p), "lm")

SCENES = {k: globals()["s_" + k] for k in ("hook", "intro", "what", "board", "arch", "storage", "gpio", "power", "history", "family", "family2",
                                           "table", "pick", "uses", "pros", "cons", "answer", "outro")}

# ---- frame ----
def make_bg():
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    for x in range(0, W, 48): d.line((x, 0, x, H), fill=(16, 19, 26))
    for y in range(0, H, 48): d.line((0, y, W, y), fill=(16, 19, 26))
    text(d, (W - 40, 40), "LEARN TECH BY BUILDING", font(FB, 22), (110, 116, 134), "ra")
    return im
BGIMG = make_bg()
def seg_at(t):
    cur = SEGS[0]
    for s in SEGS:
        if t >= s["t0"] - 0.4: cur = s
    return cur
def header(d, s, t):
    if s["id"] not in HEAD: return
    a, b = HEAD[s["id"]]; p = eout((t - s["t0"] + 0.4) / 0.5)
    text(d, (CX0, 52), a, font(FB, 24), mix(ORANGE, p)); text(d, (CX0, 84), b, font(FK, 50), mix(TXT, p))
def progress(d, t):
    d.rectangle((0, 0, W * t / TOTAL, 6), fill=ORANGE)
    for s in SEGS[1:]:
        x = W * (s["t0"] - 0.4) / TOTAL; d.rectangle((x - 1, 0, x + 1, 6), fill=BG)
import re
NUM = {"two": "2", "three": "3", "four": "4", "five": "5", "six": "6"}
def display(say):
    """Caption text: undo the spellings that only exist to make the voice pronounce things right."""
    s = say.replace("risk five", "RISC-V").replace("U S B C", "USB-C").replace("micro H D M I", "micro-HDMI").replace("micro S D", "microSD")
    s = s.replace("H two six four", "H.264").replace("M dot two", "M.2").replace("I two C", "I²C")
    s = s.replace("A P C I express", "A PCIe")
    s = re.sub(r"\b(?:[A-Z] )+[A-Z](?=s?\b)", lambda m: m.group(0).replace(" ", ""), s)   # "G P I O" -> "GPIO"
    R = [("ESP thirty two", "ESP32"), ("BCM twenty seven twelve", "BCM2712"), ("Cortex A seventy six", "Cortex-A76"), ("Cortex M zero plus", "Cortex-M0+"),
         ("L two", "L2"), ("L three", "L3"), ("VideoCore seven", "VideoCore VII"), ("Vulkan one point three", "Vulkan 1.3"), ("LPDDR four X", "LPDDR4X"),
         ("PCI express", "PCIe"), ("NVME", "NVMe"), ("RP one", "RP1"), ("RP twenty forty", "RP2040"), ("RP twenty three fifty", "RP2350"),
         ("Raspberry Pi OS", "Raspberry Pi OS"), ("IO controller", "I/O controller"), ("USB three", "USB 3"), ("USB two", "USB 2"),
         ("three B plus", "3B+"), ("B plus", "B+"), ("Pi three B", "Pi 3B"), ("Pi four B", "Pi 4B"), ("Zero two W", "Zero 2 W"),
         ("four hundred, five hundred, and five hundred plus", "400, 500, and 500+"), ("five hundred plus", "500+"), ("the five hundred if", "the 500 if")]
    for a, b in R: s = s.replace(a, b)
    s = re.sub(r"\bPi (two|three|four|five)\b", lambda m: "Pi " + NUM[m.group(1)], s)
    return s
def caption(d, t, s):
    if not (s["t0"] <= t <= s["t1"] + 0.2): return
    words = display(s["say"]).split(); lt = (t - s["t0"]) / max(0.1, s["t1"] - s["t0"])
    wts = np.cumsum([len(w) + 2 for w in words]); wts = wts / wts[-1]; i = int(np.searchsorted(wts, min(lt, 0.999)))
    chunks, cur = [], []
    for j, w in enumerate(words):
        cur.append(j)
        if len(cur) >= 9 or w[-1] in ".,?!:": chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    ch = next(c for c in chunks if i <= c[-1]); f = font(FB, 34); line = " ".join(words[j] for j in ch)
    tw = d.textlength(line, font=f); x = CXM - tw / 2; y = 972
    d.rounded_rectangle((x - 22, y - 12, x + tw + 22, y + 54), 14, fill=(8, 9, 13))
    for j in ch:
        w = words[j] + " "; d.text((x, y), w, font=f, fill=(255, 214, 102) if j == i else TXT); x += d.textlength(w, font=f)
def fox(img, t, s):
    talk = TALK[min(len(TALK) - 1, int(t * FPS))]; sid = s["id"]
    state = "celebrate" if sid == "outro" and t > s["t1"] - 0.5 else ("wave" if sid == "intro" and t - s["t0"] < 2.0 else "teach")
    face = None
    if sid in ("intro", "outro", "pros"): face = "happy"
    if sid == "hook" and t > kw("hook", "second chip"): face = "surprised" if t < kw("hook", "Keep that") else "wink"
    if sid == "answer" and t > kw("answer", "Two chips"): face = "stars"
    if sid == "gpio" and abs(t - kw("gpio", "permanently damage") - 0.5) < 1.2: face = "surprised"
    if sid == "cons" and t - s["t0"] < 2: face = "sad"
    sp = FOX.sprite(t, state, talk, 330, face=face).transpose(Image.FLIP_LEFT_RIGHT)
    img.paste(sp, (1545, H - sp.size[1] + 10), sp)
def frame(t):
    img = BGIMG.copy(); d = ImageDraw.Draw(img); s = seg_at(t)
    header(d, s, t); SCENES[s["id"]](img, d, t); d = ImageDraw.Draw(img)
    caption(d, t, s); progress(d, t); fox(img, t, s)
    if t < 0.8: img = Image.blend(Image.new("RGB", (W, H)), img, ease(t / 0.8))
    if t > TOTAL - 1.0: img = Image.blend(Image.new("RGB", (W, H)), img, ease((TOTAL - t) / 1.0))
    return img
def render(i): return frame(i / FPS).tobytes()

if __name__ == "__main__":
    for s in SEGS: SCENES[s["id"]]  # every segment has a scene
    if "--still" in sys.argv:
        for t in [float(x) for x in sys.argv[sys.argv.index("--still") + 1:] if not x.startswith("-")]: frame(t).save(f"build/still_{t:06.1f}.png")
        sys.exit()
    if "--sheet" in sys.argv:  # 3 stills per scene (start, middle, end) -> build/sheet_N.png
        ts = [];
        for s in SEGS: ts += [s["t0"] + 1.0, (s["t0"] + s["t1"]) / 2, s["t1"] - 0.3]
        with Pool(4) as pool: ims = pool.map(frame, ts)
        for k in range(0, len(ims), 12):
            sh = Image.new("RGB", (4 * 480, 3 * 270))
            for j, im in enumerate(ims[k:k + 12]): sh.paste(im.resize((480, 270), Image.LANCZOS), ((j % 4) * 480, (j // 4) * 270))
            sh.save(f"build/sheet_{k // 12}.png")
        sys.exit()
    n = int(TOTAL * FPS)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-i", "build/voice.wav", "-i", "build/music.wav",
                            "-filter_complex", "[2:a]volume=0.22[m];[1:a]aresample=44100,pan=stereo|c0=c0|c1=c0,volume=1.6[v];[v][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",
                            "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "build/video.mp4"], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for i, b in enumerate(pool.imap(render, range(n), chunksize=8)):
            enc.stdin.write(b)
            if i % 900 == 0: print(f"{i}/{n}", flush=True)
    enc.stdin.close(); enc.wait(); print("done", enc.returncode)
