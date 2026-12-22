"""Generic long-form screencast renderer.

python3 longform/engine/render_longform.py PROJECT_DIR            full render -> PROJECT_DIR/build/video.mp4 (+ .srt, chapters)
python3 longform/engine/render_longform.py PROJECT_DIR --stills   contact sheet -> PROJECT_DIR/build/stills.png
PROJECT_DIR/script.py defines SHOTS, FILES, PROMPT_DIR, PROJECT, TREE, TREE_INITIAL, DIAGRAMS (see longform/LONGFORM.md).
"""
import hashlib, json, math, os, random, re, subprocess, sys, bisect
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.abspath(sys.argv[1]); sys.path.insert(0, HERE)
import script as S
BUILD = os.path.join(HERE, "build"); os.makedirs(BUILD, exist_ok=True)
PROJECT = getattr(S, "PROJECT", "project")
# "clean" (default since Nov 26): plain dark background, no camera moves, no cursor, no typing; code/commands appear
# in whole chunks with the new lines highlighted; diagrams, charts and titles are shown finished.
CLEAN = getattr(S, "STYLE", "clean") == "clean"
CLEAN_BG = (14, 16, 21)
W, H, FPS = 1920, 1080, 30
FD = "/usr/share/fonts/truetype/dejavu/"; _fc = {}
def font(n, s):
    k = (n, s)
    if k not in _fc: _fc[k] = ImageFont.truetype(FD + n, s)
    return _fc[k]
MONO = lambda s: font("DejaVuSansMono.ttf", s); MONOB = lambda s: font("DejaVuSansMono-Bold.ttf", s)
SANS = lambda s: font("DejaVuSans.ttf", s); SANSB = lambda s: font("DejaVuSans-Bold.ttf", s)
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(t): t = clamp(t); return t * t * (3 - 2 * t)
def eout(t): t = clamp(t); return 1 - (1 - t) ** 3

# ------------------------------------------------------------------ audio: narration
# Voice (owner, Nov 30): calmer and less bold, with real pauses, and acronyms spelled letter by letter (G P U I).
VOICE = getattr(S, "VOICE", "am_fenrir"); VSPEED = getattr(S, "VOICE_SPEED", 1.15)  # owner picked Fenrir, Nov 30 (energetic)
P_SENT, P_BEAT = getattr(S, "PAUSE_SENT", 0.18), getattr(S, "PAUSE_BEAT", 0.35)
KEEP_WORDS = {"TOML", "JSON", "YAML", "NASA", "RAM", "ROM", "OK", "I", "A", "WASM", "SIMD", "LLVM"}
def speakable(text):
    """Text as the TTS should read it (captions keep the original): script PRONOUNCE map, then ALL-CAPS acronyms
    spelled out (letter A as "eh", which Kokoro reads as the letter name). "|" marks an extra pause and is dropped."""
    for k, v in {"README": "read me", **getattr(S, "PRONOUNCE", {})}.items(): text = re.sub(rf"(?<![\w.]){re.escape(k)}(?![\w])", v, text)
    def spell(m):
        w = m.group(1)
        if w in KEEP_WORDS: return m.group(0)
        parts = ["eh" if c == "A" else c for c in re.findall(r"[A-Z]|[0-9]+", w)]
        if m.group(2): parts[-1] += "'s"
        return " ".join(parts)
    return re.sub(r"\b([A-Z][A-Z0-9]*[A-Z][A-Z0-9]*|[A-Z][0-9]+)(s?)\b", spell, text)
def caption_text(text): return re.sub(r"\s*\|\s*", " ", text).strip()
def _style(K):
    parts = [p.split(":") for p in VOICE.split(",")]
    if len(parts) == 1 and len(parts[0]) == 1: return parts[0][0]
    return sum(K.get_voice_style(n) * float(w) for n, w in parts)
def voice_for(text, key):
    sig = f"{speakable(text)}|{VOICE}|{VSPEED}|{P_SENT}|{P_BEAT}|v3"
    path = os.path.join(BUILD, f"vo_{key}_{hashlib.md5(sig.encode()).hexdigest()[:8]}.wav")
    import soundfile as sf
    if not os.path.exists(path):
        from kokoro_onnx import Kokoro
        global _K
        if "_K" not in globals():
            kd = os.path.expanduser("~/.cache/kokoro"); _K = Kokoro(kd + "/kokoro-v1.0.onnx", kd + "/voices-v1.0.bin")
        st = _style(_K); pieces = []; sr = 24000
        # one clip per sentence, joined with short real silences: P_SENT between sentences, P_BEAT at a "|" beat
        for para in [p.strip() for p in text.split("|") if p.strip()]:
            for sent in [x for x in re.split(r"(?<=[.!?])\s+", para) if x.strip()]:
                a, sr = _K.create(speakable(sent), voice=st, speed=VSPEED, lang="en-gb" if VOICE[:1] == "b" else "en-us")
                pieces += [a, np.zeros(int(P_SENT * sr), np.float32)]
            pieces.append(np.zeros(int(max(0, P_BEAT - P_SENT) * sr), np.float32))
        a = np.concatenate(pieces[:-2] if len(pieces) > 2 else pieces); sf.write(path, a, sr)
    a, sr = sf.read(path); return a.astype(np.float32), sr

# ------------------------------------------------------------------ timeline
rng = random.Random(7)
EV = {"t1": [], "t2": [], "t3": [], "t4": [], "ed": [], "keys": [], "clicks": [], "mouse": [], "badge": []}
SHOTS = []  # dicts: start, dur, shot
CHAPTERS = []

def type_times(text, cps, t0):
    """Human-ish keystroke times."""
    ts = []; t = t0
    for i, ch in enumerate(text):
        base = 1.0 / cps
        dt = base * rng.uniform(0.55, 1.6)
        if ch == " ": dt *= 1.25
        if i and text[i - 1] in ",.;({": dt *= 1.4
        if rng.random() < 0.025: dt += rng.uniform(0.2, 0.5)  # tiny hesitation
        t += dt; ts.append(t)
    return ts

TERM_POS = {"single": {1: (70, 64, 1780, 970)}, "split": {1: (30, 64, 920, 970), 2: (970, 64, 920, 970)}}
def prompt_text(d): return f"dev@ubuntu:{S.PROMPT_DIR[d]}$ "

# Channel intro + quiet lead-in (owner, Nov 30): a short branded intro, then the first shot holds for LEAD_IN
# seconds before the narration starts.
INTRO_LINE = getattr(S, "INTRO_LINE", "Hey there, welcome to Learn Tech by Building, where we learn tech by actually building it!")
INTRO_VO = voice_for(INTRO_LINE, "channel_intro") if getattr(S, "CHANNEL_INTRO", True) and INTRO_LINE else None
INTRO_DUR = (max(3.5, 0.9 + len(INTRO_VO[0]) / INTRO_VO[1] + 0.7) if INTRO_VO else 3.5) if getattr(S, "CHANNEL_INTRO", True) else 0.0
LEAD_IN = getattr(S, "LEAD_IN", 2.0)
def schedule():
    t = INTRO_DUR; last_dir = {1: "home", 2: "proj"}
    for si, sh in enumerate(S.SHOTS):
        a, sr = voice_for(sh["say"], sh["id"]); vdur = len(a) / sr
        start = t; cur = t + 0.6
        scene = sh["scene"]
        if sh.get("chapter"): CHAPTERS.append((start + 0.2, sh["chapter"]))
        if scene in ("terminal", "split"):
            layout = "split" if scene == "split" else "single"
            for act in sh.get("actions", []):
                term = act.get("term", 1); key = f"t{term}"
                if act["kind"] == "cmd":
                    d = act.get("dir", "proj"); last_dir[term] = d
                    EV["mouse"].append((cur, ("term", layout, term)))
                    if scene == "split": EV["clicks"].append(cur + 0.45); cur += 0.6
                    EV[key].append((cur, "prompt", prompt_text(d)))
                    cmd = act["cmd"]; cps = 11 if len(cmd) < 45 else 19
                    ts = [cur + 0.3] * len(cmd) if CLEAN else type_times(cmd, cps, cur + 0.25)
                    if CLEAN: EV[key].append((cur + 0.3, "set_input", cmd)); ts = [cur + 0.3]
                    else:
                        for i, tt in enumerate(ts): EV[key].append((tt, "set_input", cmd[:i + 1])); EV["keys"].append(tt)
                    cur = ts[-1] + rng.uniform(0.25, 0.45); EV[key].append((cur, "enter", None)); EV["keys"].append(cur)
                    if cmd == "clear":
                        EV[key].append((cur + 0.05, "clear", None)); cur += 0.3
                        continue
                    if act.get("keys"):  # sudo password prompt
                        EV[key].append((cur + 0.2, "line", act["keys"])); cur += 1.4
                        for k in range(8): EV["keys"].append(cur - 1.0 + k * 0.1)
                    if act.get("stream"):
                        st = act["stream"]; t_first = st[0][0]; tt0 = cur + 0.3
                        build_end = max((x for x, l in st if "exporting" in l or "Built" in l), default=t_first)
                        for x, l in st:
                            rel = x - t_first
                            # the image build is shown 3x faster than real time
                            dt = rel / 3.0 if x <= build_end else (build_end - t_first) / 3.0 + (x - build_end)
                            EV[key].append((tt0 + dt / act.get("speed", 1.0), "line", l))
                        last = tt0 + ((build_end - t_first) / 3.0 + (st[-1][0] - build_end)) / act.get("speed", 1.0)
                        if any(x <= build_end and "#" in l for x, l in st): EV["badge"].append((tt0, tt0 + (build_end - t_first) / 3.0, "▶▶  3× speed"))
                        cur = last + act.get("pause", 0.6)
                    elif act.get("htop"):
                        hp_ = act["htop"]; snaps = hp_["snaps"][hp_["start"]:]; keyat = dict((k - hp_["start"], v) for k, v in hp_["keys"])
                        hold = max(1.2, (vdur - (cur - start) - 2.5) / len(snaps)); tt = cur + 0.4
                        for i, sn in enumerate(snaps):
                            if i in keyat:
                                EV["badge"].append((tt - 0.35, tt + 1.2, keyat[i])); EV["keys"].append(tt - 0.3)
                            EV[key].append((tt, "screen", sn["screen"])); tt += hold
                        EV["badge"].append((tt - 0.3, tt + 1.0, "q")); EV["keys"].append(tt - 0.25)
                        EV[key].append((tt, "endscreen", None)); cur = tt + 0.5
                    elif act.get("bg"):
                        bg = act["bg"]; L = bg["lines"]; anchor = cur + 0.25; t_a = L[0][0]
                        bgt = [anchor + (x - t_a) for x, _ in L]
                        for (x, l), tt in zip(L, bgt): EV[f"t{bg['term']}"].append((tt, "line", l))
                        outl = act.get("out", "").split("\n"); times = []
                        for l, pat in zip(outl, bg["sync"]):
                            tt = next(tt for (x, ll), tt in zip(L, bgt) if pat in ll) + 0.03; EV[key].append((tt, "line", l)); times.append(tt)
                        cur = max(bgt[-1], times[-1]) + act.get("pause", 0.6)
                        EV[f"t{bg['term']}"].append((bgt[-1] + 0.01, "noop", None))
                    else:
                        out = act.get("out", "")
                        lines = out.split("\n") if out else []
                        sp = act.get("speed"); tt = cur + rng.uniform(0.12, 0.35); times = []
                        if act.get("wait"):  # a long real run, shown compressed: say so on screen
                            EV["badge"].append((cur + 0.1, cur + act["wait"], act.get("wait_badge", "▶▶ sped up"))); tt = cur + act["wait"]
                        for l in lines:
                            EV[key].append((tt, "line", l)); times.append(tt)
                            tt += (1.0 / sp) if sp else 0.0
                        act["_times"] = times
                        cur = tt + act.get("pause", 0.6)
                    EV[key].append((cur, "prompt_idle", prompt_text(last_dir[term])))
                elif act["kind"] == "reveal":
                    prev = sh["actions"][sh["actions"].index(act) - 1]; times = prev.get("_times", [])[1:]
                    for l, tt in zip(act["text"].split("\n"), times): EV[key].append((tt + 0.04, "line", l))
                elif act["kind"] == "keys":
                    EV["mouse"].append((cur, ("term", layout, term)))
                    if scene == "split": EV["clicks"].append(cur + 0.45); cur += 0.6
                    EV["badge"].append((cur, cur + 1.6, act["keys"])); EV["keys"].append(cur + 0.1)
                    for i, l in enumerate(act["text"].split("\n")):
                        EV[key].append((cur + 0.15 + i * 0.35, "input_line" if i == 0 else "line", l))
                    cur += 0.25 + 0.35 * len(act["text"].split("\n")) + 0.8
                    EV[key].append((cur, "prompt_idle", prompt_text(last_dir[term])))
        elif scene == "editor":
            f = sh["file"]; full = S.FILES[f]
            EV["mouse"].append((cur, ("file", f))); EV["clicks"].append(cur + 0.55)
            EV["ed"].append((cur + 0.6, "open", f)); cur += 0.9
            if sh.get("show"):
                EV["ed"].append((cur, "set", (f, len(full), 0)))
                for i, ln in enumerate(sh.get("highlight", [])): EV["ed"].append((cur + 1.0 + i * 0.4, "hl", ln))
            else:
                a0, b0 = sh["type"]; b0 = min(b0, len(full))
                if CLEAN:  # the whole chunk appears at once; its new lines stay highlighted while they're explained
                    EV["ed"].append((cur, "set", (f, b0, 0)))
                    for ln in range(a0 + 1, b0 + 1):
                        if full[ln - 1].strip(): EV["ed"].append((cur + 0.05, "hl", ln))
                    cur += 0.8
                    continue_after = True
                else:
                    continue_after = False
                    EV["ed"].append((cur, "set", (f, a0, 0)))
                chunk = "\n".join(full[a0:b0]) if not continue_after else ""; typed = re.sub(r"(?m)^ +", "", chunk)  # indentation is auto
                avail = max(4.0, vdur * 0.9 - 1.2); cps = clamp(len(typed) / avail, 9, 24)
                ts = type_times(typed, cps, cur + 0.3); k = 0
                # map typed chars back to (line, col) in the full file
                pos = []
                for li in range(a0, b0):
                    line = full[li]; ind = len(line) - len(line.lstrip(" "))
                    for c in range(ind, len(line)): pos.append((li, c + 1))
                    pos.append((li + 1, 0))  # newline
                pos = pos[:len(typed)]
                for tt, (li, col) in zip(ts, pos):
                    EV["ed"].append((tt, "set", (f, li, col))); EV["keys"].append(tt)
                cur = (ts[-1] if ts else cur) + 0.6
                EV["ed"].append((cur, "set", (f, b0, 0)))
        elif scene == "chart" and sh["chart"].get("mode") == "rate" and not CLEAN:
            cur = start + 1.0 + sh["chart"].get("seconds", 10) + 1.6
        elif scene == "chart" and sh["chart"].get("mode") == "race" and not CLEAN:
            cur = start + 1.0 + max(b["value"] for b in sh["chart"]["bars"]) + 1.6
        else:
            cur = start + 1.0
        dur = max(vdur + 1.0, cur - start + 0.8)
        clips = []  # real audio clips (e.g. a recorded question, then the program's own spoken reply) after the narration
        if sh.get("clips"):
            import soundfile as sf
            off = max(vdur + 0.7, cur - start + 0.3)
            for c in sh["clips"]:
                ca, csr = sf.read(os.path.join(HERE, c["file"]), dtype="float32")
                if ca.ndim > 1: ca = ca.mean(1)
                rms = float(np.sqrt(np.mean(ca ** 2))) or 1.0; ca = ca * (c.get("rms", 0.07) / rms)  # match the narration level
                clips.append(dict(a=ca, sr=csr, off=off, text=c.get("text", ""))); off += len(ca) / csr + c.get("gap", 0.6)
            dur = max(dur, off + 0.8)
        voice2 = None; voff2 = 0.0
        if sh.get("say2"):
            a2, sr2 = voice_for(sh["say2"], sh["id"] + "_2"); voff2 = max(cur - start + 0.3, vdur + 0.8)
            voice2 = (a2, sr2); dur = max(dur, voff2 + len(a2) / sr2 + 1.4)
        if scene == "title" and sh.get("outro"): dur += 2.0
        vo = 0.5 + (LEAD_IN if si == 0 else 0.0); dur += vo - 0.5
        SHOTS.append(dict(start=start, dur=dur, shot=sh, voice=(a, sr), voice2=voice2, voff2=voff2, vo=vo, clips=clips))
        t = start + dur
    return t

TOTAL = schedule()
NFR = int(TOTAL * FPS)
STARTS = [s["start"] for s in SHOTS]
for k in EV: EV[k].sort(key=lambda e: e[0] if isinstance(e, tuple) else e)
EVT = {k: [e[0] if isinstance(e, tuple) else e for e in v] for k, v in EV.items()}

def shot_at(t):
    i = max(0, bisect.bisect_right(STARTS, t) - 1); return i, SHOTS[i]

# ------------------------------------------------------------------ state reconstruction
def term_state(key, t):
    lines = []; inp = None; prompt = None; screen = None
    n = bisect.bisect_right(EVT[key], t)
    for (_, op, val) in EV[key][:n]:
        if op == "prompt": prompt = val; inp = ""
        elif op == "set_input": inp = val
        elif op == "enter": lines.append(("cmd", prompt or "", inp or "")); inp = None; prompt = None
        elif op == "clear": lines = []
        elif op == "line": lines.append(("out", "", val))
        elif op == "input_line":
            if prompt is not None: lines.append(("cmd", prompt, (inp or "") + val)); prompt = None; inp = None
            else: lines.append(("out", "", val))
        elif op == "prompt_idle": prompt = val; inp = ""
        elif op == "noop": pass
        elif op == "screen": screen = val
        elif op == "endscreen": screen = None
    if screen is not None: return lines, ("SCREEN", screen), None
    return lines, prompt, inp

def editor_state(t):
    n = bisect.bisect_right(EVT["ed"], t); f = None; opened = []; cur = {}; hl = []
    for (tt, op, val) in EV["ed"][:n]:
        if op == "open":
            f = val; hl = []
            if val not in opened: opened.append(val)
        elif op == "set": cur[val[0]] = (val[1], val[2])
        elif op == "hl": hl.append((val, tt))
    return f, opened, cur, hl

# ------------------------------------------------------------------ desktop
def make_wallpaper():
    if CLEAN: return Image.new("RGB", (W, H), CLEAN_BG)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    a = np.zeros((H, W, 3), np.float32)
    g = (x / W * 0.6 + y / H * 0.4)
    c1, c2 = np.array([24, 18, 46]), np.array([92, 34, 70])
    a[:] = c1 * (1 - g[..., None]) + c2 * g[..., None]
    for cx, cy, r, col in ((0.8, 0.25, 0.45, (200, 80, 60)), (0.15, 0.85, 0.5, (40, 90, 160))):
        d = np.exp(-(((x / W - cx) ** 2 + (y / H - cy) ** 2) / (r * r)) * 3)[..., None]
        a += d * np.array(col) * 0.35
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img); d.rectangle((0, 0, W, 34), fill=(14, 14, 16))
    d.text((18, 7), "Activities", font=SANSB(17), fill=(235, 235, 235))
    for i, xx in enumerate((W - 120, W - 90, W - 60)): d.ellipse((xx, 11, xx + 12, 23), outline=(220, 220, 220), width=2)
    return img
WALL = make_wallpaper()
import datetime as _dt
_CLOCK0 = _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=5, minutes=30))).replace(hour=14, minute=10, second=0)
def clock_str(t):
    c = _CLOCK0 + _dt.timedelta(seconds=t); return c.strftime("%a %b %d  %H:%M").replace(" 0", "  ").replace("   ", "  ")

def win_frame(img, x, y, w, h, title, focused=True, light=False):
    d = ImageDraw.Draw(img)
    sh = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((30, 36, w + 30, h + 36), 14, fill=(0, 0, 0, 120))
    img.paste(sh.filter(ImageFilter.GaussianBlur(14)), (x - 30, y - 30), sh.filter(ImageFilter.GaussianBlur(14)))
    head = (235, 235, 235) if light else ((48, 48, 52) if focused else (40, 40, 44))
    d.rounded_rectangle((x, y, x + w, y + h), 12, fill=(250, 250, 250) if light else (30, 30, 32))
    d.rounded_rectangle((x, y, x + w, y + 46), 12, fill=head); d.rectangle((x, y + 30, x + w, y + 46), fill=head)
    tc = (40, 40, 40) if light else (225, 225, 225)
    tw = d.textlength(title, font=SANSB(17)); d.text((x + (w - tw) / 2, y + 13), title, font=SANSB(17), fill=tc)
    for i, c in enumerate(((120, 120, 120), (120, 120, 120), (200, 70, 60))):
        cx = x + w - 30 - i * 34; d.ellipse((cx - 9, y + 14, cx + 9, y + 32), fill=c if i == 0 or not light else c)
    return x, y + 46

# ------------------------------------------------------------------ terminal drawing
TFS = 26 if CLEAN else 22; TCW = MONO(TFS).getlength("M"); TLH = 36 if CLEAN else 30
SERVICE_COL = {"broker": (90, 200, 230), "subscriber": (230, 200, 90), "publisher": (130, 220, 120)}
def out_segments(l):
    m = re.match(r"^(\s*)(Compiling|Finished|Adding|Updating|Locking|Creating|Downloaded|Downloading)\b(.*)$", l)
    if m: return [(m.group(1), (220, 220, 220), False), (m.group(2), (120, 220, 90), True), (m.group(3), (220, 220, 220), False)]
    m = re.match(r"^(\w+)-1(\s*\|)(.*)$", l)
    if m: return [(m.group(1) + "-1" + m.group(2), SERVICE_COL.get(m.group(1), (200, 200, 200)), False), (m.group(3), (225, 225, 225), False)]
    if re.match(r"^error(\[E\d+\])?:", l): return [(l.split(":")[0], (240, 80, 80), True), (l[len(l.split(":")[0]):], (235, 235, 235), True)]
    if re.match(r"^real\s", l) or l.startswith("Requests/sec:"): return [(l, (250, 210, 90), True)]
    if "Socket errors:" in l and "timeout 0" not in l: return [(l, (240, 90, 90), True)]
    if re.match(r"^(user|sys)\s", l): return [(l, (140, 140, 150), False)]
    if l.startswith("note:"): return [("note", (110, 190, 255), True), (l[4:], (220, 220, 220), False)]
    if re.match(r"^\s+\+ ", l): return [(l, (150, 210, 150), False)]
    if re.match(r"^\s+- ", l): return [(l, (150, 150, 150), False)]
    if re.match(r"^#\d+ ", l) or l.startswith(" Image") or l.startswith(" Container") or l.startswith(" Network"): return [(l, (165, 165, 175), False)]
    if l.endswith(": OK") or l in ("active", "cgroup2fs") or "can use Kiri now" in l: return [(l, (120, 220, 90), True)]
    return [(l, (225, 225, 225), False)]

def draw_terminal(img, rect, key, t, title, focused):
    x, y, w, h = rect; bx, by = win_frame(img, x, y, w, h, title, focused)
    d = ImageDraw.Draw(img); cols = int((w - 36) / TCW); rows = int((h - 46 - 24) / TLH)
    lines, prompt, inp = term_state(key, t)
    if isinstance(prompt, tuple) and prompt[0] == "SCREEN":
        return draw_ansi_screen(d, bx, by, w, h, prompt[1])
    vis = []
    for kind, p, txt in lines:
        if kind == "cmd": segs = [(p.split(":")[0], (138, 226, 52), True), (":", (225, 225, 225), False), (p.split(":", 1)[1][:-2], (114, 159, 207), True), ("$ ", (225, 225, 225), False), (txt, (235, 235, 235), False)]
        else: segs = out_segments(txt)
        vis += wrap_segs(segs, cols)
    caret = None
    if prompt is not None:
        segs = [(prompt.split(":")[0], (138, 226, 52), True), (":", (225, 225, 225), False), (prompt.split(":", 1)[1][:-2], (114, 159, 207), True), ("$ ", (225, 225, 225), False), (inp or "", (235, 235, 235), False)]
        wl = wrap_segs(segs, cols); vis += wl; caret = (len(vis) - 1, sum(len(s[0]) for s in wl[-1]))
    start = max(0, len(vis) - rows)
    for r, segs in enumerate(vis[start:]):
        xx = bx + 18; yy = by + 12 + r * TLH
        for txt, col, bold in segs:
            d.text((xx, yy), txt, font=(MONOB if bold else MONO)(TFS), fill=col); xx += TCW * len(txt)
    focus = None
    if caret:
        r = caret[0] - start; cx = bx + 18 + caret[1] * TCW; cy = by + 12 + r * TLH
        if focused and (int(t * 2) % 2 == 0 or inp): d.rectangle((cx, cy + 2, cx + TCW - 1, cy + TLH - 4), fill=(225, 225, 225))
        focus = (cx, cy)
    elif vis:
        r = min(len(vis), rows) - 1; focus = (bx + 18 + 20 * TCW, by + 12 + r * TLH)
    return focus

ANSI16 = [(30, 30, 30), (205, 49, 49), (78, 201, 90), (229, 229, 16), (36, 114, 200), (188, 63, 188), (17, 168, 205), (229, 229, 229),
          (102, 102, 102), (241, 76, 76), (35, 209, 139), (245, 245, 67), (59, 142, 234), (214, 112, 214), (41, 184, 219), (255, 255, 255)]
def x256(n):
    if n < 16: return ANSI16[n]
    if n >= 232: v = 8 + (n - 232) * 10; return (v, v, v)
    n -= 16; return tuple(0 if c == 0 else 55 + c * 40 for c in (n // 36, (n // 6) % 6, n % 6))
def ansi_line(line):
    segs = []; fg = None; bg = None; bold = False; rev = False; pos = 0
    for m in re.finditer(r"\x1b\[([0-9;]*)m|([^\x1b]+)", line):
        if m.group(2) is not None:
            f, b = (bg, fg) if rev else (fg, bg)
            segs.append((m.group(2), f, b, bold)); continue
        codes = [int(c) if c else 0 for c in m.group(1).split(";")]; i = 0
        while i < len(codes):
            c = codes[i]
            if c == 0: fg = bg = None; bold = rev = False
            elif c == 1: bold = True
            elif c == 22: bold = False
            elif c == 7: rev = True
            elif c == 27: rev = False
            elif 30 <= c <= 37: fg = ANSI16[c - 30 + (8 if bold else 0)]
            elif 90 <= c <= 97: fg = ANSI16[c - 90 + 8]
            elif 40 <= c <= 47: bg = ANSI16[c - 40]
            elif 100 <= c <= 107: bg = ANSI16[c - 100 + 8]
            elif c == 39: fg = None
            elif c == 49: bg = None
            elif c in (38, 48) and i + 2 < len(codes) and codes[i + 1] == 5:
                (fg if False else None); col = x256(codes[i + 2])
                if c == 38: fg = col
                else: bg = col
                i += 2
            i += 1
    return segs
def draw_ansi_screen(d, bx, by, w, h, screen):
    rows = screen.split("\n")
    for r, line in enumerate(rows[: int((h - 46 - 24) / TLH)]):
        xx = bx + 18; yy = by + 12 + r * TLH
        for txt, fg, bg, bold in ansi_line(line):
            wd = TCW * len(txt)
            if bg: d.rectangle((xx, yy, xx + wd, yy + TLH), fill=bg)
            d.text((xx, yy), txt, font=(MONOB if bold else MONO)(TFS), fill=fg or (225, 225, 225)); xx += wd
    return (bx + 18 + 40 * TCW, by + 12 + 12 * TLH)

def wrap_segs(segs, cols):
    out = [[]]; n = 0
    for txt, col, bold in segs:
        while txt:
            room = cols - n
            if room <= 0: out.append([]); n = 0; continue
            piece, txt = txt[:room], txt[room:]
            out[-1].append((piece, col, bold)); n += len(piece)
    return out

# ------------------------------------------------------------------ editor drawing
EFS = 26 if CLEAN else 22; ECW = MONO(EFS).getlength("M"); ELH = 37 if CLEAN else 31
KW = set("fn let mut pub struct enum impl use mod match if else for while loop return async await move ref as in const static type unsafe dyn self Self crate super true false Some None Ok Err break".split())
def hl_rust(line):
    out = []
    for m in re.finditer(r'(//.*$)|(r#".*?"#|"(?:[^"\\]|\\.)*")|(#\[[^\]]*\])|([A-Za-z_][A-Za-z0-9_]*!?)|(\d[\d_\.]*)|(\s+)|(.)', line):
        tok = m.group(0)
        if m.group(1): out.append((tok, (106, 153, 85)))
        elif m.group(2): out.append((tok, (206, 145, 120)))
        elif m.group(3): out.append((tok, (190, 190, 120)))
        elif m.group(4):
            if tok.endswith("!"): out.append((tok, (86, 156, 214)))
            elif tok in KW: out.append((tok, (197, 134, 192)))
            elif tok[0].isupper(): out.append((tok, (78, 201, 176)))
            else: out.append((tok, (156, 220, 254)))
        elif m.group(5): out.append((tok, (181, 206, 168)))
        else: out.append((tok, (212, 212, 212)))
    return out
def hl_conf(line, lang):
    if line.strip().startswith("#"): return [(line, (106, 153, 85))]
    if lang == "dockerfile":
        m = re.match(r"^(\s*)([A-Z]+)(\b.*)$", line)
        if m: return [(m.group(1), (212, 212, 212)), (m.group(2), (86, 156, 214)), (m.group(3), (206, 145, 120))]
    if lang in ("yaml", "toml"):
        m = re.match(r'^(\s*-?\s*)([\w\-\.]+)(\s*[:=])(.*)$', line)
        if m: return [(m.group(1), (212, 212, 212)), (m.group(2), (156, 220, 254)), (m.group(3), (212, 212, 212)), (m.group(4), (206, 145, 120))]
        if re.match(r"^\s*\[.*\]\s*$", line): return [(line, (78, 201, 176))]
    if lang == "conf":
        p = line.split(" ", 1); return [(p[0], (156, 220, 254))] + ([(" " + p[1], (206, 145, 120))] if len(p) > 1 else [])
    return [(line, (206, 145, 120) if lang == "yaml" else (212, 212, 212))]
GEN_KW = {
 "python": set("def for in while if else elif return import from with as not and or True False None lambda class".split()),
 "js": set("const let var for of in if else return new function require class true false null".split()),
 "go": set("package import func for range if else return var type struct map go defer true false nil".split()),
 "java": set("public private class static void final long int for while if else return new import throws var true false null".split()),
 "c": set("int for while if else return void const static char unsigned".split()),
}
GEN_TY = set("uint64_t int64_t String Map HashMap Integer Path Files Counter sync WaitGroup".split())
def hl_generic(line, lang):
    out = []; com = "#" if lang == "python" else "//"
    for m in re.finditer(r'(%s.*$)|(^\s*#\w+.*$)|(f?"(?:[^"\\]|\\.)*"|`[^`]*`|\'(?:[^\'\\]|\\.)*\')|(@\w+)|([A-Za-z_][A-Za-z0-9_]*)|(\d[\d_\.]*)|(\s+)|(.)' % re.escape(com), line):
        tok = m.group(0)
        if m.group(1): out.append((tok, (106, 153, 85)))
        elif m.group(2): out.append((tok, (197, 134, 192)))
        elif m.group(3): out.append((tok, (206, 145, 120)))
        elif m.group(4): out.append((tok, (190, 190, 120)))
        elif m.group(5):
            if tok in GEN_KW.get(lang, ()): out.append((tok, (197, 134, 192)))
            elif tok in GEN_TY or (tok[0].isupper() and lang in ("java", "go")): out.append((tok, (78, 201, 176)))
            else: out.append((tok, (156, 220, 254)))
        elif m.group(6): out.append((tok, (181, 206, 168)))
        else: out.append((tok, (212, 212, 212)))
    return out
def hl_any(line, lang):
    if lang == "rust": return hl_rust(line)
    if lang in GEN_KW: return hl_generic(line, lang)
    return hl_conf(line, lang)
def lang_of(f):
    ext = {".py": "python", ".js": "js", ".go": "go", ".java": "java", ".c": "c", ".sh": "python"}
    for e, l in ext.items():
        if f.endswith(e): return l
    return "rust" if f.endswith((".rs", ".rt")) else "toml" if f.endswith(".toml") else "yaml" if f.endswith((".yaml", ".yml")) else "dockerfile" if f.endswith("Dockerfile") else "plain" if f.endswith((".md", ".txt", ".antt", ".json", ".csv", ".html", ".sql")) else "conf"

ED_RECT = (40, 64, 1840, 980)
TREE_ORDER = list(S.TREE)
def files_known(t):
    known = set(getattr(S, "TREE_INITIAL", [".gitignore", "Cargo.toml", "src/"]))
    for f in S.FILES:
        if any(e[0] <= t and e[1] == "open" and e[2] == f for e in EV["ed"]): known.add(f)
    for f_, shot_id in getattr(S, "TREE_LATER", {}).items():
        if t >= SHOTS[[s["shot"]["id"] for s in SHOTS].index(shot_id)]["start"]: known.add(f_)
    return known
def tree_rows(t):
    k = files_known(t); rows = []
    for p in TREE_ORDER:
        if p not in k: continue
        depth = p.rstrip("/").count("/"); name = p.rstrip("/").split("/")[-1]
        rows.append((p, depth, name, p.endswith("/")))
    return rows
def draw_editor(img, t, hl_now):
    x, y, w, h = ED_RECT; f, opened, cur, hls = editor_state(t)
    bx, by = win_frame(img, x, y, w, h, f"{f.split('/')[-1] if f else PROJECT} — {PROJECT} — Code")
    d = ImageDraw.Draw(img)
    d.rectangle((bx, by, bx + 54, y + h - 30), fill=(44, 44, 46))
    for i in range(4): d.rounded_rectangle((bx + 15, by + 20 + i * 56, bx + 39, by + 44 + i * 56), 5, outline=(150, 150, 155) if i else (230, 230, 230), width=2)
    sx = bx + 54; sw = 290
    d.rectangle((sx, by, sx + sw, y + h - 30), fill=(37, 37, 38))
    d.text((sx + 20, by + 14), "EXPLORER", font=SANSB(14), fill=(190, 190, 190))
    d.text((sx + 14, by + 46), "⌄ " + PROJECT.upper(), font=SANSB(15), fill=(220, 220, 220))
    rowpos = {}
    for i, (p, depth, name, is_dir) in enumerate(tree_rows(t)):
        ry = by + 76 + i * 28; sel = p == f
        if sel: d.rectangle((sx, ry - 3, sx + sw, ry + 23), fill=(55, 75, 110))
        d.text((sx + 22 + depth * 16, ry), ("⌄ " if is_dir else "  ") + name, font=SANS(16), fill=(225, 225, 225) if not is_dir else (200, 200, 200))
        rowpos[p] = (sx + 60 + depth * 16, ry + 10)
    ex = sx + sw; d.rectangle((ex, by, x + w, by + 38), fill=(37, 37, 38))
    tx = ex
    for of in opened[-4:]:
        name = of.split("/")[-1]; tw = d.textlength(name, font=SANS(16)) + 48; act = of == f
        d.rectangle((tx, by, tx + tw, by + 38), fill=(30, 30, 30) if act else (45, 45, 46))
        d.text((tx + 16, by + 10), name, font=SANS(16), fill=(240, 240, 240) if act else (160, 160, 160)); tx += tw + 1
    d.rectangle((bx, y + h - 30, x + w, y + h), fill=(0, 122, 204))
    focus = None
    if f:
        full = S.FILES[f]; nl, col = cur.get(f, (len(full), 0)); lang = lang_of(f)
        lines = full[:nl] + ([full[nl][:col]] if col and nl < len(full) else [])
        ln_cur = len(lines) if not col else nl + 1
        rows = int((h - 46 - 38 - 30 - 16) / ELH); top = max(0, ln_cur - rows + 3)
        if CLEAN and hls: top = max(0, min(top, min(hl for hl, _ in hls) - 3))  # keep the explained chunk's first lines in view
        ox, oy = ex + 70, by + 50
        for hi, ht in hls:
            r = hi - 1 - top
            if 0 <= r < rows:
                if CLEAN:  # subtle tint + thin accent edge: the new/explained lines stay readable
                    d.rectangle((ex, oy + r * ELH - 3, x + w, oy + r * ELH + ELH - 5), fill=(40, 46, 60)); d.rectangle((ex, oy + r * ELH - 3, ex + 4, oy + r * ELH + ELH - 5), fill=(222, 105, 50))
                else: d.rectangle((ex, oy + r * ELH - 3, x + w, oy + r * ELH + ELH - 5), fill=(int(55 * ease((t - ht) / 0.4)) + 30, int(50 * ease((t - ht) / 0.4)) + 30, 30))
        for r, line in enumerate(lines[top:top + rows]):
            i = top + r; yy = oy + r * ELH
            d.text((ex + 54 - d.textlength(str(i + 1), font=MONO(18)), yy + 3), str(i + 1), font=MONO(18), fill=(200, 200, 200) if i + 1 == ln_cur else (110, 110, 110))
            xx = ox
            for tok, c in hl_any(line, lang):
                d.text((xx, yy), tok, font=MONO(EFS), fill=c); xx += ECW * len(tok)
        cl = (lines[-1] if lines else "") if col else ""
        cr = (ln_cur - 1 - top); cxp = ox + ECW * (len(cl) if col else len(full[nl]) - len(full[nl].lstrip(" ")) if nl < len(full) else 0)
        if int(t * 2) % 2 == 0 or col: d.rectangle((cxp, oy + cr * ELH, cxp + 2, oy + cr * ELH + ELH - 6), fill=(230, 230, 230))
        focus = (cxp, oy + cr * ELH)
        d.text((x + w - 330, y + h - 25), f"Ln {ln_cur}, Col {(len(cl) if col else 0) + 1}   UTF-8   {dict(rust='Rust', toml='TOML', yaml='YAML', dockerfile='Dockerfile', conf='Properties', plain='Plain Text', python='Python', js='JavaScript', go='Go', java='Java', c='C')[lang]}", font=SANS(15), fill=(255, 255, 255))
    else:
        d.text((ex + 300, by + 380), PROJECT, font=SANSB(40), fill=(70, 70, 75))
    return focus, rowpos

# ------------------------------------------------------------------ whiteboard diagrams
def sketch_line(d, p0, p1, col, w=4, seed=0):
    r = random.Random(seed)
    for k in range(2):
        j = lambda: r.uniform(-2.2, 2.2)
        d.line([(p0[0] + j(), p0[1] + j()), ((p0[0] + p1[0]) / 2 + j() * 1.5, (p0[1] + p1[1]) / 2 + j() * 1.5), (p1[0] + j(), p1[1] + j())], fill=col, width=w - k, joint="curve")
def sketch_box(d, x0, y0, x1, y1, col, prog, seed, fill=None):
    if CLEAN:  # precise: straight rounded rectangle (owner, Nov 30: the hand-drawn wobble looked childish)
        d.rounded_rectangle((x0, y0, x1, y1), 12, fill=fill, outline=col, width=3); return
    if fill and prog > 0.99: d.rounded_rectangle((x0 + 3, y0 + 3, x1 - 3, y1 - 3), 10, fill=fill)
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    for i in range(4):
        p = clamp(prog * 4 - i)
        if p <= 0: break
        a, b = pts[i], pts[i + 1]; sketch_line(d, a, (a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p), col, 4, seed + i)
def sketch_arrow(d, a, b, col, prog, seed, label=None, lc=None):
    if prog <= 0: return
    if CLEAN:  # precise: straight line + solid arrowhead, label on a small dark pill above the middle
        ang = math.atan2(b[1] - a[1], b[0] - a[0]); tip = (b[0] - 4 * math.cos(ang), b[1] - 4 * math.sin(ang))
        base = (tip[0] - 18 * math.cos(ang), tip[1] - 18 * math.sin(ang))
        d.line([a, base], fill=col, width=3)
        d.polygon([tip, (base[0] + 9 * math.cos(ang + math.pi / 2), base[1] + 9 * math.sin(ang + math.pi / 2)),
                   (base[0] - 9 * math.cos(ang + math.pi / 2), base[1] - 9 * math.sin(ang + math.pi / 2))], fill=col)
        if label:
            f = SANS(21); tw = d.textlength(label, font=f); mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            vert = abs(b[0] - a[0]) < abs(b[1] - a[1])
            lx, ly = (mx + 14, my - 14) if vert else (mx - tw / 2, my - 40)
            d.rounded_rectangle((lx - 8, ly - 4, lx + tw + 8, ly + 28), 6, fill=(30, 32, 38)); d.text((lx, ly), label, font=f, fill=lc or col)
        return
    e = (a[0] + (b[0] - a[0]) * prog, a[1] + (b[1] - a[1]) * prog); sketch_line(d, a, e, col, 4, seed)
    if prog > 0.95:
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        for s_ in (2.6, -2.6): sketch_line(d, b, (b[0] + 22 * math.cos(ang + s_), b[1] + 22 * math.sin(ang + s_)), col, 4, seed + 7)
    if label and prog > 0.6:
        tw = d.textlength(label, font=SANS(22)); d.text(((a[0] + b[0]) / 2 - tw / 2, (a[1] + b[1]) / 2 - 38), label, font=SANS(22), fill=lc or col)
def text_c(d, cx, y, s, f, col):
    d.text((cx - d.textlength(s, font=f) / 2, y), s, font=f, fill=col)

def draw_diagram(img, which, lt, dur):
    """Generic sketchy whiteboard: S.DIAGRAMS[which] = {title, nodes:[{id,label,sub,x,y,w,h,color}], edges:[{src,dst,label,color}], notes:[{text,x,y,color,size}]}.
    Coordinates are on a 1680x890 board; nodes/edges/notes appear in list order over the shot."""
    spec = S.DIAGRAMS[which]
    x, y, w, h = 120, 70, 1680, 960; bx, by = win_frame(img, x, y, w, h, f"{which} — {'Diagram' if CLEAN else 'Whiteboard'}", light=not CLEAN)
    d = ImageDraw.Draw(img); ink = (232, 234, 238) if CLEAN else (40, 40, 48)
    COL = {"orange": ((215, 90, 40), (255, 240, 230)), "blue": ((40, 110, 200), (240, 244, 255)), "green": ((60, 150, 80), (232, 248, 236)),
           "purple": ((130, 80, 190), (244, 238, 252)), "gray": ((120, 120, 130), (245, 245, 247)), "red": ((200, 60, 60), (253, 236, 236))}
    if CLEAN:  # dark board: brighter lines, dark tinted fills
        COL = {"orange": ((240, 130, 75), (52, 34, 26)), "blue": ((110, 165, 245), (26, 36, 56)), "green": ((110, 205, 125), (26, 46, 32)),
               "purple": ((185, 140, 240), (40, 32, 56)), "gray": ((170, 174, 184), (38, 40, 46)), "red": ((240, 110, 110), (56, 30, 30))}
    for gx in ([] if CLEAN else range(bx + 40, x + w, 40)):
        for gy in range(by + 40, y + h, 40): d.point((gx, gy), fill=(48, 50, 58) if CLEAN else (215, 215, 220))
    text_c(d, x + w / 2, by + 30, spec.get("title", ""), SANSB(40), ink)
    items = [("node", n) for n in spec.get("nodes", [])] + [("edge", e) for e in spec.get("edges", [])] + [("note", n) for n in spec.get("notes", [])]
    n_items = max(1, len(items)); pos = {}
    ns = spec.get("nodes", [])
    if ns:  # fit the nodes inside the window (1600 px usable) and center them horizontally
        x0_ = min(n["x"] for n in ns); x1_ = max(n["x"] + n.get("w", 300) for n in ns); sc = min(1.0, 1600 / (x1_ - x0_))
        off = (1600 - (x1_ - x0_) * sc) / 2
    for n in ns: pos[n["id"]] = (x + 40 + off + (n["x"] - x0_) * sc, by + 80 + n["y"], n.get("w", 300) * sc, n.get("h", 130))
    for k, (kind, it) in enumerate(items):
        p = clamp((lt - 0.6 - k * (dur * 0.7 / n_items)) / 1.0)
        if p <= 0: continue
        if kind == "node":
            nx, ny, nw, nh = pos[it["id"]]; col, fill = COL.get(it.get("color", "blue"), COL["blue"])
            sketch_box(d, nx, ny, nx + nw, ny + nh, col, p, 10 + k, fill=fill)
            if p > 0.9:
                lab = it.get("label", ""); f = SANSB(30)
                while d.textlength(lab, font=f) > nw - 30 and f.size > 18: f = SANSB(f.size - 2)
                text_c(d, nx + nw / 2, ny + (nh / 2 - 38 if it.get("sub") else nh / 2 - 18), lab, f, ink)
                if it.get("sub"):
                    mk = MONO if it.get("mono") else SANS; f2 = mk(22)
                    while d.textlength(it["sub"], font=f2) > nw - 24 and f2.size > 14: f2 = mk(f2.size - 1)
                    text_c(d, nx + nw / 2, ny + nh / 2 + 8, it["sub"], f2, (175, 180, 190) if CLEAN else (90, 90, 90))
        elif kind == "edge":
            ax, ay, aw, ah = pos[it["src"]]; cx_, cy_, cw_, ch_ = pos[it["dst"]]
            a = (ax + aw / 2, ay + ah / 2); b = (cx_ + cw_ / 2, cy_ + ch_ / 2)
            # start/end on the box borders
            def edge_pt(c, o, bw, bh):
                dx, dy = o[0] - c[0], o[1] - c[1]; sx = (bw / 2 + 8) / abs(dx) if dx else 1e9; sy = (bh / 2 + 8) / abs(dy) if dy else 1e9; s_ = min(sx, sy)
                return (c[0] + dx * s_, c[1] + dy * s_)
            col = COL.get(it.get("color", "gray"), COL["gray"])[0]
            sketch_arrow(d, edge_pt(a, b, aw, ah), edge_pt(b, a, cw_, ch_), col, p, 40 + k, it.get("label"), col)
        else:
            if p > 0.5: text_c(d, x + 40 + it.get("x", 800), by + 80 + it.get("y", 700), it["text"], (MONO if it.get("mono") else SANSB)(it.get("size", 28)), COL.get(it.get("color", "gray"), COL["gray"])[0])

# ------------------------------------------------------------------ code grid (several files side by side)
def draw_codes(img, sh, lt, dur):
    """sh["files"]: list of FILES keys (or {"file", "title", "hl": [line numbers]}), shown in a grid, appearing one by one."""
    items = [f if isinstance(f, dict) else {"file": f} for f in sh["files"]]; n = len(items)
    cols = sh.get("cols", 3 if n > 4 else (2 if n > 1 else 1)); rows_ = math.ceil(n / cols)
    gx, gy, gw, gh, gap = 40, 64, 1840, 960, 22
    pw = (gw - gap * (cols - 1)) / cols; ph = (gh - gap * (rows_ - 1)) / rows_
    lines_all = [S.FILES[it["file"]] for it in items]
    def fit_fs(L):
        fs_ = sh.get("max_font", 26)
        while fs_ > 11 and not (max(len(l) for l in L) * MONO(fs_).getlength("M") <= pw - 50 and len(L) * fs_ * 1.38 <= ph - 46 - 24): fs_ -= 1
        return fs_
    for k, it in enumerate(items):
        fs = fit_fs(lines_all[k]); cw = MONO(fs).getlength("M"); lh = fs * 1.38
        a = eout((lt - 0.4 - k * min(0.5, dur * 0.4 / n)) / 0.5)
        if a <= 0: continue
        c, r = k % cols, k // cols; x = int(gx + c * (pw + gap)); y = int(gy + r * (ph + gap) + (1 - a) * 30)
        bx, by = win_frame(img, x, y, int(pw), int(ph), it.get("title", it["file"]), True)
        d = ImageDraw.Draw(img); lang = lang_of(it["file"])
        for hi in it.get("hl", []):
            yy = by + 12 + (hi - 1) * lh; d.rectangle((bx, yy - 2, x + pw, yy + lh - 2), fill=(70, 62, 30))
        for i, line in enumerate(lines_all[k]):
            xx = bx + 20; yy = by + 12 + i * lh
            for tok, col in hl_any(line, lang):
                d.text((xx, yy), tok, font=MONO(fs), fill=col); xx += cw * len(tok)

# ------------------------------------------------------------------ results chart (bars, or a live race)
CHART_COL = {"Rust": (222, 105, 50), "C (clang)": (110, 140, 190), "C (gcc)": (90, 115, 160), "C": (110, 140, 190), "Go": (60, 175, 200),
             "Java": (220, 70, 70), "JavaScript": (230, 200, 60), "Python": (70, 120, 200)}
def draw_chart(img, sh, lt, dur):
    """sh["chart"] = {title, sub, bars: [{label, value, note}], fmt, mode: "bar"|"race", base: label to compare against, unit_note}."""
    c = sh["chart"]; bars = c["bars"]; n = len(bars); d = ImageDraw.Draw(img)
    x, y, w, h = 90, 70, 1740, 940
    card = Image.new("RGBA", (w, h), (16, 16, 22, 235)); img.paste(card, (x, y), card)
    d.rounded_rectangle((x, y, x + w, y + h), 18, outline=(70, 70, 85), width=2)
    text_c(d, x + w / 2, y + 34, c["title"], SANSB(44), (255, 255, 255))
    if c.get("sub"): text_c(d, x + w / 2, y + 96, c["sub"], SANS(26), (175, 175, 190))
    vmax = max(b["value"] for b in bars); fmt = c.get("fmt", "{:.2f} s")
    lx = x + 60; bx0 = x + 330; bw_max = w - 330 - 330; top = y + 165; lh = min(110, (h - 200) / n); bh = lh * 0.62
    race = c.get("mode") == "race"; rate = c.get("mode") == "rate"; secs = c.get("seconds", 10); T0 = 1.0
    if rate: vmax = vmax * secs
    base = next((b["value"] for b in bars if b["label"] == c.get("base")), None)
    done_order = sorted(range(n), key=lambda i: bars[i]["value"], reverse=c.get("mode") == "rate")
    for i, b in enumerate(bars):
        yy = top + i * lh; col = tuple(b["color"]) if b.get("color") else CHART_COL.get(b["label"], (150, 150, 160))
        f = SANSB(34) if b["label"] == "Rust" else SANS(32)
        d.text((lx, yy + bh / 2 - 20), b["label"], font=f, fill=(255, 255, 255) if b["label"] == "Rust" else (215, 215, 225))
        d.rounded_rectangle((bx0, yy, bx0 + bw_max, yy + bh), 10, fill=(34, 34, 44))
        if rate:
            el = clamp(lt - T0, 0, secs); v = b["value"] * el; fin = el >= secs
        elif race:
            el = max(0.0, lt - T0); v = min(el, b["value"]); fin = el >= b["value"]
        else:
            p = eout((lt - 0.6 - i * 0.25) / 1.1); v = b["value"] * p; fin = p >= 0.999
        L = max(8, bw_max * v / vmax) if v > 0 else 0
        if rate and v > 0 and not fin:
            pr = 0.5 + 0.5 * math.sin(lt * 10); d.ellipse((bx0 + L - 9 - 4 * pr, yy + bh / 2 - 9 - 4 * pr, bx0 + L + 9 + 4 * pr, yy + bh / 2 + 9 + 4 * pr), fill=(255, 255, 255))
        if L: d.rounded_rectangle((bx0, yy, bx0 + L, yy + bh), 10, fill=col)
        if race and not rate and not fin and v > 0:  # running: a pulsing tip
            pr = 0.5 + 0.5 * math.sin(lt * 10); d.ellipse((bx0 + L - 9 - 4 * pr, yy + bh / 2 - 9 - 4 * pr, bx0 + L + 9 + 4 * pr, yy + bh / 2 + 9 + 4 * pr), fill=(255, 255, 255))
        txt = fmt.format(v) if (race or rate or v > 0) else ""
        tf = MONOB(32) if fin else MONO(32)
        d.text((bx0 + bw_max + 30, yy + bh / 2 - 20), txt, font=tf, fill=(255, 255, 255) if fin else (190, 190, 200))
        if fin and (race or rate):
            rank = done_order.index(i) + 1; d.text((x + w - 80, yy + bh / 2 - 22), f"#{rank}", font=SANSB(32), fill=col)
        if fin and not race and base and b.get("note") is None and b["label"] != c.get("base"):
            k = b["value"] / base
            note = (f"{k:.1f}x slower" if k >= 1.1 else (f"{1 / k:.1f}x faster" if k <= 0.9 else "≈ same"))
            if L + 30 + d.textlength(note, font=SANSB(26)) < bw_max: d.text((bx0 + L + 20, yy + bh / 2 - 16), note, font=SANSB(26), fill=(230, 230, 235))
            else: d.text((bx0 + L - d.textlength(note, font=SANSB(26)) - 20, yy + bh / 2 - 16), note, font=SANSB(26), fill=(20, 20, 24))
        if fin and b.get("note"):
            note = b["note"]; nf = SANSB(26)
            if L + 30 + d.textlength(note, font=nf) < bw_max: d.text((bx0 + L + 20, yy + bh / 2 - 16), note, font=nf, fill=(230, 230, 235))
            else: d.text((bx0 + L - d.textlength(note, font=nf) - 20, yy + bh / 2 - 16), note, font=nf, fill=(20, 20, 24))
    if rate:
        el = clamp(lt - T0, 0, secs); text_c(d, x + w / 2, y + h - 70, f"time  {el:4.1f} s" + ("" if el < secs else "  ·  done"), MONOB(34), (250, 210, 90))
    elif race:
        el = max(0.0, lt - T0); text_c(d, x + w / 2, y + h - 70, "time  " + fmt.format(min(el, vmax)) + ("" if el < vmax else "  ·  all done"), MONOB(34), (250, 210, 90))
    elif c.get("foot"):
        text_c(d, x + w / 2, y + h - 66, c["foot"], SANS(26), (175, 175, 190))

# ------------------------------------------------------------------ title cards, overlays, cursor
def draw_title(img, sh, lt):
    d = ImageDraw.Draw(img); a = eout(lt / 0.7)
    cw, ch = 1100, 420; x0, y0 = (W - cw) / 2, (H - ch) / 2 + (1 - a) * 40
    card = Image.new("RGBA", (cw, ch), (18, 18, 24, int(225 * a))); img.paste(card, (int(x0), int(y0)), card)
    text_c(d, W / 2, y0 + 90, sh["title"], SANSB(78), (255, 255, 255))
    text_c(d, W / 2, y0 + 200, sh["subtitle"], SANS(32), (215, 215, 220))
    chips = sh.get("chips", ["Rust"]) if not sh.get("outro") else ["👍  Like", "🔔  Subscribe", "💬  Comment"]
    chips = [c.replace("👍  ", "").replace("🔔  ", "").replace("💬  ", "") for c in chips]
    tot = sum(d.textlength(c, font=SANSB(26)) + 70 for c in chips); xx = W / 2 - tot / 2
    for i, c in enumerate(chips):
        p = eout((lt - 0.6 - i * 0.25) / 0.4); cwd = d.textlength(c, font=SANSB(26)) + 50
        if p > 0:
            col = [(215, 90, 40), (60, 150, 80), (40, 110, 200), (150, 90, 200)][i % 4]
            d.rounded_rectangle((xx, y0 + 290, xx + cwd, y0 + 345), 28, fill=col); d.text((xx + 25, y0 + 302), c, font=SANSB(26), fill=(255, 255, 255))
        xx += cwd + 20

CURSOR = [(0, 0), (0, 26), (6, 20), (11, 31), (15, 29), (10, 18), (18, 18)]
def draw_cursor(d, x, y, click):
    if click > 0: r = 10 + 26 * (1 - click); d.ellipse((x - r, y - r, x + r, y + r), outline=(255, 255, 255), width=3)
    pts = [(x + px, y + py) for px, py in CURSOR]; d.polygon([(px + 2, py + 2) for px, py in pts], fill=(0, 0, 0)); d.polygon(pts, fill=(255, 255, 255), outline=(0, 0, 0))

def lower_third(d, t):
    for (ct, text) in CHAPTERS:
        lt = t - ct
        if 0 <= lt < 4.2:
            a = 1.0 if CLEAN else eout(lt / 0.45) * (1 - ease((lt - 3.6) / 0.6)); tw = d.textlength(text, font=SANSB(30))
            x0 = (60 if not MASCOT else 520) - (1 - a) * 500; y0 = H - 140 if not MASCOT else H - 72
            d.rounded_rectangle((x0, y0, x0 + tw + 70, y0 + 64), 14, fill=(215, 90, 40)); d.rectangle((x0, y0, x0 + 10, y0 + 64), fill=(255, 220, 190))
            d.text((x0 + 38, y0 + 14), text, font=SANSB(30), fill=(255, 255, 255))

def badges(d, t):
    for (a0, a1, text) in EV["badge"]:
        if a0 <= t <= a1:
            f = SANSB(34) if ("speed" in text or "sped" in text) else MONOB(34); tw = d.textlength(text, font=f)
            x0, y0 = W - tw - 110, 70
            d.rounded_rectangle((x0, y0, x0 + tw + 50, y0 + 64), 14, fill=(20, 20, 24)); d.rounded_rectangle((x0, y0, x0 + tw + 50, y0 + 64), 14, outline=(255, 255, 255), width=2)
            d.text((x0 + 25, y0 + 12), text, font=f, fill=(255, 255, 255))

# ------------------------------------------------------------------ mouse path + camera (precomputed)
def mouse_target(t, si):
    sh = SHOTS[si]["shot"]; n = bisect.bisect_right(EVT["mouse"], t)
    ev = EV["mouse"][n - 1][1] if n else None
    if sh["scene"] in ("terminal", "split"):
        layout = "split" if sh["scene"] == "split" else "single"; term = ev[2] if ev and ev[0] == "term" else 1
        x, y, w, h = TERM_POS[layout].get(term, TERM_POS[layout][1]); return (x + w * 0.62, y + h * 0.55)
    if sh["scene"] == "editor" and ev and ev[0] == "file":
        rows = tree_rows(t + 0.5); idx = [r[0] for r in rows].index(ev[1]) if ev[1] in [r[0] for r in rows] else 0
        return (ED_RECT[0] + 54 + 120 + rows[idx][1] * 16, ED_RECT[1] + 46 + 76 + idx * 28 + 10) if t < SHOTS[si]["start"] + 1.6 else (ED_RECT[0] + 1500, ED_RECT[1] + 760)
    return (W * 0.78, H * 0.8)

def precompute_paths():
    mx, my = W * 0.7, H * 0.7; vx = vy = 0.0; cam = []
    zx, zy, zs = W / 2, H / 2, 1.0; mouse = []
    for i in range(NFR):
        t = i / FPS; si, s = shot_at(t); sh = s["shot"]
        tx, ty = mouse_target(t, si)
        # critically damped spring + tiny idle wander
        k, c = 60.0, 2 * math.sqrt(60.0); dt = 1 / FPS
        ax = k * (tx + 6 * math.sin(t * 0.9) - mx) - c * vx; ay = k * (ty + 5 * math.cos(t * 0.7) - my) - c * vy
        vx += ax * dt; vy += ay * dt; mx += vx * dt; my += vy * dt; mouse.append((mx, my))
        # camera: follow typing focus with a gentle zoom
        want = sh.get("zoom", 1.15 if sh["scene"] == "editor" else (1.08 if sh["scene"] == "terminal" else 1.0))
        fx, fy = FOCUS[i] if FOCUS[i] else (W / 2, H / 2)
        zs += (want - zs) * 0.06; zx += (fx - zx) * 0.08; zy += (fy - zy) * 0.08
        cam.append((zx, zy, zs))
    return mouse, cam

# ------------------------------------------------------------------ frame
def compose_base(t):
    si, s = shot_at(t); sh = s["shot"]; lt = t - s["start"]
    img = WALL.copy(); d = ImageDraw.Draw(img)
    if not CLEAN: cs = clock_str(t); d.text((W / 2 - d.textlength(cs, font=SANSB(17)) / 2, 7), cs, font=SANSB(17), fill=(235, 235, 235))
    if CLEAN and sh["scene"] in ("diagram", "title", "codes", "chart"): lt = 1e3 if sh["scene"] != "chart" else max(lt, s["dur"] + 30)
    focus = None
    if sh["scene"] == "terminal":
        tk = "t%d" % next((a.get("term", 1) for a in sh.get("actions", []) if a.get("term")), 1)
        focus = draw_terminal(img, TERM_POS["single"][1], tk, t, "Terminal 3" if tk == "t4" else "dev@ubuntu: " + S.PROMPT_DIR.get("proj"), True)
    elif sh["scene"] == "split":
        n = bisect.bisect_right(EVT["mouse"], t); ev = EV["mouse"][n - 1][1] if n else None
        act = ev[2] if ev and ev[0] == "term" else 1
        f1 = draw_terminal(img, TERM_POS["split"][1], "t1", t, "Terminal 1", act == 1)
        f2 = draw_terminal(img, TERM_POS["split"][2], "t2", t, "Terminal 2", act == 2)
        focus = f1 if act == 1 else f2
    elif sh["scene"] == "editor":
        focus, _ = draw_editor(img, t, None)
    elif sh["scene"] == "diagram":
        draw_diagram(img, sh["diagram"], lt, s["dur"])
    elif sh["scene"] == "title":
        draw_title(img, sh, lt)
    elif sh["scene"] == "codes":
        draw_codes(img, sh, lt, s["dur"])
    elif sh["scene"] == "chart":
        draw_chart(img, sh, lt, s["dur"])
    return img, focus

# ------------------------------------------------------------------ Bolt (owner, Dec 14): script.py MASCOT = True puts the channel robot
# bottom-left, big, TEACHING each shot (Dec 22): the shot sits on a board filling the rest of the frame; Bolt points at it.
MASCOT = bool(getattr(S, "MASCOT", False)) or os.environ.get("BOLT") == "1"
if MASCOT:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pipeline")); import mascot as BOLT
    if getattr(S, "MASCOT", None) == "fox": import mascot_fox as BOLT  # owner's fox astronaut (Dec 22), lip-synced
    BOLT_ACC = (222, 105, 50); BOLT_SIZE = 400; BOLT_XY = (40, H - 520)
    CLOUD_BOX = (450, 28, 1896, 1000); CLOUD_IN = (512, 92, 1836, 938)
    def _cloud():
        """Teaching board (owner, Dec 22: Bolt teaches the video instead of thinking it): clean slate, rust frame, ledge."""
        x0, y0, x1, y1 = CLOUD_BOX
        m = Image.new("L", (W, H)); ImageDraw.Draw(m).rounded_rectangle((x0, y0, x1, y1), 30, fill=255)
        fr = Image.new("L", (W, H)); ImageDraw.Draw(fr).rounded_rectangle((x0 - 6, y0 - 6, x1 + 6, y1 + 6), 36, fill=255)
        lg = Image.new("L", (W, H)); ImageDraw.Draw(lg).rounded_rectangle((x0 + 80, y1 + 2, x1 - 80, y1 + 20), 9, fill=255)
        fa, ma, la = (np.asarray(x, np.float32)[..., None] / 255 for x in (fr, m, lg))
        bg = np.array(CLEAN_BG, np.float32); line = np.array([v * 0.75 for v in BOLT_ACC], np.float32); fill = np.array((24, 29, 39), np.float32)
        return bg + fa * (line - bg) + ma * (fill - line) + la * (1 - ma) * (np.array([v * 0.55 for v in BOLT_ACC], np.float32) - bg)
    CLOUD_ARR = _cloud(); BG_ARR = np.asarray(WALL, np.float32)
    _BBOX = {}
    def _shot_bbox(si):
        if si not in _BBOX:
            s = SHOTS[si]; box = None
            for f in (0.1, 0.4, 0.7, 0.98):
                im, _ = compose_base(s["start"] + s["dur"] * f)
                b = Image.fromarray(np.clip(np.abs(np.asarray(im, np.int16) - np.asarray(WALL, np.int16)).max(2) * 8, 0, 255).astype(np.uint8)).getbbox()
                if b: box = b if not box else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
            _BBOX[si] = box or (0, 0, W, H)
        return _BBOX[si]
    def _talk(s, t):
        lt = t - s["start"] - s["vo"]
        for pair, off in ((s["voice"], 0.0), (s.get("voice2"), s.get("voff2", 0.0))):
            if not pair: continue
            a, sr = pair; a = np.asarray(a, np.float32)
            k = int((lt - off) * sr); n = sr // FPS
            if 0 <= k < len(a) - n:
                seg = a[k:k + n]; seg = seg if seg.ndim == 1 else seg.mean(1)
                return float(min(1.0, np.sqrt(np.mean(seg ** 2)) / 0.08))
        return 0.0
    def _pose(s, t):
        sh = s["shot"]; lt = t - s["start"]; sc = sh["scene"]
        if sc == "title" and sh.get("outro"): pf = ("wave", "wink")
        elif sc == "title": pf = ("wave", "happy") if lt < 2.0 else ("talk", "normal")
        elif sc == "chart": pf = ("talk", "stars") if lt > 1.5 else ("think", "surprised")
        else: pf = ("teach", "normal")
        if sc == "chart" and pf[0] == "talk": pf = ("teach", pf[1])
        if sc == "chart" and pf[0] == "think": pf = ("shrug", pf[1])
        o = sh.get("bolt", {}); pose = o.get("pose", pf[0])
        if sc != "title" and pose in ("talk", "think", "point", "idle"): pose = "teach"  # teaching, never "thinking"
        return pose, o.get("face", pf[1])
    def bolt_frame(img, t, si, s):
        bx = _shot_bbox(si); bw, bh = bx[2] - bx[0], bx[3] - bx[1]
        iw, ih = CLOUD_IN[2] - CLOUD_IN[0], CLOUD_IN[3] - CLOUD_IN[1]; k = min(iw / bw, ih / bh, 1.0); nw, nh = int(bw * k), int(bh * k)
        content = np.asarray(img.crop(bx).resize((nw, nh), Image.LANCZOS), np.float32) - np.array(CLEAN_BG, np.float32)
        out = CLOUD_ARR.copy(); x0 = int((CLOUD_IN[0] + CLOUD_IN[2] - nw) / 2); y0 = int((CLOUD_IN[1] + CLOUD_IN[3] - nh) / 2)
        out[y0:y0 + nh, x0:x0 + nw] += np.clip(content, 0, 255)
        img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)); pose, face = _pose(s, t)
        talk = _talk(s, t) if pose in ("talk", "teach") else 0.0
        flip = not getattr(BOLT, "FACES_RIGHT", False)
        sp = BOLT.sprite(t, pose, talk, BOLT_SIZE, BOLT_ACC, face)
        if flip: sp = sp.transpose(Image.FLIP_LEFT_RIGHT)  # faces the board
        bx0 = BOLT_XY[0] + 18 * math.sin(t * 0.8)  # small pacing sway, like a teacher at the board
        if pose == "teach":  # pointer stick from the raised hand to the board's edge, glowing tip
            sx, sy = BOLT.TEACH_SHOULDER; a = math.radians(BOLT.teach_angle(t)); k = BOLT_SIZE / 100
            lx = (sx + BOLT.TEACH_LEN * math.cos(a)) * k; hx = bx0 + (BOLT_SIZE - lx if flip else lx); hy = BOLT_XY[1] + (sy + BOLT.TEACH_LEN * math.sin(a)) * k
            tx, ty = CLOUD_BOX[0] + 24, hy - 150 + 40 * math.sin(t * 1.7)
            d = ImageDraw.Draw(img)
            d.line((hx, hy, tx, ty), fill=(20, 16, 14), width=13); d.line((hx, hy, tx, ty), fill=tuple(int(v * 0.9) for v in BOLT_ACC), width=8)
            g = 0.6 + 0.4 * talk
            for rr, al in ((26, 0.25), (17, 0.5), (10, 1.0)):
                d.ellipse((tx - rr, ty - rr, tx + rr, ty + rr), fill=tuple(int(v * al * g + 60 * (1 - al)) for v in BOLT_ACC))
        img.paste(sp, (int(bx0), int(BOLT_XY[1])), sp)
        return img

def render_frame(i):
    b = _render_frame(i)
    return warm_grade(b) if WARM else b

# brown and beige grade (owner, Dec 22): script.py THEME = "rattle" tints the neutral greys (backgrounds, windows,
# white text) towards dark brown / beige; saturated colours (code, charts, diagrams) are left alone.
WARM = getattr(S, "THEME", "") == "rattle"
def warm_grade(b):
    a = np.frombuffer(b, np.uint8).reshape(H, W, 3).astype(np.float32)
    mx, mn = a.max(2), a.min(2); w = np.clip(1 - (mx - mn) / 45.0, 0, 1)[..., None]
    g = a.mean(2, keepdims=True); tint = np.concatenate([g * 1.10 + 6, g * 0.95 + 2, g * 0.78], 2)
    return np.clip(a + w * (tint - a), 0, 255).astype(np.uint8).tobytes()

def _render_frame(i):
    t = i / FPS
    if t < INTRO_DUR: return draw_intro(t).tobytes()
    img, _ = compose_base(t); d = ImageDraw.Draw(img)
    si, s = shot_at(t)
    mx, my = MOUSE[i]
    n = bisect.bisect_right(EV["clicks"], t); click = 0.0
    if n and t - EV["clicks"][n - 1] < 0.35: click = 1 - (t - EV["clicks"][n - 1]) / 0.35
    if CLEAN:
        if MASCOT: img = bolt_frame(img, t, si, s)
        d = ImageDraw.Draw(img); lower_third(d, t); badges(d, t); return img.tobytes()
    if s["shot"]["scene"] not in ("title", "chart", "codes"): draw_cursor(d, mx, my, click)
    zx, zy, zs = CAM[i]
    if zs > 1.001:
        cw, ch = W / zs, H / zs; x0 = clamp(zx - cw / 2, 0, W - cw); y0 = clamp(zy - ch / 2, 0, H - ch)
        img = img.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))
    d = ImageDraw.Draw(img); lower_third(d, t); badges(d, t)
    # scene fades between different scene types
    st = s["start"]; lt = t - st
    if si > 0 and SHOTS[si - 1]["shot"]["scene"] != s["shot"]["scene"] and lt < 0.25:
        prev = Image.frombytes("RGB", (W, H), FRAME_CACHE.get(i, b"")) if False else None
        img = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), img, 0.4 + 0.6 * lt / 0.25)
    if t - INTRO_DUR < 0.4: img = Image.blend(Image.new("RGB", (W, H)), img, clamp((t - INTRO_DUR) / 0.4))
    if TOTAL - t < 1.2: img = Image.blend(Image.new("RGB", (W, H)), img, clamp((TOTAL - t) / 1.2))
    return img.tobytes()
FRAME_CACHE = {}

def _cube(d, cx, cy, r, col):
    """Isometric cube centered at (cx, cy), edge r: top, left and right faces in three shades of col."""
    c30, s30 = r * math.cos(math.pi / 6), r * math.sin(math.pi / 6)
    top = [(cx, cy - r), (cx + c30, cy - s30), (cx, cy), (cx - c30, cy - s30)]
    left = [(cx - c30, cy - s30), (cx, cy), (cx, cy + r), (cx - c30, cy + s30)]
    right = [(cx, cy), (cx + c30, cy - s30), (cx + c30, cy + s30), (cx, cy + r)]
    sh = lambda k: tuple(int(v * k) for v in col)
    for poly, k in ((left, 0.72), (right, 0.52), (top, 1.0)): d.polygon(poly, fill=sh(k), outline=(235, 240, 248))
    d.line([top[0], top[1], (cx + c30, cy + s30), (cx, cy + r), (cx - c30, cy + s30), top[3], top[0]], fill=(235, 240, 248), width=3)
    d.line([top[3], (cx, cy), top[1]], fill=(235, 240, 248), width=2); d.line([(cx, cy), (cx, cy + r)], fill=(235, 240, 248), width=2)
_INTRO = None
def draw_intro(t):
    """Channel intro, same branding as the banner (cube logo, "Learn Tech by Building"); no face/photo."""
    global _INTRO
    if _INTRO is None:
        img = Image.new("RGB", (W, H), CLEAN_BG); d = ImageDraw.Draw(img)
        cy = 330; r = 74; c30 = r * math.cos(math.pi / 6)
        for (dx, dy, col) in ((-c30, -r / 2, (150, 95, 235)), (-2 * c30, 0, (60, 190, 240)), (0, 0, (240, 125, 55)), (-c30, r / 2, (60, 190, 240))):
            _cube(d, W / 2 + c30 + dx, cy + dy, r, col)
        f = SANSB(92); s_ = "Learn Tech by Building"; d.text((W / 2 - d.textlength(s_, font=f) / 2, 500), s_, font=f, fill=(242, 244, 248))
        f2 = SANSB(36); s2 = "CODE  ·  CLOUD  ·  CONTAINERS  ·  IoT  ·  AI"; d.text((W / 2 - d.textlength(s2, font=f2) / 2, 640), s2, font=f2, fill=(240, 130, 60))
        f3 = SANSB(30); s3 = "Tutorials  ·  Shorts  ·  New videos every day"; tw = d.textlength(s3, font=f3)
        d.rounded_rectangle((W / 2 - tw / 2 - 34, 735, W / 2 + tw / 2 + 34, 799), 32, fill=(240, 130, 60)); d.text((W / 2 - tw / 2, 748), s3, font=f3, fill=(14, 16, 21))
        _INTRO = img
    a = clamp(t / 0.5) * clamp((INTRO_DUR - t) / 0.45)
    return Image.blend(Image.new("RGB", (W, H)), _INTRO, a) if a < 1 else _INTRO.copy()

FOCUS = None; MOUSE = None; CAM = None
def init_paths():
    global FOCUS, MOUSE, CAM
    if CLEAN:  # no camera moves and no cursor
        FOCUS = [None] * NFR; MOUSE = [(0.0, 0.0)] * NFR; CAM = [(W / 2, H / 2, 1.0)] * NFR; return
    cache = os.path.join(BUILD, "paths.json")
    key = hashlib.md5(open(os.path.join(HERE, "script.py"), "rb").read() + open(__file__, "rb").read()).hexdigest()
    if os.path.exists(cache):
        j = json.load(open(cache))
        if j.get("key") == key: FOCUS, MOUSE, CAM = j["focus"], j["mouse"], j["cam"]; return
    FOCUS = []
    for i in range(NFR):
        if i % 3 == 0: _, f = compose_base(i / FPS); last = f
        FOCUS.append(last)
    MOUSE, CAM = precompute_paths()
    json.dump({"key": key, "focus": FOCUS, "mouse": MOUSE, "cam": CAM}, open(cache, "w"))

# ------------------------------------------------------------------ audio mix
def build_audio():
    import soundfile as sf
    from scipy.signal import butter, sosfilt
    SR = 44100; N = int(TOTAL * SR) + SR
    voice = np.zeros(N, np.float32)
    from math import gcd
    from scipy.signal import resample_poly
    def rs(a, sr):  # band-limited resample (linear interp left metallic/ringing artifacts)
        g = gcd(SR, sr); return resample_poly(a, SR // g, sr // g).astype(np.float32)
    for s in SHOTS:
        a, sr = s["voice"]; a = rs(a, sr)
        i0 = int((s["start"] + s["vo"]) * SR); voice[i0:i0 + len(a)] += a[: N - i0]
        if s.get("voice2"):
            a2, sr2 = s["voice2"]; a2 = rs(a2, sr2)
            j0 = int((s["start"] + s["vo"] + s["voff2"]) * SR); voice[j0:j0 + len(a2)] += a2[: max(0, N - j0)]
        for c in s.get("clips", []):
            a3 = rs(c["a"], c["sr"]); j0 = int((s["start"] + s["vo"] + c["off"]) * SR); voice[j0:j0 + len(a3)] += a3[: max(0, N - j0)]
    r = np.random.default_rng(5); fx = np.zeros(N, np.float32)
    lp = lambda x, f: sosfilt(butter(2, f, "low", fs=SR, output="sos"), x); hp = lambda x, f: sosfilt(butter(2, f, "high", fs=SR, output="sos"), x)
    clicks = [hp(r.standard_normal(900), 1800) * np.exp(-np.arange(900) / 90) * 0.05 for _ in range(6)]
    thock = lp(r.standard_normal(1600), 900) * np.exp(-np.arange(1600) / 260) * 0.08
    for t in ([] if CLEAN else EV["keys"]):
        i0 = int(t * SR); c = clicks[r.integers(0, 6)] * r.uniform(0.6, 1.1)
        fx[i0:i0 + len(c)] += c[: max(0, N - i0)]
        fx[i0:i0 + 1600] += thock[: max(0, min(1600, N - i0))] * 0.35
    for t in ([] if CLEAN else EV["clicks"]):
        i0 = int(t * SR); c = hp(r.standard_normal(600), 2500) * np.exp(-np.arange(600) / 60) * 0.12; fx[i0:i0 + 600] += c[: max(0, N - i0)]
    # soft lo-fi bed: 76 BPM, Rhodes-ish chords + brushed beat, ducked under the voice
    bpm = 76; beat = 60 / bpm; bar = beat * 4; tt = np.arange(N) / SR; music = np.zeros(N, np.float32)
    chords = [[57, 60, 64, 67], [53, 57, 60, 64], [55, 59, 62, 65], [52, 55, 59, 62]]
    m2f = lambda m: 440 * 2 ** ((m - 69) / 12)
    for b in range(int(TOTAL / bar) + 1):
        i0 = int(b * bar * SR); L = int(bar * SR) + SR // 2; tl = np.arange(L) / SR
        env = np.minimum(1, tl / 0.05) * np.exp(-tl * 0.9)
        ch = sum(np.sin(2 * np.pi * m2f(m) * tl) * (1 + 0.3 * np.sin(2 * np.pi * 2 * m2f(m) * tl)) for m in chords[b % 4]) * env * 0.018
        ch *= 1 + 0.15 * np.sin(2 * np.pi * 4.5 * tl)
        music[i0:i0 + L] += ch[: max(0, N - i0)].astype(np.float32)
        for k in range(4):
            j0 = int((b * bar + k * beat) * SR)
            if k in (0, 2):
                kl = np.arange(int(0.25 * SR)) / SR; kick = np.sin(2 * np.pi * np.cumsum(45 + 70 * np.exp(-kl * 30)) / SR) * np.exp(-kl * 9) * 0.05
                music[j0:j0 + len(kick)] += kick[: max(0, N - j0)]
            hh = hp(r.standard_normal(int(0.05 * SR)), 6000) * np.exp(-np.arange(int(0.05 * SR)) / 300) * 0.006
            h0 = int((b * bar + k * beat + beat / 2) * SR); music[h0:h0 + len(hh)] += hh[: max(0, N - h0)]
    music = lp(music, 3500)
    env = lp(np.abs(voice), 4); env = env / (np.percentile(env[env > 1e-4], 90) + 1e-9); duck = 1 - 0.65 * np.clip(env, 0, 1)
    fade = np.clip(tt / 2, 0, 1) * np.clip((TOTAL - tt) / 3, 0, 1)
    # no background music in the clean style (owner, Nov 30: the music bed under the voice sounded like an echo)
    use_music = getattr(S, "MUSIC", not CLEAN)
    if INTRO_DUR:  # soft two-note chime + low swell under the channel intro
        for (tn, f0, g) in ((0.10, 659.25, 0.07), (0.40, 987.77, 0.06), (0.40, 1318.5, 0.02)):
            L = int(2.4 * SR); tl = np.arange(L) / SR; i0 = int(tn * SR)
            fx[i0:i0 + L] += (np.sin(2 * np.pi * f0 * tl) * np.minimum(1, tl / 0.01) * np.exp(-tl * 2.2) * g)[: max(0, N - i0)].astype(np.float32)
        L = int(INTRO_DUR * SR); tl = np.arange(L) / SR
        fx[:L] += (np.sin(2 * np.pi * 110 * tl) * np.sin(np.pi * tl / INTRO_DUR) * 0.04).astype(np.float32)
    if INTRO_VO:  # spoken channel intro line over the intro card
        a = rs(*INTRO_VO); i0 = int(0.9 * SR); voice[i0:i0 + len(a)] += a[: N - i0]
    voice = voice - 0.35 * lp(voice, 170).astype(np.float32)  # about -4 dB below 170 Hz: less boomy, less "bold"
    mix = voice * 1.0 + fx * 0.8 + (music * duck * fade if use_music else 0)
    sf.write(os.path.join(BUILD, "mix.wav"), np.stack([mix, mix], 1)[: int(TOTAL * SR)].astype(np.float32), SR)

def write_srt():
    def ts(x): return f"{int(x // 3600):02}:{int(x % 3600 // 60):02}:{x % 60:06.3f}".replace(".", ",")
    out = []; n = 1
    segs = []
    for s in SHOTS:
        segs.append((s["voice"], s["start"] + s["vo"], caption_text(s["shot"]["say"])))
        if s.get("voice2"): segs.append((s["voice2"], s["start"] + s["vo"] + s["voff2"], caption_text(s["shot"]["say2"])))
        segs += [((c["a"], c["sr"]), s["start"] + s["vo"] + c["off"], c["text"]) for c in s.get("clips", []) if c["text"]]
    for (a, sr), a0, say in segs:
        dur = len(a) / sr
        sents = re.split(r"(?<=[.!?])\s+", say); chunks = []
        for se in sents:
            words = se.split(); cur = ""
            for w_ in words:
                if len(cur) + len(w_) > 70: chunks.append(cur); cur = w_
                else: cur = (cur + " " + w_).strip()
            if cur: chunks.append(cur)
        tot = sum(len(c) for c in chunks); t0 = a0
        for c in chunks:
            t1 = t0 + dur * len(c) / tot; out.append(f"{n}\n{ts(t0)} --> {ts(t1)}\n{c}\n"); n += 1; t0 = t1
    open(os.path.join(BUILD, "video.srt"), "w").write("\n".join(out))

def chapters_txt():
    out = ["0:00 " + getattr(S, "FIRST_CHAPTER", "What we're building")]
    for (ct, text) in [(SHOTS[i]["start"], SHOTS[i]["shot"].get("chapter")) for i in range(len(SHOTS))]:
        if text: m = int(ct // 60); s_ = int(ct % 60); out.append(f"{m}:{s_:02d} {text}")
    open(os.path.join(BUILD, "chapters.txt"), "w").write("\n".join(out) + "\n"); return out

if __name__ == "__main__":
    print(f"total {TOTAL:.1f}s = {TOTAL / 60:.1f} min, {NFR} frames, {len(EV['keys'])} keystrokes")
    init_paths()
    if "--stills" in sys.argv:
        tiles = []
        for s in SHOTS:
            for f in (0.35, 0.85):
                i = int((s["start"] + s["dur"] * f) * FPS); tiles.append(Image.frombytes("RGB", (W, H), render_frame(i)).resize((480, 270)))
        cols = 6; rows = math.ceil(len(tiles) / cols); sheet = Image.new("RGB", (480 * cols, 270 * rows))
        for k, im in enumerate(tiles): sheet.paste(im, ((k % cols) * 480, (k // cols) * 270))
        sheet.save(os.path.join(BUILD, "stills.png")); print("stills", os.path.join(BUILD, "stills.png")); sys.exit()
    write_srt(); print("\n".join(chapters_txt())); build_audio()
    # two-pass loudnorm with linear=true: one fixed gain for the whole track. Single-pass (dynamic) loudnorm
    # pumps the level up in every pause, which made word tails sound like an echo.
    _m = subprocess.run(["ffmpeg", "-hide_banner", "-i", os.path.join(BUILD, "mix.wav"), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                        capture_output=True, text=True).stderr
    _j = json.loads(_m[_m.rindex("{"):_m.rindex("}") + 1])
    LOUD = (f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={_j['input_i']}:measured_TP={_j['input_tp']}:measured_LRA={_j['input_lra']}"
            f":measured_thresh={_j['input_thresh']}:offset={_j['target_offset']}:linear=true")
    OUT = os.path.join(BUILD, "video.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-i", os.path.join(BUILD, "mix.wav"), "-af", LOUD, "-map", "0:v", "-map", "1:a",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-tune", "stillimage", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool:
        for i, fr in enumerate(pool.imap(render_frame, range(NFR), chunksize=8)):
            p.stdin.write(fr)
            if i % 1800 == 0: print(f"frame {i}/{NFR}", flush=True)
    p.stdin.close(); p.wait(); print("video", OUT)
