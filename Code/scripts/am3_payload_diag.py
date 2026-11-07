"""Payload-family N failures: what happens first (CLAUDE.md, attribution step).  Per scenario one N run; reports the phase and time of the first divergence (base error > 20 mm or tilt > 15 deg), whether any rotor force (outside [0.4, 9.6] N) or joint torque (>= 0.98 of the limit)
was already saturated BEFORE that time, the peak pre-divergence tracking error in the approach/contact phases, and the abort cause.  Output results/am3_rl/payload_diag.json + printed table."""
import sys, os, json, argparse, collections, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
def run(s):
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_task import BASE
    from ocrl.am3_plant import KF, TAU_C
    ep = Episode(make_ctrl("N"), s["path"], seed=s["seed"], mismatch=s["mismatch"], T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); R = ep.rows
    t = np.array([r["t"] for r in R]); X = np.array([r["x"] for r in R]); U = np.array([r["u_app"] for r in R]); ph = [r["phase"] for r in R]
    base = np.linalg.norm(X[:, 0:3] - BASE, axis=1); tilt = np.degrees(2 * np.arcsin(np.minimum(1, np.hypot(X[:, 4], X[:, 5])))); f = KF * U[:, :4] ** 2; tau = np.abs(U[:, 4:]) / TAU_C
    bad = np.flatnonzero((base > 0.02) | (tilt > 15)); k = int(bad[0]) if len(bad) else len(t) - 1
    sat = (f[:k + 1].min(1) < 0.4) | (f[:k + 1].max(1) > 9.6) | (tau[:k + 1].max(1) >= 0.98); ks = np.flatnonzero(sat)
    return dict(id=s["id"], path=s["path"], kg=s["mismatch"]["payload"]["kg"], ok=ep.abort is None, abort=ep.abort[1] if ep.abort else None, t_end=float(t[-1]), t_div=float(t[k]) if len(bad) else None, phase_div=ph[k] if len(bad) else None,
                sat_before_div=bool(len(ks)), t_sat=float(t[ks[0]]) if len(ks) else None, base_max_mm_before=float(1e3 * base[:k + 1].max()), tilt_max_before=float(tilt[:k + 1].max()), rotor_f_range=[float(f[:k + 1].min()), float(f[:k + 1].max())], tau_util_max=float(tau[:k + 1].max()))
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=16); a = ap.parse_args()
    sc = [s for s in json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_mm_train.json")))["scenarios"] if s["family"] == "payload"]
    with Pool(a.workers) as p: res = p.map(run, sc, chunksize=1)
    json.dump(res, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "payload_diag.json"), "w"), indent=1)
    d = [r for r in res if r["t_div"] is not None]; print("scenarios", len(res), "diverged", len(d), "saturation before divergence", sum(r["sat_before_div"] for r in d))
    print("phase at divergence", dict(collections.Counter(r["phase_div"] for r in d))); print("abort", dict(collections.Counter(r["abort"] and r["abort"][:30] for r in res)))
    for lo, hi in ((0.03, 0.05), (0.05, 0.075), (0.075, 0.101)): g = [r for r in res if lo <= r["kg"] < hi]; print(f"payload {lo}-{hi} kg: n={len(g)} abort/diverge {sum(r['t_div'] is not None for r in g)}  median base_max_before {np.median([r['base_max_mm_before'] for r in g]):.1f} mm")
