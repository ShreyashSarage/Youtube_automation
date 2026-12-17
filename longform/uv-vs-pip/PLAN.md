# uv vs pip: long video (built Dec 17, 2026)

## Final numbers (captures/cap.json, `bash project/bench.sh 3`, median of 3 runs)
uv 0.11.32 vs pip 26.2.2, Python 3.13, 4 CPUs, Linux. 12 packages in project/requirements.txt = 131 installed.

| Test | pip | uv | uv faster |
|---|---|---|---|
| Create venv | 2.68 s | 0.10 s | 27x |
| First install, empty cache | 47.87 s | 5.52 s | 8.7x |
| Warm install, defaults (pip compiles .pyc, uv doesn't) | 34.69 s | 0.22 s | 158x |
| Warm, neither compiles (pip --no-compile) | 10.42 s | 0.22 s | 47x |
| Warm, both compile (uv --compile-bytecode) | 34.69 s | 6.05 s | 5.7x |

## Correction to the first draft
The first draft's numbers (4.5x cold, 58x warm) were wrong: this cloud container ships `/etc/pip.conf`
with `compile = false`, so pip skipped bytecode compilation. bench.sh now sets `PIP_CONFIG_FILE=/dev/null`
so pip runs with its real defaults (it compiled 8,341 .pyc files).

## Facts (official sources)
- README: "10-100x faster than pip" (github.com/astral-sh/uv). Launch post: 8-10x without cache, 80-115x warm (astral.sh/blog/uv).
- uv does not compile bytecode by default; modules are compiled lazily on first import; `--compile-bytecode` / `UV_COMPILE_BYTECODE`, recommended for Docker (docs.astral.sh/uv).
- link-mode default: clone (copy-on-write) on macOS/Linux, hardlink on Windows; cache must be on the same filesystem (docs.astral.sh/uv).
- `python -m venv` installs pip via ensurepip by default (docs.python.org/3/library/venv.html).

## Shorts cut from it (18:00 IST)
- A: "pip 35 seconds. uv 0.22 seconds. Same 131 packages." → the warm race.
- B: "uv is 158x faster... or 6x? The .pyc catch" → ends "full test on my channel".
