# Composite the real WordCraft screen recording (build/screen.mp4, 1600x900) with the fox narrator,
# fact cards, captions, voice and music -> build/video.mp4 (1920x1080, 30 fps).
# Usage: python3 compose.py [--still SECONDS ...]
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.abspath("../../pipeline"))
import mascot_fox as FOX
from timeline import load

W, H, FPS = 1920, 1080, 30
SEGS, TOTAL = load(); TALK = json.load(open("build/talk.json"))
AX, AY, AW, AH = 40, 96, 1440, 810                      # app recording placement
BG, PANEL, LINE, TXT, DIM = (13, 15, 21), (24, 27, 36), (52, 58, 74), (236, 238, 244), (150, 156, 172)
BLUE, RUST, GREEN = (79, 134, 247), (222, 110, 58), (88, 196, 120)
FB = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"; FR = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
_F = {}
def font(p, s):
    if (p, s) not in _F: _F[p, s] = ImageFont.truetype(p, s)
    return _F[p, s]
def ease(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

LIVE = {"live", "format", "table", "review", "sample", "files"}
STEPS = [("live", "Blank document + typing"), ("format", "Heading style, bold, italic"), ("table", "Insert a table"),
         ("review", "Track changes"), ("sample", "Dark mode + sample doc"), ("files", ".docx save + PDF export")]
CARDS = {
    "hook": [("WordCraft", "a Word-style word processor"), ("100% Rust", "free · open source · MIT / Apache-2.0")],
    "who": [("First commit", "Oct 5, 2026"), ("Pull requests", "written by AI agents"), ("Work left", "measured in agent hours")],
    "scale": [("~466,000", "lines of Rust"), ("7,595", "tests"), ("No Electron", "GPU UI with egui")],
}
SRC = "Source: WordCraft repo, ROADMAP.md + docs (v0.21–0.22, Dec 2026)"

def seg_at(t):
    cur = SEGS[0]
    for s in SEGS:
        if t >= s["t0"] - 0.4: cur = s
    return cur

def make_bg():
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    for x in range(0, W, 48): d.line((x, 0, x, H), fill=(17, 20, 27))
    for y in range(0, H, 48): d.line((0, y, W, y), fill=(17, 20, 27))
    sh = Image.new("L", (W, H), 0); ImageDraw.Draw(sh).rounded_rectangle((AX + 6, AY + 14, AX + AW + 6, AY + AH + 14), 18, fill=170)
    im.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((AX - 3, AY - 3, AX + AW + 3, AY + AH + 3), 14, outline=LINE, width=3)
    d.text((AX, 30), "WordCraft", font=font(FB, 34), fill=TXT)
    d.text((AX + 196, 38), "the Rust rebuild of Microsoft Word", font=font(FR, 26), fill=DIM)
    d.text((W - 40, 36), "LEARN TECH BY BUILDING", font=font(FB, 22), fill=(110, 116, 134), anchor="ra")
    return im
BGIMG = make_bg()
ROUND = Image.new("L", (AW, AH), 0); ImageDraw.Draw(ROUND).rounded_rectangle((0, 0, AW - 1, AH - 1), 12, fill=255)

def chip(d, x, y, text, col, t):
    f = font(FB, 22); w = d.textlength(text, font=f) + 50
    d.rounded_rectangle((x - w, y, x, y + 40), 20, fill=col)
    if "LIVE" in text:
        a = 0.5 + 0.5 * math.sin(t * 5); d.ellipse((x - w + 16, y + 13, x - w + 30, y + 27), fill=(255, int(255 - 120 * a), int(255 - 120 * a)))
        d.text((x - w + 38, y + 8), text, font=f, fill=(255, 255, 255))
    else: d.text((x - w + 25, y + 8), text, font=f, fill=(255, 255, 255))

def panel(d, x0, y0, x1, y1): d.rounded_rectangle((x0, y0, x1, y1), 16, fill=PANEL, outline=LINE, width=2)

def right_column(img, d, t, s):
    x0, x1, y = 1504, 1890, 110; lt = t - s["t0"]
    if s["id"] in CARDS:
        for i, (big, small) in enumerate(CARDS[s["id"]]):
            k = ease((lt - 0.4 - i * 1.6 * (1 if s["id"] != "hook" else 3)) / 0.5)
            if k <= 0: continue
            yy = y + i * 150 + int((1 - k) * 30)
            panel(d, x0, yy, x1, yy + 130)
            d.text((x0 + 24, yy + 18), big, font=font(FB, 44 if len(big) < 12 else 36), fill=RUST if i == 0 else TXT)
            d.text((x0 + 24, yy + 82), small, font=font(FR, 22), fill=DIM)
        if s["id"] == "scale": d.text((x0, 590), "Source: WordCraft ROADMAP.md", font=font(FR, 17), fill=(105, 110, 126))
    elif s["id"] in LIVE:
        panel(d, x0, y, x1, y + 470); d.text((x0 + 24, y + 20), "LIVE DEMO", font=font(FB, 26), fill=RUST)
        d.text((x0 + 24, y + 56), "real app · built from source", font=font(FR, 19), fill=DIM)
        ids = [k for k, _ in STEPS]; cur = ids.index(s["id"])
        for i, (k, lab) in enumerate(STEPS):
            yy = y + 108 + i * 58; done = i < cur; now = i == cur
            col = GREEN if done else (BLUE if now else (70, 76, 92))
            d.ellipse((x0 + 24, yy + 4, x0 + 50, yy + 30), fill=col if (done or now) else None, outline=col, width=3)
            if done: d.line((x0 + 31, yy + 17, x0 + 36, yy + 23, x0 + 44, yy + 11), fill=(14, 30, 20), width=4)
            d.text((x0 + 64, yy + 4), lab, font=font(FB if now else FR, 21), fill=TXT if now else (DIM if done else (95, 100, 116)))
    elif s["id"] == "answer":
        panel(d, x0, y, x1, y + 480); d.text((x0 + 24, y + 20), "The riddle", font=font(FB, 28), fill=RUST)
        bars = [("Word's ribbon commands", 97.7, BLUE, 3.0), ("Ready for real work", 63.0, RUST, 7.5)]
        for i, (lab, val, col, at) in enumerate(bars):
            k = ease((lt - at) / 1.6); yy = y + 90 + i * 150
            if lt < at - 0.3: continue
            d.text((x0 + 24, yy), lab, font=font(FR, 22), fill=TXT)
            d.rounded_rectangle((x0 + 24, yy + 40, x1 - 24, yy + 76), 10, fill=(36, 40, 52))
            wv = (x1 - 48 - x0) * val / 100 * k
            if wv > 20: d.rounded_rectangle((x0 + 24, yy + 40, x0 + 24 + wv, yy + 76), 10, fill=col)
            d.text((x1 - 24, yy + 86), f"{val * k:.1f}%", font=font(FB, 34), fill=col, anchor="ra")
        if lt > 13:
            d.text((x0 + 24, y + 400), "Alpha. The gap is the long tail:", font=font(FR, 19), fill=DIM)
            d.text((x0 + 24, y + 428), "odd files, exact pagination, stability", font=font(FR, 19), fill=DIM)
        d.text((x0, 600), "Source: WordCraft ROADMAP.md", font=font(FR, 17), fill=(105, 110, 126))
    elif s["id"] == "cta":
        k = ease(lt / 0.6); panel(d, x0, y, x1, y + 300)
        d.text((x0 + 24, y + 24), "Your turn", font=font(FB, 34), fill=RUST)
        d.text((x0 + 24, y + 84), "Would you switch to a", font=font(FB, 28), fill=TXT)
        d.text((x0 + 24, y + 122), "free Rust Word at 90%?", font=font(FB, 28), fill=TXT)
        d.text((x0 + 24, y + 200), "Answer in the comments", font=font(FR, 22), fill=DIM)
        d.text((x0 + 24, y + 234), "and subscribe for more", font=font(FR, 22), fill=DIM)

CLI = "/tmp/claude-0/s/151773878625/scratchpad/wc/cli/"
PDFPAGE = Image.open(CLI + "page-1.png").convert("RGB") if os.path.exists(CLI + "page-1.png") else None
TERM = [("$ ", "wordcraft-cli convert handbook.docx handbook.pdf", 0.0), ("", "wrote handbook.pdf", 2.6),
        ("$ ", "pdftotext handbook.pdf - | head -1", 3.6), ("", "The Open Studio Handbook", 5.8)]
def terminal_card(img, t, s):
    """Real CLI run (captured from wordcraft-cli 0.22.0 in this build) shown over the app in the 'files' segment."""
    if s["id"] != "files": return
    lt = t - s["t0"] - 6.8
    if lt < 0: return
    k = ease(lt / 0.4); x0, y0, x1, y1 = AX + 70, AY + AH - 330 + int((1 - k) * 40), AX + 900, AY + AH - 50
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rounded_rectangle((x0, y0, x1, y1), 14, fill=(10, 12, 16, int(240 * k)), outline=(70, 76, 92, int(255 * k)), width=2)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]): d.ellipse((x0 + 18 + i * 24, y0 + 16, x0 + 32 + i * 24, y0 + 30), fill=c + (int(255 * k),))
    d.text((x0 + 110, y0 + 12), "terminal · real output", font=font(FR, 18), fill=(130, 136, 150, int(255 * k)))
    mono = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 24); y = y0 + 58
    for pre, body, at in TERM:
        if lt < at: break
        if pre:  # typed command
            n = int((lt - at) * 28); body = body[:n]
            d.text((x0 + 24, y), pre, font=mono, fill=(88, 196, 120)); d.text((x0 + 24 + d.textlength(pre, font=mono), y), body, font=mono, fill=(235, 235, 235))
        else: d.text((x0 + 24, y), body, font=mono, fill=(255, 214, 102))
        y += 44
    img.paste(ov, (0, 0), ov)
    if PDFPAGE and lt > 2.8:
        k2 = ease((lt - 2.8) / 0.5); ph = 360; pw = int(PDFPAGE.width * ph / PDFPAGE.height)
        pg = PDFPAGE.resize((pw, ph), Image.LANCZOS); px, py = AX + AW - pw - 70, AY + 120 + int((1 - k2) * 30)
        dd = ImageDraw.Draw(img); dd.rectangle((px - 4, py - 4, px + pw + 4, py + ph + 4), fill=RUST)
        img.paste(pg, (px, py)); lab = "handbook.pdf · page 1"; lw = dd.textlength(lab, font=font(FB, 20))
        dd.rounded_rectangle((px - 4, py + ph + 8, px + lw + 20, py + ph + 44), 8, fill=(10, 12, 16)); dd.text((px + 8, py + ph + 14), lab, font=font(FB, 20), fill=TXT)

def caption(d, t, s):
    if not (s["t0"] <= t <= s["t1"] + 0.2): return
    words = s["say"].split(); n = len(words); lt = (t - s["t0"]) / max(0.1, s["t1"] - s["t0"])
    weights = np.cumsum([len(w) + 2 for w in words]); weights = weights / weights[-1]
    i = int(np.searchsorted(weights, min(lt, 0.999)))
    # chunk into phrases of up to 9 words, breaking after punctuation
    chunks, cur = [], []
    for j, w in enumerate(words):
        cur.append(j)
        if len(cur) >= 9 or w[-1] in ".,?!": chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    ch = next(c for c in chunks if i <= c[-1])
    f = font(FB, 36); line = " ".join(words[j] for j in ch)
    tw = d.textlength(line, font=f); cx = AX + AW / 2; x = cx - tw / 2; y = 948
    d.rounded_rectangle((x - 22, y - 12, x + tw + 22, y + 56), 14, fill=(8, 9, 13))
    for j in ch:
        w = words[j] + " "; d.text((x, y), w, font=f, fill=(255, 214, 102) if j == i else TXT); x += d.textlength(w, font=f)

def fox(img, t, s):
    fi = min(len(TALK) - 1, int(t * FPS)); talk = TALK[fi]
    state = "celebrate" if s["id"] == "cta" and t > s["t1"] - 1 else "teach"
    face = "happy" if s["id"] in ("hook", "cta", "sample") else ("surprised" if s["id"] == "answer" and 2 < t - s["t0"] < 4 else None)
    sp = FOX.sprite(t, state, talk, 300, face=face).transpose(Image.FLIP_LEFT_RIGHT)
    img.paste(sp, (1548, H - sp.size[1] + 6), sp)

def frame(t, app):
    img = BGIMG.copy(); s = seg_at(t)
    img.paste(app.resize((AW, AH), Image.LANCZOS), (AX, AY), ROUND)
    d = ImageDraw.Draw(img)
    if s["id"] in LIVE: chip(d, AX + AW, 28, "LIVE", (196, 48, 48), t)
    terminal_card(img, t, s); d = ImageDraw.Draw(img)
    right_column(img, d, t, s); caption(d, t, s); fox(img, t, s)
    if t < 1.0:  # fade in from black
        img = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), img, ease(t))
    return img

def app_frames():
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", "build/screen.mp4", "-vf", f"fps={FPS}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    last = Image.new("RGB", (1600, 900), (30, 30, 30))
    while True:
        b = p.stdout.read(1600 * 900 * 3)
        if len(b) < 1600 * 900 * 3: break
        last = Image.frombytes("RGB", (1600, 900), b); yield last
    while True: yield last

if __name__ == "__main__":
    if "--still" in sys.argv:
        ts = [float(x) for x in sys.argv[sys.argv.index("--still") + 1:]]
        for t in ts:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", "build/screen.mp4", "-frames:v", "1", "build/_app.png"], check=True)
            frame(t, Image.open("build/_app.png").convert("RGB")).save(f"build/still_{t:06.1f}.png")
        sys.exit()
    n = int(TOTAL * FPS); src = app_frames()
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-i", "build/voice.wav", "-i", "build/music.wav",
                            "-filter_complex", "[2:a]volume=0.30[m];[1:a]aresample=44100,pan=stereo|c0=c0|c1=c0,volume=1.6[v];[v][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",
                            "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "build/video.mp4"], stdin=subprocess.PIPE)
    for i in range(n):
        enc.stdin.write(frame(i / FPS, next(src)).tobytes())
        if i % 300 == 0: print(f"{i}/{n}", flush=True)
    enc.stdin.close(); enc.wait(); print("done", enc.returncode)
