# Arduino explainer: fully animated long video (1920x1080, 30 fps) with the fox narrator.
# Each segment of narration.json has a scene below; elements appear when the narration reaches the
# word that introduces them (KW needles). Every spec on screen is from the official
# Arduino documentation (github.com/arduino/docs-content: tech-specs.yml of each board, Getting Started guide, UNO R4 ADC tutorial).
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



# ---- Arduino drawing helpers ----
ATEAL, ATEAL2, SILVER, BLACKP = (0, 120, 128), (0, 150, 158), (176, 182, 192), (26, 26, 30)
ACOL = (0, 170, 180)   # Arduino accent
def label_at(d, p, anchor, pos, lab, col=ORANGE, f=None):
    if p <= 0: return
    f = f or font(FB, 26); (ax, ay), (lx, ly) = anchor, pos; tw = d.textlength(lab, font=f)
    d.line((ax, ay, lx, ly), fill=mix(col, p), width=3); d.ellipse((ax - 6, ay - 6, ax + 6, ay + 6), fill=mix(col, p))
    d.rounded_rectangle((lx - tw / 2 - 14, ly - 22, lx + tw / 2 + 14, ly + 22), 11, fill=mix(PANEL, p), outline=mix(col, p), width=2)
    text(d, (lx, ly), lab, f, mix(TXT, p), "mm")
def headers(d, x0, y, n, pitch, p, col=BLACKP):
    d.rectangle((x0 - pitch * 0.5, y - pitch * 0.5, x0 + (n - 0.5) * pitch, y + pitch * 0.5), fill=mix(col, p))
    for k in range(n): d.rectangle((x0 + k * pitch - pitch * 0.18, y - pitch * 0.18, x0 + k * pitch + pitch * 0.18, y + pitch * 0.18), fill=mix((70, 70, 76), p))
def uno(d, X0, Y0, S, p, t=0.0, led=None, r4=False):
    """Top view of an UNO (68.6 x 53.4 mm) at S px/mm; returns part centres."""
    if p <= 0: return {}
    W_, H_ = 68.6 * S, 53.4 * S; X1, Y1 = X0 + W_, Y0 + H_
    d.rounded_rectangle((X0, Y0, X1, Y1), int(3 * S), fill=mix(ATEAL, p), outline=mix(ATEAL2, p), width=3)
    m = lambda x, y: (X0 + x * S, Y0 + y * S); pts = {}
    if r4: d.rounded_rectangle((X0 - 1.5 * S, Y0 + 8 * S, X0 + 7 * S, Y0 + 17 * S), 4, fill=mix(SILVER, p))
    else: d.rectangle((X0 - 6 * S, Y0 + 6 * S, X0 + 10 * S, Y0 + 18 * S), fill=mix(SILVER, p))
    pts["usb"] = m(1, 12.5)
    d.rectangle((X0 - 2 * S, Y0 + 38 * S, X0 + 12 * S, Y0 + 47 * S), fill=mix(BLACKP, p)); pts["jack"] = m(4, 42.5)
    if not r4:
        d.rectangle((X0 + 17 * S, Y0 + 9 * S, X0 + 23 * S, Y0 + 15 * S), fill=mix(BLACKP, p)); pts["u2"] = m(20, 12)
        d.rectangle((X0 + 30 * S, Y0 + 36 * S, X0 + 65 * S, Y0 + 44 * S), fill=mix(BLACKP, p))
        for k in range(14):
            x = X0 + (31.5 + k * 2.5) * S
            for yy in (Y0 + 35 * S, Y0 + 44 * S): d.rectangle((x - 0.5 * S, yy - 0.8 * S, x + 0.5 * S, yy + 0.8 * S), fill=mix(SILVER, p))
        text(d, m(47.5, 40), "ATmega328P", font(FB, 2.6 * S), mix((150, 150, 156), p), "mm"); pts["mcu"] = m(47.5, 40)
    else:
        d.rectangle((X0 + 36 * S, Y0 + 26 * S, X0 + 46 * S, Y0 + 36 * S), fill=mix(BLACKP, p)); text(d, m(41, 31), "RA4M1", font(FB, 2.2 * S), mix((150, 150, 156), p), "mm"); pts["mcu"] = m(41, 31)
    headers(d, X0 + 18 * S, Y0 + 2.5 * S, 10, 2.54 * S, p); headers(d, X0 + 44.5 * S, Y0 + 2.5 * S, 8, 2.54 * S, p)
    headers(d, X0 + 27 * S, Y1 - 2.5 * S, 8, 2.54 * S, p); headers(d, X0 + 49.5 * S, Y1 - 2.5 * S, 6, 2.54 * S, p)
    pts["dig"] = m(50, 2.5); pts["pwr"] = m(36, 50.9); pts["ana"] = m(56, 50.9)
    lc = led if led is not None else 0.3
    d.rectangle((X0 + 26 * S, Y0 + 9 * S, X0 + 28.5 * S, Y0 + 11 * S), fill=mix(mix((255, 190, 60), lc, (90, 70, 40)), p)); pts["led"] = m(27.2, 10)
    d.ellipse((X0 + 3 * S, Y0 + 1.5 * S, X0 + 7 * S, Y0 + 5.5 * S), fill=mix((200, 60, 60), p)); pts["rst"] = m(5, 3.5)
    text(d, m(20, 30), "UNO", font(FK, 7 * S), mix((210, 236, 238), p), "mm")
    return pts
def nano(d, cx, cy, S, p, col=ATEAL, label=None):
    """Nano-size board (45 x 18 mm), horizontal, centred."""
    if p <= 0: return
    w, h = 45 * S, 18 * S; x0, y0 = cx - w / 2, cy - h / 2
    d.rounded_rectangle((x0, y0, x0 + w, y0 + h), int(1.5 * S), fill=mix(col, p), outline=mix(tuple(min(255, c + 40) for c in col), p), width=2)
    for k in range(15):
        x = x0 + (3 + k * 2.54) * S
        for yy in (y0 + 1.6 * S, y0 + h - 1.6 * S): d.ellipse((x - 0.7 * S, yy - 0.7 * S, x + 0.7 * S, yy + 0.7 * S), fill=mix(GOLD, p))
    d.rectangle((x0 - 1.5 * S, cy - 3.5 * S, x0 + 5 * S, cy + 3.5 * S), fill=mix(SILVER, p))
    d.rectangle((cx - 4 * S, cy - 4 * S, cx + 4 * S, cy + 4 * S), fill=mix(BLACKP, p))
    if label: text(d, (cx + 13 * S, cy), label, font(FB, 3.4 * S), mix(TXT, p), "mm")
def knob(d, cx, cy, r, frac, p):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=mix((60, 64, 76), p), outline=mix(SILVER, p), width=4)
    a = math.radians(225 - 270 * frac); d.line((cx, cy, cx + r * 0.8 * math.cos(a), cy - r * 0.8 * math.sin(a)), fill=mix(GOLD, p), width=8)
    for k in range(11):
        a = math.radians(225 - 27 * k); d.line((cx + (r + 8) * math.cos(a), cy - (r + 8) * math.sin(a), cx + (r + 18) * math.cos(a), cy - (r + 18) * math.sin(a)), fill=mix(DIM, p), width=3)
def toggles(d, x0, y, n, bits, p, w=56, col=ACOL):
    for k in range(n):
        x = x0 + k * (w + 14); on = (bits >> (n - 1 - k)) & 1
        d.rounded_rectangle((x, y, x + w, y + w * 1.7), 12, fill=mix(PANEL2, p), outline=mix(col if on else LINE, p), width=3)
        ky = y + 10 if on else y + w * 1.7 - 10 - w * 0.7
        d.rounded_rectangle((x + 8, ky, x + w - 8, ky + w * 0.7), 9, fill=mix(col if on else (80, 84, 96), p))
        text(d, (x + w / 2, y + w * 1.7 + 26), "1" if on else "0", font(FK, 28), mix(col if on else DIM, p), "mm")

# ---- scenes ----
HEAD = {"intro": ("WELCOME", "Arduino, explained"), "what": ("BASICS", "What is Arduino?"), "board": ("BASICS", "A tour of the UNO R3"),
        "brain": ("INSIDE", "The brain: ATmega328P"), "signals": ("INSIDE", "Talking to the world"), "software": ("INSIDE", "Sketches, the IDE and libraries"),
        "uno": ("BOARDS", "The UNO family"), "nano": ("BOARDS", "The Nano family"), "big": ("BOARDS", "Mega, GIGA and the Pro boards"),
        "table": ("BOARDS", "Side by side"), "pick": ("BOARDS", "Which one should you buy?"), "uses": ("USE CASES", "What people build with it"),
        "pros": ("PROS & CONS", "The pros"), "cons": ("PROS & CONS", "The cons"), "answer": ("THE RIDDLE", "Why 1023?"), "outro": ("NEXT", "What's coming")}

def s_hook(img, d, t):
    s = SEG["hook"]; p0 = eout((t - s["t0"] + 0.3) / 0.8)
    pts = uno(d, 120, 250, 8.5, p0, t)
    if not pts: return
    pk = app(t, "hook", "knob"); t_dn, t_up = kw("hook", "all the way down"), kw("hook", "all the way up")
    frac = ease((t - t_up) / 1.6) if t > t_up else 0.0
    if pk > 0:
        knob(d, 900, 380, 80, frac, pk)
        ax, ay = pts["ana"]; d.line([(900, 470), (900, 790), (ax, 790), (ax, ay + 8)], fill=mix(GOLD, pk), width=5)
        text(d, (900, 260), "knob (potentiometer) → pin A0", font(FS, 26), mix(DIM, pk), "mm")
    pr = app(t, "hook", "reads zero")
    if pr > 0:
        v = 5.0 * frac; val = int(round(1023 * frac)); card(d, (1080, 270, 1460, 560), pr, ACOL)
        text(d, (1270, 315), f"{v:.2f} V in", font(FB, 32), mix(DIM, pr), "mm"); text(d, (1270, 420), f"{val}", font(FK, 120), mix(GOLD if val == 1023 else TXT, pr), "mm")
        text(d, (1270, 515), "number the board reads", font(FS, 24), mix(DIM, pr), "mm")
    for i, (nd, lab) in enumerate((("Not one thousand.", "1000?"), ("Not five thousand.", "5000?"))):
        q = app(t, "hook", nd)
        if q > 0: x = 1130 + i * 200; text(d, (x, 620), lab, font(FK, 48), mix(RED, q), "mm"); d.line((x - 60, 620, x + 60, 620), fill=mix(RED, q), width=6)
    prd = eout((t - kw("hook", "riddle")) / 0.6)
    if prd > 0:
        y = 900 - 40 * prd; card(d, (110, y - 55, 1460, y + 55), prd, PURPLE, (30, 24, 48)); put_emoji(img, "🧩", 165, y, 58, prd)
        text(d, (215, y), "Riddle: why does 5 volts read as 1023?", font(FB, 36), mix(TXT, prd), "lm")

def s_intro(img, d, t):
    p = eout((t - SEG["intro"]["t0"] + 0.3) / 0.7)
    uno(d, 110, 290, 5.0, p)
    text(d, (560, 300), "Arduino", font(FK, 120), mix(TXT, p)); text(d, (565, 440), "explained", font(FB, 56), mix(ACOL, p))
    items = [("what it is", "🔎", "What it is"), ("on the board", "🔌", "The board"), ("program it", "💻", "Programming"),
             ("families of boards", "🧬", "The families"), ("people build", "🛠️", "What people build"), ("pros and cons", "⚖️", "Pros and cons")]
    for i, (nd, em, lab) in enumerate(items):
        q = app(t, "intro", nd); x = 110 + i * 225; y = 640
        card(d, (x, y + 20 * (1 - q), x + 210, y + 150 + 20 * (1 - q)), q, ACOL if i == 0 else LINE)
        put_emoji(img, em, x + 105, y + 50 + 20 * (1 - q), 50, q); text(d, (x + 105, y + 115 + 20 * (1 - q)), lab, font(FB, 23), mix(TXT, q), "mm")
    q = app(t, "intro", "official documentation")
    if q > 0: put_emoji(img, "📄", 130, 860, 40, q); text(d, (165, 860), "Every number: Arduino's official documentation", font(FS, 30), mix(GREEN, q), "lm")

def s_what(img, d, t):
    q = app(t, "what", "two thousand five")
    if q > 0: d.rounded_rectangle((CX0, 195, CX0 + 420, 255), 30, fill=mix((14, 50, 54), q)); text(d, (CX0 + 210, 225), "a platform since 2005", font(FB, 28), mix(ACOL, q), "mm")
    for i, (nd, em, lab, sub) in enumerate((("boards,", "🔌", "Boards", "hundreds of designs"), ("free software", "💻", "Free software", "the Arduino IDE"), ("C plus plus", "📝", "A simple language", "based on C++"))):
        p = app(t, "what", nd); x0 = CX0 + i * 475
        if p <= 0: continue
        card(d, (x0, 290 + 20 * (1 - p), x0 + 455, 500 + 20 * (1 - p)), p, ACOL); put_emoji(img, em, x0 + 75, 395 + 20 * (1 - p), 70, p)
        text(d, (x0 + 140, 370 + 20 * (1 - p)), lab, font(FK, 34), mix(TXT, p), "lm"); text(d, (x0 + 140, 420 + 20 * (1 - p)), sub, font(FS, 26), mix(ACOL, p), "lm")
    q = app(t, "what", "runs one program")
    if q > 0:
        card(d, (CX0, 550, CX0 + 640, 700), q, GOLD, (44, 38, 18)); put_emoji(img, "🧠", CX0 + 70, 625, 64, q)
        text(d, (CX0 + 135, 600), "microcontroller", font(FK, 34), mix(TXT, q), "lm"); text(d, (CX0 + 135, 650), "runs one program, starts at power-on", font(FS, 25), mix(GOLD, q), "lm")
    q = app(t, "what", "No operating system")
    if q > 0: text(d, (CX0 + 320, 735), "no operating system · no desktop", font(FB, 26), mix(RED, q), "mm")
    for i, (nd, lab, sub, col) in enumerate((("cousin of the E S P", "ESP32", "a cousin: one program", GREEN), ("Raspberry Pi", "Raspberry Pi", "very different: runs an OS", RED))):
        q = app(t, "what", nd); y = 550 + i * 85
        if q > 0: card(d, (800, y, 1470, y + 72), q, col); text(d, (830, y + 36), lab, font(FK, 30), mix(TXT, q), "lm"); text(d, (1060, y + 36), sub, font(FS, 25), mix(col, q), "lm")

def s_board(img, d, t):
    p0 = eout((t - SEG["board"]["t0"] + 0.3) / 0.6); X0, Y0, S = 390, 290, 10.6
    led = 0.5 + 0.5 * math.sin(t * 6) if t > kw("board", "built in L E D") else 0.3
    pts = uno(d, X0, Y0, S, p0, t, led=led)
    if not pts: return
    q = app(t, "board", "sixty nine")
    if q > 0: text(d, (X0 + 34.3 * S, Y0 + 53.4 * S + 40), "68.6 × 53.4 mm", font(FB, 26), mix(DIM, q), "mm")
    L = [("microcontroller, the brain", "mcu", (1300, 700), "microcontroller (the brain)", GOLD), ("U S B port", "usb", (180, 230), "USB port", SILVER),
         ("second chip", "u2", (500, 200), "USB-to-serial chip", PURPLE), ("barrel jack", "jack", (180, 800), "barrel jack · 7–12 V", RED),
         ("fourteen digital", "dig", (1100, 200), "14 digital pins (6 PWM)", GREEN), ("six analog", "ana", (1180, 900), "6 analog inputs", ACOL),
         ("ground, and V in", "pwr", (700, 900), "5V · 3.3V · GND · VIN", ORANGE), ("built in L E D", "led", (850, 230), "LED on pin 13", GOLD)]
    for nd, key, pos, lab, col in L: label_at(d, app(t, "board", nd), pts[key], pos, lab, col)

def s_brain(img, d, t):
    p0 = eout((t - SEG["brain"]["t0"] + 0.3) / 0.6)
    cx, cy = 330, 470
    if p0 > 0:
        d.rectangle((cx - 230, cy - 70, cx + 230, cy + 70), fill=mix(BLACKP, p0))
        for k in range(14):
            x = cx - 210 + k * 32
            for yy in (cy - 82, cy + 82): d.rectangle((x - 6, yy - 12, x + 6, yy + 12), fill=mix(SILVER, p0))
        text(d, (cx, cy - 10), "ATmega328P", font(FK, 46), mix((200, 200, 206), p0), "mm")
    q = app(t, "brain", "sixteen megahertz")
    if q > 0:
        ph = (t * 4) % 1; text(d, (cx, cy + 40), "16 MHz", font(FB, 30), mix(GOLD, q), "mm")
        pts = [(cx - 200 + k * 25, cy + 160 + (0 if (k // 1) % 2 == 0 else -30)) for k in range(17)]
        sq = []
        for k in range(16): x = cx - 200 + k * 25; hi = (k + int(t * 8)) % 2; sq += [(x, cy + 170 - 30 * hi), (x + 25, cy + 170 - 30 * hi)]
        d.line(sq, fill=mix(GOLD, q), width=4); text(d, (cx, cy + 210), "16 million ticks a second", font(FS, 24), mix(DIM, q), "mm")
    MEM = [("thirty two kilobytes of flash", "Flash", "32 KB", "your program · kept at power-off", BLUE, "💾"),
           ("Two kilobytes of S R A M", "SRAM", "2 KB", "your variables · reset at power-off", PURPLE, "⚡"),
           ("E E PROM", "EEPROM", "1 KB", "small settings you want to keep", ORANGE, "🔒")]
    for i, (nd, name, size, sub, col, em) in enumerate(MEM):
        q = app(t, "brain", nd); y = 230 + i * 165
        if q <= 0: continue
        card(d, (700, y, 1470, y + 145), q, col); put_emoji(img, em, 760, y + 72, 56, q)
        text(d, (820, y + 50), name, font(FK, 36), mix(TXT, q), "lm"); text(d, (1440, y + 50), size, font(FK, 44), mix(col, q), "rm")
        text(d, (820, y + 105), sub, font(FS, 27), mix(col, q), "lm")
        if name == "SRAM":
            w = (1440 - 820) * 2 / 32; d.rounded_rectangle((1440 - (1440 - 820), y + 128, 1440, y + 136), 4, fill=mix(PANEL2, q))
    q = app(t, "brain", "two thousand characters")
    if q > 0: d.rounded_rectangle((700, 735, 1470, 805), 35, fill=mix((40, 30, 60), q)); text(d, (1085, 770), "2 KB ≈ 2,000 characters of text", font(FK, 32), mix(TXT, q), "mm")
    q = app(t, "brain", "thousands of projects")
    if q > 0: text(d, (1085, 845), "…and it's enough for thousands of projects", font(FB, 28), mix(GREEN, q), "mm")

def s_signals(img, d, t):
    P = [("digital pin", "Digital", "HIGH / LOW · 1 / 0", GREEN), ("analog input pin", "Analog in", "0–5 V → a number", ACOL),
         ("P W M", "PWM out", "0–255 · fast on/off", ORANGE), ("serial protocols", "Serial", "UART · SPI · I²C", PURPLE)]
    for i, (nd, name, sub, col) in enumerate(P):
        q = app(t, "signals", nd); x0 = CX0 + (i % 2) * 715; y0 = 200 + (i // 2) * 300
        if q <= 0: continue
        card(d, (x0, y0, x0 + 695, y0 + 280), q, col); text(d, (x0 + 30, y0 + 40), name, font(FK, 34), mix(TXT, q), "lm"); text(d, (x0 + 30, y0 + 82), sub, font(FS, 25), mix(col, q), "lm")
        gx, gy = x0 + 40, y0 + 130
        if i == 0:
            on = int(t * 1.2) % 2; sq = []
            for k in range(12): hi = (k + int(t * 2)) // 2 % 2; sq += [(gx + k * 40, gy + 110 - 80 * hi), (gx + k * 40 + 40, gy + 110 - 80 * hi)]
            d.line(sq, fill=mix(col, q), width=4); put_emoji(img, "💡", x0 + 620, gy + 60, 64, q * (1.0 if on else 0.25))
        elif i == 1:
            v = 2.5 + 2.5 * math.sin(t * 0.9); d.rounded_rectangle((gx, gy + 40, gx + 420, gy + 80), 20, fill=mix(PANEL2, q)); d.rounded_rectangle((gx, gy + 40, gx + 420 * v / 5, gy + 80), 20, fill=mix(col, q))
            text(d, (gx, gy + 115), f"{v:.2f} V", font(FB, 28), mix(DIM, q), "lm"); text(d, (x0 + 650, gy + 60), f"{int(v / 5 * 1023)}", font(FK, 56), mix(GOLD, q), "rm")
        elif i == 2:
            duty = 0.5 + 0.45 * math.sin(t * 0.8); sq = []
            for k in range(6): x = gx + k * 80; sq += [(x, gy + 110), (x, gy + 30), (x + 80 * duty, gy + 30), (x + 80 * duty, gy + 110), (x + 80, gy + 110)]
            d.line(sq, fill=mix(col, q), width=4); text(d, (x0 + 650, gy + 70), f"{int(duty * 255)}", font(FK, 56), mix(GOLD, q), "rm")
        else:
            for k, (lab, c2) in enumerate((("UART", BLUE), ("SPI", GREEN), ("I²C", ORANGE))):
                y = gy + 10 + k * 40; d.line((gx + 80, y, gx + 600, y), fill=mix(c2, q), width=4); text(d, (gx, y), lab, font(FB, 24), mix(c2, q), "lm")
                flow_dots(d, [(gx + 80, y), (gx + 600, y)], t + k * 0.3, c2, q, n=3, speed=0.9, r=6)
    q = app(t, "signals", "twenty milliamps")
    if q > 0:
        card(d, (CX0, 810, 1470, 880), q, RED, (48, 20, 24)); text(d, (CX0 + 30, 845), "UNO R3: about 20 mA per pin", font(FK, 30), mix(TXT, q), "lm")
        q2 = app(t, "signals", "not for a motor"); text(d, (1440, 845), "LED ✓   motor ✗", font(FB, 30), mix(RED, q2), "rm")

def s_software(img, d, t):
    q = app(t, "software", "called a sketch")
    if q > 0: card(d, (CX0, 200, CX0 + 400, 290), q, ACOL); put_emoji(img, "📄", CX0 + 50, 245, 48, q); text(d, (CX0 + 95, 245), "a program = a sketch", font(FB, 30), mix(TXT, q), "lm")
    qs, ql = app(t, "software", "Setup runs once"), app(t, "software", "Loop runs")
    if qs > 0: card(d, (CX0, 340, CX0 + 400, 460), qs, GREEN); text(d, (CX0 + 200, 380), "setup", font(FK, 40), mix(TXT, qs), "mm"); text(d, (CX0 + 200, 428), "runs once, at power-on", font(FS, 24), mix(GREEN, qs), "mm")
    if ql > 0:
        d.line((CX0 + 200, 460, CX0 + 200, 520), fill=mix(DIM, ql), width=4)
        cx, cy, r = CX0 + 200, 650, 120; d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=mix(ORANGE, ql), width=6)
        a = t * 4; d.ellipse((cx + r * math.cos(a) - 12, cy + r * math.sin(a) - 12, cx + r * math.cos(a) + 12, cy + r * math.sin(a) + 12), fill=mix(GOLD, ql))
        text(d, (cx, cy - 15), "loop", font(FK, 44), mix(TXT, ql), "mm"); text(d, (cx, cy + 30), "forever", font(FS, 26), mix(ORANGE, ql), "mm")
    qi = app(t, "software", "Arduino I D E")
    if qi > 0:
        card(d, (620, 340, 920, 520), qi, BLUE); put_emoji(img, "💻", 770, 410, 70, qi); text(d, (770, 485), "Arduino IDE (free)", font(FB, 26), mix(TXT, qi), "mm")
    qu = app(t, "software", "press upload")
    if qu > 0:
        d.line((920, 430, 1150, 430), fill=mix(GOLD, qu), width=6); flow_dots(d, [(920, 430), (1150, 430)], t, GOLD, qu, n=3, speed=1.2, r=8)
        text(d, (1035, 395), "upload · USB", font(FB, 24), mix(GOLD, qu), "mm"); uno(d, 1160, 330, 4.3, qu)
        text(d, (1310, 580), "→ into flash memory", font(FS, 24), mix(BLUE, app(t, "software", "flash memory")), "mm")
    qb = app(t, "software", "thousands of libraries")
    if qb > 0: card(d, (620, 640, 1470, 740), qb, PURPLE); put_emoji(img, "📚", 680, 690, 50, qb); text(d, (730, 690), "thousands of libraries · open source · free", font(FB, 30), mix(TXT, qb), "lm")
    qm = app(t, "software", "serial monitor")
    if qm > 0: card(d, (620, 770, 1470, 860), qm, GREEN); put_emoji(img, "💬", 680, 815, 46, qm); text(d, (730, 815), "Serial Monitor: the board talks back to your computer", font(FB, 27), mix(TXT, qm), "lm")

UNOS = [("has grown up", "UNO R3", "ATmega328P · 16 MHz", ["2 KB RAM · USB-B", "the classic"], ACOL),
        ("R four Minima", "UNO R4 Minima", "Arm Cortex-M4 · 48 MHz", ["32 KB RAM (16×)", "USB-C · DAC · CAN"], BLUE),
        ("R four WiFi", "UNO R4 WiFi", "+ ESP32-S3 radio", ["Wi-Fi + Bluetooth", "same UNO shape"], GREEN),
        ("the UNO Q", "UNO Q (2025)", "Linux + microcontroller", ["4× Cortex-A53 · Debian", "STM32U585 for real time"], PURPLE)]
def s_uno(img, d, t):
    for i, (nd, name, chip, lines, col) in enumerate(UNOS):
        p = app(t, "uno", nd); x0 = CX0 + i * 352; y0 = 230 + 25 * (1 - p)
        if p <= 0: continue
        card(d, (x0, y0, x0 + 335, y0 + 520), p, col)
        uno(d, x0 + 45, y0 + 30, 3.6, p, r4=(i in (1, 2)))
        text(d, (x0 + 167, y0 + 260), name, font(FK, 30), mix(TXT, p), "mm"); text(d, (x0 + 167, y0 + 310), chip, font(FB, 23), mix(col, p), "mm")
        for k, l in enumerate(lines): text(d, (x0 + 167, y0 + 370 + k * 44), l, font(FS, 23), mix(DIM if k else TXT, p), "mm")
        if i < 3: d.polygon([(x0 + 338, y0 + 120), (x0 + 350, y0 + 132), (x0 + 338, y0 + 144)], fill=mix(DIM, p))
    q = app(t, "uno", "two brains")
    if q > 0: d.rounded_rectangle((CX0 + 1056, 790, CX0 + 1391, 850), 30, fill=mix((40, 30, 60), q)); text(d, (CX0 + 1223, 820), "two brains, one board", font(FB, 26), mix(PURPLE, q), "mm")

NANOS = [("original Nano", "Nano", "ATmega328 · 16 MHz", ATEAL), ("Nano Every", "Nano Every", "ATmega4809 · 20 MHz", ATEAL),
         ("thirty three B L E", "Nano 33 BLE Sense", "Bluetooth + sensors", (30, 90, 150)), ("Nano E S P", "Nano ESP32", "ESP32-S3 · 240 MHz · Wi-Fi", (30, 90, 150)),
         ("Nano R four", "Nano R4", "same chip as UNO R4", ATEAL), ("Nano Matter", "Nano Matter", "Matter + Zigbee", (90, 60, 140))]
def s_nano(img, d, t):
    q = app(t, "nano", "forty five")
    if q > 0: d.rounded_rectangle((CX0, 190, CX0 + 560, 250), 30, fill=mix((14, 50, 54), q)); text(d, (CX0 + 280, 220), "45 × 18 mm · breadboard-friendly", font(FB, 28), mix(ACOL, q), "mm")
    for i, (nd, name, sub, col) in enumerate(NANOS):
        p = app(t, "nano", nd); c, r = i % 3, i // 3; x0 = CX0 + c * 470; y0 = 290 + r * 290
        if p <= 0: continue
        card(d, (x0, y0, x0 + 450, y0 + 265), p, ACOL); nano(d, x0 + 225, y0 + 85, 7.0, p, col)
        text(d, (x0 + 225, y0 + 175), name, font(FK, 30), mix(TXT, p), "mm"); text(d, (x0 + 225, y0 + 222), sub, font(FS, 24), mix(ACOL, p), "mm")

def s_big(img, d, t):
    for i, (nd, name, em, lines, col) in enumerate((("Mega twenty five sixty", "Mega 2560", "🦾", ["54 digital pins", "16 analog inputs", "8 KB SRAM · 16 MHz"], ACOL),
                                                    ("Giga R one", "GIGA R1 WiFi", "🚀", ["dual core: 480 + 240 MHz", "1 MB RAM", "76 digital pins"], ORANGE))):
        p = app(t, "big", nd); x0 = CX0 + i * 720
        if p <= 0: continue
        card(d, (x0, 210, x0 + 690, 540), p, col); put_emoji(img, em, x0 + 610, 270, 64, p); text(d, (x0 + 35, 270), name, font(FK, 46), mix(TXT, p), "lm")
        for k, l in enumerate(lines): d.ellipse((x0 + 38, 360 + k * 58 - 9, x0 + 56, 360 + k * 58 + 9), fill=mix(col, p)); text(d, (x0 + 75, 360 + k * 58), l, font(FB, 30), mix(TXT, p), "lm")
    q = app(t, "big", "the Pro family")
    if q > 0: text(d, (CX0, 590), "Arduino Pro, for industry:", font(FB, 28), mix(DIM, q))
    for i, (nd, name, em, sub, col) in enumerate((("Portenta boards", "Portenta", "🏢", "professional products", BLUE), ("Nicla boards", "Nicla", "👁️", "tiny · vision + sensing", PURPLE),
                                                  ("Opta", "Opta", "🏭", "micro PLC for factories", GREEN))):
        p = app(t, "big", nd); x0 = CX0 + i * 475
        if p <= 0: continue
        card(d, (x0, 630, x0 + 455, 790), p, col); put_emoji(img, em, x0 + 65, 710, 60, p); text(d, (x0 + 125, 685), name, font(FK, 34), mix(TXT, p), "lm"); text(d, (x0 + 125, 735), sub, font(FS, 25), mix(col, p), "lm")

TABLE = [("UNO R3", "ATmega328P", "16 MHz", "2 KB", "5 V", "—"), ("UNO R4 Minima", "RA4M1 (Cortex-M4)", "48 MHz", "32 KB", "5 V", "—"),
         ("UNO R4 WiFi", "RA4M1 + ESP32-S3", "48 MHz", "32 KB", "5 V", "Wi-Fi + BT"), ("Nano", "ATmega328", "16 MHz", "2 KB", "5 V", "—"),
         ("Nano Every", "ATmega4809", "20 MHz", "6 KB", "5 V", "—"), ("Nano 33 BLE Sense Rev2", "nRF52840", "64 MHz", "256 KB", "3.3 V", "BLE"),
         ("Nano ESP32", "ESP32-S3", "240 MHz", "512 KB", "3.3 V", "Wi-Fi + BT"), ("Mega 2560", "ATmega2560", "16 MHz", "8 KB", "5 V", "—"),
         ("GIGA R1 WiFi", "STM32H747 (M7 + M4)", "480 MHz", "1 MB", "3.3 V", "Wi-Fi")]
COLS = [("Board", 70, 330), ("Chip", 400, 330), ("Clock", 730, 170), ("RAM", 900, 170), ("I/O voltage", 1070, 190), ("Wireless", 1260, 220)]
def s_table(img, d, t):
    t0 = SEG["table"]["t0"]; Y0, RH = 215, 62
    hl = {2: kw("table", "clock speed"), 3: kw("table", "the memory"), 4: kw("table", "voltage column")}
    last = max([k for k, v in hl.items() if t >= v], default=None, key=lambda k: hl[k])
    for ci, (name, x, w) in enumerate(COLS):
        on = last == ci; hp = eout((t - hl.get(ci, 1e9)) / 0.5)
        if on: d.rounded_rectangle((x - 6, Y0 - 8, x + w - 10, Y0 + RH * 10 + 4), 12, fill=mix((38, 34, 22), hp), outline=mix(GOLD, hp), width=3)
        text(d, (x + 8, Y0 + 30), name, font(FB, 24), mix(GOLD if on else DIM, eout((t - t0 + 0.3) / 0.5)), "lm")
    for r, row in enumerate(TABLE):
        p = eout((t - t0 - 0.22 * r) / 0.5); y = Y0 + RH * (r + 1)
        if p <= 0: continue
        if r % 2 == 0: d.rectangle((CX0 - 6, y, 1480, y + RH), fill=mix((20, 23, 31), p))
        for ci, (name, x, w) in enumerate(COLS):
            v = row[ci]; col = ACOL if ci == 1 else DIM if v == "—" else TXT
            if ci == 4: col = GREEN if v == "5 V" else ORANGE
            text(d, (x + 8, y + RH / 2), v, font(FB if ci in (0, 2) else FS, 24 if ci != 1 else 22), mix(col, p), "lm")
    text(d, (1470, 170), "Source: Arduino documentation, tech specs of each board", font(FR, 22), mix(DIM, eout((t - t0) / 0.5)), "ra")

PICK = [("Just starting out", "🎓", "Just starting out", "UNO R4 Minima / UNO"), ("Want Wi-Fi", "📶", "You want Wi-Fi", "UNO R4 WiFi / Nano ESP32"),
        ("on a breadboard", "🧩", "Small, on a breadboard", "a Nano"), ("Lots of pins", "🤖", "Lots of pins: robots, lighting", "Mega / GIGA"), ("need Linux", "🐧", "You need Linux too", "UNO Q")]
def s_pick(img, d, t):
    for i, (nd, em, need, pick) in enumerate(PICK):
        p = app(t, "pick", nd); y = 230 + i * 120
        if p <= 0: continue
        card(d, (CX0, y, 960, y + 100), p); put_emoji(img, em, CX0 + 50, y + 50, 48, p); text(d, (CX0 + 100, y + 50), need, font(FB, 29), mix(TXT, p), "lm")
        q = eout((t - kw("pick", nd) - 0.7) / 0.5)
        if q > 0:
            d.line((960, y + 50, 1020, y + 50), fill=mix(ACOL, q), width=4); d.polygon([(1020, y + 38), (1040, y + 50), (1020, y + 62)], fill=mix(ACOL, q))
            d.rounded_rectangle((1050, y + 10, 1470, y + 90), 40, fill=mix((14, 50, 54), q), outline=mix(ACOL, q), width=3); text(d, (1260, y + 50), pick, font(FK, 27), mix(TXT, q), "mm")

USES = [("blink an L E D", "💡", "Blink an LED"), ("read a button", "🔘", "Read a button"), ("read a sensor", "🌡️", "Read a sensor"), ("drive a motor", "⚙️", "Drive a motor"),
        ("Internet of Things", "📡", "Internet of Things")]
REAL = [("plant watering", "🪴", "plant watering systems"), ("weather stations", "🌦️", "weather stations"), ("line following robots", "🤖", "line-following robots"),
        ("smart lights", "💡", "smart lights"), ("door alarms", "🚪", "door alarms"), ("M I D I", "🎹", "MIDI music controllers"), ("science experiments", "🔬", "classroom science experiments")]
def s_uses(img, d, t):
    q0 = app(t, "uses", "documentation's own examples")
    if q0 > 0: text(d, (CX0, 200), "From the official getting-started guide:", font(FB, 28), mix(DIM, q0))
    for i, (nd, em, lab) in enumerate(USES):
        p = app(t, "uses", nd); x0 = CX0 + i * 282
        if p <= 0: continue
        card(d, (x0, 250, x0 + 265, 400), p); put_emoji(img, em, x0 + 132, 300, 56, p); text(d, (x0 + 132, 365), lab, font(FB, 24), mix(TXT, p), "mm")
    q = app(t, "uses", "LoRa")
    if q > 0: text(d, (CX0 + 1410, 430), "Wi-Fi · Bluetooth · LoRa · cellular", font(FS, 24), mix(ACOL, q), "ra")
    q0 = app(t, "uses", "In practice")
    if q0 > 0: text(d, (CX0, 480), "In practice:", font(FB, 28), mix(ACOL, q0))
    for i, (nd, em, lab) in enumerate(REAL):
        p = app(t, "uses", nd); r, c = divmod(i, 2); x0 = CX0 + c * 705; y0 = 520 + r * 82
        if p <= 0: continue
        d.rounded_rectangle((x0, y0, x0 + 685, y0 + 68), 34, fill=mix((14, 44, 48), p), outline=mix(ACOL, p), width=2)
        put_emoji(img, em, x0 + 45, y0 + 34, 40, p); text(d, (x0 + 85, y0 + 34), lab, font(FB, 28), mix(TXT, p), "lm")

PROS = [("easiest way", "Easiest way into electronics", "made for beginners"), ("software is free", "Free and open source", "free IDE, open-source libraries"),
        ("starts instantly", "Starts instantly", "no OS to boot or shut down"), ("analog inputs built in", "Simple pins", "analog inputs built in"),
        ("older sensors", "5 V on the classic UNO", "works with lots of older modules"), ("community is enormous", "Huge community", "almost every question is answered")]
CONS = [("classic boards are small", "Small memory", "UNO R3: 2 KB of SRAM fills up fast"), ("slow for audio", "Slow for heavy work", "16 MHz: no audio, video or heavy math"),
        ("no Wi-Fi or Bluetooth", "No wireless on the UNO R3", "pick an R4 WiFi or Nano ESP32"), ("about twenty milliamps", "Weak pins", "20 mA (UNO R3), 8 mA (UNO R4): motors need a driver"),
        ("watch the voltage", "Mixed voltages", "many new boards are 3.3 V: check before 5 V parts")]
def checklist(img, d, t, sid, items, em, col):
    for i, (nd, a, b) in enumerate(items):
        p = app(t, sid, nd); y = 205 + i * 112
        if p <= 0: continue
        dx = 40 * (1 - p); card(d, (CX0 + dx, y, 1460 + dx, y + 96), p, col)
        put_emoji(img, em, CX0 + dx + 50, y + 48, 46, p)
        text(d, (CX0 + dx + 100, y + 30), a, font(FB, 32), mix(TXT, p), "lm"); text(d, (CX0 + dx + 100, y + 70), b, font(FS, 25), mix(col, p), "lm")
def s_pros(img, d, t): checklist(img, d, t, "pros", PROS, "✅", GREEN)
def s_cons(img, d, t): checklist(img, d, t, "cons", CONS, "⚠️", ORANGE)

def s_answer(img, d, t):
    q = app(t, "answer", "ten bit resolution")
    if q > 0: text(d, (CX0, 210), "the UNO's analog input = 10-bit", font(FK, 40), mix(ACOL, q))
    qs = app(t, "answer", "ten tiny switches")
    if qs > 0:
        tc = kw("answer", "Ten switches give"); cnt = int(min(1023, max(0, (t - tc) * 260))) if t > tc else 0
        if t > kw("answer", "Count them from zero"): cnt = 1023
        toggles(d, CX0 + 20, 280, 10, cnt, qs)
        text(d, (CX0 + 735, 300), f"= {cnt}", font(FK, 64), mix(GOLD, qs), "lm")
    q = app(t, "answer", "two to the power")
    if q > 0: card(d, (CX0, 470, CX0 + 660, 560), q, GOLD, (44, 38, 18)); text(d, (CX0 + 330, 515), "2¹⁰ = 1024 combinations", font(FK, 38), mix(TXT, q), "mm")
    q = app(t, "answer", "Count them from zero")
    if q > 0: card(d, (CX0 + 700, 470, CX0 + 1400, 560), q, GREEN); text(d, (CX0 + 1050, 515), "0, 1, 2 … 1023  ✓", font(FK, 38), mix(TXT, q), "mm")
    q = app(t, "answer", "five millivolts")
    if q > 0:
        X0, X1, y = CX0, CX0 + 1400, 610; text(d, (X0, y - 5), "0 V", font(FB, 22), mix(DIM, q), "lm"); text(d, (X1, y - 5), "5 V", font(FB, 22), mix(DIM, q), "rm")
        n = 64; w = (X1 - X0) / n
        for k in range(n): d.rectangle((X0 + k * w + 1, y + 15, X0 + (k + 1) * w - 1, y + 55), fill=mix(mix(ACOL, k / n, (20, 60, 70)), q))
        text(d, ((X0 + X1) / 2, y + 85), "1024 steps · about 4.9 mV each", font(FB, 26), mix(ACOL, q), "mm")
    q = app(t, "answer", "fourteen bits")
    if q > 0:
        X0, X1, y = CX0, CX0 + 1400, 730; n = 256; w = (X1 - X0) / n
        for k in range(n): d.rectangle((X0 + k * w, y + 15, X0 + (k + 1) * w - 0.5, y + 55), fill=mix(mix(GOLD, k / n, (60, 50, 20)), q))
        text(d, ((X0 + X1) / 2, y + 85), "UNO R4, 14-bit: 16,384 steps, 16× finer", font(FK, 28), mix(GOLD, q), "mm")
    text(d, (1470, 170), "Source: Arduino docs, Getting Started + UNO R4 ADC resolution", font(FR, 22), mix(DIM, app(t, "answer", "back to the riddle")), "ra")

def s_outro(img, d, t):
    t1 = kw("outro", "build real projects")
    for i, (em, lab) in enumerate((("🪴", "Plant watering"), ("🌦️", "Weather station"), ("🤖", "Line-follower robot"), ("🚪", "Door alarm"))):
        p = eout((t - t1 - 0.35 * i) / 0.5); x0 = CX0 + i * 352
        if p <= 0: continue
        card(d, (x0, 230 + 20 * (1 - p), x0 + 330, 450 + 20 * (1 - p)), p, ACOL); put_emoji(img, em, x0 + 165, 310 + 20 * (1 - p), 80, p)
        text(d, (x0 + 165, 405 + 20 * (1 - p)), lab, font(FB, 28), mix(TXT, p), "mm")
    q = app(t, "outro", "wired up")
    if q > 0: text(d, (CXM, 510), "wired up · coded · tested on real hardware", font(FS, 30), mix(ACOL, q), "mm")
    q = app(t, "outro", "Which Arduino")
    if q > 0: card(d, (CXM - 450, 580, CXM + 450, 690), q, PURPLE, (30, 24, 48)); put_emoji(img, "💬", CXM - 390, 635, 50, q); text(d, (CXM + 30, 635), "Which Arduino do you own?", font(FK, 40), mix(TXT, q), "mm")
    q = app(t, "outro", "subscribe")
    if q > 0:
        pulse = 1 + 0.04 * math.sin(t * 6); w2, h2 = 190 * pulse, 42 * pulse
        d.rounded_rectangle((CXM - w2, 780 - h2, CXM + w2, 780 + h2), 14, fill=mix((204, 32, 32), q)); text(d, (CXM, 780), "SUBSCRIBE", font(FK, 36), mix((255, 255, 255), q, (204, 32, 32)), "mm")

SCENES = {k: globals()["s_" + k] for k in ("hook", "intro", "what", "board", "brain", "signals", "software", "uno", "nano", "big",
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
    s = say.replace("U S B C", "USB-C").replace("I two C", "I²C").replace("C plus plus", "C++").replace("V in", "VIN")
    s = re.sub(r"\b(?:[A-Z] )+[A-Z](?=s?\b)", lambda m: m.group(0).replace(" ", ""), s)   # "S R A M" -> "SRAM"
    R = [("ESP thirty two S three", "ESP32-S3"), ("ESP thirty two", "ESP32"), ("AT mega three twenty eight P", "ATmega328P"), ("EE PROM", "EEPROM"),
         ("UNO R three", "UNO R3"), ("UNO R four", "UNO R4"), ("R four Minima", "R4 Minima"), ("R four WiFi", "R4 WiFi"), ("Nano R four", "Nano R4"),
         ("Giga R one", "GIGA R1"), ("Mega twenty five sixty", "Mega 2560"), ("Nano thirty three", "Nano 33"), ("Cortex M four", "Cortex-M4"), ("IO voltage", "I/O voltage")]
    for a, b in R: s = s.replace(a, b)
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
    if sid == "hook" and t > kw("hook", "Not one thousand"): face = "surprised" if t < kw("hook", "Keep it") else "wink"
    if sid == "answer" and t > kw("answer", "Same knob"): face = "stars"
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
