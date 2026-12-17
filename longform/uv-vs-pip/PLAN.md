# uv vs pip: long video plan (draft, not built, not scheduled)

## The puzzle (hook)
uv's README says "10-100x faster than pip". We measured it: **4.5x** on a fresh install, **58x** on a
repeat install. Same tool, same packages, a 13x difference between them. Why? The video answers it.

## Real numbers (measured Dec 17, 2026, this cloud container: 4 CPUs, 15 GB RAM, Linux)
uv 0.11.32 vs pip 26.2.2, Python 3.13, 12 packages (requests flask fastapi pandas numpy matplotlib
scikit-learn sqlalchemy pydantic pytest black jupyter) = 131 installed packages. 3 runs each; `bench.sh`.

| Step | pip (3 runs) | uv (3 runs) | avg pip | avg uv | uv faster |
|---|---|---|---|---|---|
| Create venv | 2.62 / 2.27 / 2.17 s | 0.20 / 0.10 / 0.10 s | 2.35 s | 0.13 s | ~18x |
| Install, COLD cache | 20.51 / 20.97 / 20.28 s | 4.83 / 4.84 / 4.13 s | 20.59 s | 4.60 s | ~4.5x |
| Install, WARM cache | 9.26 / 9.60 / 9.29 s | 0.17 / 0.16 / 0.16 s | 9.38 s | 0.16 s | ~58x |

Caveat to say on screen: cold installs here go through a network proxy, so download time caps both tools.
Re-run `bench.sh` on the recording machine and use THOSE numbers if they differ.

## Facts (official sources only)
- uv is made by Astral and written in Rust; README claim "10-100x faster than pip" (github.com/astral-sh/uv).
- Astral's launch post: 8-10x faster than pip/pip-tools without cache, 80-115x with a warm cache (astral.sh/blog/uv).
- Why warm is so fast: uv keeps one global cache and *links* files into the venv instead of copying;
  default link mode is clone (copy-on-write) on macOS/Linux, hardlink on Windows (docs.astral.sh/uv settings: link-mode).
- Cache and venv must be on the same filesystem for this (docs.astral.sh/uv/concepts/cache).

## Title / thumbnail
- Title: `uv vs pip: Is Python's Rust-Powered Installer Really 100x Faster? (Real Test)`
- Thumbnail: big `58x?` + small `pip 9.38s → uv 0.16s` terminal crop, Bolt on the side.

## Structure (10-12 min, clean style, MASCOT = True)
1. Cold open: the two terminals side by side, uv finishes while pip is still resolving.
2. The claim vs our numbers (the 4.5x vs 58x puzzle).
3. Setup: install uv, the 12-package requirements file, the bench script (shown, not hidden).
4. Round 1 venv · Round 2 cold · Round 3 warm, real captured output each time + bar chart.
5. Why: Rust + parallel downloads + global cache + copy-on-write links (diagram).
6. When pip is still fine / how to switch (`uv pip install -r requirements.txt` drop-in).
7. Outro: "Run bench.sh on your laptop and post your number in the comments."

## Shorts cut from it (18:00 IST, so they don't clash with the 10:00 daily Short)
- Short A: "pip 9.4 seconds, uv 0.16 seconds. Same packages." → the warm-cache race.
- Short B: "Why is uv only 4.5x faster the first time?" → the cache answer, ends "full test on my channel".

## Proposed dates (needs owner OK)
Long video Wed Dec 23, 18:00 IST · Short A Thu Dec 24 · Short B Sat Dec 26.
