"""Audit gate E5c (2026-11-06), diagnostic only: which soft NMPC constraint carries the slack when a payload run departs?  Wraps the acados solve call (read-only access to the slack of each horizon stage), logs per cycle the
dominant constraint index (0 tilt, 1-3 joint upper, 4-6 joint lower, 7-9 qd upper, 10-12 qd lower, 13 force cap, 14 closing speed, 15 elbow clearance, 16 wrist clearance), its slack, and joint positions vs operational limits.
Usage: am3_e5_slack.py  -> results/am3_rl/e5_slack.json"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
NAMES = ["tilt"] + [f"q{i+1}_hi" for i in range(3)] + [f"q{i+1}_lo" for i in range(3)] + [f"qd{i+1}_hi" for i in range(3)] + [f"qd{i+1}_lo" for i in range(3)] + ["force_cap", "closing_speed", "elbow_clear", "wrist_clear"]
def run(case):
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_nmpc import QLO, QHI
    from ocrl.am3_task import BASE
    kg, pos, path, seed, g0, dyz = case; ctrl = make_ctrl("N"); orig = ctrl.solver.solve; log = []
    def wrapped(*a, **k):
        r = orig(*a, **k); sl = np.abs(np.stack([ctrl.solver.solver.get(j, "su") for j in range(ctrl.N)], 1)).max(1); log.append(sl); return r
    ctrl.solver.solve = wrapped
    mm = None if kg == 0 else {"payload": {"kg": kg, "pos_hand_m": pos}}
    ep = Episode(ctrl, path, seed=seed, mismatch=mm, T_max=3.0, x0=initial_state(g0, (dyz[0], 1.04 + dyz[1]))).run(); R = ep.rows; n = min(len(R), len(log))
    t = np.array([R[i]["t"] for i in range(n)]); X = np.array([R[i]["x"] for i in range(n)]); S = np.array(log[:n]); b = 1e3 * np.linalg.norm(X[:, 0:3] - BASE, axis=1)
    on = np.flatnonzero(S.max(1) > 0.1); i0 = int(on[0]) if len(on) else None
    out = dict(kg=kg, pos=pos, path=path, q_lo=np.degrees(QLO).round(1).tolist(), q_hi=np.degrees(QHI).round(1).tolist(), abort=ep.abort[1] if ep.abort else None, onset_t=float(t[i0]) if i0 is not None else None)
    if i0 is not None:
        for k in (i0, min(i0 + 10, n - 1), min(i0 + 20, n - 1)): out[f"at_{t[k]:.2f}s"] = dict(top=[(NAMES[j], round(float(S[k, j]), 2)) for j in np.argsort(S[k])[::-1][:3]], q_deg=np.degrees(X[k, 13:16]).round(1).tolist(), base_mm=round(float(b[k]), 1))
    out["q_deg_t0"] = np.degrees(X[0, 13:16]).round(1).tolist(); out["q_deg_max_abs_dev"] = np.degrees(np.abs(X[:, 13:16] - X[0, 13:16]).max(0)).round(1).tolist()
    return out
if __name__ == "__main__":
    cases = [(0.10, [0.0, 0.0, -0.02][1:] , "line", 0, 0.06, (0.0, 0.0)), (0.075, [0.0, -0.06], "line", 0, 0.06, (0.0, 0.0)), (0.075, [0.0, -0.02], "line", 0, 0.06, (0.0, 0.0)), (0.0, None, "line", 0, 0.06, (0.0, 0.0)),
             (0.0487, [0.0, -0.0392, -0.0285][1:], "line", 11, 0.06, (0.0, 0.0))]
    cases[0] = (0.10, [0.0, -0.02], "line", 0, 0.06, (0.0, 0.0)); cases[4] = (0.0487, [-0.0392, -0.0285], "line", 11, 0.06, (0.0, 0.0))
    # hand-offset convention: pos_hand_m = [0.0, y, z]
    cases = [(kg, ([0.0] + p if p else p), *rest) for kg, p, *rest in cases]
    res = [run(c) for c in cases]; json.dump(res, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e5_slack.json"), "w"), indent=1)
    for r in res: print(json.dumps(r))
