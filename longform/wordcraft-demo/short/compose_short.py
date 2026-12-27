# Vertical Short (1080x1920) cut from the same real WordCraft recording (../build/screen.mp4).
# Each segment samples a span of the recording (sped up where marked) inside a cropped window.
# Usage (from this folder): python3 compose_short.py [--still T ...]
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.abspath("../../../pipeline")); sys.path.insert(0, os.path.abspath(".."))
import mascot_fox as FOX
from timeline import load

W, H, FPS = 1080, 1920, 30
SEGS, TOTAL = load(); TALK = json.load(open("build/talk.json"))
SRC = "../build/screen.mp4"
BG, PANEL, LINE, TXT, DIM = (13, 15, 21), (24, 27, 36), (52, 58, 74), (236, 238, 244), (150, 156, 172)
BLUE, RUST, GREEN, RED = (79, 134, 247), (222, 110, 58), (88, 196, 120), (196, 48, 48)
FB = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"; FK = "/usr/share/fonts/opentype/inter/Inter-Black.otf"; FR = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
_F = {}
def font(p, s):
    if (p, s) not in _F: _F[p, s] = ImageFont.truetype(p, s)
    return _F[p, s]
def ease(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

# segment -> (source start, source end, crop box in the 1600x900 recording)
CUT = {"hook": (2.0, 9.6, (360, 90, 1160, 880)), "demo1": (55.0, 79.0, (430, 180, 1130, 830)),
       "demo2": (80.5, 104.0, (430, 180, 1130, 830)), "riddle": (117.0, 130.5, (380, 0, 1380, 900)),
       "cta": (139.5, 143.6, (420, 0, 1320, 900))}
HEAD = {"hook": ("MICROSOFT WORD", "…IN RUST?!"), "demo1": ("LIVE DEMO", "real app, built from source"),
        "demo2": ("LIVE DEMO", "track changes · dark mode · .docx · PDF"), "riddle": ("THE RIDDLE", "98% of the buttons… 63% ready?"),
        "cta": ("YOUR TURN", "would you switch at 90%?")}

def seg_at(t):
    cur = SEGS[0]
    for s in SEGS:
        if t >= s["t0"] - 0.3: cur = s
    return cur
def seg_span(s):  # on-screen span of a segment: from its start to the next one's start
    i = SEGS.index(s); end = SEGS[i + 1]["t0"] - 0.3 if i + 1 < len(SEGS) else TOTAL
    return s["t0"] - 0.3 if i else 0.0, end
def src_time(t):
    s = seg_at(t); a, b, _ = CUT[s["id"]]; t0, t1 = seg_span(s)
    return a + (b - a) * max(0.0, min(1.0, (t - t0) / (t1 - t0))), (b - a) / (t1 - t0)

FRAMES = {}
def load_frames():
    """Decode only the source frames we need, at 30 fps, into memory (scaled crops)."""
    need = sorted({int(round(src_time(i / FPS)[0] * FPS)) for i in range(int(TOTAL * FPS))})
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", SRC, "-vf", "fps=30", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    want = set(need); k = 0; last = max(need)
    while k <= last:
        b = p.stdout.read(1600 * 900 * 3)
        if len(b) < 1600 * 900 * 3: break
        if k in want: FRAMES[k] = Image.frombytes("RGB", (1600, 900), b)
        k += 1
    p.kill()
def app_at(t):
    st, _ = src_time(t); k = int(round(st * FPS))
    while k not in FRAMES and k > 0: k -= 1
    return FRAMES.get(k) or next(iter(FRAMES.values()))

def head(d, t, s):
    big, small = HEAD[s["id"]]; t0, _ = seg_span(s); k = ease((t - t0) / 0.35)
    if s["id"] == "hook":
        d.text((W / 2, 120 - (1 - k) * 30), big, font=font(FK, 92), fill=TXT, anchor="ma")
        d.text((W / 2, 225), small, font=font(FK, 120), fill=RUST, anchor="ma")
    else:
        col = RED if "LIVE" in big else RUST
        f = font(FK, 84); tw = d.textlength(big, font=f)
        if "LIVE" in big:
            d.rounded_rectangle((W / 2 - tw / 2 - 70, 130, W / 2 + tw / 2 + 40, 250), 26, fill=RED)
            a = 0.5 + 0.5 * math.sin(t * 5); d.ellipse((W / 2 - tw / 2 - 48, 172, W / 2 - tw / 2 - 18, 202), fill=(255, int(255 - 110 * a), int(255 - 110 * a)))
            d.text((W / 2 + 10, 148), big, font=f, fill=(255, 255, 255), anchor="ma")
        else: d.text((W / 2, 140), big, font=f, fill=col, anchor="ma")
        d.text((W / 2, 285), small, font=font(FB, 42), fill=TXT, anchor="ma")

def riddle_bars(img, d, t, s):
    if s["id"] != "riddle": return
    lt = t - s["t0"]; x0, x1, y = 60, W - 60, 1010
    d.rounded_rectangle((x0 - 10, y - 30, x1 + 10, y + 330), 24, fill=(18, 20, 28), outline=LINE, width=3)
    for i, (lab, val, col, at) in enumerate([("Word's buttons covered", 97.7, BLUE, 1.6), ("Ready for real work", 63.0, RUST, 4.6)]):
        if lt < at - 0.2: continue
        k = ease((lt - at) / 1.2); yy = y + i * 150
        d.text((x0 + 20, yy), lab, font=font(FB, 40), fill=TXT)
        d.rounded_rectangle((x0 + 20, yy + 58, x1 - 190, yy + 110), 14, fill=(36, 40, 52))
        wv = (x1 - 210 - x0) * val / 100 * k
        if wv > 24: d.rounded_rectangle((x0 + 20, yy + 58, x0 + 20 + wv, yy + 110), 14, fill=col)
        d.text((x1 - 20, yy + 56), f"{val * k:.0f}%", font=font(FK, 52), fill=col, anchor="ra")
    if lt > 8.5: d.text((W / 2, y + 290), "Source: WordCraft ROADMAP.md", font=font(FR, 26), fill=DIM, anchor="ma")

def caption(d, t, s):
    if not (s["t0"] <= t <= s["t1"] + 0.2): return
    words = s["say"].split(); lt = (t - s["t0"]) / max(0.1, s["t1"] - s["t0"])
    cw = np.cumsum([len(w) + 2 for w in words]); cw = cw / cw[-1]; i = int(np.searchsorted(cw, min(lt, 0.999)))
    chunks, cur = [], []
    for j, w in enumerate(words):
        cur.append(j)
        if len(cur) >= 4 or w[-1] in ".,?!": chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    ch = next(c for c in chunks if i <= c[-1]); f = font(FK, 62)
    line = " ".join(words[j] for j in ch); tw = d.textlength(line, font=f); x = W / 2 - tw / 2; y = 1430
    d.rounded_rectangle((x - 28, y - 16, x + tw + 28, y + 84), 20, fill=(8, 9, 13))
    for j in ch:
        w = words[j] + " "; d.text((x, y), w, font=f, fill=(255, 214, 102) if j == i else TXT); x += d.textlength(w, font=f)

def frame(t):
    img = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(img); s = seg_at(t)
    head(d, t, s)
    _, _, box = CUT[s["id"]]; app = app_at(t).crop(box); aw = W - 60; ah = int(aw * app.height / app.width)
    ay = 380; img.paste(app.resize((aw, ah), Image.LANCZOS), (30, ay))
    d.rounded_rectangle((27, ay - 3, 30 + aw + 2, ay + ah + 2), 18, outline=RUST if s["id"] == "hook" else LINE, width=4)
    sp = src_time(t)[1]
    if sp > 1.3: d.rounded_rectangle((W - 220, ay + 20, W - 50, ay + 74), 14, fill=(8, 9, 13)); d.text((W - 135, ay + 30), f"{sp:.0f}× speed", font=font(FB, 30), fill=TXT, anchor="ma")
    riddle_bars(img, d, t, s); caption(d, t, s)
    fi = min(len(TALK) - 1, int(t * FPS)); state = "celebrate" if s["id"] == "cta" and t > s["t1"] else "teach"
    face = "surprised" if s["id"] == "riddle" and 0.5 < t - s["t0"] < 2.2 else ("happy" if s["id"] in ("hook", "cta") else None)
    fx = FOX.sprite(t, state, TALK[fi], 300, face=face); img.paste(fx, (W - 340, H - fx.size[1] - 20), fx)
    d.text((50, H - 120), "WordCraft · github.com/storytold/wordcraft", font=font(FR, 28), fill=DIM)
    d.text((50, H - 78), "LEARN TECH BY BUILDING", font=font(FB, 28), fill=(110, 116, 134))
    return img

if __name__ == "__main__":
    load_frames()
    if "--still" in sys.argv:
        for t in [float(x) for x in sys.argv[sys.argv.index("--still") + 1:]]: frame(t).save(f"build/still_{t:05.1f}.png")
        sys.exit()
    n = int(TOTAL * FPS)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-i", "build/voice.wav", "-i", "build/music.wav",
                            "-filter_complex", "[2:a]volume=0.28[m];[1:a]aresample=44100,pan=stereo|c0=c0|c1=c0,volume=1.6[v];[v][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",
                            "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "build/short.mp4"], stdin=subprocess.PIPE)
    for i in range(n):
        enc.stdin.write(frame(i / FPS).tobytes())
        if i % 300 == 0: print(f"{i}/{n}", flush=True)
    enc.stdin.close(); enc.wait(); print("done", enc.returncode)
