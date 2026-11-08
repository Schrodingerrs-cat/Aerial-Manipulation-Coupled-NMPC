"""Contact fidelity (user decision 7 Nov 2026), diagnostic, mismatch-free and nominal-model: (A) predictor one-step and 5-step (0.1 s) prediction errors from logged closed-loop N runs, by phase (approach / settle / trace / endhold / release / retreat), including the predicted vs plant normal force;
(B) plant time-step sensitivity: the same closed-loop N run with the physics step 0.25 ms (production) and 0.125 ms: peak normal force, impulse, contact fraction, path-tracking RMS, base maximum.  Usage: am3_e14_contact_fidelity.py [--workers 6]  -> results/am3_rl/e14_contact_fidelity.json"""
import sys, os, json, argparse, collections, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
PATHS = ("line", "circle", "rounded_triangle")
def episode(path, dt=None, seed=0):
    import ocrl.am3_plant as P
    if dt is not None: d = list(P.AMPlant3.__init__.__defaults__); d[3] = dt; P.AMPlant3.__init__.__defaults__ = tuple(d)
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    return Episode(make_ctrl("N"), path, seed=seed, mismatch=None, T_max=40.0, x0=initial_state(0.06, (0.0, 1.04))).run()
def fidelity(path):
    from ocrl.am3_pred import AMPred3
    from ocrl.am3_nmpc import Formulation
    ep = episode(path); R = ep.rows; form = Formulation(AMPred3()); pr = form.pr; step = form.step; X = np.array([r["x"] for r in R]); U = np.array([r["u_app"] for r in R]); ph = [r["phase"] for r in R]; F = np.array([r["F"] for r in R]); out = collections.defaultdict(lambda: collections.defaultdict(list))
    pad = lambda x: np.array(pr.pad_f(x)[0]).ravel()
    for k in range(len(R) - 5):
        xp = np.array(step(X[k], U[k])).ravel(); x5 = X[k].copy()
        for j in range(5): x5 = np.array(step(x5, U[k + j])).ravel()
        o = out[ph[k]]; o["pad1_mm"].append(1e3 * np.linalg.norm(pad(xp) - pad(X[k + 1]))); o["pad5_mm"].append(1e3 * np.linalg.norm(pad(x5) - pad(X[k + 5]))); o["v1"].append(np.linalg.norm(xp[7:10] - X[k + 1][7:10])); o["q1_mrad"].append(1e3 * np.abs(xp[13:16] - X[k + 1][13:16]).max())
        Fp = float(np.array(pr.contact_f(X[k], np.zeros(7), np.zeros(2))[2])); o["dF"].append(abs(Fp - F[k])); o["F"].append(F[k])
    return dict(path=path, phases={p: {k: float(np.sqrt(np.mean(np.square(v)))) if k != "F" else float(np.max(v)) for k, v in d.items()} | {"n": len(d["F"])} for p, d in out.items()})
def dtstudy(job):
    path, dt = job; ep = episode(path, dt); from ocrl.am3_eval import metrics; m = metrics(ep)
    return dict(path=path, dt=dt, peak_Fn=m["contact"]["peak_Fn_N"], impulse=m["contact"]["impulse_Ns"], valid_fraction=m["contact"]["valid_fraction"], track_rms_mm=m.get("trace", {}).get("track_rms_mm"), base_max_mm=m["base"]["max_mm"], losses=m["contact"]["losses"], completed=m["completed"])
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=6); a = ap.parse_args(); p = Pool(a.workers)
    A = p.map(fidelity, PATHS, chunksize=1); B = p.map(dtstudy, [(pa, dt) for pa in PATHS for dt in (0.00025, 0.000125)], chunksize=1)
    json.dump(dict(A=A, B=B), open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e14_contact_fidelity.json"), "w"), indent=1)
    for r in A:
        print("A", r["path"])
        for ph, d in r["phases"].items(): print("   ", ph, "n", d["n"], "pad1 %.3f mm  pad5 %.3f mm  v1 %.4f m/s  q1 %.3f mrad  |dF| %.3f N (peak F %.2f N)" % (d["pad1_mm"], d["pad5_mm"], d["v1"], d["q1_mrad"], d["dF"], d["F"]))
    for r in B: print("B", r["path"], "dt", r["dt"], {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k not in ("path", "dt")})
