"""Mechanism trace (user decision 25 Nov 2026): why does a small attitude-measurement bias drive N into the wall?  Nominal N, line path, no mismatch in the plant, measured attitude biased by `att_bias_deg` (pitch).  Per control cycle: phase, true vs measured pitch, base error, pad-reference error,
normal force, total rotor thrust (N), min/max rotor force, tilt, joint torque utilisation.  Prints the series at 0.5 s steps for the failing and the passing sign and the first time of each event.
Usage: am3_e24_bias_trace.py -> results/am3_rl/e24_bias_trace.json"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
CASES = [("clean", 0.0), ("pitch -0.5", -0.5), ("pitch -1", -1.0), ("pitch +0.5", 0.5), ("pitch +1", 1.0)]
def pitch_deg(Q): return np.degrees(np.arcsin(np.clip(2 * (Q[0] * Q[2] - Q[3] * Q[1]), -1, 1)))
def run(case):
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_task import BASE
    from ocrl.am3_plant import KF, TAU_C
    name, b = case; mm = dict(imu=dict(att_bias_deg=[0.0, b, 0.0])) if b else None; ep = Episode(make_ctrl("N"), "line", seed=0, mismatch=mm, T_max=40.0, x0=initial_state(0.06, (0.0, 1.04))).run(); R = ep.rows
    t = np.array([r["t"] for r in R]); X = np.array([r["x"] for r in R]); XM = np.array([r["xm"] for r in R]); F = np.array([r["F"] for r in R]); U = np.array([r["u_app"] for r in R]); ph = [r["phase"] for r in R]
    f = KF * U[:, :4] ** 2; thrust = f.sum(1); pt = np.array([pitch_deg(q) for q in X[:, 3:7]]); pm = np.array([pitch_deg(q) for q in XM[:, 3:7]]); e = 1e3 * (X[:, 0:3] - BASE); pad = np.array([r["pad"] for r in R]); ref = np.array([r["ref"]["p"] for r in R]); pe = 1e3 * (pad - ref)
    tilt = np.degrees(2 * np.arcsin(np.minimum(1, np.hypot(X[:, 4], X[:, 5])))); tu = np.abs(U[:, 4:7]).max(1) / TAU_C; fi = lambda v: float(t[np.argmax(v)]) if v.any() else None
    ev = dict(first_F_gt_1N=fi(F > 1.0), first_thrust_limit=fi((f.max(1) > 9.6) | (f.min(1) < 0.4)), first_tilt_gt_5deg=fi(tilt > 5), peak_F=float(F.max()), peak_tilt=float(tilt.max()), abort=ep.abort[1] if ep.abort else None)
    idx = [int(np.argmin(abs(t - s))) for s in np.arange(0, t[-1], 0.5)]
    ser = [dict(t=float(t[i]), phase=ph[i], pitch_true=float(pt[i]), pitch_meas=float(pm[i]), base_mm=e[i].round(1).tolist(), pad_err_mm=pe[i].round(1).tolist(), Fn=float(F[i]), thrust=float(thrust[i]), f_min=float(f[i].min()), f_max=float(f[i].max()), tilt=float(tilt[i]), tau_util=float(tu[i])) for i in idx]
    return dict(case=name, bias=b, events=ev, series=ser)
if __name__ == "__main__":
    res = [run(c) for c in CASES]; json.dump(res, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e24_bias_trace.json"), "w"), indent=1)
    for r in res:
        print("==", r["case"], r["events"])
        for s in r["series"][:40]: print(f"   t {s['t']:5.1f} {s['phase']:9s} pitch true {s['pitch_true']:+6.2f} meas {s['pitch_meas']:+6.2f} | base x/y/z mm {s['base_mm']} | pad err x/y/z mm {s['pad_err_mm']} | Fn {s['Fn']:.2f} thrust {s['thrust']:.2f} N f[{s['f_min']:.2f},{s['f_max']:.2f}] tilt {s['tilt']:.1f} tau {s['tau_util']:.2f}")
