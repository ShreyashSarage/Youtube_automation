"""Compile (and run) every code scene so no broken Rust ever reaches the channel.

Per code scene in spec.json:
  "code"   what is shown on screen (short lines)
  "check"  optional full program that contains/extends the shown code (used instead of "code")
  "expect" optional exact stdout the program must print
  "expect_error": "E0384"  the program must FAIL to compile with this error code (for "common mistake" scenes)
  "files"  optional {"garden.rs": "..."}: extra source files next to main.rs (src/ in the cargo run), for multi-file module lessons
  "lang": "python"  optional: the scene is Python 3, checked and run with python3 (expect_error = the exception name, e.g. "KeyError")
Usage: python3 check_code.py EPISODE_DIR
"""
import json, os, subprocess, sys, tempfile, shutil

EP = sys.argv[1]; spec = json.load(open(os.path.join(EP, "spec.json"))); errs = []; n = 0
if not shutil.which("rustc") and any(x.get("type") == "code" and x.get("lang") != "python" for x in spec["scenes"]):
    print("check_code: rustc not found; install with: curl -sSf https://sh.rustup.rs | sh -s -- -y"); sys.exit(1)
for i, sc in enumerate(spec["scenes"]):
    if sc.get("type") != "code": continue
    n += 1; src = sc.get("check") or sc["code"]
    if sc.get("lang") == "python":
        with tempfile.TemporaryDirectory() as td:
            f = os.path.join(td, "main.py"); open(f, "w").write(src)
            r = subprocess.run([sys.executable, "-I", f], capture_output=True, text=True, timeout=10, cwd=td)
        want_err = sc.get("expect_error")
        if want_err:
            if r.returncode == 0: errs.append(f"scene {i}: expected Python error {want_err}, but it ran fine")
            elif want_err not in r.stderr: errs.append(f"scene {i}: failed but not with {want_err}:\n{r.stderr[-600:]}")
        elif r.returncode != 0: errs.append(f"scene {i}: Python program fails:\n{r.stderr[-800:]}")
        elif "expect" in sc and r.stdout.strip() != sc["expect"].strip(): errs.append(f"scene {i}: output {r.stdout.strip()!r} != expected {sc['expect'].strip()!r}")
        continue
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "main.rs"); open(f, "w").write(src); exe = os.path.join(td, "main")
        for fn, body in sc.get("files", {}).items():
            os.makedirs(os.path.dirname(os.path.join(td, fn)) or td, exist_ok=True); open(os.path.join(td, fn), "w").write(body)
        r = subprocess.run(["rustc", "--edition", "2021", "-A", "warnings", "-o", exe, f], capture_output=True, text=True)
        want_err = sc.get("expect_error")
        if want_err:
            if r.returncode == 0: errs.append(f"scene {i}: expected compile error {want_err}, but it compiled")
            elif want_err not in r.stderr: errs.append(f"scene {i}: compile failed but not with {want_err}:\n{r.stderr[:600]}")
            continue
        if r.returncode != 0:
            errs.append(f"scene {i}: does not compile (add a full program in \"check\" if the shown code is a snippet):\n{r.stderr[:800]}"); continue
        if "expect" in sc:
            out = subprocess.run([exe], capture_output=True, text=True, timeout=10).stdout
            if out.strip() != sc["expect"].strip(): errs.append(f"scene {i}: output {out.strip()!r} != expected {sc['expect'].strip()!r}")
# ---- "run" scenes: real `cargo run` output (or the real compiler error) for the video
runs = {}
for i, sc in enumerate(spec["scenes"]):
    if sc.get("type") != "run": continue
    j = sc.get("from_code")
    if j is None or j >= len(spec["scenes"]) or spec["scenes"][j].get("type") != "code":
        errs.append(f"scene {i} (run): from_code must point at a code scene"); continue
    src_sc = spec["scenes"][j]; crate = spec.get("crate", "demo")
    if src_sc.get("lang") == "python":  # real `python3 main.py` output; on an exception keep the last traceback lines
        with tempfile.TemporaryDirectory() as td:
            open(os.path.join(td, "main.py"), "w").write(src_sc.get("check") or src_sc["code"])
            r = subprocess.run([sys.executable, "-I", "main.py"], cwd=td, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
        lines = [l.rstrip() for l in r.stdout.replace(td, "~").split("\n")]
        while lines and not lines[-1].strip(): lines.pop()
        if r.returncode != 0: lines = lines[-6:]
        if len(lines) > 14: errs.append(f"scene {i} (run): output is {len(lines)} lines; keep the example small (max 14)")
        if src_sc.get("expect_error") and r.returncode == 0: errs.append(f"scene {i} (run): expected a Python error")
        runs[str(j)] = {"cmd": "python3 main.py", "lines": lines[:14], "ok": r.returncode == 0}
        continue
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["cargo", "new", "-q", "--vcs", "none", crate], cwd=td, check=True)
        pd = os.path.join(td, crate); open(os.path.join(pd, "src", "main.rs"), "w").write(src_sc.get("check") or src_sc["code"])
        for fn, body in src_sc.get("files", {}).items():
            fp = os.path.join(pd, "src", fn); os.makedirs(os.path.dirname(fp), exist_ok=True); open(fp, "w").write(body)
        r = subprocess.run(["cargo", "run", "-q" if sc.get("quiet") else "--color=never"] + ([] if sc.get("quiet") else []), cwd=pd,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300,  # one stream: same order as a terminal
                           env={**{k: v for k, v in os.environ.items() if k != "RUST_BACKTRACE"}, "CARGO_TERM_COLOR": "never"})
        text = r.stdout.replace(td, "~")
    lines = [l.rstrip() for l in text.split("\n")]
    cut = next((k for k, l in enumerate(lines) if l.startswith("error: could not compile") or l.startswith("For more information")), len(lines))
    lines = lines[:cut]
    if r.returncode != 0:  # failed build: drop warning blocks so the real error is what's shown
        kept, skip = [], False
        for l in lines:
            if l.startswith("warning"): skip = True; continue
            if skip and (l.startswith(("error", "thread '")) or l.lstrip().startswith(("Compiling", "Finished", "Running"))): skip = False
            if not skip: kept.append(l)
        lines = kept
    if r.returncode != 0:  # drop "note: ... defined here" blocks that point into the std library (/rustc/<hash>/... paths)
        k = next((k for k, l in enumerate(lines) if l.startswith("note:") and "defined here" in l), None)
        if k is not None: lines = lines[:k]
    if r.returncode != 0:  # long compiler errors: keep the top through the first "= help"/"= note" line
        h = next((k for k, l in enumerate(lines) if l.strip().startswith(("= help", "= note"))), None)
        if h is not None: lines = lines[:h + 1]
    while lines and not lines[-1].strip(): lines.pop()
    if len(lines) > 14: errs.append(f"scene {i} (run): output is {len(lines)} lines; keep the example small (max 14)")
    if src_sc.get("expect_error") and r.returncode == 0: errs.append(f"scene {i} (run): expected a compile error")
    runs[str(j)] = {"cmd": "cargo run", "lines": lines[:14], "ok": r.returncode == 0}
os.makedirs(os.path.join(EP, "build"), exist_ok=True)
json.dump({str(i): runs[str(sc["from_code"])] for i, sc in enumerate(spec["scenes"]) if sc.get("type") == "run" and str(sc.get("from_code")) in runs},
          open(os.path.join(EP, "build", "code_runs.json"), "w"), indent=1)
if errs: print("CODE ERRORS:\n  " + "\n  ".join(errs)); sys.exit(1)
print(f"code ok: {n} code scene(s) compiled")
