#!/usr/bin/env bash
# uv vs pip benchmark used for the video. Run: bash bench.sh [runs]
# COLD = both caches deleted first; WARM = fresh venv, packages already in each tool's cache.
set -u; cd "$(dirname "$0")"; R=${1:-3}; W=$(mktemp -d)
t(){ s=$(date +%s.%N); "${@:2}" >/dev/null 2>&1; r=$?; e=$(date +%s.%N); printf "%-18s %6.2fs rc=%d\n" "$1" "$(echo "$e-$s"|bc)" $r; }
uv --version; python3 --version
for i in $(seq "$R"); do
  rm -rf "$W"/pv "$W"/uvv ~/.cache/pip ~/.cache/uv
  t "pip venv"  python3 -m venv "$W/pv"
  t "uv venv"   uv venv -q "$W/uvv"
  t "pip COLD"  "$W/pv/bin/pip" install -q -r requirements-bench.txt
  t "uv COLD"   uv pip install -q -p "$W/uvv/bin/python" -r requirements-bench.txt
  rm -rf "$W"/pv "$W"/uvv; python3 -m venv "$W/pv"; uv venv -q "$W/uvv"
  t "pip WARM"  "$W/pv/bin/pip" install -q -r requirements-bench.txt
  t "uv WARM"   uv pip install -q -p "$W/uvv/bin/python" -r requirements-bench.txt
  echo ---
done; rm -rf "$W"
