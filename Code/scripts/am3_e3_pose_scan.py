"""Audit gate E3 / pose ablation (2026-11-06), derived quantities, no closed-loop simulation.  Static equilibria of the predictor (nominal and true-payload model) for candidate base references (BASE + (dx, 0, dz)) at the task's pad targets:
hover start (gap 0.06 m at the patch centre), pre-approach gap 0.04 m, contact (indentation 1 mm) at the path points of the line / circle / rounded_triangle with the equilibrium contact force k*delta, and retreat (gap 0.06 m = contact_policy retreat_m).
Per candidate: minimum joint margin to the operational limits (deg) over all points and which joint/side, maximum tilt, rotor force range and reserve to [0.1, 10] N, maximum joint torque utilisation, elbow/wrist clearance margin z_clear - height-in-base-frame (positive = inside the NMPC constraint), IK residual.
Baseline BASE = (0.508, 0, 1.2) from config/am3_task_v1.json; nothing is changed.  Usage: am3_e3_pose_scan.py -> results/am3_rl/e3_pose_scan.json"""
import sys, os, json, itertools, numpy as np, casadi as ca
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ocrl.am3_pred import AMPred3, C, quat2R
from ocrl.am3_ref import Equilibrium
from ocrl.am3_task import BASE, YZ0, TASK, make_path
from ocrl.am3_nmpc import QLO, QHI, LIM
from ocrl.am3_path import reference
XW, RP = C["wall_x_m"], C["pad"]["radius_m"]; K = C["contact"]["k_N_m"]; DELTA = TASK["contact_policy"]["indentation_ref_m"]
def points():
    pts = [("hover", XW - RP - 0.06, YZ0, 0.0), ("pre", XW - RP - 0.04, YZ0, 0.0), ("retreat", XW - RP - 0.06, YZ0, 0.0)]
    for name in ("line", "circle", "rounded_triangle"):
        path, T = make_path(name)
        for s in np.linspace(0, path.length, 9): pts.append((f"{name}@{s / path.length:.2f}", XW - RP + DELTA, YZ0 + path.at(s)[0], K * DELTA))
    return pts
def scan(payload, base, pts, pr):
    eq = Equilibrium(pr, base); rows = []; zb = None
    for nm, x, yz, F in pts:
        e = eq.solve([x, *yz], [-F, 0.0, 0.0] if F else [0.0, 0.0, 0.0]); xs, u = e["x"], e["u"]; R = np.array(quat2R(ca.DM(xs[3:7]))); tilt = np.degrees(np.arccos(np.clip(R[2, 2], -1, 1)))
        o3, o4, _ = [np.array(a).ravel() for a in pr.pts_f(xs)]; zc = [float(R[2, :] @ o) for o in (o3, o4)]; f = pr.kf * u[:4] ** 2
        rows.append(dict(pt=nm, res=e["res"], q_deg=np.degrees(xs[13:16]).tolist(), tilt=float(tilt), f_min=float(f.min()), f_max=float(f.max()), tau_util=float((np.abs(u[4:7]) / pr.tau_c).max()), clear_elbow=LIM["z_clear"] - zc[0], clear_wrist=LIM["z_clear"] - zc[1]))
    return rows
def summarise(rows):
    Q = np.array([r["q_deg"] for r in rows]); lo, hi = np.degrees(QLO), np.degrees(QHI); mar = np.minimum(Q - lo, hi - Q); j = np.unravel_index(np.argmin(mar), mar.shape)
    return dict(min_margin_deg=float(mar.min()), at=(rows[j[0]]["pt"], f"q{j[1] + 1}", "hi" if hi[j[1]] - Q[j] < Q[j] - lo[j[1]] else "lo"), start_q_deg=rows[0]["q_deg"], tilt_max=max(r["tilt"] for r in rows), f_min=min(r["f_min"] for r in rows), f_max=max(r["f_max"] for r in rows), tau_util_max=max(r["tau_util"] for r in rows),
                clear_min_m=min(min(r["clear_elbow"], r["clear_wrist"]) for r in rows), res_max=max(r["res"] for r in rows))
if __name__ == "__main__":
    pts = points(); out = []; pr0 = AMPred3(); lo, hi = np.degrees(QLO), np.degrees(QHI); print("operational limits deg", lo.tolist(), hi.tolist(), "z_clear", LIM["z_clear"])
    for dx, dz in itertools.product((-0.04, -0.02, 0.0, 0.02, 0.04), (-0.06, -0.04, -0.02, 0.0, 0.02, 0.04, 0.06)):
        base = BASE + np.array([dx, 0.0, dz]); r = dict(dx=dx, dz=dz, nominal=summarise(scan(None, base, pts, pr0)))
        for kg, off in ((0.10, [0.0, 0.0, -0.02]), (0.075, [0.0, 0.0, -0.06])): r[f"payload_{kg}_{off[2]}"] = summarise(scan(dict(kg=kg, pos_hand_m=off), base, pts, AMPred3(payload=dict(kg=kg, pos_hand_m=off))))
        out.append(r); n = r["nominal"]; print(f"dx {dx:+.2f} dz {dz:+.2f}: margin {n['min_margin_deg']:.1f} deg at {n['at']}, start q {np.round(n['start_q_deg'], 1).tolist()}, tilt {n['tilt_max']:.1f}, rotors [{n['f_min']:.2f}, {n['f_max']:.2f}] N, tau {n['tau_util_max']:.2f}, clear {1e3 * n['clear_min_m']:.0f} mm, res {n['res_max']:.1e}", flush=True)
    json.dump(out, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e3_pose_scan.json"), "w"), indent=1)
