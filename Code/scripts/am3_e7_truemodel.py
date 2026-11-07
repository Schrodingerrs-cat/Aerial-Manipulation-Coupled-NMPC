"""Audit gate E7 (2026-11-06): 2 x 2 payload positive control on the exact failing scenarios.  Run once per pose (env OCRL_TASK_CONFIG selects the base-reference/task file; default = baseline), each run does BOTH controllers:
  nominal N      : predictor without the payload (the baseline controller)
  true-model N   : predictor with the actual payload mass, centre and inertia (diagnostic only; same objective, constraints, solver, plant, initial state, sensor noise, actuator limits)
Panel: training-list scenarios mm_train_{005,020,030,045,080,105,000,010} (all phases, 40 s, acceptance v2) plus three hover-stress scenarios (E2 cases) on the line.  Per run: acceptance flags, abort, base/tilt maxima, first base > 20 mm,
first slack > 0.1, minimum joint margin to the operational limits, and (every 5th cycle, first 3 s) base error, tilt, joints, applied joint torque, gravity joint torque of the nominal and of the true model, slack.
Usage: OCRL_TASK_CONFIG=<file> am3_e7_truemodel.py TAG [--workers 11]  -> results/am3_rl/e7_TAG.json"""
import sys, os, json, argparse, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
IDS = ["mm_train_005", "mm_train_020", "mm_train_030", "mm_train_045", "mm_train_080", "mm_train_105", "mm_train_000", "mm_train_010"]
HOVER = [dict(id="hover_75g_z-0.06", family="payload", path="line", seed=0, gap0=0.06, dyz=[0.0, 0.0], mismatch=dict(payload=dict(kg=0.075, pos_hand_m=[0.0, 0.0, -0.06]))), dict(id="hover_100g_z-0.02", family="payload", path="line", seed=0, gap0=0.06, dyz=[0.0, 0.0], mismatch=dict(payload=dict(kg=0.10, pos_hand_m=[0.0, 0.0, -0.02]))),
         dict(id="hover_100g_z-0.06", family="payload", path="line", seed=0, gap0=0.06, dyz=[0.0, 0.0], mismatch=dict(payload=dict(kg=0.10, pos_hand_m=[0.0, 0.0, -0.06])))]
def run(job):
    from ocrl.am3_ctrl_n import NMPC
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from ocrl.am3_pred import AMPred3
    from ocrl.am3_nmpc import QLO, QHI
    from ocrl.am3_task import BASE
    s, true_model = job; pl = s["mismatch"]["payload"]; ctrl = NMPC(payload=pl if true_model else None, name="N_true" if true_model else "N"); orig = ctrl.solver.solve; sl_log = []
    def wrapped(*a, **k): r = orig(*a, **k); sl_log.append(r.get("slack_max", 0.0)); return r
    ctrl.solver.solve = wrapped
    ep = Episode(ctrl, s["path"], seed=s["seed"], mismatch=s["mismatch"], T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); R = ep.rows; p = passes(metrics(ep), CRIT)
    t = np.array([r["t"] for r in R]); X = np.array([r["x"] for r in R]); U = np.array([r["u_app"] for r in R]); b = 1e3 * np.linalg.norm(X[:, 0:3] - BASE, axis=1); tilt = np.degrees(2 * np.arcsin(np.minimum(1, np.hypot(X[:, 4], X[:, 5])))); sl = np.array(sl_log[:len(t)])
    q = np.degrees(X[:, 13:16]); marg = np.minimum(q - np.degrees(QLO), np.degrees(QHI) - q); fi = lambda v: float(t[np.argmax(v)]) if v.any() else None
    pn, pt = AMPred3(), AMPred3(payload=pl); idx = np.arange(0, min(len(t), 150), 5); gn = np.array([-np.array(pn.grav_f(X[i])).ravel()[6:9] for i in idx]); gt = np.array([-np.array(pt.grav_f(X[i])).ravel()[6:9] for i in idx])
    series = [dict(t=float(t[i]), phase=R[i]["phase"], base_mm=float(b[i]), tilt=float(tilt[i]), q_deg=q[i].round(1).tolist(), tau_applied=U[i, 4:7].round(3).tolist(), grav_tau_nominal=gn[k].round(3).tolist(), grav_tau_true=gt[k].round(3).tolist(), slack=float(sl[i]) if i < len(sl) else None) for k, i in enumerate(idx)]
    return dict(id=s["id"], true_model=true_model, kg=pl["kg"], pos=pl["pos_hand_m"], ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], abort=ep.abort[1] if ep.abort else None, base_max=float(b.max()), tilt_max=float(tilt.max()), first_base20=fi(b > 20), first_slack=fi(sl > 0.1),
                min_joint_margin_deg=float(marg.min()), min_margin_phase=R[int(np.argmin(marg.min(1)))]["phase"], q_start=q[0].round(1).tolist(), series=series)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("--workers", type=int, default=11); a = ap.parse_args()
    sc = {x["id"]: x for x in json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_mm_train.json")))["scenarios"]}; panel = [sc[i] for i in IDS] + HOVER
    jobs = [(s, tm) for s in panel for tm in (False, True)]
    with Pool(a.workers) as p: res = p.map(run, jobs, chunksize=1)
    json.dump(dict(task_config=os.environ.get("OCRL_TASK_CONFIG", "am3_task_v1.json"), runs=res), open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", f"e7_{a.tag}.json"), "w"), indent=1)
    print("pose", a.tag, "task", os.environ.get("OCRL_TASK_CONFIG", "am3_task_v1.json")); print("id | ctrl | pass | abort | base_max tilt_max | first_base20 first_slack | min joint margin deg (phase) | q_start | failed")
    for r in res: print(r["id"], "TRUE" if r["true_model"] else "nom ", "PASS" if r["ok"] else "FAIL", (r["abort"] or "-")[:28], f"{r['base_max']:.1f} {r['tilt_max']:.1f}", r["first_base20"] and round(r["first_base20"], 2), r["first_slack"] and round(r["first_slack"], 2), f"{r['min_joint_margin_deg']:.1f} ({r['min_margin_phase']})", r["q_start"], r["failed"][:4])
