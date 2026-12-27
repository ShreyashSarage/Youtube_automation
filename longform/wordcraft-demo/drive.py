# Drive the real WordCraft window through its control channel on the shared timeline while ffmpeg
# records the X display -> build/screen.mp4 (1600x900, 30 fps). Every frame is the actual app.
import subprocess, threading, time, os, re
from wc import WC
from timeline import load

S = "/tmp/claude-0/s/151773878625/scratchpad/wc/"
SEGS, TOTAL = load(); T = {s["id"]: s["t0"] for s in SEGS}
w = WC(); LOG = []

def typ(text, cps=None):
    # word-sized chunks: one ui.type call costs ~0.12 s on the software renderer
    for chunk in re.findall(r"\S+\s*", text): w.call("ui.type", text=chunk)
def sel(text):
    r = w.ex("select.text", text=text)
    if not r["ok"]: w.ex("caret.docStart"); r = w.ex("select.text", text=text)
    return r["ok"]
def scroll(n, dy=-140, gap=0.35):
    for _ in range(n): w.call("ui.wheel", x=800, y=520, dy=dy); time.sleep(gap)
def tab(name): return w.ex("ui.tab", tab=name.lower())["ok"]

P = [  # (segment, offset s, action)
 ("hook", 8.5, lambda: scroll(9)), ("hook", 16.0, lambda: scroll(9, dy=140, gap=0.2)),
 ("who", 1.0, lambda: tab("Insert")), ("who", 4.5, lambda: tab("Design")), ("who", 8.0, lambda: tab("Layout")),
 ("who", 11.0, lambda: tab("References")), ("who", 13.8, lambda: tab("Review")),
 ("scale", 0.5, lambda: tab("Home")), ("scale", 3.0, lambda: w.ex("view.zoom", value="multiplePages")), ("scale", 11.5, lambda: w.ex("view.zoom", value=100)),
 ("live", 0.3, lambda: w.ex("file.new", template="blank")), ("live", 1.8, lambda: w.call("ui.clickText", page=0, x=100, y=80)),
 ("live", 2.2, lambda: (typ("Rust just rebuilt Microsoft Word", 20), w.call("ui.key", key="Enter"),
                        typ("WordCraft is a free, open-source word processor written entirely in Rust. It runs on Linux, macOS, Windows and the web.", 40))),
 ("format", 0.8, lambda: sel("Rust just rebuilt Microsoft Word")), ("format", 2.4, lambda: w.ex("styles.apply", style="Heading 1")),
 ("format", 5.0, lambda: (sel("free, open-source"), time.sleep(0.6), w.call("ui.key", key="B", command=True))),
 ("format", 7.4, lambda: (sel("entirely in Rust"), time.sleep(0.6), w.call("ui.key", key="I", command=True))),
 ("format", 9.8, lambda: w.ex("caret.docEnd")),
 ("table", 0.1, lambda: (w.ex("caret.docEnd"), w.ex("text.insert", text="\n", paragraphs=True), w.ex("insert.table", rows=3, cols=3))),
 ("table", 0.8, lambda: [(w.ex("text.insert", text=c), w.call("ui.key", key="Tab") if i < 8 else None) for i, c in enumerate(["App", "Replaces", "Built in", "WordCraft", "Word", "Rust", "GridCraft", "Excel", "Rust"])]),
 ("review", 0.4, lambda: tab("Review")), ("review", 1.8, lambda: w.ex("review.trackChanges", value=True)),
 ("review", 4.0, lambda: (w.ex("caret.docStart"), sel("entirely "))), ("review", 5.0, lambda: w.ex("text.delete")),
 ("review", 6.6, lambda: w.ex("text.insert", text="100% ")),
 ("sample", 0.3, lambda: w.ex("ui.theme", value="dark")), ("sample", 2.6, lambda: w.ex("file.new", template="sample")),
 ("sample", 4.6, lambda: w.ex("view.navigationPane")), ("sample", 6.0, lambda: scroll(4)),
 ("files", 0.6, lambda: w.call("ui.click", label="File")), ("files", 4.2, lambda: w.call("ui.key", key="Escape")),
 ("files", 5.0, lambda: w.ex("file.saveAs", path=S + "handbook.docx")), ("files", 6.0, lambda: w.ex("file.exportPdf", path=S + "handbook.pdf")),
 ("answer", 0.6, lambda: w.ex("view.zoom", value="multiplePages")), ("answer", 12.0, lambda: scroll(6, gap=0.6)),
 ("cta", 0.4, lambda: w.ex("view.zoom", value=100)),
]
P.sort(key=lambda p: T[p[0]] + p[1])

rec = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "x11grab", "-draw_mouse", "0", "-framerate", "30", "-video_size", "1600x900", "-i", ":77",
                        "-t", str(TOTAL + 0.5), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", "-pix_fmt", "yuv420p", "build/screen.mp4"],
                       env={**os.environ, "DISPLAY": ":77"})
t_start = time.time() + 0.25   # ffmpeg grab start latency
for seg, off, act in P:
    at = T[seg] + off; d = at - (time.time() - t_start)
    if d > 0: time.sleep(d)
    late = (time.time() - t_start) - at
    try: r = act(); ok = True
    except Exception as e: r, ok = str(e), False
    LOG.append((seg, off, round(late, 2), ok, str(r)[:120])); print(seg, off, f"late {late:+.2f}", ok, str(r)[:90], flush=True)
rec.wait(); print("recorded", rec.returncode)
