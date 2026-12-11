"""Run one closed-loop episode and store everything needed to audit it: results/am3_runs/<tag>/{summary.json, log.npz, config.json}.
Usage: am3_run.py TAG CONTROLLER PATH [--seed S] [--free] [--tmax T] [--miss P]   CONTROLLER in {B, N, Nd} (Nd = NMPC with decoupled model)   PATH: a path name from config/am3_task_v1.json or `free`"""
import sys, os, json, time, hashlib, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from ocrl.am3_episode import Episode, initial_state
from ocrl.am3_eval import metrics
from ocrl.am3_pred import AMPred3
FREE_WPS = None
TRUTH = None          # scenario mismatch for the diagnostic true-model controller "NT" (set by am3_compare.py)
def make_ctrl(name):
    if name == "NT":
        from ocrl.am3_ctrl_n import NMPC; return NMPC(truth=TRUTH, name="N_true")
    if name == "D":
        from ocrl.am3_ctrl_corr import CorrectedNMPC, ZeroCorrector; from ocrl.am3_ekf import ClassicalCorrector
        n = CorrectedNMPC(ZeroCorrector(), "D"); r = os.path.join(HERE, "..", "results", "am3_predictor", "ekf_residuals.json")
        qs = None
        if os.path.exists(r): e = json.load(open(r)); qs = np.r_[[e["p"]["sigma_mad"]] * 3, [e["att"]["sigma_mad"]] * 3, [e["v"]["sigma_mad"]] * 3, [e["w"]["sigma_mad"]] * 3, [e["q"]["sigma_mad"]] * 3, [e["qd"]["sigma_mad"]] * 3, [e["Om"]["sigma_mad"]] * 4]
        n.corrector = ClassicalCorrector(n.form.pr, n.form.step_d, q_state=qs); return n
    if name == "D_tuned":          # D with the configuration selected on the development list (scripts/am3_e11_dtune.py): q_scale 1.0, qd_scale 0.3, r_scale 1.0
        from am3_e11_dtune import ctrl_for; return ctrl_for((1.0, 0.3, 1.0))
    if name == "D_bias":          # D_tuned configuration + attitude-bias states (ocrl/am3_ekf_bias.py)
        import am3_e11_dtune; from ocrl.am3_ekf_bias import BiasCorrector, BiasCorrectedNMPC
        n = BiasCorrectedNMPC(__import__("ocrl.am3_ctrl_corr", fromlist=["x"]).ZeroCorrector(), "D_bias"); d = am3_e11_dtune.ctrl_for((1.0, 0.3, 1.0)).corrector; n.corrector = BiasCorrector(n.form.pr, n.form.step_d, q_state=np.sqrt(d.Qx), q_d=np.sqrt(d.Qd), r_scale=1.0); return n
    if name.startswith("L:"):
        from stable_baselines3 import SAC, PPO; from ocrl.am3_ctrl_corr import CorrectedNMPC; from ocrl.am3_rl import PolicyCorrector
        path = os.path.join(HERE, "..", name[2:]); n = CorrectedNMPC(None, "L"); n.corrector = PolicyCorrector((PPO if "ppo_" in path else SAC).load(path, device="cpu"), n.form.pr); return n
    if name.startswith("C:"):          # learned controller (Track C): C:<model.npz relative to Code/>
        from ocrl.am3_ctrl_learned import LearnedController; return LearnedController(dict(np.load(os.path.join(HERE, "..", name[2:]))))
    if name.startswith("RL:"):          # RL-trained direct-control policy: RL:<model.zip relative to Code/>
        from stable_baselines3 import SAC; from ocrl.am3_rl_control import DirectController; return DirectController(dict(np.load(os.path.join(HERE, "..", "results", "am3_ctrlC", "c1_v1", "model.npz"))), SAC.load(os.path.join(HERE, "..", name[3:]), device="cpu"))
    if name.startswith("CB:"):          # learned controller trained on the bias cases (bias features): CB:<model.npz>
        from ocrl.am3_ctrl_learned import LearnedController; return LearnedController(dict(np.load(os.path.join(HERE, "..", name[3:]))), bias=True)
    if name.startswith("NB:"):          # N with the learned attitude-bias estimator (Track B): NB:<model.npz>
        from ocrl.am3_ctrl_bias import BiasEstimatingNMPC; return BiasEstimatingNMPC(dict(np.load(os.path.join(HERE, "..", name[3:]))), "est")
    if name == "Z":
        from ocrl.am3_ctrl_corr import CorrectedNMPC, ZeroCorrector; return CorrectedNMPC(ZeroCorrector(), "Z")
    if name == "B4": from ocrl.am3_ctrl_b_v4 import BaselineBV4; return BaselineBV4()          # archived information-sharing B v4
    if name == "B": from ocrl.am3_ctrl_b import BaselineB; return BaselineB()
    from ocrl.am3_ctrl_n import NMPC; return NMPC("full" if name == "N" else "decoupled")
def free_waypoints(kind="free", gap0=0.06):
    x0, _ = initial_state(gap0); p0 = np.array(AMPred3().pad_f(x0)[0]).ravel()
    if kind.split("_")[0] == "free" and kind.split("_")[1:2] and kind.split("_")[1] in ("circ", "yosc", "zosc", "reach"):          # continuous periodic pad motion (ocrl/am3_free_motion.py), 3 s stationary hover first
        import ocrl.am3_episode as E; from ocrl.am3_free_motion import FreeMotion, MOTION_S; from ocrl.am3_task import TASK; TASK["hover_s"] = 3.0; E.Task = FreeMotion; return [p0], MOTION_S
    if kind.startswith("free_osc"):        # "free_osc<A>_T<half_period_s>": pad oscillates +-A m along (y, z/2), 12 legs after a 3 s stationary hover (am3_arm_motion.py --kind osc)
        from ocrl.am3_task import TASK; TASK["hover_s"] = 3.0; A, T = kind[8:].split("_T"); return [p0 + (-1) ** k * float(A) * np.array([0, 1.0, 0.5]) for k in range(12)], float(T)
    if kind.startswith("free_s"):          # "free_s<scale>_T<segment_s>": the standard free loop scaled about the start point, with a 3 s stationary hover first (am3_arm_motion.py)
        from ocrl.am3_task import TASK; TASK["hover_s"] = 3.0; sc, T = kind[6:].split("_T"); return [p0 + float(sc) * (w - p0) for w in free_waypoints("free", gap0)[0]], float(T)
    if kind == "free_big": return [p0 + d for d in ([0.02, 0.08, 0.04], [0.0, -0.08, 0.04], [0.03, -0.08, -0.04], [0.0, 0.08, -0.04], [0, 0, 0])], 1.2
    return [p0 + [0, 0.06, 0.03], p0 + [0.02, -0.06, 0.03], p0 + [0, 0, -0.03], p0], None
def run(tag, ctrl_name, path, seed=0, tmax=40.0, miss_p=0.0, outdir=None, record=None, gap0=0.06, dyz=(0.0, 0.0), enforce_deadline=False, mismatch=None):
    rng = np.random.default_rng(1000 + seed); miss = (lambda k: bool(rng.random() < miss_p)) if miss_p > 0 else None
    wp, seg = free_waypoints(path) if path.startswith("free") else (None, None); ep = Episode(make_ctrl(ctrl_name), path, seed=seed, T_max=tmax, free_waypoints=wp, segment_s=seg, miss=miss, x0=initial_state(gap0, (0.0 + dyz[0], 1.04 + dyz[1])), enforce_deadline=enforce_deadline, mismatch=mismatch)
    if record is not None: record.attach(ep)
    ep.run(); m = metrics(ep)
    out = outdir or os.path.join(HERE, "..", "results", "am3_runs", tag); os.makedirs(out, exist_ok=True); R = ep.rows
    np.savez_compressed(os.path.join(out, "log.npz"), t=[r["t"] for r in R], x=[r["x"] for r in R], xm=[r["xm"] for r in R], F=[r["F"] for r in R], Fm=[r["Fm"] for r in R], ft=[r["ft"] for r in R], pad=[r["pad"] for r in R], ref=[r["ref"]["p"] for r in R], phase=[r["phase"] for r in R],
                        u_cmd=[r["u_cmd"] for r in R], u_app=[r["u_app"] for r in R], com=[r["com"] for r in R], cycle_s=[r["cycle_s"] for r in R], physics_t=ep.pl.log["t"], physics_Fn=ep.pl.log["Fn"], physics_ft=ep.pl.log["ft"], physics_tau=ep.pl.log["tau"], physics_Omega=ep.pl.log["Omega"])
    src = hashlib.sha1(b"".join(open(os.path.join(HERE, "..", "ocrl", f), "rb").read() for f in sorted(os.listdir(os.path.join(HERE, "..", "ocrl"))) if f.startswith("am3_") and f.endswith(".py"))).hexdigest()[:12]
    json.dump(dict(m, command=" ".join(sys.argv), source_hash=src, miss_p=miss_p), open(os.path.join(out, "summary.json"), "w"), indent=1, default=str); return ep, m
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("controller"); ap.add_argument("path"); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--tmax", type=float, default=40.0); ap.add_argument("--miss", type=float, default=0.0); a = ap.parse_args()
    ep, m = run(a.tag, a.controller, a.path, a.seed, a.tmax, a.miss); print(json.dumps({k: m[k] for k in ("controller", "path", "abort", "completed", "base", "pad_vs_reference", "trace", "contact", "timing") if k in m}, default=str, indent=1))
