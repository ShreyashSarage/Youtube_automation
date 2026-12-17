#!/usr/bin/env bash
# uv vs pip benchmark.   Usage: bash bench.sh [runs]
# cold = both download caches deleted first
# warm = fresh venv, packages already in the cache
# pip compiles .pyc files by default, uv does not:
#   "pip -pyc" = pip --no-compile, "uv +pyc" = uv --compile-bytecode
set -u; R=${1:-3}
export PIP_DISABLE_PIP_VERSION_CHECK=1
export PIP_CONFIG_FILE=/dev/null  # ignore pip.conf: real pip defaults
REQ=requirements.txt

t() {  # t LABEL COMMAND...   prints the wall-clock seconds
  local s e; s=$(date +%s.%N)
  "${@:2}" > /dev/null 2>&1 || echo "FAILED: $1"
  e=$(date +%s.%N)
  printf "%-14s %6.2f s\n" "$1" "$(echo "$e - $s" | bc)"
}
fresh() {  # new empty venvs, caches untouched
  rm -rf .b-pip .b-uv; python3 -m venv .b-pip; uv venv -q .b-uv
}

for i in $(seq "$R"); do
  echo "run $i"
  rm -rf .b-pip .b-uv ~/.cache/pip ~/.cache/uv
  t "pip venv" python3 -m venv .b-pip
  t "uv venv"  uv venv -q .b-uv
  t "pip cold" .b-pip/bin/pip install -q -r $REQ
  t "uv cold"  uv pip install -q -p .b-uv -r $REQ
  fresh; t "pip warm"     .b-pip/bin/pip install -q -r $REQ
  fresh; t "pip -pyc warm" \
           .b-pip/bin/pip install -q --no-compile -r $REQ
  fresh; t "uv warm"      uv pip install -q -p .b-uv -r $REQ
  fresh; t "uv +pyc warm" \
           uv pip install -q --compile-bytecode -p .b-uv -r $REQ
done
rm -rf .b-pip .b-uv
