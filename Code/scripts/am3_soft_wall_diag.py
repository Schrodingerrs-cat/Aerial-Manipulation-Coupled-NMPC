"""Why NDF/NDA scrawl on the soft wall (2026-12-01): over the trace phase of one run (sentence 0, seed 0, lab noise), compare the real pad depth with the
reference depth, the measured force with what the controller's contact model predicts at the true state, the pad's in-plane error, servo torque use and tilt."""
import sys, numpy as np, am3_write_bench as B
from multiprocessing import Pool
from ocrl.am3_pred import AMPred3
def one(job):
    ctrl, case = job; c = B.make(ctrl); pr = AMPred3()
    ep = B.WriteEpisode(c, B.SENTENCES[0], height=B.HEIGHT, v_write=B.SPEED, seed=0, mismatch=dict(B.CASES[case]) if case else None); ep.sens = B.LabSensors(0); ep.wall_limit = B.WALL_LIMIT_S; ep.run()
    R = [r for r in ep.rows if r["phase"] == "trace"]
    depth = -1e3 * np.array([r["gap"] for r in R])                                                     # mm into the wall
    dref = -1e3 * np.array([pr.x_wall - r["ref"]["p"][0] - pr.r_pad for r in R])
    Fm = np.array([r["F"] for r in R]); Fmod = np.array([float(pr.contact_f(r["x"], r["u_app"], np.zeros(2))[2]) for r in R])
    inpl = 1e3 * np.array([np.linalg.norm((r["pad"] - r["ref"]["p"])[1:3]) for r in R])
    tau = np.array([np.abs(r["u_app"][4:7]) for r in R]) / pr.tau_c
    tilt = np.degrees(np.array([np.arccos(np.clip(1 - 2 * (r["x"][4] ** 2 + r["x"][5] ** 2), -1, 1)) for r in R]))
    return (f"{ctrl[:12]:12s} {case or 'nominal':9s} depth ref {dref.mean():.1f} mm, real {np.median(depth):.1f} (max {depth.max():.1f}) | force real {np.median(Fm):.2f} N, "
            f"model says {np.median(Fmod):.2f} N at that depth | in-plane err {np.sqrt(np.mean(inpl ** 2)):.1f} mm | servo use max {tau.max(axis=0).round(2)}, >=95% {100 * np.mean(tau.max(axis=1) >= 0.95):.0f}% | tilt med {np.median(tilt):.1f} deg")
if __name__ == "__main__":
    Z = "NDAL:results/am3_rl/2026-11-23_1827_L9W_lag22_lab_fromL9W_s0/model_final.zip"
    with Pool(6) as p:
        for r in p.map(one, [(c, k) for c in ("NDF:0.5,f", "NDA", Z) for k in (None, "wall_soft")]): print(r, flush=True)
