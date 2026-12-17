"""uv vs pip: is the Rust-powered Python installer really 100x faster? A real, fair benchmark.
Every terminal output is from captures/cap.json; the charts use the medians of the `bash bench.sh 3` capture.
Facts: github.com/astral-sh/uv (README: "10-100x faster than pip"); astral.sh/blog/uv (launch post: 8-10x
without cache, 80-115x with a warm cache); docs.astral.sh/uv (compile-bytecode off by default, compiled lazily
on first import; link-mode default clone on macOS/Linux, hardlink on Windows; cache on the same filesystem;
UV_COMPILE_BYTECODE recommended for Docker images); docs.python.org venv (installs pip via ensurepip)."""
import json, os, re, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
CAP = json.load(open(os.path.join(HERE, "captures/cap.json")))
def out(k): return CAP[k]["out"].expandtabs(8)
def src(path): return open(os.path.join(HERE, "project", path)).read().expandtabs(4).rstrip("\n").split("\n")

RUNS = {}
for lab, v in re.findall(r"^(.+?)\s+([\d.]+) s$", CAP["bench"]["out"], re.M): RUNS.setdefault(lab.strip(), []).append(float(v))
M = {k: st.median(v) for k, v in RUNS.items()}
def real(k): m = re.search(r"real\s+(\d+)m([\d.]+)s", CAP[k]["out"]); return int(m.group(1)) * 60 + float(m.group(2))
def user(k): m = re.search(r"user\s+(\d+)m([\d.]+)s", CAP[k]["out"]); return int(m.group(1)) * 60 + float(m.group(2))
X_VENV = M["pip venv"] / M["uv venv"]; X_COLD = M["pip cold"] / M["uv cold"]; X_WARM = M["pip warm"] / M["uv warm"]
X_NOPYC = M["pip -pyc warm"] / M["uv warm"]; X_PYC = M["pip warm"] / M["uv +pyc warm"]
PYC = int(re.search(r"pip venv: (\d+)", out("pyc")).group(1))
def s1(v): return f"{v:.1f}"
def x(v): return f"{v:.0f}" if v >= 10 else f"{v:.1f}"

STYLE = "clean"; MASCOT = True
PRONOUNCE = {"uv": "U V", "venv": "V env", "venvs": "V envs", ".pyc": "dot P Y C", "pyc": "P Y C", "README": "read me",
             "ensurepip": "ensure pip", "Astral": "Astral", "PyPI": "pie P I", "CPU": "C P U"}
PROJECT = "uv-vs-pip"
FIRST_CHAPTER = "The claim"
PROMPT_DIR = {"home": "~", "proj": "~/uv-vs-pip"}
TREE = ["bench.sh", "requirements.txt"]; TREE_INITIAL = TREE; TREE_LATER = {}
FILES = {f: src(f) for f in TREE}
def line_of(f, needle): return next(i + 1 for i, l in enumerate(FILES[f]) if needle in l)

PIP, UV, UV2, GRAY = (70, 120, 200), (222, 105, 50), (240, 160, 90), (110, 110, 130)

DIAGRAMS = {
 "plan": {"title": "The test: same machine, same 12 packages",
   "nodes": [{"id": "req", "label": "requirements.txt", "sub": "12 packages → 131 with dependencies", "x": 540, "y": 20, "w": 600, "h": 140, "color": "gray"},
             {"id": "r1", "label": "Round 1", "sub": "create a venv", "x": 0, "y": 290, "w": 520, "h": 140, "color": "blue"},
             {"id": "r2", "label": "Round 2 · cold", "sub": "empty cache: download everything", "x": 580, "y": 290, "w": 520, "h": 140, "color": "orange"},
             {"id": "r3", "label": "Round 3 · warm", "sub": "already cached: a fresh venv", "x": 1160, "y": 290, "w": 520, "h": 140, "color": "green"}],
   "edges": [{"src": "req", "dst": "r1", "color": "gray"}, {"src": "req", "dst": "r2", "color": "gray"}, {"src": "req", "dst": "r3", "color": "gray"}],
   "notes": [{"text": "pip and uv with their default settings · 3 full runs · median", "x": 840, "y": 560, "color": "purple", "size": 32},
             {"text": "4 CPU cores · Linux · Python 3.13 · uv 0.11 · pip 26.2", "x": 840, "y": 640, "color": "gray", "size": 26}]},
 "pyc": {"title": "The hidden step: .pyc files",
   "nodes": [{"id": "py", "label": "your_module.py", "sub": "source code", "x": 0, "y": 200, "w": 460, "h": 140, "color": "gray"},
             {"id": "pyc", "label": "__pycache__/*.pyc", "sub": "compiled bytecode", "x": 610, "y": 200, "w": 460, "h": 140, "color": "purple"},
             {"id": "run", "label": "fast import", "sub": "Python skips compiling", "x": 1220, "y": 200, "w": 460, "h": 140, "color": "green"}],
   "edges": [{"src": "py", "dst": "pyc", "label": "compile", "color": "purple"}, {"src": "pyc", "dst": "run", "color": "green"}],
   "notes": [{"text": "pip: compiles every file while installing", "x": 840, "y": 500, "color": "blue", "size": 32},
             {"text": "uv: skips it · Python compiles each module the first time you import it", "x": 840, "y": 580, "color": "orange", "size": 30},
             {"text": "the work doesn't vanish, it moves to your first run", "x": 840, "y": 670, "color": "gray", "size": 26}]},
 "why": {"title": "Why uv is fast (and where Rust helps)",
   "nodes": [{"id": "a", "label": "One global cache", "sub": "packages kept ready to link", "x": 0, "y": 40, "w": 800, "h": 140, "color": "orange"},
             {"id": "b", "label": "Link, don't copy", "sub": "clone (copy-on-write) or hardlink", "x": 860, "y": 40, "w": 800, "h": 140, "color": "green"},
             {"id": "c", "label": "Work in parallel", "sub": "downloads, unpacking, compiling", "x": 0, "y": 250, "w": 800, "h": 140, "color": "blue"},
             {"id": "d", "label": "A native binary", "sub": "written in Rust · starts in milliseconds", "x": 860, "y": 250, "w": 800, "h": 140, "color": "purple"}],
   "edges": [],
   "notes": [{"text": "Rust's part: safe multi-threading + no interpreter start-up. The cache design does the rest.", "x": 830, "y": 520, "color": "gray", "size": 28}]},
 "switch": {"title": "Should you switch?",
   "nodes": [{"id": "y", "label": "Yes, easily", "sub": "uv pip install -r requirements.txt", "x": 0, "y": 40, "w": 800, "h": 150, "color": "green"},
             {"id": "d", "label": "Docker / CI", "sub": "add UV_COMPILE_BYTECODE=1", "x": 860, "y": 40, "w": 800, "h": 150, "color": "orange"},
             {"id": "p", "label": "pip is still fine", "sub": "one small install now and then", "x": 0, "y": 270, "w": 800, "h": 150, "color": "blue"},
             {"id": "c", "label": "Keep the cache close", "sub": "same disk as your venvs, or links fail", "x": 860, "y": 270, "w": 800, "h": 150, "color": "purple"}],
   "edges": [],
   "notes": [{"text": "Biggest win: many venvs, CI, Docker builds · re-installing the same packages again and again", "x": 830, "y": 560, "color": "gray", "size": 28}]},
}

def T(cmd, out="", term=1, d="proj", speed=None, pause=0.6, **kw):
    return dict(kind="cmd", cmd=cmd, out=out, term=term, dir=d, speed=speed, pause=pause, **kw)
def C(k_, **kw): return T(CAP[k_]["cmd"], out(k_), **kw)
def SLOW(k_, **kw): return C(k_, wait=3.5, wait_badge=f"▶▶ {real(k_):.0f} s install, sped up", **kw)
def pair(title, sub, a, b, la="pip", lb="uv", cb=UV, note=None):
    return {"title": title, "sub": sub, "fmt": "{:.2f} s",
            "bars": [{"label": la, "value": a, "color": PIP}, {"label": lb, "value": b, "color": cb, "note": note or f"{x(a / b)}x faster"}]}

SHOTS = [
 dict(id="cold_open", scene="chart", chart=pair("Install 131 Python packages (already cached)", "Same machine · same packages · default settings · median of 3 runs",
      M["pip warm"], M["uv warm"]),
   say=f"Same machine. Same one hundred thirty one Python packages. pip takes {M['pip warm']:.0f} seconds. uv takes {M['uv warm']:.2f}. That's {X_WARM:.0f} times faster. But by the end of this video you'll see why that number is real, and also not the whole truth."),
 dict(id="intro", scene="title", title="uv vs pip: Really 100x Faster?", subtitle="A real benchmark of the Rust-powered Python installer", chips=["uv 0.11", "pip 26.2", "Python 3.13", "3 runs"],
   say="Hey everyone. uv is a Python package installer from a company called Astral, and it's written in Rust. Its README says it's ten to a hundred times faster than pip. That's a huge range. So I measured it myself, three times, and found where that range comes from."),
 dict(id="plan", scene="diagram", diagram="plan", chapter="The fair setup",
   say="Here's the test. One requirements file with twelve popular packages, things like pandas, numpy, scikit learn, FastAPI and Jupyter. With their dependencies, that's a hundred thirty one packages. Three rounds: creating a virtual environment, a cold install where nothing is downloaded yet, and a warm install where everything is already in the cache. Both tools use their default settings, and the whole benchmark runs three times."),
 dict(id="setup", scene="terminal", actions=[C("tools"), C("ls", pause=1.0)],
   say="The setup: uv zero point eleven, Python three point thirteen, four CPU cores. The folder has the requirements file and a small bench script, which I'll show you in a minute."),

 dict(id="venv", scene="terminal", chapter="Round 1 · Create a venv", actions=[T("clear", pause=0.2), C("clean"), C("venv_pip", pause=0.8), C("venv_uv", pause=1.2)],
   say=f"Round one. Clear both caches first. Then python dash m venv: {real('venv_pip'):.1f} seconds. And uv venv:",
   say2=f"{real('venv_uv'):.2f} seconds. To be fair, part of that gap is extra work: Python's venv also installs pip into the new environment, and uv's venv doesn't need to."),

 dict(id="cold", scene="terminal", chapter="Round 2 · First install (cold)", actions=[T("clear", pause=0.2), SLOW("cold_pip", pause=1.0), C("cold_uv", pause=1.0), C("count", pause=1.0)],
   say="Round two: the cold install. Nothing is cached, so both tools must download every package. pip first.",
   say2=f"{real('cold_pip'):.0f} seconds. Now uv, same packages: {real('cold_uv'):.1f} seconds. And both environments really have the same packages. pip shows one extra, because pip itself is installed in its venv."),
 dict(id="cold_chart", scene="chart", chart=pair("Round 2 · First install, empty cache", "131 packages · median of 3 runs · lower is better", M["pip cold"], M["uv cold"]),
   say=f"Over three runs, the median: pip {M['pip cold']:.0f} seconds, uv {s1(M['uv cold'])}. That's {x(X_COLD)} times faster, which matches what Astral itself measured at launch: eight to ten times faster without a cache. Not a hundred times. Downloading is the slow part here, for both tools."),

 dict(id="warm", scene="terminal", chapter="Round 3 · Install again (warm)", actions=[T("clear", pause=0.2), C("cache", pause=0.8), C("reset"), SLOW("warm_pip", pause=1.0), C("warm_uv", speed=60, pause=1.2)],
   say=f"Round three. Both caches are full now. pip keeps {out('cache').split()[0]}, uv keeps {out('cache').split()[2]}, because uv stores packages ready to be linked straight into an environment. Fresh venvs, install again. pip:",
   say2=f"{real('warm_pip'):.0f} seconds, even with nothing to download. uv: resolved in milliseconds, installed in milliseconds, {real('warm_uv'):.2f} seconds in total."),
 dict(id="warm_chart", scene="chart", chart=pair("Round 3 · Install again, warm cache", "131 packages · default settings · median of 3 runs", M["pip warm"], M["uv warm"]),
   say=f"Median of three runs: {M['pip warm']:.0f} seconds versus {M['uv warm']:.2f}. {X_WARM:.0f} times faster. Even more than the hundred times on the README. So, case closed? Not quite. pip was doing something that uv skipped."),

 dict(id="pyc_found", scene="terminal", chapter="The catch: .pyc files", actions=[T("clear", pause=0.2), C("pyc", pause=1.5)],
   say=f"Count the compiled Python files in each environment. pip's venv has {PYC:,} dot P Y C files. uv's has zero."),
 dict(id="pyc_diagram", scene="diagram", diagram="pyc",
   say="Here's what that means. Python compiles each source file into bytecode, a dot P Y C file, so the next import is faster. pip does that for every file while installing. uv skips it by default, and its docs say so: Python compiles each module the first time you import it. So the work doesn't disappear. It moves to your program's first run."),
 dict(id="pyc_uv", scene="terminal", actions=[T("clear", pause=0.2), C("pyc_uv", pause=1.5)],
   say="For a fair fight, uv has a compile bytecode flag. Fresh venv, same install, now compiling everything like pip does.",
   say2=f"{real('pyc_uv'):.1f} seconds. Still fast, and look at the user time: {user('pyc_uv'):.0f} seconds of CPU work in {real('pyc_uv'):.0f} seconds. uv compiled on all four cores at once. pip's run used about one."),

 dict(id="code", scene="editor", file="bench.sh", show=True, chapter="The full benchmark",
   highlight=[line_of("bench.sh", 'printf "%-14s'), line_of("bench.sh", '"pip -pyc warm"'), line_of("bench.sh", '"uv +pyc warm"')],
   say="So I added both fair versions to the benchmark. The t function times any command. Every run deletes both caches, then measures venvs, cold installs and warm installs. Plus pip with no compile, and uv with compile bytecode, so we can compare like with like."),
 dict(id="bench", scene="terminal", actions=[T("clear", pause=0.2), C("bench", wait=3.5, wait_badge="▶▶ 3 full runs, about 6 minutes, sped up", speed=12, pause=1.5)],
   say="Three full runs, about six minutes.",
   say2="And here are all three, run by run. Quite consistent."),
 dict(id="fair_chart", scene="chart", chart={"title": "Warm install: three fair comparisons", "sub": "131 packages · median of 3 runs · lower is better", "fmt": "{:.2f} s",
      "bars": [{"label": "pip", "value": M["pip warm"], "color": PIP, "note": "compiles .pyc"},
               {"label": "uv +pyc", "value": M["uv +pyc warm"], "color": UV2, "note": f"{x(X_PYC)}x faster · compiles too"},
               {"label": "pip -pyc", "value": M["pip -pyc warm"], "color": GRAY, "note": "no .pyc"},
               {"label": "uv", "value": M["uv warm"], "color": UV, "note": f"{x(X_NOPYC)}x faster than pip -pyc"}]},
   say=f"So here's the honest picture. If both tools compile bytecode, uv is {x(X_PYC)} times faster. If neither does, uv is {x(X_NOPYC)} times faster. And with each tool's default, {X_WARM:.0f} times. That's the whole puzzle. Ten to a hundred times is true, but it depends on the cache and on what each tool counts as an install."),
 dict(id="summary", scene="chart", chapter="Results", chart={"title": "uv vs pip: how much faster?", "sub": "Median of 3 runs · this machine · default settings unless noted", "fmt": "{:.0f}x",
      "bars": [{"label": "create venv", "value": X_VENV, "color": UV}, {"label": "cold install", "value": X_COLD, "color": UV},
               {"label": "warm, both .pyc", "value": X_PYC, "color": UV2}, {"label": "warm, no .pyc", "value": X_NOPYC, "color": UV2},
               {"label": "warm, defaults", "value": X_WARM, "color": UV}]},
   say=f"All results in one place. Creating a venv: {X_VENV:.0f} times faster. A first install: {x(X_COLD)} times. A warm install: between {x(X_PYC)} and {X_WARM:.0f} times, depending on bytecode. uv won every single test."),

 dict(id="why", scene="diagram", diagram="why", chapter="Why uv is so fast",
   say="Why? Four things. One global cache, where packages are kept ready to use. Instead of copying files into each venv, uv links them: on Linux and Mac the default is a copy on write clone, on Windows a hard link. It does the work in parallel, as we saw with the bytecode. And it's a native Rust binary, so there's no interpreter to start. Rust makes that safe, fast parallel code practical, but honestly, the cache design is the biggest part of the win."),
 dict(id="switch", scene="diagram", diagram="switch", chapter="Should you switch?",
   say="Should you switch? Trying it costs nothing: uv pip install dash r requirements dot txt works the same way. If you build Docker images or run CI, uv's docs suggest turning bytecode compilation on, so your app starts fast. Keep uv's cache on the same disk as your environments, or it has to copy instead of link. And if you install one small package once a month, pip is still completely fine."),
 dict(id="outro", scene="title", title=f"uv: {x(X_COLD)}x to {X_WARM:.0f}x faster than pip", subtitle=f"cold {x(X_COLD)}x · warm {x(X_PYC)}x (fair) to {X_WARM:.0f}x (defaults) · written in Rust", outro=True,
   say=f"So, is uv really a hundred times faster? With a warm cache and default settings, yes, even more. In a fair fight, about {X_PYC:.0f} times, and on a first install, about {X_COLD:.0f}. The benchmark script is linked in the description. Run it on your machine and post your numbers in the comments. Subscribe for more Rust, and see you in the next one!"),
]
