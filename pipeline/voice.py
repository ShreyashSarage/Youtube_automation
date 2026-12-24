"""Narration: one Kokoro TTS clip per scene ("say" field) -> build/voice.wav + build/durs.json.
Spec options: "voice" (Kokoro voice, bf_/bm_ = British), "speed", "lang", "voice_fx": "helmet" | "fox".
Usage: python3 voice.py EPISODE_DIR
"""
import json, os, sys, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro

EP = os.path.abspath(sys.argv[1]); BUILD = os.path.join(EP, "build"); os.makedirs(BUILD, exist_ok=True)
spec = json.load(open(os.path.join(EP, "spec.json")))
KD = os.environ.get("KOKORO_DIR", os.path.expanduser("~/.cache/kokoro"))
VOICE = spec.get("voice", "am_michael"); SPEED = spec.get("speed", 1.12)
LANG = spec.get("lang", "en-gb" if VOICE[:1] == "b" else "en-us")  # bf_/bm_ voices are British
# "voice_fx": "helmet" = in-suit comms sound for OXIDE (band-limited + two very short reflections); length unchanged
# "voice_fx": "fox" = the fox mascot's voice (owner pick, Dec 24: af_heart pitched up 3 semitones); length unchanged
_P = 2 ** (3 / 12)
FX = {"helmet": "highpass=f=140,lowpass=f=7500,aecho=0.8:0.5:18|32:0.25|0.15",
      "fox": f"asetrate={{rate}},aresample={{sr}},atempo={1 / _P:.5f}"}.get(spec.get("voice_fx", ""))
MIN = dict(run=6.0, hook=3.5, title=4.0, terminal=6.0, code=6.5, bars=6.0, cards=4.5, bullets=4.5, timeline=4.5, cta=3.5, visual=4.5)
LEAD, TAIL = 0.2, 0.4

k = Kokoro(os.path.join(KD, "kokoro-v1.0.onnx"), os.path.join(KD, "voices-v1.0.bin"))
parts, durs, sr0, cues, t0 = [], [], 24000, [], 0.0
for sc in spec["scenes"]:
    if sc.get("say"): a, sr = k.create(sc["say"], voice=VOICE, speed=SPEED, lang=LANG); sr0 = sr
    else: a, sr = np.zeros(1, np.float32), sr0
    dur = round(max(sc.get("dur", MIN.get(sc["type"], 5.0)), LEAD + len(a) / sr + TAIL) * 30) / 30
    buf = np.zeros(int(round(dur * sr)), dtype=np.float32); s = int(LEAD * sr); buf[s:s + len(a)] = a[: len(buf) - s]
    parts.append(buf); durs.append(dur); cues.append([t0 + LEAD, t0 + LEAD + len(a) / sr, sc.get("say", "")]); t0 += dur
sf.write(os.path.join(BUILD, "voice.wav"), np.concatenate(parts), sr0)
if FX:
    import subprocess; vw = os.path.join(BUILD, "voice.wav"); tmp = os.path.join(BUILD, "voice_fx.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vw, "-af", FX.replace("{rate}", str(int(sr0 * _P))).replace("{sr}", str(sr0)), "-ar", str(sr0), tmp], check=True); os.replace(tmp, vw)
json.dump(durs, open(os.path.join(BUILD, "durs.json"), "w"))
json.dump(cues, open(os.path.join(BUILD, "cues.json"), "w"))
print("voice", round(sum(durs), 2), "s", [round(d, 2) for d in durs])
if sum(durs) > 79: sys.exit(f"TOO LONG ({sum(durs):.1f}s): keep the Short at or under 1:20. Trim the narration (aim for <= 185 words) or drop a scene.")
