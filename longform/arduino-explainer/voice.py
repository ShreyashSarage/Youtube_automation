# Voice each narration segment with the fox voice (af_heart, +3 semitones, speed 1.05).
import json, os, subprocess, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
KD = os.path.expanduser("~/.cache/kokoro"); k = Kokoro(f"{KD}/kokoro-v1.0.onnx", f"{KD}/voices-v1.0.bin")
segs = json.load(open("narration.json")); P = 2 ** (3 / 12); out = {}
for s in segs:
    a, sr = k.create(s["say"], voice="af_heart", speed=1.05, lang="en-us")
    raw = f"build/{s['id']}_raw.wav"; sf.write(raw, a, sr)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af", f"asetrate={int(sr*P)},aresample={sr},atempo={1/P:.5f}", f"build/{s['id']}.wav"], check=True)
    out[s["id"]] = round(len(a) / sr, 3); os.remove(raw)
json.dump(out, open("build/seg_durs.json", "w"), indent=1); print(out, round(sum(out.values()), 1))
