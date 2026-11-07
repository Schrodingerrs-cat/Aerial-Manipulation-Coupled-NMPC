"""Audit gate E5 (2026-11-06), diagnostic only: first-event ordering for hover with a payload (no wall contact yet).  For selected (payload kg, hand offset, seed) runs of N: per control cycle base error, tilt, joint
positions/torque utilisation, rotor forces, solver status/slack/fallback; prints the time of the first occurrence of each event and a short time series; saves the full series.
Events: base>10 mm, base>20 mm, tilt>5 deg, tilt>15 deg, solver status != 0, fallback, slack>0.1, rotor force<0.4 or >9.6 N, joint torque util>=0.98 (continuous torque), servo-limited command (u_cmd != u_app on joints).
Usage: am3_e5_trace.py [--workers 6]  ->  results/am3_rl/e5_trace.json"""
import sys, os, json, argparse, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
OUT = os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl")
CASES = [(0.0, (0.0, -0.02), 0), (0.05, (-0.05, -0.04), 0), (0.075, (0.0, -0.06), 0), (0.075, (0.0, -0.06), 1), (0.075, (0.0, -0.02), 0), (0.10, (0.0, -0.02), 0), (0.10, (0.0, -0.06), 0), (0.10, (0.05, -0.04), 1)]
def run(case):
    if isinstance(case, str): return run_scenario(case)
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_task import BASE
    from ocrl.am3_plant import KF, TAU_C
    kg, off, seed = case; mm = None if kg == 0 else {"payload": {"kg": kg, "pos_hand_m": [0.0, off[0], off[1]]}}
    ep = Episode(make_ctrl("N"), "line", seed=seed, mismatch=mm, T_max=3.0, x0=initial_state(0.06, (0.0, 1.04))).run(); R = ep.rows
    t = np.array([r["t"] for r in R]); X = np.array([r["x"] for r in R]); Ua = np.array([r["u_app"] for r in R]); Uc = np.array([r["u_cmd"] for r in R]); b = 1e3 * np.linalg.norm(X[:, 0:3] - BASE, axis=1)
    tilt = np.degrees(2 * np.arcsin(np.minimum(1, np.hypot(X[:, 4], X[:, 5])))); f = KF * Ua[:, :4] ** 2; tu = np.abs(Ua[:, 4:7]) / TAU_C; q = X[:, 13:16]; q0 = q[0]
    inf = [r["info"] for r in R]; st = np.array([i.get("status", 0) for i in inf]); fb = np.array([bool(i.get("fallback", False)) for i in inf]); sl = np.array([i.get("slack", 0.0) for i in inf]); ph = [r["phase"] for r in R]
    ev = {"base>10mm": b > 10, "base>20mm": b > 20, "tilt>5deg": tilt > 5, "tilt>15deg": tilt > 15, "solver_status!=0": st != 0, "fallback": fb, "slack>0.1": sl > 0.1, "rotor_force_out_of_[0.4,9.6]": (f.min(1) < 0.4) | (f.max(1) > 9.6),
          "joint_torque_util>=0.98": tu.max(1) >= 0.98, "joint_cmd_clipped": (np.abs(Uc[:, 4:7] - Ua[:, 4:7]) > 1e-9).any(1), "joint_dev>0.05rad": (np.abs(q - q0) > 0.05).any(1)}
    first = {k: (float(t[np.argmax(v)]) if v.any() else None) for k, v in ev.items()}; idx = np.arange(0, len(t), 5)
    series = [dict(t=float(t[i]), phase=ph[i], base_mm=float(b[i]), tilt=float(tilt[i]), dq=(q[i] - q0).round(4).tolist(), tau_util=tu[i].round(2).tolist(), f=f[i].round(2).tolist(), status=int(st[i]), slack=float(sl[i])) for i in idx]
    return dict(kg=kg, off=list(off), seed=seed, first=first, abort=ep.abort[1] if ep.abort else None, series=series, tilt_max=float(tilt.max()), base_max=float(b.max()))
def run_scenario(sid):
    """Full training-list scenario (all phases, 40 s): first events as above plus per-phase maxima of base error and tilt and maximum joint deviation."""
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_task import BASE
    from ocrl.am3_plant import KF, TAU_C
    s = [x for x in json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_mm_train.json")))["scenarios"] if x["id"] == sid][0]
    ep = Episode(make_ctrl("N"), s["path"], seed=s["seed"], mismatch=s["mismatch"], T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); R = ep.rows
    t = np.array([r["t"] for r in R]); X = np.array([r["x"] for r in R]); b = 1e3 * np.linalg.norm(X[:, 0:3] - BASE, axis=1); tilt = np.degrees(2 * np.arcsin(np.minimum(1, np.hypot(X[:, 4], X[:, 5])))); ph = np.array([r["phase"] for r in R]); dq = np.abs(X[:, 13:16] - X[0, 13:16]).max(1)
    sl = np.array([r["info"].get("slack", 0.0) for r in R]); fi = lambda v: float(t[np.argmax(v)]) if v.any() else None
    per = {p: dict(t0=float(t[ph == p][0]), base_max=float(b[ph == p].max()), tilt_max=float(tilt[ph == p].max()), dq_max=float(dq[ph == p].max()), slack_max=float(sl[ph == p].max())) for p in dict.fromkeys(ph)}
    return dict(id=sid, family=s["family"], path=s["path"], kg=s["mismatch"].get("payload", {}).get("kg"), pos=s["mismatch"].get("payload", {}).get("pos_hand_m"), abort=ep.abort[1] if ep.abort else None, first_base20=fi(b > 20), first_tilt15=fi(tilt > 15), first_slack=fi(sl > 0.1), per_phase=per)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=8); ap.add_argument("--scenarios", default=""); a = ap.parse_args()
    if a.scenarios:
        with Pool(a.workers) as p: res = p.map(run, a.scenarios.split(","), chunksize=1)
        json.dump(res, open(os.path.join(OUT, "e5_scenarios.json"), "w"), indent=1)
        for r in res: print("==", r["id"], r["path"], "kg", r["kg"], "pos", r["pos"], "abort", r["abort"], "| first base>20mm", r["first_base20"], "tilt>15", r["first_tilt15"], "slack>0.1", r["first_slack"]); [print("    ", p, {k: round(v, 3) for k, v in d.items()}) for p, d in r["per_phase"].items()]
        sys.exit(0)
    with Pool(a.workers) as p: res = p.map(run, CASES, chunksize=1)
    json.dump(res, open(os.path.join(OUT, "e5_trace.json"), "w"), indent=1)
    for r in res:
        print(f"== kg {r['kg']} off {r['off']} seed {r['seed']} base_max {r['base_max']:.1f} mm tilt_max {r['tilt_max']:.1f} abort {r['abort']}"); print("   first events:", {k: (round(v, 2) if v is not None else None) for k, v in sorted(r["first"].items(), key=lambda kv: (kv[1] is None, kv[1] or 0))})
        if r["kg"] >= 0.075 and r["seed"] == 0 and r["off"] in ([0.0, -0.06], [0.0, -0.02]):
            for s in r["series"][:14]: print("   ", {k: s[k] for k in ("t", "phase", "base_mm", "tilt", "dq", "tau_util", "f", "status", "slack")})
