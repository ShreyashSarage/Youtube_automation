# ESP32 explainer: fully animated long video (1920x1080, 30 fps) with the fox narrator.
# Each segment of narration.json has a scene below; elements appear when the narration reaches the
# word that introduces them (KW needles). Every spec on screen is from Espressif's datasheets
# (ESP32 v5.3, ESP32-S2/S3/C3/C6/C5/H2/P4, ESP8684 = C2) and ESP-IDF docs (get-started, soc_caps.h).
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

# ---- scenes ----
HEAD = {"intro": ("WELCOME", "ESP32, explained"), "what": ("BASICS", "What is an ESP32?"), "board": ("BASICS", "Chip → module → board"),
        "arch": ("ARCHITECTURE", "Inside the original ESP32"), "memory": ("ARCHITECTURE", "Where your code lives"),
        "periph": ("ARCHITECTURE", "Pins and peripherals"), "power": ("ARCHITECTURE", "Power modes"), "family": ("MODELS", "The ESP32 family"),
        "family2": ("MODELS", "Two rule-breakers"), "table": ("MODELS", "Side by side"), "pick": ("MODELS", "Which one should you buy?"),
        "uses": ("USE CASES", "What people build with it"), "pros": ("PROS & CONS", "The pros"), "cons": ("PROS & CONS", "The cons"),
        "answer": ("THE RIDDLE", "How a sleeping chip notices the door"), "outro": ("NEXT", "What's coming")}

def s_hook(img, d, t):
    s = SEG["hook"]; lt = t - s["t0"]; p0 = eout((lt + 0.3) / 0.8)
    t_send, t_sleep, t_x, t_rid = kw("hook", "sending"), kw("hook", "sleeps"), kw("hook", "twenty four thousand"), kw("hook", "riddle")
    asleep = ease((t - t_sleep) / 0.8); cx, cy = 470, 500
    if t_send - 0.2 < t < t_sleep + 0.6: waves(d, cx, cy, t, BLUE, (1 - asleep) * ease((t - t_send) / 0.4), r0=190, spread=230, start=-40, end=40)
    chip(d, cx, cy, 300, "ESP32", p0, glow=mix(RED, 1 - asleep) if t > t_send else None, dim=asleep)
    text(d, (cx, cy + 250), "smaller than your fingernail", font(FS, 30), mix(DIM, p0), "mm")
    if asleep > 0:
        for k in range(3):
            ph = (t * 0.5 + k / 3) % 1; text(d, (cx + 150 + ph * 70 + k * 10, cy - 160 - ph * 120), "z", font(FK, 34 + k * 10), mix(PURPLE, asleep * (1 - ph)))
    # current meter
    pm = eout((t - t_send + 0.2) / 0.6)
    if pm > 0:
        card(d, (820, 250, 1450, 640), pm)
        text(d, (860, 285), "CURRENT DRAW", font(FB, 26), mix(DIM, pm))
        k = ease((t - t_sleep) / 1.6); val = math.exp(math.log(240e3) * (1 - k) + math.log(10) * k)  # µA, log tween
        s_val = f"{val / 1000:.0f} mA" if val >= 1000 else f"{val:.0f} µA"
        col = RED if k < 0.5 else GREEN
        text(d, (1135, 420), s_val, font(FK, 120), mix(col, pm), "mm")
        text(d, (1135, 520), "Wi-Fi sending" if k < 0.5 else "deep sleep", font(FS, 34), mix(TXT, pm), "mm")
        frac = math.log10(val) / math.log10(240e3)
        d.rounded_rectangle((860, 575, 1410, 600), 12, fill=mix(PANEL2, pm)); d.rounded_rectangle((860, 575, 860 + max(24, 550 * frac), 600), 12, fill=mix(col, pm))
    px = eout((t - t_x) / 0.5)
    if px > 0:
        d.rounded_rectangle((900, 670, 1370, 760), 45, fill=mix(GREEN, px)); text(d, (1135, 715), "24,000× less", font(FK, 50), mix((10, 30, 16), px, GREEN), "mm")
    pr = eout((t - t_rid) / 0.6)
    if pr > 0:
        y = 900 - 40 * pr; card(d, (110, y - 55, 1460, y + 55), pr, PURPLE, (30, 24, 48))
        put_emoji(img, "🧩", 165, y, 58, pr); put_emoji(img, "🚪", 1405, y, 58, pr)
        text(d, (215, y), "Riddle: the chip is fast asleep. How does it notice your door opening?", font(FB, 32), mix(TXT, pr), "lm")

def s_intro(img, d, t):
    p = eout((t - SEG["intro"]["t0"] + 0.3) / 0.7)
    chip(d, 330, 470, 250, "ESP32", p, glow=ORANGE)
    text(d, (560, 330), "ESP32", font(FK, 120), mix(TXT, p)); text(d, (565, 470), "explained", font(FB, 56), mix(ORANGE, p))
    items = [("what it is", "🔎", "What it is"), ("inside", "🧠", "What's inside"), ("models", "🧬", "All the models"),
             ("build", "🛠️", "What people build"), ("pros and cons", "⚖️", "Pros and cons")]
    for i, (nd, em, lab) in enumerate(items):
        q = app(t, "intro", nd); x = 140 + i * 268; y = 640
        card(d, (x, y + 20 * (1 - q), x + 248, y + 150 + 20 * (1 - q)), q, ORANGE if i == 0 else LINE)
        put_emoji(img, em, x + 124, y + 50 + 20 * (1 - q), 50, q); text(d, (x + 124, y + 115 + 20 * (1 - q)), lab, font(FB, 26), mix(TXT, q), "mm")
    q = app(t, "intro", "datasheets")
    if q > 0:
        put_emoji(img, "📄", 160, 860, 40, q); text(d, (195, 860), "Every number: Espressif's official datasheets", font(FS, 30), mix(GREEN, q), "lm")

def s_what(img, d, t):
    q1 = app(t, "what", "microcontroller"); q2 = app(t, "what", "Espressif")
    text(d, (CX0, 210), "A microcontroller: a tiny computer that runs one program", font(FB, 36), mix(TXT, q1))
    text(d, (CX0, 262), "made by Espressif", font(FS, 30), mix(DIM, q2))
    tiles = [("processor", "🧠", "Processor", BLUE), ("memory", "💾", "Memory", PURPLE), ("Wi-Fi radio", "📶", "Wi-Fi", TEAL),
             ("Bluetooth radio", "🔵", "Bluetooth", BLUE), ("pins", "📍", "Input/output pins", GOLD)]
    merge = ease((t - kw("what", "all on one piece")) / 1.2); soc = app(t, "what", "system on a chip")
    ccx, ccy = 560, 620
    for i, (nd, em, lab, col) in enumerate(tiles):
        q = app(t, "what", nd); ang = -math.pi / 2 + i * 2 * math.pi / 5; R = 300 * (1 - merge) + 0
        x = ccx + R * math.cos(ang) * 1.25; y = ccy + R * math.sin(ang) * 0.72
        if merge < 0.98:
            sc = 1 - 0.6 * merge; w2, h2 = 120 * sc, 56 * sc
            card(d, (x - w2, y - h2, x + w2, y + h2), q * (1 - merge * 0.6), col)
            put_emoji(img, em, x - w2 + 40 * sc, y, int(44 * sc), q * (1 - merge)); text(d, (x - w2 + 76 * sc, y), lab, font(FB, 24 * sc + 1), mix(TXT, q * (1 - merge)), "lm")
    if merge > 0.5 or soc > 0:
        pc = max(ease((merge - 0.5) / 0.5), soc * 0.6); chip(d, ccx, ccy, 230, "ESP32", pc, glow=ORANGE if merge > 0.9 else None)
        if merge > 0.9: text(d, (ccx, ccy + 190), "everything on one piece of silicon", font(FS, 28), mix(ORANGE, ease((merge - 0.9) / 0.1)), "mm")
    if soc > 0:
        card(d, (980, 360, 1440, 480), soc, ORANGE); text(d, (1210, 400), "System on a Chip", font(FK, 38), mix(TXT, soc), "mm")
        text(d, (1210, 448), "(SoC)", font(FS, 28), mix(ORANGE, soc), "mm")
    qb = app(t, "what", "Before chips like this")
    if qb > 0:
        card(d, (980, 540, 1440, 650), qb, RED, (40, 22, 26)); text(d, (1210, 575), "before", font(FB, 24), mix(RED, qb), "mm")
        text(d, (1210, 615), "MCU + a separate Wi-Fi chip", font(FS, 26), mix(TXT, qb), "mm")
        card(d, (980, 680, 1440, 790), qb, GREEN, (20, 38, 28)); text(d, (1210, 715), "ESP32", font(FB, 24), mix(GREEN, qb), "mm")
        text(d, (1210, 755), "one chip does it all", font(FS, 26), mix(TXT, qb), "mm")

def s_board(img, d, t):
    st_mod = ease((t - kw("board", "inside a module")) / 1.0); st_brd = ease((t - kw("board", "development board")) / 1.0)
    p0 = eout((t - SEG["board"]["t0"] + 0.3) / 0.6)
    if st_brd <= 0:  # chip, then module around it
        cx, cy = 775, 520; sz = 220 * (1 - 0.35 * st_mod)
        if st_mod > 0:
            mw, mh = 520 * st_mod + sz, 380 * st_mod + sz
            card(d, (cx - mw / 2, cy - mh / 2 - 40 * st_mod, cx + mw / 2, cy + mh / 2), st_mod, (120, 128, 140), (150, 156, 166), r=10)
            text(d, (cx, cy - 30), "metal shield", font(FB, 34), mix((40, 44, 52), st_mod, (150, 156, 166)), "mm")
            text(d, (cx, cy + 20), "chip + flash inside", font(FS, 26), mix((60, 64, 72), st_mod, (150, 156, 166)), "mm")
            ay = cy - mh / 2 - 40 * st_mod; d.rectangle((cx - mw / 2, ay - 90 * st_mod, cx + mw / 2, ay), fill=mix((20, 60, 120), st_mod))
            pts = [(cx - mw / 2 + 30 + k * (mw - 60) / 12, ay - 20 - (60 * st_mod if k % 2 else 0)) for k in range(13)]
            d.line(pts, fill=mix(GOLD, st_mod), width=5); text(d, (cx + mw / 2 + 20, ay - 45 * st_mod), "antenna", font(FB, 28), mix(GOLD, app(t, "board", "antenna")), "lm")
        else: chip(d, cx, cy, sz, "ESP32", p0)
        return
    q = st_brd; X0, Y0, X1, Y1 = 260, 330, 1290, 700
    d.rounded_rectangle((X0, Y0, X1, Y1), 18, fill=mix((18, 56, 112), q), outline=mix((40, 90, 160), q), width=3)
    for k in range(19):  # pin headers
        x = X0 + 70 + k * (X1 - X0 - 140) / 18
        for y in (Y0 + 28, Y1 - 28): d.ellipse((x - 11, y - 11, x + 11, y + 11), fill=mix(GOLD, q)); d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=mix((40, 40, 40), q))
    mx0, my0, mx1, my1 = 870, 395, 1240, 635  # module (antenna to the right)
    d.rectangle((mx1 - 90, my0, mx1, my1), fill=mix((22, 70, 140), q))
    d.line([(mx1 - 75 + (k % 2) * 55, my0 + 20 + k * 18) for k in range(12)], fill=mix(GOLD, q), width=4)
    d.rounded_rectangle((mx0, my0, mx1 - 95, my1), 8, fill=mix((158, 164, 174), q), outline=mix((110, 116, 126), q), width=3)
    text(d, ((mx0 + mx1 - 95) / 2, (my0 + my1) / 2), "ESP32", font(FK, 40), mix((50, 54, 62), q, (158, 164, 174)), "mm")
    d.rounded_rectangle((X0 - 40, 470, X0 + 40, 560), 8, fill=mix((176, 180, 188), q))       # USB
    d.rectangle((470, 485, 530, 545), fill=mix((20, 20, 24), q))                               # regulator
    for k in range(3): d.rectangle((476 + k * 20, 545, 484 + k * 20, 560), fill=mix((180, 180, 180), q))
    for by, lab in ((410, "BOOT"), (620, "EN")):
        d.rounded_rectangle((360, by - 22, 420, by + 22), 6, fill=mix((210, 210, 214), q)); d.ellipse((376, by - 12, 404, by + 12), fill=mix((40, 40, 44), q))
        text(d, (430, by), lab, font(FB, 20), mix(TXT, q), "lm")
    labels = [("U S B port", "USB: power + programming", (X0, 515), (330, 790)), ("regulator", "regulator: 5 V → 3.3 V", (500, 515), (420, 860)),
              ("boot and enable", "BOOT + EN buttons", (390, 410), (300, 230)), ("rows of pins", "pins → breadboard", (700, Y0 + 28), (700, 230)),
              ("module", "module: chip + flash + antenna", (1050, 395), (1080, 230))]
    for nd, lab, (ax, ay), (lx, ly) in labels:
        p = app(t, "board", nd)
        if p <= 0: continue
        d.line((ax, ay, lx, ly + (20 if ly < ay else -20)), fill=mix(ORANGE, p), width=3); d.ellipse((ax - 7, ay - 7, ax + 7, ay + 7), fill=mix(ORANGE, p))
        f = font(FB, 28); tw = d.textlength(lab, font=f)
        d.rounded_rectangle((lx - tw / 2 - 16, ly - 24, lx + tw / 2 + 16, ly + 24), 12, fill=mix(PANEL, p), outline=mix(ORANGE, p), width=2)
        text(d, (lx, ly), lab, f, mix(TXT, p), "mm")

ARCH = [("two processor cores", "cpu", (520, 260, 960, 470), BLUE), ("R O M", "rom", (520, 510, 735, 640), PURPLE), ("S R A M", "sram", (745, 510, 960, 640), PURPLE),
        ("R T C domain", "rtc", (90, 260, 450, 640), GREEN), ("Wi-Fi four", "wifi", (1030, 260, 1440, 400), TEAL), ("Bluetooth four", "bt", (1030, 410, 1440, 520), BLUE),
        ("encryption", "crypto", (1030, 530, 1440, 640), RED), ("peripherals", "per", (90, 690, 1440, 800), GOLD)]
def s_arch(img, d, t):
    seen = [(kw("arch", nd), key, box, col) for nd, key, box, col in ARCH]
    cur = max([x for x in seen if x[0] <= t], key=lambda x: x[0], default=None)
    d.rounded_rectangle((60, 230, 1470, 830), 28, outline=mix(LINE, eout((t - SEG["arch"]["t0"]) / 0.6)), width=3)
    for ta, key, (x0, y0, x1, y1), col in seen:
        p = eout((t - ta) / 0.5)
        if p <= 0: continue
        hot = cur and cur[1] == key and t - ta < 6
        d.rounded_rectangle((x0, y0, x1, y1), 16, fill=mix((col[0] // 5 + 14, col[1] // 5 + 14, col[2] // 5 + 18), p), outline=mix(col, p), width=6 if hot else 3)
        cxm = (x0 + x1) / 2
        if key == "cpu":
            for k in range(2):
                bx = x0 + 30 + k * 205; d.rounded_rectangle((bx, y0 + 70, bx + 180, y0 + 160), 12, fill=mix(PANEL2, p), outline=mix(BLUE, p), width=2)
                text(d, (bx + 90, y0 + 115), f"Core {k}", font(FB, 30), mix(TXT, p), "mm")
            text(d, (cxm, y0 + 35), "2 × Xtensa LX6", font(FK, 32), mix(TXT, p), "mm"); text(d, (cxm, y1 - 30), "up to 240 MHz", font(FB, 28), mix(BLUE, p), "mm")
        elif key in ("rom", "sram"):
            text(d, (cxm, y0 + 45), "ROM" if key == "rom" else "SRAM", font(FB, 28), mix(DIM, p), "mm"); text(d, (cxm, y0 + 92), "448 KB" if key == "rom" else "520 KB", font(FK, 38), mix(TXT, p), "mm")
        elif key == "rtc":
            text(d, (cxm, y0 + 40), "RTC domain", font(FK, 32), mix(GREEN, p), "mm"); text(d, (cxm, y0 + 78), "the low-power island", font(FS, 24), mix(DIM, p), "mm")
            for i, lab in enumerate(("ULP co-processor", "16 KB RTC memory", "RTC timer + pins")):
                yy = y0 + 125 + i * 80; d.rounded_rectangle((x0 + 25, yy, x1 - 25, yy + 62), 12, fill=mix(PANEL2, p), outline=mix(GREEN, p), width=2)
                text(d, (cxm, yy + 31), lab, font(FB, 26), mix(TXT, p), "mm")
        elif key == "wifi":
            text(d, (x0 + 25, y0 + 38), "Wi-Fi 4 · 802.11 b/g/n", font(FB, 30), mix(TXT, p), "lm"); text(d, (x0 + 25, y0 + 90), "2.4 GHz · up to 150 Mbps", font(FS, 26), mix(TEAL, p), "lm")
        elif key == "bt":
            text(d, (x0 + 25, y0 + 36), "Bluetooth 4.2", font(FB, 30), mix(TXT, p), "lm"); text(d, (x0 + 25, y0 + 80), "Classic + Low Energy", font(FS, 26), mix(BLUE, p), "lm")
        elif key == "crypto":
            text(d, (x0 + 25, y0 + 36), "Crypto hardware", font(FB, 30), mix(TXT, p), "lm"); text(d, (x0 + 25, y0 + 80), "AES · SHA · RSA · secure boot", font(FS, 24), mix(RED, p), "lm")
        elif key == "per":
            text(d, (cxm, y0 + 55), "Peripherals:  GPIO · ADC · DAC · touch · UART · SPI · I²C · I²S · PWM · CAN · Ethernet", font(FB, 30), mix(TXT, p), "mm")
    # buses from the CPU, with data moving
    bp = eout((t - kw("arch", "peripherals")) / 0.6)
    if bp > 0:
        for pts, col in (([(520, 365), (450, 365)], GREEN), ([(960, 330), (1030, 330)], TEAL), ([(960, 465), (1030, 465)], BLUE),
                         ([(960, 585), (1030, 585)], RED), ([(740, 640), (740, 690)], GOLD)):
            d.line(pts, fill=mix(col, bp), width=5); flow_dots(d, pts, t, col, bp, n=2, speed=0.8, r=6)
    q = app(t, "arch", "two processor cores")
    text(d, (CX0, 860), "Source: ESP32 Series Datasheet v5.3 (Espressif)", font(FR, 22), mix(DIM, q))

def s_memory(img, d, t):
    pf, pq, pc, ps, pk = (app(t, "memory", n) for n in ("external flash chip", "quad S P I", "A cache", "S R A M holds", "two cores share"))
    ph = app(t, "memory", "doesn't live inside")
    if ph > 0:
        d.rounded_rectangle((CX0, 205, CX0 + 640, 275), 35, fill=mix((50, 36, 20), ph)); text(d, (CX0 + 320, 240), "Surprise: your code lives OFF the chip", font(FB, 30), mix(ORANGE, ph), "mm")
    chip(d, 230, 520, 200, "FLASH", pf, sub="your program")
    if pq > 0:
        for k in range(4):
            y = 470 + k * 33; d.line((345, y, 520, y), fill=mix(GOLD, pq), width=4); flow_dots(d, [(345, y), (520, y)], t + k * 0.13, ORANGE, pq * (pc > 0.5 or 0.4), n=2, speed=0.9, r=6)
        text(d, (432, 620), "Quad SPI · 4 data lines", font(FB, 24), mix(GOLD, pq), "mm")
    card(d, (525, 430, 735, 610), pc, ORANGE); text(d, (630, 495), "Cache", font(FK, 36), mix(TXT, pc), "mm"); text(d, (630, 545), "fast copy", font(FS, 24), mix(ORANGE, pc), "mm")
    if pc > 0: d.line((735, 520, 860, 520), fill=mix(ORANGE, pc), width=5); flow_dots(d, [(735, 520), (860, 520)], t, ORANGE, pc, n=2, speed=1.0, r=6)
    pcores = max(pc, pk)
    for k in range(2):
        y0 = 330 + k * 200; act = pk * (0.55 + 0.45 * abs(math.sin(t * (3.1 + k * 1.7))))
        card(d, (860, y0, 1180, y0 + 170), pcores, BLUE)
        text(d, (1020, y0 + 45), f"Core {k}", font(FK, 34), mix(TXT, pcores), "mm")
        text(d, (1020, y0 + 92), ("radio stack" if k == 0 else "your code") if pk > 0 else "", font(FB, 26), mix(TEAL if k == 0 else ORANGE, pk), "mm")
        d.rounded_rectangle((895, y0 + 125, 1145, y0 + 145), 10, fill=mix(PANEL2, pcores)); d.rounded_rectangle((895, y0 + 125, 895 + 250 * act, y0 + 145), 10, fill=mix(TEAL if k == 0 else ORANGE, pk))
    card(d, (1220, 380, 1460, 660), ps, PURPLE); text(d, (1340, 440), "SRAM", font(FK, 36), mix(TXT, ps), "mm")
    for i, l in enumerate(("variables", "Wi-Fi buffers", "520 KB")): text(d, (1340, 500 + i * 45), l, font(FS, 26), mix(PURPLE if i < 2 else DIM, ps), "mm")

PERIPH = [("thirty four", "📍", "34 GPIO pins", "programmable", GOLD), ("G P I O matrix", "🔀", "GPIO matrix", "route signals to most pins", GOLD),
          ("twelve bit", "📈", "ADC · 12-bit", "up to 18 channels", TEAL), ("two eight bit", "🎚️", "DAC · 8-bit × 2", "make a voltage", TEAL),
          ("ten touch", "👆", "Touch × 10", "copper pad = button", PURPLE), ("U A R T", "🔌", "UART · SPI · I²C · I²S", "talk to chips + audio", BLUE),
          ("P W M", "💡", "PWM", "LEDs + motors", ORANGE), ("C A N", "🚗", "CAN-compatible (TWAI)", "cars + machines", RED), ("Ethernet", "🌐", "Ethernet MAC", "wired network", GREEN)]
def s_periph(img, d, t):
    pc = eout((t - SEG["periph"]["t0"] + 0.3) / 0.6); chip(d, CXM, 530, 230, "ESP32", pc, glow=GOLD)
    for i, (nd, em, lab, sub, col) in enumerate(PERIPH):
        p = app(t, "periph", nd); left = i < 5; j = i if left else i - 5
        x0 = 80 if left else 1080; y0 = 200 + j * 128 + (0 if left else 64); x1 = x0 + 400
        if p <= 0: continue
        dx = (-40 if left else 40) * (1 - p); card(d, (x0 + dx, y0, x1 + dx, y0 + 108), p, col)
        put_emoji(img, em, x0 + dx + 48, y0 + 54, 46, p)
        text(d, (x0 + dx + 92, y0 + 36), lab, font(FB, 27), mix(TXT, p), "lm"); text(d, (x0 + dx + 92, y0 + 74), sub, font(FS, 22), mix(col, p), "lm")
        ax = x1 + dx if left else x0 + dx; bx = CXM - 135 if left else CXM + 135
        d.line((ax, y0 + 54, bx, 530 + (y0 + 54 - 530) * 0.25), fill=mix(col, p * 0.7), width=3)
        flow_dots(d, [(bx, 530 + (y0 + 54 - 530) * 0.25), (ax, y0 + 54)], t + i * 0.17, col, p, n=1, speed=0.7, r=5)

POWER = [("Sending Wi-Fi", "Wi-Fi sending", 240e3, None, "240 mA", RED), ("radio off", "CPU on, radio off", 68e3, 20e3, "20–68 mA", ORANGE),
         ("light sleep", "Light sleep", 800, None, "0.8 mA", GOLD), ("deep sleep", "Deep sleep", 10, None, "10 µA", GREEN), ("hibernation", "Hibernation", 5, None, "5 µA", TEAL)]
def s_power(img, d, t):
    X0, X1, Y0 = 430, 1430, 240; dec = 6  # 1 µA .. 1 A
    pg = eout((t - SEG["power"]["t0"] + 0.3) / 0.6); hot = app(t, "power", "Look at this chart")
    for k in range(dec + 1):
        x = X0 + (X1 - X0) * k / dec; d.line((x, Y0 - 10, x, Y0 + 5 * 115 + 10), fill=mix((60, 66, 84) if hot < 0.5 else (110, 96, 60), pg), width=2)
        text(d, (x, Y0 + 5 * 115 + 30), ["1 µA", "10 µA", "100 µA", "1 mA", "10 mA", "100 mA", "1 A"][k], font(FS, 22), mix(GOLD if hot > 0.5 else DIM, pg), "mm")
    if hot > 0: text(d, (X1, Y0 - 45), "each line = 10× more current", font(FB, 28), mix(GOLD, hot), "rm")
    for i, (nd, lab, v, v2, vs, col) in enumerate(POWER):
        p = app(t, "power", nd, 0.9); y = Y0 + i * 115
        if p <= 0: continue
        text(d, (X0 - 25, y + 40), lab, font(FB, 30), mix(TXT, p), "rm")
        L = (X1 - X0) * math.log10(v) / dec * eout(p)
        if v2: d.rounded_rectangle((X0, y + 12, X0 + (X1 - X0) * math.log10(v2) / dec * eout(p), y + 68), 12, fill=mix(col, p))
        d.rounded_rectangle((X0, y + 12, X0 + max(20, L), y + 68), 12, fill=mix(col, p * (0.55 if v2 else 1)))
        text(d, (X0 + L + 18, y + 40), vs, font(FK, 32), mix(col, p), "lm")
    q = app(t, "power", "R T C domain stays on")
    if q > 0: text(d, (X0, Y0 + 3 * 115 + 85), "only the RTC domain stays on", font(FS, 22), mix(GREEN, q))
    text(d, (CX0, 880), "Source: ESP32 datasheet v5.3, Tables 4-2 and 5-4 (3.3 V, 25 °C)", font(FR, 22), mix(DIM, pg))

FAM = [("The original", "ESP32", ["2 × Xtensa LX6 · 240 MHz", "Wi-Fi 4 + Bluetooth Classic & LE"], ORANGE, 0, 0),
       ("S two", "ESP32-S2", ["1 × Xtensa LX7 · 240 MHz", "native USB · no Bluetooth"], ORANGE, 0, 1),
       ("S three", "ESP32-S3", ["2 × Xtensa LX7 · 240 MHz", "BLE 5 · vector instructions for AI"], ORANGE, 0, 2),
       ("C two", "ESP32-C2", ["RISC-V · 120 MHz", "simple, high-volume products"], TEAL, 1, 0),
       ("C three", "ESP32-C3", ["RISC-V · 160 MHz", "Wi-Fi 4 + BLE 5"], TEAL, 1, 1),
       ("C six", "ESP32-C6", ["RISC-V · 160 MHz", "Wi-Fi 6 + Thread/Zigbee"], TEAL, 1, 2),
       ("C five", "ESP32-C5", ["RISC-V · 240 MHz", "Wi-Fi 6 on 2.4 + 5 GHz"], TEAL, 1, 3)]
def s_family(img, d, t):
    pr0 = app(t, "family", "The original"); pr1 = app(t, "family", "the C chips")
    for r, (lab, col, p) in enumerate((("Xtensa cores", ORANGE, pr0), ("risk five", TEAL, pr1))):
        if p <= 0: continue
        y = 250 + r * 320; text(d, (CX0, y - 45), "Xtensa cores" if r == 0 else "RISC-V cores (open design)", font(FB, 28), mix(col, p))
        d.line((CX0, y - 15, CX0 + 1380 * eout(p), y - 15), fill=mix(col, p * 0.6), width=3)
    for nd, name, lines, col, r, c in FAM:
        p = app(t, "family", nd)
        if p <= 0: continue
        x0 = CX0 + c * 350; y0 = 250 + r * 320 + 30 * (1 - p)
        card(d, (x0, y0, x0 + 330, y0 + 215), p, col)
        text(d, (x0 + 24, y0 + 45), name, font(FK, 36), mix(TXT, p), "lm")
        yy = y0 + 100
        for i, l in enumerate(lines):
            for ll in wrap(d, l, font(FS, 22), 290): text(d, (x0 + 24, yy), ll, font(FS, 22), mix(col if i == 0 else DIM, p), "lm"); yy += 30
            yy += 8

def s_family2(img, d, t):
    for k, (nd, name, em, lines, col) in enumerate((("H two", "ESP32-H2", "🔋", [("H two has no Wi-Fi", "no Wi-Fi at all"), ("Bluetooth low energy", "Bluetooth LE 5.3 + Thread / Zigbee"),
                                                     ("battery powered", "RISC-V · 96 MHz · battery sensors")], GREEN),
                                                    ("P four", "ESP32-P4", "📷", [("no radio either", "no radio at all"), ("four hundred", "2 × RISC-V · up to 400 MHz"),
                                                     ("high speed U S B", "USB 2.0 High-Speed · Ethernet"), ("M I P I", "MIPI cameras + displays")], PURPLE))):
        p = app(t, "family2", nd); x0 = CX0 + k * 720
        if p <= 0: continue
        card(d, (x0, 230, x0 + 680, 700), p, col); put_emoji(img, em, x0 + 600, 300, 70, p)
        text(d, (x0 + 35, 300), name, font(FK, 54), mix(TXT, p), "lm")
        for i, (n2, l) in enumerate(lines):
            q = app(t, "family2", n2)
            if q <= 0: continue
            y = 400 + i * 72; d.ellipse((x0 + 38, y - 9, x0 + 56, y + 9), fill=mix(RED if i == 0 else col, q))
            text(d, (x0 + 75, y), l, font(FB, 30), mix(TXT, q), "lm")
    q = app(t, "family2", "pairs it with")
    if q > 0:
        card(d, (790, 740, 1470, 840), q, TEAL); text(d, (1130, 790), "+ ESP32-C5 or C6 for Wi-Fi", font(FB, 32), mix(TEAL, q), "mm")
        d.line((1130, 740, 1130, 700), fill=mix(TEAL, q), width=4)

TABLE = [("ESP32", "2× Xtensa LX6", "240", "Wi-Fi 4", "4.2 Classic + LE", "—"), ("ESP32-S2", "1× Xtensa LX7", "240", "Wi-Fi 4", "—", "—"),
         ("ESP32-S3", "2× Xtensa LX7", "240", "Wi-Fi 4", "LE 5", "—"), ("ESP32-C2", "1× RISC-V", "120", "Wi-Fi 4", "LE 5.3", "—"),
         ("ESP32-C3", "1× RISC-V", "160", "Wi-Fi 4", "LE 5", "—"), ("ESP32-C6", "1× RISC-V", "160", "Wi-Fi 6", "LE 5.3", "✓"),
         ("ESP32-C5", "1× RISC-V", "240", "Wi-Fi 6 · 2.4+5 GHz", "LE 6.0", "✓"), ("ESP32-H2", "1× RISC-V", "96", "—", "LE 5.3", "✓"),
         ("ESP32-P4", "2× RISC-V", "400", "— (add C5/C6)", "—", "—")]
COLS = [("Model", 70, 220), ("CPU", 290, 250), ("Max MHz", 540, 160), ("Wi-Fi", 700, 300), ("Bluetooth", 1000, 270), ("Thread/Zigbee", 1270, 210)]
def s_table(img, d, t):
    t0 = SEG["table"]["t0"]; Y0, RH = 215, 64
    hl = {2: app(t, "table", "clock speeds"), 1: app(t, "table", "the cores"), 3: app(t, "table", "the radios"), 4: app(t, "table", "the radios")}
    last = max((k for k, v in hl.items() if v > 0), default=None, key=lambda k: [kw("table", "clock speeds"), kw("table", "the cores"), kw("table", "the radios"), kw("table", "the radios")][k - 1])
    for ci, (name, x, w) in enumerate(COLS):
        on = (last == ci) or (last in (3, 4) and ci in (3, 4))
        if on: d.rounded_rectangle((x - 6, Y0 - 8, x + w - 6, Y0 + RH * 10 + 4), 12, fill=mix((38, 34, 22), hl.get(ci, 0)), outline=mix(GOLD, hl.get(ci, 0)), width=3)
        text(d, (x + 8, Y0 + 30), name, font(FB, 24), mix(GOLD if on else DIM, eout((t - t0 + 0.3) / 0.5)), "lm")
    for r, row in enumerate(TABLE):
        p = eout((t - t0 - 0.25 * r) / 0.5); y = Y0 + RH * (r + 1)
        if p <= 0: continue
        if r % 2 == 0: d.rectangle((CX0 - 6, y, 1480, y + RH), fill=mix((20, 23, 31), p))
        for ci, (name, x, w) in enumerate(COLS):
            v = row[ci]; col = TXT if ci == 0 else (DIM if v.startswith("—") else TXT)
            if ci == 2 and row[0] in ("ESP32-H2", "ESP32-P4") and hl[2] > 0: col = GOLD
            if ci == 4 and r == 0 and app(t, "table", "classic Bluetooth") > 0: col = ORANGE
            if ci == 1: col = ORANGE if "Xtensa" in v else TEAL
            text(d, (x + 8, y + RH / 2), v, font(FB if ci in (0, 2) else FS, 25 if ci != 3 else 23), mix(col, p), "lm")
    q = app(t, "table", "classic Bluetooth")
    if q > 0: text(d, (CX0, Y0 + RH * 10 + 40), "Only the original ESP32 has classic Bluetooth (used by many wireless speakers)", font(FB, 26), mix(ORANGE, q))
    text(d, (1470, 170), "Sources: Espressif datasheets for each chip · ESP-IDF docs", font(FR, 22), mix(DIM, eout((t - t0) / 0.5)), "ra")

PICK = [("Just learning", "🎓", "Learning · want the most tutorials", "ESP32 or S3"), ("Camera, voice", "🎙️", "Camera, voice, a bit of AI", "S3"),
        ("cheap Wi-Fi sensor", "🌡️", "A cheap Wi-Fi sensor", "C3 or C2"), ("smart home device", "🏠", "Smart home on Thread / Zigbee", "C6 · H2 on battery"),
        ("five gigahertz", "📶", "5 GHz Wi-Fi", "C5"), ("touch screen", "🖥️", "Touch screen or a powerful camera", "P4")]
def s_pick(img, d, t):
    for i, (nd, em, need, pick) in enumerate(PICK):
        p = app(t, "pick", nd); y = 215 + i * 108
        if p <= 0: continue
        card(d, (CX0, y, 1010, y + 92), p); put_emoji(img, em, CX0 + 50, y + 46, 46, p)
        text(d, (CX0 + 100, y + 46), need, font(FB, 30), mix(TXT, p), "lm")
        q = eout((t - kw("pick", nd) - 0.7) / 0.5)
        if q > 0:
            d.line((1010, y + 46, 1080, y + 46), fill=mix(ORANGE, q), width=4); d.polygon([(1080, y + 34), (1100, y + 46), (1080, y + 58)], fill=mix(ORANGE, q))
            d.rounded_rectangle((1110, y + 6, 1470, y + 86), 40, fill=mix((60, 36, 18), q), outline=mix(ORANGE, q), width=3)
            text(d, (1290, y + 46), pick, font(FK, 32), mix(TXT, q), "mm")

USES = [("smart homes", "🏠", "Smart home"), ("industrial automation", "🏭", "Industrial automation"), ("health care", "🩺", "Health care"),
        ("smart agriculture", "🌾", "Smart agriculture"), ("audio devices", "🔊", "Audio devices"), ("cameras for video", "📷", "Video cameras"),
        ("speech and image", "🗣️", "Speech + image recognition"), ("service robots", "🤖", "Service robots"), ("data loggers", "📊", "Low-power data loggers")]
REAL = [("smart plugs", "🔌", "smart plugs + lights"), ("weather stations", "🌦️", "weather stations"), ("plant monitors", "🪴", "plant monitors"),
        ("door alarms", "🚪", "door alarms"), ("robot controllers", "🦾", "robot controllers"), ("Wi-Fi cameras", "📹", "Wi-Fi cameras")]
def s_uses(img, d, t):
    for i, (nd, em, lab) in enumerate(USES):
        p = app(t, "uses", nd); r, c = divmod(i, 3); x0 = CX0 + c * 470; y0 = 200 + r * 150
        if p <= 0: continue
        card(d, (x0, y0 + 15 * (1 - p), x0 + 445, y0 + 130 + 15 * (1 - p)), p); put_emoji(img, em, x0 + 60, y0 + 65 + 15 * (1 - p), 58, p)
        for k, l in enumerate(wrap(d, lab, font(FB, 28), 320)): text(d, (x0 + 115, y0 + 65 + 15 * (1 - p) + (k - (len(wrap(d, lab, font(FB, 28), 320)) - 1) / 2) * 34), l, font(FB, 28), mix(TXT, p), "lm")
    q0 = app(t, "uses", "In practice")
    if q0 > 0: text(d, (CX0, 680), "In practice:", font(FB, 28), mix(ORANGE, q0))
    for i, (nd, em, lab) in enumerate(REAL):
        p = app(t, "uses", nd); r, c = divmod(i, 3); x0 = CX0 + c * 470; y0 = 725 + r * 75
        if p <= 0: continue
        d.rounded_rectangle((x0, y0, x0 + 445, y0 + 62), 31, fill=mix((48, 34, 22), p), outline=mix(ORANGE, p), width=2)
        put_emoji(img, em, x0 + 38, y0 + 31, 36, p); text(d, (x0 + 70, y0 + 31), lab, font(FB, 26), mix(TXT, p), "lm")
    text(d, (CX0 + 1410, 170), "Areas listed in the ESP32 datasheet", font(FR, 22), mix(DIM, app(t, "uses", "datasheet lists")), "ra")

PROS = [("built in", "Wi-Fi + Bluetooth built in", "no extra radio chips"), ("fast for a microcontroller", "Fast", "up to 240 MHz on two cores"),
        ("deep sleep is tiny", "Tiny deep sleep", "10 µA, so batteries last a long time"), ("hardware for security", "Security hardware", "AES · SHA · RSA · secure boot · flash encryption"),
        ("huge choice", "A model for every job", "S, C, H and P series"), ("program it in many ways", "Many ways to program", "ESP-IDF · Arduino · MicroPython · Rust")]
CONS = [("radio is hungry", "Power-hungry radio", "240 mA peaks can reset a weak power supply"), ("three point three volts", "3.3 V only", "absolute max 3.6 V: 5 V sensors need a level shifter"),
        ("Some pins are tricky", "Tricky pins", "5 strapping pins decide booting · 6 are input-only"), ("calibration", "ADC needs calibration", "for accurate readings"),
        ("two point four gigahertz", "Mostly 2.4 GHz only", "the C5 adds 5 GHz"), ("not a Raspberry Pi", "Not a Raspberry Pi", "no desktop operating system")]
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
    t_open, t_wake, t_wifi, t_sleep = kw("answer", "The door opens"), kw("answer", "chip is awake"), kw("answer", "on Wi-Fi"), kw("answer", "back to sleep")
    awake = ease((t - t_wake) / 0.6) * (1 - ease((t - t_sleep - 0.8) / 1.0))
    p0 = eout((t - SEG["answer"]["t0"] + 0.3) / 0.6)
    X0, Y0, X1, Y1 = 560, 300, 1040, 720
    d.rounded_rectangle((X0, Y0, X1, Y1), 24, fill=mix((30, 33, 42), p0), outline=mix((80, 86, 100), p0), width=4)
    text(d, ((X0 + X1) / 2, Y0 - 30), "ESP32 in deep sleep", font(FB, 28), mix(DIM, p0), "mm")
    for k in range(2):  # main cores
        bx = X0 + 30 + k * 215; col = mix(ORANGE, awake, (44, 46, 56))
        d.rounded_rectangle((bx, Y0 + 30, bx + 200, Y0 + 190), 14, fill=mix(col, p0), outline=mix(ORANGE if awake > 0.5 else (70, 74, 86), p0), width=3)
        text(d, (bx + 100, Y0 + 85), f"Core {k}", font(FB, 30), mix((20, 20, 24) if awake > 0.5 else DIM, p0, col), "mm")
        text(d, (bx + 100, Y0 + 135), "AWAKE" if awake > 0.5 else "OFF", font(FK, 28), mix((20, 20, 24) if awake > 0.5 else (110, 114, 128), p0, col), "mm")
    if awake < 0.3:
        for k in range(3):
            ph = (t * 0.5 + k / 3) % 1; text(d, (X1 - 40 + ph * 50, Y0 + 20 - ph * 90), "z", font(FK, 30 + 8 * k), mix(PURPLE, p0 * (1 - ph) * (1 - awake)))
    pr = app(t, "answer", "R T C domain stays awake"); ring = 0.5 + 0.5 * math.sin(t * 4)
    d.rounded_rectangle((X0 + 30, Y0 + 220, X1 - 30, Y1 - 30), 16, fill=mix((20, 52, 32), max(pr, 0.25) * p0), outline=mix(GREEN, max(pr, 0.3) * p0 * (0.6 + 0.4 * ring)), width=4)
    text(d, ((X0 + X1) / 2, Y0 + 260), "RTC domain · always on", font(FB, 28), mix(GREEN, max(pr, 0.3) * p0), "mm")
    for i, l in enumerate(("ULP co-processor", "timer", "RTC pins")):
        q = app(t, "answer", ["tiny co-processor", "its timer", "special pins"][i]); x, w = [(X0 + 45, 180), (X0 + 235, 95), (X0 + 340, 110)][i]
        d.rounded_rectangle((x, Y0 + 300, x + w, Y0 + 370), 12, fill=mix(PANEL2, q), outline=mix(GREEN, q), width=2); text(d, (x + w / 2, Y0 + 335), l, font(FB, 19), mix(TXT, q), "mm")
    pc = app(t, "answer", "check sensors")
    if pc > 0 and awake < 0.5:
        ph = (t * 0.8) % 1; r = 30 + ph * 60; cx, cy = X0 + 140, Y0 + 335; d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=mix(GREEN, pc * (1 - ph)), width=3)
    # door on the left, signal wire to an RTC pin
    po = ease((t - t_open) / 0.8); pdoor = app(t, "answer", "notice your door")
    if pdoor > 0:
        fx0, fy0 = 150, 360; d.rectangle((fx0 - 10, fy0 - 10, fx0 + 210, fy0 + 330), fill=mix((70, 50, 34), pdoor))
        dw = 200 * (1 - 0.75 * po); d.rectangle((fx0, fy0, fx0 + 200, fy0 + 320), fill=mix((14, 16, 20), pdoor))
        d.polygon([(fx0, fy0), (fx0 + dw, fy0 + 25 * po), (fx0 + dw, fy0 + 320 - 25 * po), (fx0, fy0 + 320)], fill=mix((150, 96, 56), pdoor))
        d.ellipse((fx0 + dw - 30, fy0 + 155, fx0 + dw - 14, fy0 + 171), fill=mix(GOLD, pdoor))
        text(d, (fx0 + 100, fy0 + 370), "front door", font(FB, 26), mix(DIM, pdoor), "mm")
        wire = [(fx0 + 210, fy0 + 60), (420, fy0 + 60), (420, Y0 + 335), (X0 + 30, Y0 + 335)]
        d.line(wire, fill=mix(GOLD, pdoor * 0.7), width=4)
        if po > 0 and t < t_wake + 1: flow_dots(d, wire, t, GOLD, po, n=3, speed=1.2, r=8)
    # Wi-Fi to a phone
    pw = ease((t - t_wifi) / 0.5) * (1 - ease((t - t_sleep - 0.8) / 1.0))
    if pw > 0: waves(d, X1, Y0 + 110, t, TEAL, pw, r0=30, spread=150, start=-40, end=40)
    pm = app(t, "answer", "sending you a message")
    if pm > 0:
        put_emoji(img, "📱", 1300, 430, 150, pm)
        d.rounded_rectangle((1150, 540, 1460, 620), 18, fill=mix(PANEL, pm), outline=mix(TEAL, pm), width=3)
        text(d, (1305, 580), "Front door opened!", font(FB, 26), mix(TXT, pm), "mm")
    text(d, (CX0, 880), "ESP32 datasheet v5.3, §4.3.2: the ULP co-processor and RTC memory stay powered in Deep-sleep", font(FR, 22), mix(DIM, app(t, "answer", "datasheet says")))

def s_outro(img, d, t):
    for i, (em, lab) in enumerate((("📡", "Radar scanner"), ("🪴", "Plant monitor"), ("🚪", "Door alarm"), ("🐾", "OLED pet"))):
        p = app(t, "outro", "build real projects") if i == 0 else eout((t - kw("outro", "build real projects") - 0.35 * i) / 0.5); x0 = CX0 + i * 352
        if p <= 0: continue
        card(d, (x0, 230 + 20 * (1 - p), x0 + 330, 450 + 20 * (1 - p)), p, ORANGE); put_emoji(img, em, x0 + 165, 310 + 20 * (1 - p), 80, p)
        text(d, (x0 + 165, 405 + 20 * (1 - p)), lab, font(FB, 30), mix(TXT, p), "mm")
    q = app(t, "outro", "wired up")
    if q > 0: text(d, (CXM, 510), "wired up · coded · tested on real hardware", font(FS, 30), mix(ORANGE, q), "mm")
    q = app(t, "outro", "Which model")
    if q > 0: card(d, (CXM - 450, 580, CXM + 450, 690), q, PURPLE, (30, 24, 48)); put_emoji(img, "💬", CXM - 390, 635, 50, q); text(d, (CXM + 30, 635), "Which ESP32 do you own?", font(FK, 40), mix(TXT, q), "mm")
    q = app(t, "outro", "subscribe")
    if q > 0:
        pulse = 1 + 0.04 * math.sin(t * 6); w2, h2 = 190 * pulse, 42 * pulse
        d.rounded_rectangle((CXM - w2, 780 - h2, CXM + w2, 780 + h2), 14, fill=mix((204, 32, 32), q)); text(d, (CXM, 780), "SUBSCRIBE", font(FK, 36), mix((255, 255, 255), q, (204, 32, 32)), "mm")

SCENES = {"hook": s_hook, "intro": s_intro, "what": s_what, "board": s_board, "arch": s_arch, "memory": s_memory, "periph": s_periph,
          "power": s_power, "family": s_family, "family2": s_family2, "table": s_table, "pick": s_pick, "uses": s_uses, "pros": s_pros,
          "cons": s_cons, "answer": s_answer, "outro": s_outro}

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
    s = say.replace("Ex-tensa", "Xtensa").replace("risk five", "RISC-V").replace("Risk five", "RISC-V")
    s = re.sub(r"\b(?:[A-Z] )+[A-Z](?=[a-z]*\b)", lambda m: m.group(0).replace(" ", ""), s)   # "S P I" -> "SPI", "L E Ds" -> "LEDs"
    s = s.replace("ESP thirty two", "ESP32").replace("I two C", "I²C").replace("I two S", "I²S")
    s = re.sub(r"\b(ESP32 |the |a |an |)([SCHP]) (two|three|five|six|four)\b", lambda m: m.group(1) + m.group(2) + NUM[m.group(3)], s)
    s = re.sub(r"\bWi-Fi (four|six)\b", lambda m: "Wi-Fi " + NUM[m.group(1)], s)
    s = re.sub(r"\bLX (six|seven)\b", lambda m: "LX" + {"six": "6", "seven": "7"}[m.group(1)], s)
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
    if sid == "hook" and t > kw("hook", "riddle"): face = "surprised" if t < kw("hook", "Keep that") else "wink"
    if sid == "answer" and abs(t - kw("answer", "The door opens") - 0.8) < 1.0: face = "surprised"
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
