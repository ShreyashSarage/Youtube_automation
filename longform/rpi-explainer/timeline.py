# Shared timeline: segment start/end (s) so the live demo driver and compositor stay in sync.
import json, os
LEAD, GAP, TAIL = (0.3, 0.3, 1.2) if os.path.exists("SHORT") else (0.6, 0.8, 1.5)
def load():
    d = json.load(open("build/seg_durs.json")); segs = json.load(open("narration.json")); t = LEAD; out = []
    for s in segs:
        out.append(dict(id=s["id"], say=s["say"], t0=round(t, 3), t1=round(t + d[s["id"]], 3))); t += d[s["id"]] + GAP
    return out, round(t - GAP + TAIL, 3)
if __name__ == "__main__":
    segs, total = load()
    for s in segs: print(f"{s['id']:8s} {s['t0']:7.2f} {s['t1']:7.2f}")
    print("total", total)
