"""Parity of the three execution paths on one scenario: N (Episode), CorrectedNMPC+zero corrector (Episode), zero-action StepEpisode (training loop).  Usage: am3_check_zero_parity.py [--tmax 12] [--scenario i]"""
import sys, os, json, argparse, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
from am3_run import make_ctrl
from ocrl.am3_episode import Episode, initial_state
from ocrl.am3_rl import StepEpisode, ExternalCorrector
from ocrl.am3_ctrl_corr import CorrectedNMPC
ap = argparse.ArgumentParser(); ap.add_argument("--tmax", type=float, default=12.0); ap.add_argument("--scenario", type=int, default=0); a = ap.parse_args()
sc = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_mm_train.json")))["scenarios"][a.scenario]; x0 = initial_state(sc["gap0"], (sc["dyz"][0], 1.04 + sc["dyz"][1]))
kw = dict(seed=sc["seed"], mismatch=sc["mismatch"], T_max=a.tmax, x0=x0)
U = {}
U["N"] = np.array([r["u_cmd"] for r in Episode(make_ctrl("N"), sc["path"], **kw).run().rows])
U["Z"] = np.array([r["u_cmd"] for r in Episode(make_ctrl("Z"), sc["path"], **kw).run().rows])
ep = StepEpisode(CorrectedNMPC(ExternalCorrector(), "Zstep"), sc["path"], **kw); xm, Fm = ep.start()
while ep.abort is None and not ep.finished: ep.commit(); ep.observe()
U["Step"] = np.array([r["u_cmd"] for r in ep.rows])
n = min(len(v) for v in U.values()); print("cycles", {k: len(v) for k, v in U.items()})
for k in ("Z", "Step"): print(f"max |u_{k} - u_N| over {n} cycles:", float(np.abs(U[k][:n] - U["N"][:n]).max()), " first differing cycle:", next((i for i in range(n) if np.abs(U[k][i] - U["N"][i]).max() > 1e-9), None))
