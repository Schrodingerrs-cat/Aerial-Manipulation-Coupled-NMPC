"""Audit gate S5 / handoff section 5 (2026-11-06), derived quantity, no simulation: generalized-force error of a hand payload (plant vs payload-free predictor, quasi-static) and its projection on the correction map
D = [J_pad^T n, E_pitch] (n = wall normal, E_pitch = unit moment about the base y axis, nu = (v, omega_body, qd)), at the hover pose.  Kinetic metric: residual = min_d (g - D d)' M^-1 (g - D d) / (g' M^-1 g), M the plant mass matrix (payload included).
Also: the least-squares correction d* against D_MAX = [0.5 N, 0.10 Nm], and the payload-induced joint-torque error (rows 7-9) against the continuous servo torque.
Usage: am3_e6_projection.py  -> results/am3_rl/e6_projection.json"""
import sys, os, json, itertools, numpy as np, mujoco
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ocrl.am3_plant import AMPlant3, TAU_C
from ocrl.am3_episode import initial_state
from ocrl.am3_nmpc import D_MAX
G = 9.81
def one(kg, y, z):
    pl = AMPlant3(); pl.apply_mismatch({"payload": {"kg": kg, "pos_hand_m": [0.0, y, z]}}); x0, _ = initial_state(0.06, (0.0, 1.04)); pl.set_state(x0); m, d = pl.m, pl.d; nv = m.nv
    b = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "payload"); jp, jr = np.zeros((3, nv)), np.zeros((3, nv)); mujoco.mj_jac(m, d, jp, jr, d.xipos[b].copy(), b); g = jp.T @ np.array([0.0, 0.0, -kg * G])
    jc = np.zeros((3, nv)); jr2 = np.zeros((3, nv)); mujoco.mj_jacSite(m, d, jc, jr2, pl.sid); D1 = jc.T @ np.array([-1.0, 0.0, 0.0]); D2 = np.zeros(nv); D2[4] = 1.0          # body-frame angular velocity about y
    M = np.zeros((nv, nv)); mujoco.mj_fullM(m, d, M); Mi = np.linalg.inv(M); D = np.c_[D1, D2]; W = Mi
    dstar = np.linalg.solve(D.T @ W @ D, D.T @ W @ g); r = g - D @ dstar; res = float(r @ W @ r / (g @ W @ g))
    return dict(kg=kg, y=y, z=z, g=g.round(3).tolist(), residual_fraction=res, d_star=dstar.round(3).tolist(), d_over_dmax=(np.abs(dstar) / D_MAX).round(2).tolist(), joint_tau_err_Nm=g[-3:].round(3).tolist(), tau_util_of_err=(np.abs(g[-3:]) / TAU_C).round(2).tolist(), base_fz_N=float(g[2]))
if __name__ == "__main__":
    out = [one(kg, y, z) for kg in (0.03, 0.05, 0.075, 0.10) for y, z in itertools.product((-0.05, 0.0, 0.05), (-0.06, -0.04, -0.02))]
    json.dump(out, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e6_projection.json"), "w"), indent=1)
    print("D_MAX", D_MAX.tolist(), "TAU_C", TAU_C)
    for kg in (0.03, 0.05, 0.075, 0.10):
        R = [o for o in out if o["kg"] == kg]; print(f"kg {kg}: residual fraction (kinetic metric) min/median/max {min(o['residual_fraction'] for o in R):.3f}/{np.median([o['residual_fraction'] for o in R]):.3f}/{max(o['residual_fraction'] for o in R):.3f};  |d*|/D_MAX median {np.median([o['d_over_dmax'][0] for o in R]):.2f}, {np.median([o['d_over_dmax'][1] for o in R]):.2f};  |joint torque err| Nm max per joint {np.abs([o['joint_tau_err_Nm'] for o in R]).max(0).round(3).tolist()}  base Fz {R[0]['base_fz_N']:.2f} N")
    print("example", json.dumps(out[4]))
