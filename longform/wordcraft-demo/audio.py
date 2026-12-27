# Lay the voice clips on the shared timeline -> build/voice.wav, durs.json (for music.py), talk.json (fox lip sync).
import json, numpy as np, soundfile as sf
from timeline import load
segs, total = load(); sr = 24000; v = np.zeros(int(total * sr) + sr, np.float32)
for s in segs:
    a, r = sf.read(f"build/{s['id']}.wav", dtype="float32"); i = int(s["t0"] * sr); v[i:i + len(a)] += a[: len(v) - i]
v = v[: int(total * sr)]; sf.write("build/voice.wav", v, sr)
b = [0.0] + [s["t1"] + 0.4 for s in segs[:-1]] + [total]; json.dump([round(b[i + 1] - b[i], 3) for i in range(len(b) - 1)], open("build/durs.json", "w"))
hop = sr // 30; rms = np.array([np.sqrt(np.mean(v[i:i + hop] ** 2)) for i in range(0, len(v), hop)])
talk = np.clip(rms / (np.percentile(rms[rms > 1e-4], 90) + 1e-6), 0, 1); talk = np.convolve(talk, [0.25, 0.5, 0.25], "same")
json.dump([round(float(x), 3) for x in talk], open("build/talk.json", "w")); print("audio", total, "s,", len(talk), "frames")
