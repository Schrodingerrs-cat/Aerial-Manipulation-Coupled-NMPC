"""Check of the bias mechanism (25 Nov 2026).  Hypothesis: N controls the believed pad gap g_b (from the measured, biased attitude) to the reference -Delta; the true gap is g = g_b - d_gap with d_gap = believed gap - true gap = -(dx),
dx = x-component of (pad_believed - pad_true) = (b_w x r_w)_x for a small attitude bias b_w (world frame) and base->pad lever r_w.  In contact: F = k*(-g) (k = 600 N/m, c*vc small), so F_pred = k*(Delta - dx) if g_b = -Delta.
Per control cycle logs true/believed gap, dx (computed from the believed and true states) vs first-order dx, F vs F_pred, tilt, and for the first contact the pad approach speed and the force at 20 ms steps (impact vs static over-press).
Usage: am3_e25_bias_math.py -> results/am3_rl/e25_bias_math.json"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
CASES = [("clean", [0, 0, 0]), ("pitch -0.25", [0, -0.25, 0]), ("pitch -0.5", [0, -0.5, 0]), ("pitch -1", [0, -1, 0]), ("pitch +1", [0, 1, 0]), ("roll +3", [3, 0, 0]), ("yaw +2", [0, 0, 2])]
def quat2R(Q): w, x, y, z = Q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
def run(case):
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_task import XW, R_PAD, DELTA
    name, b = case; c = make_ctrl("N"); pad = lambda x: np.array(c.form.pr.pad_f(x)[0]).ravel(); K = 600.0
    ep = Episode(c, "line", seed=0, mismatch=dict(imu=dict(att_bias_deg=b)) if any(b) else None, T_max=12.0, x0=initial_state(0.06, (0.0, 1.04))).run(); R = ep.rows; out = []
    for r in R:
        x, xm = np.asarray(r["x"]), np.asarray(r["xm"]); pt, pb = pad(x), pad(xm); rw = pt - x[0:3]; bw = quat2R(x[3:7]) @ np.radians(b); dx = (pb - pt)[0]; dx1 = float(np.cross(bw, rw)[0])
        u = np.asarray(r["u_app"]); z = np.zeros(2); xa = x.copy(); xa[3:7] = xm[3:7]; m = float(c.form.pr.m_tot); a_t = float(c.form.pr.xdot_f(x, u, z)[7]); a_b = float(c.form.pr.xdot_f(xa, u, z)[7])          # predicted base x-acceleration with the true attitude vs the measured (biased) attitude, same input
        dFn = float(c.form.pr.contact_f(xa, u, z)[2]) - float(c.form.pr.contact_f(x, u, z)[2]); dF_total = m * (a_b - a_t)
        g_t = XW - R_PAD - pt[0]; g_b = XW - R_PAD - pb[0]; out.append(dict(t=r["t"], phase=r["phase"], gap_ref=r["ref"]["gap"], g_true=g_t, g_believed=g_b, dx=dx, dx_first_order=dx1, F=r["F"], F_pred=K * max(0.0, -g_t), dF_total=dF_total, dF_contact=-dFn, dF_rest=dF_total + dFn, tilt=float(np.degrees(2 * np.arcsin(min(1.0, np.hypot(x[4], x[5]))))), lever_w=rw.tolist(), pad_x=pt[0]))
    first = next((i for i, o in enumerate(out) if o["F"] > 0.15), None); imp = None
    if first is not None:
        v = (out[first]["pad_x"] - out[first - 3]["pad_x"]) / (out[first]["t"] - out[first - 3]["t"]); imp = dict(t=out[first]["t"], pad_speed_m_s=v, F_series=[(round(o["t"] - out[first]["t"], 2), round(o["F"], 2)) for o in out[first - 2:first + 30:2]])
    st = [o for o in out if o["phase"] in ("settle", "trace")]; sm = lambda k: float(np.mean([o[k] for o in st])) if st else None
    return dict(case=name, bias_deg=b, first_contact=imp, summary=dict(dx_mm=1e3 * sm("dx"), dx1_mm=1e3 * sm("dx_first_order"), g_true_mm=1e3 * sm("g_true"), g_believed_mm=1e3 * sm("g_believed"), gap_ref_mm=1e3 * sm("gap_ref"), F=sm("F"), F_pred=sm("F_pred"), dF_total=sm("dF_total"), dF_contact=sm("dF_contact"), dF_rest=sm("dF_rest"), tilt=sm("tilt"), Delta_mm=1e3 * DELTA), lever_w=out[0]["lever_w"], series=out[::25])
if __name__ == "__main__":
    res = [run(c) for c in CASES]; json.dump(res, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e25_bias_math.json"), "w"), indent=1)
    for r in res: print("==", r["case"], "lever_w", np.round(r["lever_w"], 3).tolist(), {k: (round(v, 2) if v is not None else None) for k, v in r["summary"].items()}); print("   first contact", r["first_contact"])
