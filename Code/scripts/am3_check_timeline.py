"""Command-timeline audit: does the input handed to the corrector at cycle k equal the input the plant applied during the interval that just ended (rows[k]['u_app'], logged at the start of cycle k)?  Probe corrector records what it receives.  Usage: am3_check_timeline.py [--miss 0.0] [--tmax 6]"""
import sys, os, argparse, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
from ocrl.am3_episode import Episode
from ocrl.am3_ctrl_corr import CorrectedNMPC
ap = argparse.ArgumentParser(); ap.add_argument("--miss", type=float, default=0.0); ap.add_argument("--tmax", type=float, default=6.0); a = ap.parse_args()
class Probe:
    def __init__(self): self.calls = []
    def reset(self): self.calls = []
    def update(self, xm, Fm, u_applied, contact, **ctx): self.calls.append((float(xm[0]), [np.array(u) for u in u_applied])); return np.zeros(2)
rng = np.random.default_rng(1); probe = Probe(); ep = Episode(CorrectedNMPC(probe, "probe"), "line", T_max=a.tmax, miss=(lambda k: bool(rng.random() < a.miss)) if a.miss > 0 else None).run()
rows = ep.rows; called = [k for k, r in enumerate(rows) if not r["missed"]]; bad = 0; multi = 0
for n, k in enumerate(called):
    if n == 0: continue
    want = [rows[j]["u_app"] for j in range(called[n - 1] + 1, k + 1)]; got = probe.calls[n][1]; multi += len(want) > 1
    if len(got) != len(want) or any(np.abs(g - w).max() > 1e-12 for g, w in zip(got, want)): bad += 1
print(f"cycles {len(rows)}, missed {sum(r['missed'] for r in rows)}, corrector calls {len(probe.calls)}; calls with wrong input list: {bad}; calls spanning several periods: {multi}")
