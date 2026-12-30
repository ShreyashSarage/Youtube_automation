"""Generic cinematic Shorts renderer.

Usage: python3 render.py EPISODE_DIR
Reads EPISODE_DIR/spec.json, EPISODE_DIR/build/{voice.wav,music.wav,durs.json}
Writes EPISODE_DIR/build/video.mp4 (1080x1920, 30 fps, -14 LUFS).
Preview stills: python3 render.py EPISODE_DIR --preview 0.3,0.6   (fractions of each scene)
"""
import subprocess, math, sys, os, json, re
import numpy as np
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont, ImageFilter

EP = os.path.abspath(sys.argv[1]); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); BUILD = os.path.join(EP, "build")
SPEC = json.load(open(os.path.join(EP, "spec.json")))
SCENES = SPEC["scenes"]
DURS = json.load(open(os.path.join(BUILD, "durs.json")))
W, H, FPS = 1080, 1920, 30
STARTS = np.cumsum([0] + DURS[:-1]).tolist(); TOTAL = sum(DURS); NFR = int(round(TOTAL * FPS))
DROP = 8.0
BRAND = SPEC.get("brand", "RUST  ·  DAILY")

FD = "/usr/share/fonts/truetype/dejavu/"
_fc = {}
def font(n, s):
    k = (n, int(s))
    if k not in _fc: _fc[k] = ImageFont.truetype(FD + n, max(8, int(s)))
    return _fc[k]
B = lambda s: font("DejaVuSans-Bold.ttf", s)
R = lambda s: font("DejaVuSans.ttf", s)
M = lambda s: font("DejaVuSansMono.ttf", s)
MB = lambda s: font("DejaVuSansMono-Bold.ttf", s)

WHITE = (240, 242, 245); DIM = (150, 158, 170); GREEN = (70, 210, 95)
PANEL = (24, 30, 40); PURPLE = (190, 120, 255); YELLOW = (240, 200, 90)
# colour themes: accent, second, blob colours (warm, cool, extra)
THEMES = {
    "rust":   dict(A=(255, 104, 36), A2=(88, 166, 255),  b1=(90, 30, 8),  b2=(10, 30, 75), b3=(60, 18, 40)),
    "ocean":  dict(A=(40, 200, 255), A2=(120, 110, 255), b1=(5, 50, 85),  b2=(30, 20, 80), b3=(0, 45, 55)),
    "matrix": dict(A=(60, 235, 130), A2=(40, 170, 255),  b1=(5, 60, 30),  b2=(5, 30, 60),  b3=(20, 50, 20)),
    "neon":   dict(A=(255, 70, 190), A2=(140, 100, 255), b1=(80, 10, 60), b2=(30, 15, 90), b3=(70, 10, 30)),
    "pyrust": dict(A=(255, 212, 59), A2=(75, 139, 190), b1=(10, 30, 60), b2=(40, 34, 6), b3=(8, 24, 44)),
    "gold":   dict(A=(255, 190, 40), A2=(255, 110, 60),  b1=(80, 55, 5),  b2=(60, 20, 10), b3=(50, 35, 0)),
    # brown and beige (owner, Dec 22): warm dark-brown ground and panels instead of blue-black
    "rattle": dict(A=(214, 150, 86), A2=(236, 214, 178), b1=(70, 40, 20), b2=(50, 32, 20), b3=(60, 36, 18),
                   bg=(30, 21, 15), panel=(48, 35, 26), cloud=(44, 32, 24), term=(24, 17, 12), note=(52, 38, 28), edge=(120, 92, 66)),
}
TH = THEMES[SPEC.get("theme", "rust")]
# "clean" (default since Nov 26): flat dark background, no motion graphics; scenes are shown in their finished state
CLEAN = SPEC.get("style", "clean") == "clean"
CLEAN_BG = TH.get("bg", (14, 16, 21)); PANEL = TH.get("panel", PANEL)
CLOUD = TH.get("cloud", (24, 29, 39)); TERM_BG = TH.get("term", (14, 16, 22)); NOTE_BG = TH.get("note", (30, 34, 44)); EDGE = TH.get("edge", (70, 80, 95))
RUST = TH["A"]; BLUE = TH["A2"]; BLUE_BAR = tuple(int(c * 0.65) for c in TH["A2"])
import visuals as VIS
VIS.setpal(A=RUST, A2=BLUE, PANEL=PANEL)
# Bolt, the channel robot (owner, Dec 14): spec "mascot": true puts it centred on screen,
# big in the hook and cta, small under the captions elsewhere. Mouth follows the voice.
MASCOT = bool(SPEC.get("mascot"))
OXIDE = SPEC.get("mascot") == "oxide"  # armoured-suit hero: faceplate opens while he talks, flies between spots

def clamp(t): return max(0.0, min(1.0, t))
def ease(t): t = clamp(t); return 1 - (1 - t) ** 3
def backout(t):
    t = clamp(t); c = 1.9; return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2
def mix(c, a): a = clamp(a); return tuple(int(v * a) for v in c)
def appear(t, start, dur=0.5):
    if CLEAN: return 1.0, 0
    e = ease((t - start) / dur); return e, (1 - e) * 70

def wrap(d, text, fn, size, maxw, maxlines=3, minsize=28):
    """Greedy word wrap; shrink font until it fits in maxlines."""
    while True:
        f = fn(size); words = text.split(); lines = []; cur = ""
        for w_ in words:
            trial = (cur + " " + w_).strip()
            if d.textlength(trial, font=f) <= maxw or not cur: cur = trial
            else: lines.append(cur); cur = w_
        if cur: lines.append(cur)
        if (len(lines) <= maxlines and all(d.textlength(l, font=f) <= maxw for l in lines)) or size <= minsize:
            return lines, f, size
        size = int(size * 0.92)

def ctext(d, y, s, f, c, a=1.0, dy=0, x=0):
    w = d.textlength(s, font=f); d.text(((W - w) / 2 + x, y + dy), s, font=f, fill=mix(c, a))

def cblock(d, y, text, fn, size, c, a=1.0, dy=0, maxw=W - 160, maxlines=3, gap=1.18):
    lines, f, sz = wrap(d, text, fn, size, maxw, maxlines)
    for i, l in enumerate(lines): ctext(d, y + i * sz * gap, l, f, c, a, dy)
    return y + len(lines) * sz * gap

def stagger(n, dur, start=0.6, end_frac=0.72):
    span = max(0.5, dur * end_frac - start)
    return [start + i * span / max(1, n) for i in range(n)]

# ---------------- scene types ----------------
def dimmed_visual(d, name, t, dur, s, k=0.5):
    from PIL import ImageChops
    tmp = Image.new("RGB", (W, H)); VIS.VISUALS[name](ImageDraw.Draw(tmp), t, dur, s)
    tmp = tmp.transform((W, H), Image.AFFINE, (1, 0, 0, 0, 1, -70))
    base = d._image; base.paste(ImageChops.add(base, tmp.point(lambda v: int(v * k))))

def sc_visual(d, t, s, dur):
    if s.get("heading"):
        a, dy = appear(t, 0.0); y = cblock(d, 290, s["heading"], B, 80, WHITE, a, dy, maxlines=2)
        if s.get("sub"): a, dy = appear(t, 0.3); cblock(d, y + 5, s["sub"], R, 44, DIM, a, dy, maxlines=2)
    if s.get("steps") and "_times" not in s: s["_times"] = step_times(s, dur)  # voice-synced events for animated visuals
    VIS.VISUALS[s["visual"]](d, t, dur, s)
    if s.get("caption"):
        a, dy = appear(t, dur * 0.62); cblock(d, 1365, s["caption"], B, 56, RUST, a, dy, maxlines=1)

def sc_hook(d, t, s, dur):
    if s.get("visual"):
        if not MASCOT: dimmed_visual(d, s["visual"], t, dur, s, 0.3)
        a, dy = appear(t, 0.1); ybig = 470
        if s.get("top"):
            lines, f, sz = wrap(d, s["top"], MB, 90, 960, 1, 40)
            ctext(d, 330, lines[0], f, WHITE, a, dy); ybig = 330 + sz * 1.25
        big = s.get("big", "")
        if "count" in s and "{n}" in big:
            n = s["count"] * ease((t - 0.6) / 1.0)
            big = big.replace("{n}", f"{n:.0f}" if float(s["count"]).is_integer() else f"{n:.2f}")
        sc = backout((t - 0.5) / 0.5)
        lines, f, sz = wrap(d, big, B, int(140 * (0.7 + 0.3 * sc)), 960, 2)
        for i, l in enumerate(lines): ctext(d, ybig + (1 - sc) * 40 + i * sz * 1.05, l, f, RUST, clamp(sc))
        if MASCOT and s.get("animate"):  # animated hook: the visual plays below the mascot
            if s.get("steps") and "_times" not in s: s["_times"] = step_times(s, dur)
            VIS.VISUALS[s["visual"]](d, t, dur, s); return
        a, dy = appear(t, 1.9); y = 1340
        for l in s.get("sub", [])[:1]: y = cblock(d, y, l, B, 54, WHITE, a, dy, maxlines=1)
        return
    p = ease((t - 0.6) / 1.0); cx, cy, r = 540, 880, 470
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=mix((60, 30, 20), ease(t / 0.4)), width=6)
    if p > 0:
        d.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + 360 * p, fill=RUST, width=14)
        a = math.radians(-90 + 360 * p)
        d.ellipse((cx + r * math.cos(a) - 18, cy + r * math.sin(a) - 18, cx + r * math.cos(a) + 18, cy + r * math.sin(a) + 18), fill=WHITE)
    for i in range(60):
        a = math.radians(i * 6); r1 = r - 30 if i % 5 == 0 else r - 18
        d.line((cx + r1 * math.cos(a), cy + r1 * math.sin(a), cx + (r - 6) * math.cos(a), cy + (r - 6) * math.sin(a)),
               fill=mix((110, 60, 40), ease(t / 0.6)), width=4 if i % 5 == 0 else 2)
    a, dy = appear(t, 0.1)
    if s.get("top"):
        lines, f, sz = wrap(d, s["top"], MB, 96, 780, 2)
        for i, l in enumerate(lines): ctext(d, 700 - (len(lines) - 1) * sz * 1.1 + i * sz * 1.1, l, f, WHITE, a, dy)
    big = s.get("big", "")
    if "count" in s and "{n}" in big:
        n = s["count"] * ease((t - 0.6) / 1.0)
        big = big.replace("{n}", f"{n:.0f}" if float(s["count"]).is_integer() else f"{n:.2f}")
    sc = backout((t - 0.5) / 0.5)
    lines, f, sz = wrap(d, big, B, int(138 * (0.7 + 0.3 * sc)), 820, 2)
    for i, l in enumerate(lines): ctext(d, 830 + (1 - sc) * 40 + i * sz * 1.05, l, f, RUST, clamp(sc))
    a, dy = appear(t, 1.9)
    y = 1440
    for l in s.get("sub", []): y = cblock(d, y, l, R, 52, DIM, a, dy, maxlines=2)

def sc_title(d, t, s, dur):
    cx, cy = 540, 760; a0 = ease(t / 0.6)
    for i in range(48):
        ang = math.radians(i * 7.5 + t * 25); r1, r2 = 330, 360 if i % 4 else 385
        d.line((cx + r1 * math.cos(ang), cy + r1 * math.sin(ang), cx + r2 * math.cos(ang), cy + r2 * math.sin(ang)),
               fill=mix(RUST if i % 4 == 0 else (120, 55, 25), a0), width=6)
    for i in range(24):
        ang = i * 15 - t * 40
        d.arc((cx - 300, cy - 300, cx + 300, cy + 300), ang, ang + 7, fill=mix((70, 110, 170), a0), width=4)
    a, dy = appear(t, 0.0)
    if s.get("kicker"): ctext(d, 460, s["kicker"], R(72), DIM, a, dy)
    sc = backout((t - 0.25) / 0.55)
    lines, f, sz = wrap(d, s["title"], B, int(230 * (0.6 + 0.4 * sc)), 560, 2, 60)
    y0 = cy - len(lines) * sz * 1.02 / 2 - sz * 0.1
    for i, l in enumerate(lines): ctext(d, y0 + i * sz * 1.02, l, f, RUST, clamp(sc * 1.5))
    items = s.get("bullets", [])
    for i, (it, st) in enumerate(zip(items, stagger(len(items), dur, 1.2))):
        e = ease((t - st) / 0.5)
        lines, f, sz = wrap(d, it, B, 58, W - 160, 1, 34)
        ctext(d, 1240 + i * 115, lines[0], f, WHITE, e, 0, x=(1 - e) * (-500 if i % 2 == 0 else 500))

def sc_bullets(d, t, s, dur):
    a, dy = appear(t, 0.0); y = cblock(d, 330, s["heading"], B, 84, WHITE, a, dy, maxlines=2)
    if s.get("sub"): a, dy = appear(t, 0.3); y = cblock(d, y + 10, s["sub"], R, 46, DIM, a, dy, maxlines=2)
    items = s.get("items", []); y0 = max(y + 90, 640)
    for i, (it, st) in enumerate(zip(items, stagger(len(items), dur, 0.8))):
        e = ease((t - st) / 0.55); off = (1 - e) * (800 if i % 2 else -800)
        if e <= 0: continue
        yy = y0 + i * 210
        d.rounded_rectangle((100 + off, yy, W - 100 + off, yy + 170), 26, fill=PANEL, outline=(60, 68, 80), width=3)
        d.ellipse((140 + off, yy + 60, 190 + off, yy + 110), fill=RUST)
        d.text((153 + off, yy + 62), str(i + 1), font=B(38), fill=(0, 0, 0))
        lines, f, sz = wrap(d, it, B, 50, W - 360, 2, 30)
        ty = yy + 85 - len(lines) * sz * 1.15 / 2
        for j, l in enumerate(lines): d.text((230 + off, ty + j * sz * 1.15), l, font=f, fill=WHITE)

def sc_terminal(d, t, s, dur):
    a, dy = appear(t, 0.0); y = cblock(d, 300, s["heading"], B, 84, WHITE, a, dy, maxlines=2)
    if s.get("sub"): a, dy = appear(t, 0.3); cblock(d, y + 10, s["sub"], R, 46, DIM, a, dy, maxlines=2)
    cmds = s.get("commands", [])
    e = ease((t - 0.4) / 0.6); x0, x1 = 90, W - 90; yc = 900; hh = 300 * e
    y0 = yc - hh
    if e > 0.02:
        d.rounded_rectangle((x0, y0, x1, yc + hh), 28, fill=PANEL, outline=EDGE, width=3)
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse((x0 + 40 + i * 50, y0 + 32, x0 + 70 + i * 50, y0 + 62), fill=mix(c, e))
    if e > 0.95:
        y = y0 + 110; tt = t - 1.0; step = max(1.6, (dur * 0.55) / max(1, len(cmds)))
        f = M(38)
        for i, cm in enumerate(cmds[:3]):
            c, outp = (cm[0], cm[1] if len(cm) > 1 else "") if isinstance(cm, list) else (cm, "")
            while d.textlength("$ " + c, font=f) > x1 - x0 - 90 and f.size > 24: f = M(f.size - 2)
            n = int(max(0, min(len(c), (tt - i * step) * 26)))
            if n > 0 or i == 0:
                d.text((x0 + 45, y), "$ ", font=MB(f.size + 4), fill=GREEN)
                d.text((x0 + 45 + d.textlength("$ ", font=MB(f.size + 4)), y), c[:n], font=f, fill=WHITE)
                if n < len(c) and int(t * 3) % 2 == 0:
                    cx = x0 + 45 + d.textlength("$ " + c[:n], font=f); d.rectangle((cx + 4, y + 4, cx + 24, y + 48), fill=WHITE)
                if outp and n == len(c) and tt - i * step > len(c) / 26 + 0.2:
                    d.text((x0 + 45, y + 60), outp[:44], font=M(34), fill=DIM)
            y += 160
    for i, (lab, st) in enumerate(zip(s.get("checks", [])[:2], stagger(len(s.get("checks", [])), dur, dur * 0.55, 0.85))):
        sc = backout((t - st) / 0.45)
        if sc > 0:
            lines, f, sz = wrap(d, "✓  " + lab, B, int(50 * (0.5 + 0.5 * sc)), W - 140, 1, 30)
            ctext(d, 1250 + i * 88 + (1 - sc) * 20, lines[0], f, GREEN, clamp(sc * 1.5))

KW = set("fn let mut pub struct enum impl trait use mod match if else for while loop return async await move ref where as in const static type unsafe dyn self Self crate super true false Some None Ok Err".split())
PY_KW = set("def return if elif else for while in not and or is None True False class import from as with lambda pass break continue try except finally raise yield global nonlocal".split())
PY_BI = set("print len range enumerate dict list set tuple int str float sorted min max sum abs zip map input".split())
def hl_line(line, lang="rust"):
    """Tiny Rust / Python syntax highlighter -> list of (text, color)."""
    out = []; py = lang == "python"
    com = r'(#.*$)' if py else r'(//.*$)'
    for m in re.finditer(com + r'|("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')|([A-Za-z_][A-Za-z0-9_]*!?)|(\d[\d_\.]*)|(\s+)|(.)' if py else
                         com + r'|("(?:[^"\\]|\\.)*")|([A-Za-z_][A-Za-z0-9_]*!?)|(\d[\d_\.]*)|(\s+)|(.)', line):
        tok = m.group(0)
        if m.group(1): out.append((tok, (110, 120, 135)))
        elif m.group(2): out.append((tok, (152, 195, 121)))
        elif m.group(3) and py:
            if tok in PY_KW: out.append((tok, RUST))
            elif tok in PY_BI: out.append((tok, PURPLE))
            elif tok[0].isupper(): out.append((tok, YELLOW))
            else: out.append((tok, WHITE))
        elif m.group(3):
            if tok.endswith("!"): out.append((tok, PURPLE))
            elif tok in KW: out.append((tok, RUST))
            elif tok[0].isupper(): out.append((tok, YELLOW))
            else: out.append((tok, WHITE))
        elif m.group(4): out.append((tok, (209, 154, 102)))
        else: out.append((tok, (190, 196, 205)))
    return out

def sc_code(d, t, s, dur):
    a, dy = appear(t, 0.0); y = cblock(d, 300, s["heading"], B, 80, WHITE, a, dy, maxlines=2)
    if s.get("sub"): a, dy = appear(t, 0.3); y = cblock(d, y + 10, s["sub"], R, 44, DIM, a, dy, maxlines=2)
    lines = s["code"].rstrip("\n").split("\n")[:16]
    longest = max(len(l) for l in lines) or 1
    fs = int(min(46, (W - 230) / (longest * 0.602)))
    f = M(fs); lh = fs * 1.5
    e = 1.0 if CLEAN else ease((t - 0.4) / 0.6); x0, x1 = 60, W - 60
    top = (y + 40) if MASCOT else max(y + 50, 560); hgt = 120 + lh * len(lines)
    steps = s.get("steps", [])
    reveal = min(1.6, dur * 0.25) if steps else dur * 0.6
    if e > 0.02:
        d.rounded_rectangle((x0, top, x1, top + hgt * e), 26, fill=PANEL, outline=EDGE, width=3)
        d.text((x0 + 40, top + 25), s.get("file", "main.py" if s.get("lang") == "python" else "main.rs"), font=MB(32), fill=mix(DIM, e))
    # which step is active: steps share the time after the code is revealed
    cur = None
    if steps:
        k = -1
        for j, st_t in enumerate(step_times(s, dur)):
            if t >= st_t: k = j
        if k >= 0: cur = steps[k]
    if e > 0.95:
        per = max(0.08, reveal / len(lines))
        for i, l in enumerate(lines):
            la = 1.0 if CLEAN else ease((t - 1.0 - i * per) / 0.3)
            if la <= 0: break
            x = x0 + 46; yy = top + 90 + i * lh
            hi = (i + 1 in cur["lines"]) if cur else (i + 1 in s.get("highlight", []))
            dim = 0.45 if (cur and not hi) else 1.0
            if hi: d.rectangle((x0 + 6, yy - 6, x1 - 6, yy + lh - 8), fill=mix((70, 35, 15), la))
            for tok, col in hl_line(l, s.get("lang", "rust")):
                d.text((x, yy), tok, font=f, fill=mix(col, la * dim)); x += d.textlength(tok, font=f)
    note = cur.get("note") if cur else s.get("caption")
    if note:
        a2 = 1.0 if cur else appear(t, dur * 0.7)[0]
        ny = top + hgt + 50 if MASCOT else min(top + hgt + 50, 1380)  # on the board the scene is scaled to fit, so never cover the code
        lines_, f2, sz = wrap(d, note, B, 54, W - 200, 1, 34); tw = d.textlength(lines_[0], font=f2)
        d.rounded_rectangle((W / 2 - tw / 2 - 30, ny - 14, W / 2 + tw / 2 + 30, ny + sz + 18), 26, fill=mix(NOTE_BG, a2), outline=mix(RUST, a2), width=3)
        ctext(d, ny, lines_[0], f2, RUST, a2)

CUES = []
_cp2 = os.path.join(BUILD, "cues.json")
if os.path.exists(_cp2): CUES = json.load(open(_cp2))
def step_times(s, dur):
    """When each code step starts (scene-relative): at the moment its 'at' phrase is spoken."""
    steps = s["steps"]; i = SCENES.index(s); say = s.get("say", "").lower()
    if CUES and i < len(CUES) and say:
        a, b = CUES[i][0] - STARTS[i], CUES[i][1] - STARTS[i]
    else:
        a, b = 0.3, dur - 0.3
    out = []
    for k, st in enumerate(steps):
        ph = st.get("at", "").lower(); pos = say.find(ph) if ph else -1
        frac = pos / max(1, len(say)) if pos >= 0 else k / len(steps)
        out.append(max(0.9, a + frac * (b - a) - 0.15))
    return out

RUNS = {}
_rp = os.path.join(BUILD, "code_runs.json")
if os.path.exists(_rp): RUNS = json.load(open(_rp))
def sc_run(d, t, s, dur):
    """Terminal running the real program (or the real compiler error) captured by check_code.py."""
    a, dy = appear(t, 0.0); y = cblock(d, 300, s["heading"], B, 80, WHITE, a, dy, maxlines=2)
    if s.get("sub"): a, dy = appear(t, 0.3); y = cblock(d, y + 10, s["sub"], R, 44, DIM, a, dy, maxlines=2)
    run = RUNS.get(str(SCENES.index(s)), {"cmd": "cargo run", "lines": ["(run check_code.py first)"]})
    # readable on a phone: font >= 31 px, long lines soft-wrap like a real terminal
    fs = 33; cols = int((W - 130) / (fs * 0.602)); out = []
    for l in run["lines"][:14]:
        while len(l) > cols:
            cut = l.rfind(" ", 0, cols); cut = cut if cut > cols * 0.6 else cols
            out.append(l[:cut]); l = "    " + l[cut:].lstrip()
        out.append(l)
    out = out[:18]; f = M(fs); lh = fs * 1.42
    e = ease((t - 0.4) / 0.6); x0, x1 = 40, W - 40; top = (y + 30) if MASCOT else max(y + 40, 520); hgt = 110 + lh * (len(out) + 1)
    if e > 0.02:
        d.rounded_rectangle((x0, top, x1, top + hgt * e), 26, fill=TERM_BG, outline=EDGE, width=3)
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse((x0 + 30 + i * 46, top + 26, x0 + 58 + i * 46, top + 54), fill=mix(c, e))
    if e < 0.95: return
    yy = top + 80; tt = t - 1.0; n = int(max(0, min(len(run["cmd"]), tt * 18)))
    d.text((x0 + 36, yy), "$ ", font=MB(fs), fill=GREEN); cx = x0 + 36 + d.textlength("$ ", font=MB(fs))
    d.text((cx, yy), run["cmd"][:n], font=f, fill=WHITE)
    if n < len(run["cmd"]):
        if int(t * 3) % 2 == 0: d.rectangle((cx + d.textlength(run["cmd"][:n], font=f) + 3, yy + 3, cx + d.textlength(run["cmd"][:n], font=f) + fs * 0.55, yy + fs * 1.1), fill=WHITE)
        return
    t_out = tt - len(run["cmd"]) / 18 - 0.3; span = max(0.6, dur * 0.35)
    for i, l in enumerate(out):
        if t_out < i * span / len(out): break
        yy = top + 80 + (i + 1) * lh; col = (220, 222, 228)
        if yy > 1450: break
        m = re.match(r"^(\s*)(Compiling|Finished|Running|Checking)(.*)$", l)
        if m:
            d.text((x0 + 28, yy), m.group(1), font=f, fill=col); xx = x0 + 28 + d.textlength(m.group(1), font=f)
            d.text((xx, yy), m.group(2), font=MB(fs), fill=GREEN); xx += d.textlength(m.group(2), font=MB(fs)); d.text((xx, yy), m.group(3), font=f, fill=col); continue
        if l.startswith("error"): col = (255, 95, 86)
        elif l.startswith("warning"): col = YELLOW
        elif l.lstrip().startswith("-->") or l.lstrip().startswith("|") or re.match(r"^\s*\d+ \|", l): col = (110, 160, 255)
        elif l.startswith("help"): col = (90, 220, 200)
        bold = l.startswith(("error", "help", "warning"))
        d.text((x0 + 28, yy), l, font=(MB if bold else M)(fs), fill=col)
    if s.get("caption") and t > dur * 0.7:
        a2 = appear(t, dur * 0.7)[0]; cblock(d, min(top + hgt + 50, 1380), s["caption"], B, 52, RUST, a2, 0, maxlines=1)

def sc_bars(d, t, s, dur):
    a, dy = appear(t, 0.0); y = cblock(d, 300, s["heading"], B, 80, WHITE, a, dy, maxlines=2)
    if s.get("sub"): a, dy = appear(t, 0.3); cblock(d, y + 5, s["sub"], R, 44, DIM, a, dy, maxlines=2)
    bars = s["bars"][:4]; vmax = max(b["value"] for b in bars); maxw = W - 200
    gap = 330 if len(bars) <= 2 else 250
    sts = stagger(len(bars), dur, 1.0, 0.55)
    for i, (b, st) in enumerate(zip(bars, sts)):
        yy = 640 + i * gap; col = RUST if b.get("highlight") else BLUE_BAR; lc = RUST if b.get("highlight") else BLUE
        a, dy2 = appear(t, 0.6 + i * 0.3)
        d.text((100, yy + dy2), b["label"], font=B(58), fill=mix(WHITE, a))
        d.rounded_rectangle((100, yy + 95, 100 + maxw, yy + 185), 14, outline=mix((50, 58, 70), a), width=2)
        g = ease((t - st) / 1.4)
        if g > 0:
            d.rounded_rectangle((100, yy + 95, 100 + max(14, maxw * b["value"] / vmax * g), yy + 185), 14, fill=col)
            v = b["value"] * g; dec = b.get("decimals", 0 if float(b["value"]).is_integer() else 2)
            lab = f"{v:,.{dec}f} {b.get('unit', '')}".strip()
            d.text((W - 100 - d.textlength(lab, font=B(58)), yy), lab, font=B(58), fill=lc)
    if s.get("callout"):
        sc = backout((t - dur * 0.6) / 0.5)
        if sc > 0: ctext(d, 640 + len(bars) * gap + 40, s["callout"], B(int(74 * (0.6 + 0.4 * sc))), RUST, clamp(sc * 1.5))
    if s.get("footnote"):
        a, _ = appear(t, dur * 0.7); yy = 1625
        for l in s["footnote"][:3]: yy = cblock(d, yy, l, R, 36, DIM, a, 0, maxlines=1)

def sc_cards(d, t, s, dur):
    a, dy = appear(t, 0.0); cblock(d, 360, s["heading"], B, 88, WHITE, a, dy, maxlines=2)
    cards = s["cards"][:4]; gap = 260 if len(cards) <= 3 else 220
    for i, (c, st) in enumerate(zip(cards, stagger(len(cards), dur, 0.6))):
        e = ease((t - st) / 0.55); off = (1 - e) * (800 if i % 2 else -800)
        if e <= 0: continue
        yy = 620 + i * gap; hl = c.get("highlight")
        d.rounded_rectangle((110 + off, yy, W - 110 + off, yy + gap - 60), 26, fill=PANEL, outline=RUST if hl else (60, 68, 80), width=4 if hl else 3)
        lines, f, _ = wrap(d, c["title"], B, 62, W - 300, 1, 34); d.text((160 + off, yy + 28), lines[0], font=f, fill=RUST)
        lines, f, _ = wrap(d, c.get("text", ""), R, 44, W - 300, 1, 28); d.text((160 + off, yy + 112), lines[0] if lines else "", font=f, fill=WHITE)

def sc_timeline(d, t, s, dur):
    a, dy = appear(t, 0.0); cblock(d, 440, s["heading"], B, 104, WHITE, a, dy, maxlines=2)
    pts = s["points"][:3]; x0, x1, y = 170, 910, 840
    g = ease((t - 0.8) / (dur * 0.4))
    d.line((x0, y, x0 + (x1 - x0) * g, y), fill=(120, 60, 35), width=8)
    xs = [x0 + (x1 - x0) * i / max(1, len(pts) - 1) for i in range(len(pts))]
    for i, (p, x) in enumerate(zip(pts, xs)):
        st = 0.8 + dur * 0.4 * (i / max(1, len(pts) - 1)); sc = backout((t - st) / 0.45)
        if sc <= 0: continue
        r = 26 * sc; d.ellipse((x - r, y - r, x + r, y + r), fill=RUST)
        for txt, fn, sz, yy, col in ((p["top"], B, 52, y - 120, WHITE), (p.get("bottom", ""), R, 38, y + 55, DIM)):
            lines, f, _ = wrap(d, txt, fn, sz, 300, 1, 24)
            if lines: d.text((x - d.textlength(lines[0], font=f) / 2, yy), lines[0], font=f, fill=mix(col, sc))
    if s.get("callout"): a, dy = appear(t, dur * 0.6); cblock(d, 1110, s["callout"], B, 84, RUST, a, dy, maxlines=1)
    if s.get("sub"): a, dy = appear(t, dur * 0.68); cblock(d, 1225, s["sub"], R, 48, WHITE, a, dy, maxlines=2)

def sc_cta(d, t, s, dur):
    a, dy = appear(t, 0.0); ctext(d, 560, s.get("heading", "Try it"), B(120), WHITE, a, dy)
    if s.get("link"):
        e = backout((t - 0.4) / 0.6)
        if e > 0:
            pulse = 0.65 + 0.35 * math.sin(t * 5); hw = (W / 2 - 80) * clamp(e); yc = 880
            d.rounded_rectangle((W / 2 - hw, yc - 70, W / 2 + hw, yc + 70), 30, fill=PANEL, outline=mix(RUST, pulse), width=5)
            if e > 0.8:
                lines, f, sz = wrap(d, s["link"], MB, 54, W - 220, 1, 26)
                ctext(d, yc - sz * 0.62, lines[0], f, RUST, clamp((e - 0.8) * 5))
    a, dy = appear(t, dur * 0.4); y = 1130
    for l in s.get("question", []): y = cblock(d, y, l, B, 64, WHITE, a, dy, maxlines=2)
    if s.get("sub"): a, dy = appear(t, dur * 0.6); cblock(d, y + 80, s["sub"], R, 50, DIM, a, dy, maxlines=2)

TYPES = dict(hook=sc_hook, title=sc_title, bullets=sc_bullets, terminal=sc_terminal, code=sc_code,
             bars=sc_bars, cards=sc_cards, timeline=sc_timeline, cta=sc_cta, visual=sc_visual, run=sc_run)

# ---------------- background, camera, post FX ----------------
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
BASE = np.zeros((H, W, 3), np.float32); g = yy / H
BASE[..., 0] = 8 + 10 * g; BASE[..., 1] = 9 + 4 * g; BASE[..., 2] = 18 + 10 * (1 - g)
rr = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H * 0.45) / (H * 0.62)) ** 2)
VIG = np.clip(1.15 - 0.75 * rr ** 2, 0.25, 1)[..., None].astype(np.float32)
del yy, xx, rr, g
def blob(rad, col):
    y, x = np.mgrid[-rad:rad, -rad:rad].astype(np.float32)
    return (np.exp(-(x * x + y * y) / (2 * (rad / 2.6) ** 2))[..., None] * np.array(col, np.float32)).astype(np.float32)
BLOB1 = blob(560, TH['b1']); BLOB2 = blob(520, TH['b2']); BLOB3 = blob(380, TH['b3'])
rng = np.random.default_rng(3)
GRAIN = [(rng.standard_normal((H // 2, W // 2)).astype(np.float32) * 6).repeat(2, 0).repeat(2, 1)[..., None] for _ in range(6)]
P = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(30, 110), rng.uniform(0.3, 1.2), rng.uniform(0, 6.28), rng.uniform(1.5, 4.5), rng.uniform(0.3, 1)) for _ in range(70)]
HORIZON = 1390

def addblob(out, b, cx, cy, k=1.0):
    h, w = b.shape[:2]; x0, y0 = int(cx - w / 2), int(cy - h / 2)
    sx0, sy0 = max(0, -x0), max(0, -y0); dx0, dy0 = max(0, x0), max(0, y0); dx1, dy1 = min(W, x0 + w), min(H, y0 + h)
    if dx1 > dx0 and dy1 > dy0: out[dy0:dy1, dx0:dx1] += b[sy0:sy0 + dy1 - dy0, sx0:sx0 + dx1 - dx0] * k

CLEAN_ARR = np.zeros((H, W, 3), np.float32) + np.array(CLEAN_BG, np.float32)
def background(T, beat):
    if CLEAN: return CLEAN_ARR.copy()
    img = Image.new("RGB", (W, H)); d = ImageDraw.Draw(img); sp = (T * 0.55) % 1.0
    for i in range(14):
        z = (i + sp) / 14; y = HORIZON + (H - HORIZON) * z ** 2.2
        c = int(25 + 70 * z ** 1.5 * (1 + 0.4 * beat)); d.line((0, y, W, y), fill=tuple(int(c * v / 255) for v in RUST), width=2 + int(2 * z))
    for i in range(-12, 13): d.line((W / 2 + i * 14, HORIZON, W / 2 + i * 190, H), fill=tuple(int(v * 0.24) for v in RUST), width=2)
    for (x, y0, v, f, ph, s, br) in P:
        y = (y0 - T * v) % (H + 60) - 30; x2 = x + 35 * math.sin(T * f + ph)
        d.ellipse((x2 - s, y - s, x2 + s, y + s), fill=mix(tuple(min(255, v + 40) for v in RUST), br * (0.5 + 0.5 * math.sin(T * 3 + ph))))
    arr = BASE + np.asarray(img, np.float32)
    addblob(arr, BLOB1, W * 0.25 + 220 * math.sin(T * 0.31), H * 0.32 + 260 * math.cos(T * 0.23), 1 + 0.35 * beat)
    addblob(arr, BLOB2, W * 0.8 + 200 * math.cos(T * 0.27), H * 0.62 + 240 * math.sin(T * 0.19))
    addblob(arr, BLOB3, W * 0.5 + 300 * math.sin(T * 0.17 + 1), H * 0.85 + 120 * math.cos(T * 0.29))
    return arr

def hud(T):
    img = Image.new("RGB", (W, H)); d = ImageDraw.Draw(img)
    if not CLEAN: d.rectangle((0, 0, W, 8), fill=(30, 36, 44)); d.rectangle((0, 0, W * T / TOTAL, 8), fill=RUST)
    d.text((60, 64), BRAND, font=B(34), fill=RUST)
    return np.asarray(img, np.float32)

def render(idx):
    T = idx / FPS
    si = max(i for i, s in enumerate(STARTS) if s <= T + 1e-6); t = T - STARTS[si]; dur = DURS[si]
    beat = math.exp(-((T % 0.5) * 9)) if T >= DROP else 0.0
    out = background(T, beat)
    layer = Image.new("RGB", (W, H)); sc = SCENES[si]
    if CLEAN:
        # finished state of the scene; code scenes keep real time so the explained line is highlighted with the voice
        TYPES[sc["type"]](ImageDraw.Draw(layer), t if sc["type"] == "code" or sc.get("animate") else max(dur - 0.05, 0.0), sc, dur)
        if MASCOT and sc["type"] not in HERO:  # the mascot teaches from a board: content scales to fit it
            out = out + CLOUD_ARR + np.asarray(into_cloud(layer, si, dur), np.float32) + hud(T)
        else: out = out + np.asarray(layer, np.float32) + hud(T)
        frame = np.clip(out, 0, 255).astype(np.uint8)
        if CAPS: frame = burn_caption(frame, T)
        if MASCOT: frame = burn_bolt(frame, T, sc, t)
        return frame.tobytes()
    TYPES[sc["type"]](ImageDraw.Draw(layer), t, sc, dur)
    last = si == len(SCENES) - 1
    e = ease(t / 0.55); x = 0 if last else clamp((t - (dur - 0.4)) / 0.4)
    s = (1 + 0.045 * t / dur) * (1 + 0.18 * (1 - e)) * (1 + 0.35 * x * x) * (1 + 0.012 * beat)
    rot = math.radians(0.5 * math.sin(T * 0.5) + (3.5 if si % 2 else -3.5) * (1 - e))
    ox = 8 * math.sin(T * 0.7); oy = 10 * math.cos(T * 0.5) + 60 * (1 - e)
    ca, sa = math.cos(rot) / s, math.sin(rot) / s; cx, cy = W / 2, H / 2
    layer = layer.transform((W, H), Image.AFFINE, (ca, sa, cx - ca * (cx + ox) - sa * (cy + oy), -sa, ca, cy + sa * (cx + ox) - ca * (cy + oy)), Image.BILINEAR)
    k = e * (1 - x) * (clamp((TOTAL - T) / 1.2) if last else 1)
    small = layer.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BILINEAR)
    out += (np.asarray(layer, np.float32) + np.asarray(small, np.float32) * 1.1) * k
    out *= VIG; out += hud(T)
    fl = 120 * math.exp(-t * 14) if si > 0 and t < 0.35 else 0
    if 0 <= T - DROP < 0.3: fl = max(fl, 90 * math.exp(-(T - DROP) * 12))
    if fl: out += fl
    sh = int(16 * math.exp(-t * 10)) if si > 0 and t < 0.3 else 0
    if si == 0 and (1.55 < t < 1.75 or 3.1 < t < 3.2): sh = 14 + int(8 * math.sin(T * 90))
    if sh:
        out[..., 0] = np.roll(out[..., 0], sh, 1); out[..., 2] = np.roll(out[..., 2], -sh, 1)
        if si == 0:
            for y0 in (820, 900, 960): out[y0:y0 + 40] = np.roll(out[y0:y0 + 40], int(30 * math.sin(T * 50 + y0)), 1)
    out += GRAIN[idx % 6]
    frame = np.clip(out, 0, 255).astype(np.uint8)
    if CAPS: frame = burn_caption(frame, T)
    return frame.tobytes()

CAPS = []
_cp = os.path.join(BUILD, "captions_burn.json")
if SPEC.get("captions", True) and os.path.exists(_cp): CAPS = json.load(open(_cp))
CAP_Y = 1520 if MASCOT else 1505
def burn_caption(frame, T):
    cur = next((c for c in CAPS if c[0] <= T < c[1] + 0.08), None)
    if not cur: return frame
    a0, a1, text = cur; words = text.split(); img = Image.fromarray(frame); d = ImageDraw.Draw(img)
    pop = 1.0 if CLEAN else backout((T - a0) / 0.18); size = int(66 * (0.82 + 0.18 * pop)); f = B(size)
    sp = d.textlength(" ", font=f); widths = [d.textlength(w_, font=f) for w_ in words]
    total = sum(widths) + sp * (len(words) - 1)
    while total > 860 and size > 40:
        size -= 4; f = B(size); sp = d.textlength(" ", font=f); widths = [d.textlength(w_, font=f) for w_ in words]; total = sum(widths) + sp * (len(words) - 1)
    # active word by character-proportional timing
    chars = [len(w_) + 1 for w_ in words]; prog = (T - a0) / max(0.05, a1 - a0) * sum(chars); acc = 0; act = len(words) - 1
    for i, c in enumerate(chars):
        if prog < acc + c: act = i; break
        acc += c
    x = (W - total) / 2; y = CAP_Y - (size - 66) / 2
    for i, (w_, wd) in enumerate(zip(words, widths)):
        on = (i == act) and not CLEAN
        if on:  # highlight pill behind the active word
            d.rounded_rectangle((x - 12, y - 6, x + wd + 12, y + size * 1.16), 16, fill=RUST)
        d.text((x, y), w_, font=f, fill=(10, 10, 14) if on else WHITE, stroke_width=0 if on else 6, stroke_fill=(0, 0, 0))
        x += wd + sp
    return np.asarray(img)

TALK = np.zeros(1)
if MASCOT:
    import wave as _wave
    if OXIDE: import mascot_suit as BOLT
    elif SPEC.get("mascot") == "fox": import mascot_fox as BOLT  # owner's fox astronaut (Dec 22), lip-synced
    else: import mascot as BOLT
    with _wave.open(os.path.join(BUILD, "voice.wav")) as _w:
        _sr, _ch, _sw = _w.getframerate(), _w.getnchannels(), _w.getsampwidth()
        _a = np.frombuffer(_w.readframes(_w.getnframes()), {2: np.int16, 4: np.int32}[_sw]).astype(np.float32)
    _a = _a.reshape(-1, _ch).mean(1); _hop = _sr // FPS
    TALK = np.array([np.sqrt(np.mean(_a[i * _hop:(i + 1) * _hop] ** 2)) for i in range(len(_a) // _hop)] or [0.0])
    TALK = np.clip(TALK / (np.percentile(TALK, 95) + 1e-9), 0, 1)
HERO = ("hook", "cta")
# teaching layout (1080x1920): board on top, the mascot stands below beside it and points up at it
CLOUD_BOX = (30, 108, 1050, 1000); CLOUD_IN = (76, 178, 1004, 948); BOLT_SIZE, BOLT_Y = 400, 1040
def _cloud():
    """Teaching board (owner, Dec 22: the mascot teaches the lesson instead of thinking it): a clean slate with a
    rust frame and a ledge along the bottom; no thought-cloud scallops or trail dots."""
    x0, y0, x1, y1 = CLOUD_BOX
    m = Image.new("L", (W, H)); d = ImageDraw.Draw(m); d.rounded_rectangle((x0, y0, x1, y1), 34, fill=255)
    fr = Image.new("L", (W, H)); ImageDraw.Draw(fr).rounded_rectangle((x0 - 6, y0 - 6, x1 + 6, y1 + 6), 40, fill=255)
    ledge = Image.new("L", (W, H)); ImageDraw.Draw(ledge).rounded_rectangle((x0 + 60, y1 + 2, x1 - 60, y1 + 20), 9, fill=255)
    arr = np.zeros((H, W, 3), np.float32); bg = np.array(CLEAN_BG, np.float32)
    fa = np.asarray(fr, np.float32)[..., None] / 255; ma = np.asarray(m, np.float32)[..., None] / 255
    la = np.asarray(ledge, np.float32)[..., None] / 255
    line = np.array([v * 0.75 for v in RUST], np.float32); fill = np.array(CLOUD, np.float32)
    arr += fa * (line - bg); arr += ma * (fill - line); arr += la * (1 - ma) * (np.array([v * 0.55 for v in RUST], np.float32) - bg)
    return arr
CLOUD_ARR = _cloud() if MASCOT else None
_BBOX = {}
def into_cloud(layer, si, dur):
    """Shrink the scene (heading + code/terminal/diagram) to fit inside the cloud; same scale for the whole scene."""
    if si not in _BBOX:
        sc = SCENES[si]; box = None
        for f in (0.05, 0.3, 0.55, 0.8, 0.99):
            tmp = Image.new("RGB", (W, H)); TYPES[sc["type"]](ImageDraw.Draw(tmp), dur * f if sc["type"] == "code" or sc.get("animate") else max(dur - 0.05, 0.0), sc, dur)
            b = tmp.crop((0, 150, W, H)).getbbox()
            if b: b = (b[0], b[1] + 150, b[2], b[3] + 150); box = b if not box else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
        _BBOX[si] = box or (0, 150, W, 1450)
    bx = _BBOX[si]; bw, bh = bx[2] - bx[0], bx[3] - bx[1]; iw, ih = CLOUD_IN[2] - CLOUD_IN[0], CLOUD_IN[3] - CLOUD_IN[1]
    k = min(iw / bw, ih / bh, 1.0); nw, nh = int(bw * k), int(bh * k)
    out = Image.new("RGB", (W, H))
    out.paste(layer.crop(bx).resize((nw, nh), Image.LANCZOS), (int((CLOUD_IN[0] + CLOUD_IN[2] - nw) / 2), int((CLOUD_IN[1] + CLOUD_IN[3] - nh) / 2)))
    return out
def bolt_pose(sc, t):
    """(pose, face) for a scene; a scene can override with "bolt": {"pose": .., "face": ..}."""
    ty = sc["type"]; run_ok = RUNS.get(str(SCENES.index(sc)), {}).get("ok", True)
    if ty == "hook": pf = ("shrug", "surprised") if t < 1.8 else ("talk", "normal")
    elif ty == "cta": pf = ("wave", "wink")
    elif ty == "code" and sc.get("expect_error"): pf = ("talk", "sad")
    elif ty == "run" and not run_ok: pf = ("talk", "angry")
    elif ty == "run": pf = ("celebrate", "happy") if t < 2.2 else ("talk", "stars")
    else: pf = ("teach", "normal")
    if ty == "run" and pf[0] == "talk": pf = ("teach", pf[1])
    if ty == "code" and pf[0] == "talk": pf = ("teach", pf[1])
    o = sc.get("bolt", {}); pose = o.get("pose", pf[0])
    if ty not in HERO and pose in ("talk", "think", "point", "idle"): pose = "teach"  # teaching, never "thinking"
    return pose, o.get("face", pf[1])
def burn_bolt(frame, T, sc, t):
    pose, face = bolt_pose(sc, t); i = int(T * FPS); talk = float(TALK[min(i, len(TALK) - 1)])
    if sc["type"] == "hook": size, y = (380, 640) if sc.get("animate") else (470, 665)
    elif sc["type"] == "cta": size, y = 330, 712
    else: size, y = BOLT_SIZE, BOLT_Y
    img = Image.fromarray(frame)
    cx, fly = oxide_x(T)
    if not OXIDE: fly = 0.0
    x = cx - size / 2; flip = cx < W / 2 - 40  # on the left of the board he turns to face it
    if getattr(BOLT, "FACES_RIGHT", False): flip = not flip  # fox: pointing paw is on the image's right
    if OXIDE: sp = BOLT.sprite(T, pose, talk, size, RUST, face, oxide_mask(T), fly)
    else: sp = BOLT.sprite(T, pose, talk, size, RUST, face)
    if flip: sp = sp.transpose(Image.FLIP_LEFT_RIGHT)
    if pose == "teach":  # pointer stick from his raised hand up to the board, glowing tip
        sx, sy = BOLT.TEACH_SHOULDER; a = math.radians(BOLT.teach_angle(T)); k = size / 100
        hx, hy = (sx + BOLT.TEACH_LEN * math.cos(a)) * k, (sy + BOLT.TEACH_LEN * math.sin(a)) * k + y
        dx = math.cos(a)
        if flip: hx, dx = size - hx, -dx
        hx += x; L = (hy - (CLOUD_BOX[3] - 18)) / max(-math.sin(a), 0.2)
        tx, ty = hx + dx * L, hy + math.sin(a) * L
        d = ImageDraw.Draw(img)
        d.line((hx, hy, tx, ty), fill=(20, 16, 14), width=13); d.line((hx, hy, tx, ty), fill=tuple(int(v * 0.9) for v in RUST), width=8)
        g = 0.6 + 0.4 * talk
        for rr, al in ((26, 0.25), (17, 0.5), (10, 1.0)):
            c = tuple(int(255 * (1 - al) * 0.2 + v * al * g + 255 * al * (1 - g) * 0.3) for v in RUST)
            d.ellipse((tx - rr, ty - rr, tx + rr, ty + rr), fill=c)
    img.paste(sp, (int(x), int(y)), sp)
    return np.asarray(img)

# OXIDE's faceplate follows the narration: opens ~0.2 s before each spoken line, closes ~0.3 s after it
_CUES = json.load(open(os.path.join(BUILD, "cues.json"))) if OXIDE and os.path.exists(os.path.join(BUILD, "cues.json")) else []
def oxide_mask(T):
    m = 0.0
    for a, b, txt in _CUES:
        if not txt: continue
        m = max(m, min(clamp((T - (a - 0.25)) / 0.22), clamp(((b + 0.3) - T) / 0.22)))
    return m
# the mascot moves around: each teaching scene he walks/flies to the other side of the board (hook/cta stay centred)
_SPOTS = (-250, 250, -230, 240, -260, 230, -240, 255)
def _target(si):
    return 0 if SCENES[si]["type"] in HERO else _SPOTS[si % len(_SPOTS)]
def oxide_x(T):
    si = max(i for i, s in enumerate(STARTS) if s <= T + 1e-6); t = T - STARTS[si]
    a = _target(si - 1) if si > 0 else 0; b = _target(si); p = clamp(t / 0.9)
    k = ease(p) if a != b else 1.0; fly = math.sin(math.pi * p) if a != b else 0.0
    drift = 14 * math.sin(T * 0.9 + si) if SCENES[si]["type"] not in HERO else 0
    return W / 2 + a + (b - a) * k + drift, fly

# ---------------- thumbnail (cover frame) ----------------
def thumb_spec():
    th = dict(SPEC.get("thumbnail", {}))
    if "lines" not in th:
        words = SPEC.get("topic", "Rust").upper().split(); half = (len(words) + 1) // 2
        th["lines"] = [" ".join(words[:half]), " ".join(words[half:])] if len(words) > 2 else [" ".join(words)]
    th.setdefault("visual", SCENES[0].get("visual") or next((x["visual"] for x in SCENES if x.get("visual")), "compiler"))
    if SPEC.get("day"): th.setdefault("badge", f"DAY {SPEC['day']}")
    th.setdefault("tag", "IN 60 SECONDS"); th.setdefault("series", "RUST  ·  ZERO TO PRO")
    return th

def thumb_image():
    th = thumb_spec(); vis = th["visual"]
    params = next((x for x in SCENES if x.get("visual") == vis), {}); params = dict(params, **th.get("params", {}))
    out = background(4.0, 0.0)
    layer = Image.new("RGB", (W, H)); VIS.VISUALS[vis](ImageDraw.Draw(layer), 30.0, 6.0, params)  # finished state
    sc = 1.12; layer = layer.transform((W, H), Image.AFFINE, (1 / sc, 0, W / 2 - W / 2 / sc, 0, 1 / sc, 1010 - 1010 / sc + 60 / sc), Image.BILINEAR)
    small = layer.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(9)).resize((W, H), Image.BILINEAR)
    if CLEAN: out += np.asarray(layer, np.float32)
    else: out += np.asarray(layer, np.float32) * 0.9 + np.asarray(small, np.float32) * 1.4; out *= VIG
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(img)
    # top band: badge + title (inside Shorts-safe area)
    if th.get("badge"):
        f = B(64); bw = d.textlength(th["badge"], font=f) + 80
        d.rounded_rectangle((W / 2 - bw / 2, 150, W / 2 + bw / 2, 250), 50, fill=RUST)
        d.text((W / 2 - d.textlength(th["badge"], font=f) / 2, 165), th["badge"], font=f, fill=(8, 8, 12))
    y = 300
    for i, line in enumerate(th["lines"][:3]):
        lines, f, sz = wrap(d, line, B, 150, W - 100, 1, 60)
        col = WHITE if i == 0 else RUST
        d.text(((W - d.textlength(lines[0], font=f)) / 2, y), lines[0], font=f, fill=col, stroke_width=10, stroke_fill=(0, 0, 0))
        y += sz * 1.08
    # bottom: tag pill + series name (above the Shorts UI)
    f = B(56); tw = d.textlength(th["tag"], font=f) + 70
    d.rounded_rectangle((W / 2 - tw / 2, 1420, W / 2 + tw / 2, 1510), 45, fill=(250, 250, 252))
    d.text((W / 2 - d.textlength(th["tag"], font=f) / 2, 1434), th["tag"], font=f, fill=(8, 8, 12))
    f = B(40); d.text((W / 2 - d.textlength(th["series"], font=f) / 2, 1545), th["series"], font=f, fill=RUST, stroke_width=4, stroke_fill=(0, 0, 0))
    return img

def thumb_wide():
    """1280x720 custom thumbnail: text left, the lesson's visual right."""
    th = thumb_spec(); vis = th["visual"]; TW, THH = 1280, 720
    params = next((x for x in SCENES if x.get("visual") == vis), {}); params = dict(params, **th.get("params", {}))
    params = {k: v for k, v in params.items() if k not in ("heading", "sub", "caption")}
    bg = background(4.0, 0.0)[560:560 + 608] * (1 if CLEAN else VIG[560:560 + 608])
    img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8)).resize((TW, THH), Image.BILINEAR)
    layer = Image.new("RGB", (W, H)); VIS.VISUALS[vis](ImageDraw.Draw(layer), 30.0, 6.0, params)
    art = layer.crop((40, 520, 1040, 1380)).resize((780, 671), Image.BILINEAR)
    glow = art.resize((195, 168), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6)).resize((780, 671), Image.BILINEAR)
    region = np.asarray(img, np.float32); x0, y0 = TW - 780 + 40, 30
    sub = region[y0:y0 + 671, x0:x0 + 740]
    sub += (np.asarray(art, np.float32) * (1.0 if CLEAN else 0.95) + np.asarray(glow, np.float32) * (0 if CLEAN else 1.3))[:, :740][: sub.shape[0]]
    img = Image.fromarray(np.clip(region, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(img)
    y = 70
    if th.get("badge"):
        f = B(48); bw = d.textlength(th["badge"], font=f) + 56
        d.rounded_rectangle((60, y, 60 + bw, y + 76), 38, fill=RUST); d.text((88, y + 12), th["badge"], font=f, fill=(8, 8, 12)); y += 110
    for i, line in enumerate(th["lines"][:3]):
        lines, f, sz = wrap(d, line, B, 120, 640, 1, 50)
        d.text((60, y), lines[0], font=f, fill=WHITE if i == 0 else RUST, stroke_width=8, stroke_fill=(0, 0, 0)); y += sz * 1.08
    f = B(40); tw = d.textlength(th["tag"], font=f) + 50
    d.rounded_rectangle((60, y + 20, 60 + tw, y + 90), 35, fill=(250, 250, 252)); d.text((85, y + 32), th["tag"], font=f, fill=(8, 8, 12))
    f = B(32); d.text((60, THH - 70), th["series"], font=f, fill=RUST, stroke_width=3, stroke_fill=(0, 0, 0))
    return img

def save_thumbs(img):
    img.convert("RGB").save(os.path.join(BUILD, "thumbnail.png"))
    img.convert("RGB").save(os.path.join(BUILD, "thumbnail_vertical.jpg"), quality=90, optimize=True)
    thumb_wide().save(os.path.join(BUILD, "thumbnail_16x9.jpg"), quality=92, optimize=True)
    for n in ("thumbnail_vertical.jpg", "thumbnail_16x9.jpg"):
        q = 90
        while os.path.getsize(os.path.join(BUILD, n)) > 1_900_000 and q > 50:
            q -= 10; Image.open(os.path.join(BUILD, n)).save(os.path.join(BUILD, n), quality=q, optimize=True)

THUMB_FRAMES = int(SPEC.get("thumbnail", {}).get("frames", 4))  # ~0.27 s cover at the very start

if __name__ == "__main__":
    for sc in SCENES: assert sc["type"] in TYPES, f"unknown scene type {sc['type']}"
    TH_IMG = thumb_image(); save_thumbs(TH_IMG)
    if "--thumb" in sys.argv: print("thumbnail", os.path.join(BUILD, "thumbnail.png")); sys.exit()
    TH_BYTES = np.asarray(TH_IMG.convert("RGB")).tobytes()
    if "--preview" in sys.argv:
        fr = [float(v) for v in sys.argv[sys.argv.index("--preview") + 1].split(",")]
        thumbs = []
        for i, (st, du) in enumerate(zip(STARTS, DURS)):
            for f in fr: thumbs.append(Image.frombytes("RGB", (W, H), render(int((st + du * f) * FPS))).resize((270, 480)))
        cols = len(fr) * 4; rows = math.ceil(len(thumbs) / cols)
        sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for i, im in enumerate(thumbs): sheet.paste(im, ((i % cols) * 270, (i // cols) * 480))
        thumbs.insert(0, TH_IMG.resize((270, 480)))
        cols = len(fr) * 4; rows = math.ceil(len(thumbs) / cols); sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for i, im in enumerate(thumbs): sheet.paste(im, ((i % cols) * 270, (i // cols) * 480))
        sheet.save(os.path.join(BUILD, "preview.png")); print("preview", os.path.join(BUILD, "preview.png")); sys.exit()
    OUT = os.path.join(BUILD, "video.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", os.path.join(BUILD, "music.wav"), "-i", os.path.join(BUILD, "voice.wav"),
        "-filter_complex",
        f"[1:a]volume={SPEC.get('music_volume', 0.85)}[m];[2:a]aresample=44100,pan=stereo|c0=c0|c1=c0,volume=1.5[v];"
        "[m][v]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]",
        "-map", "0:v", "-map", "[a]", "-ar", "44100",
        "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool:
        for i in range(min(THUMB_FRAMES, NFR)): p.stdin.write(TH_BYTES)  # designed cover = first frames
        for i, fr in enumerate(pool.imap(render, range(min(THUMB_FRAMES, NFR), NFR), chunksize=4)):
            p.stdin.write(fr)
            if i % 300 == 0: print(f"frame {i}/{NFR}", flush=True)
    p.stdin.close(); p.wait()
    if p.returncode: sys.exit("ffmpeg failed")
    print("video", OUT)
