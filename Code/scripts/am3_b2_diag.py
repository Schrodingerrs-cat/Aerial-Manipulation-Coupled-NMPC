"""Where does the learned bias estimator go wrong?  Re-run held-out scenarios with the estimator and print the pitch estimate vs the true pitch bias per task phase, plus N and oracle results for the same scenario.
Usage: am3_b2_diag.py MODEL.npz ID [ID ...] [--pitch-only]  (ids of the b1 held-out set 'te_<i>', seed 8008)"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from am3_b1_bias import scen
def run(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_bias import BiasEstimatingNMPC
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    s, model = job; imu = s["mismatch"].get("imu", {}); c = BiasEstimatingNMPC(dict(np.load(model)), "est", 0.0, imu, s["seed"])
    ep = Episode(c, s["path"], seed=s["seed"], mismatch=s["mismatch"], T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); p = passes(metrics(ep), CRIT)
    by = {}
    for t, ph, bh, bt in c.trace: by.setdefault(ph, []).append((bh[1], bt[1]))
    rows = {ph: (len(v), float(np.mean([a for a, b in v])), float(np.mean([b for a, b in v])), float(np.max(np.abs([a - b for a, b in v])))) for ph, v in by.items()}
    return s["id"], s["path"], s["mismatch"].get("imu", {}), bool(p["all"]), [k for k, v in p.items() if not v and k != "all"], rows
if __name__ == "__main__":
    from multiprocessing import Pool
    S = {s["id"]: s for s in scen(np.random.default_rng(8008), 42, "te", True)}
    with Pool(6, maxtasksperchild=1) as p: out = p.map(run, [(S[i], sys.argv[1]) for i in sys.argv[2:]], chunksize=1)
    for i, path, imu, ok, failed, rows in out:
        print(i, path, "bias_pitch", imu.get("att_bias_deg", [0, 0, 0])[1], "drift", imu.get("att_drift_deg_s", [0, 0, 0])[1], "PASS" if ok else f"FAIL {failed}")
        for ph, (n, mh, mt, mx) in rows.items(): print(f"    {ph:14s} n={n:5d} mean est {mh:+.2f}  mean true {mt:+.2f}  max|err| {mx:.2f} deg")
