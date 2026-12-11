"""RL audit: training-reward components computed from a controller's own recorded closed-loop Episode (no replay, physics-rate force samples included).  `reward_of(ep, success)` re-implements ControlEnv.step; the mode `validate` checks it against ControlEnv
on closed-loop rollouts of the imported c3_v6 policy (must agree to 1e-9); the mode `cases` scores N, C and a PPO checkpoint on the same scenarios.  Usage: am3_rl_audit_reward_traj.py TAG validate | cases CKPT ID [ID ...]"""
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
MODEL = os.path.join(HERE, "..", "results", "am3_ctrlC", "c3_v6", "model_best.npz")
def load_policy_only(path):
    """PPO.load for checkpoints saved with a split optimizer (update-size runs): restore the policy weights only; the optimizer state is not needed for evaluation."""
    if os.environ.get("OCRL_ALGO") == "SAC": from stable_baselines3 import SAC; return SAC.load(path, device="cpu")          # SAC checkpoints are saved with the standard optimizer layout
    from stable_baselines3 import PPO
    _set = PPO.set_parameters; PPO.set_parameters = lambda self, lp, exact_match=True, device="auto": _set(self, {"policy": lp["policy"]}, exact_match=False, device=device)
    try: return PPO.load(path, device="cpu")
    finally: PPO.set_parameters = _set
def reward_of(ep, success):
    from ocrl.am3_rl_control import MID, HALF, soft, C_MAX
    from ocrl.am3_rl import W, CRIT, CONTACT_PHASES, F_BOUND, T_NORM, T_MAX, RESERVE_SOFT_N, DT_C, BASE
    from ocrl.am3_plant import KF
    n_sub = int(round(DT_C / ep.pl.dt)); Fn = ep.pl.log["Fn"]; assert len(Fn) >= len(ep.rows) * n_sub; comp = dict.fromkeys(("base", "pad", "loss", "force", "tilt", "reserve", "slew"), 0.0); a_prev = np.zeros(7); R = Rd = 0.0; G = float(np.exp(-0.02 / 30.0))
    for k, row in enumerate(ep.rows):
        x = row["x"]; a = np.clip((np.asarray(row["u_cmd"]) - MID) / HALF, -1, 1); peak = max(Fn[k * n_sub:(k + 1) * n_sub]); tilt = np.degrees(2 * np.arcsin(min(1.0, np.hypot(x[4], x[5])))); f = KF * np.asarray(x[19:23]) ** 2
        c = dict(base=soft(np.linalg.norm(x[0:3] - BASE) / 0.005), pad=soft(np.linalg.norm(row["pad"] - row["ref"]["p"]) / 0.003), loss=float(row["phase"] in CONTACT_PHASES and not ep.task.free and row["F"] < 0.08), force=min(max(0.0, (peak - 0.5 * F_BOUND) / F_BOUND), 2.0),
                 tilt=float(tilt > CRIT["tilt_max_deg"]), slew=min(float((a - a_prev) @ (a - a_prev)), 1.0), reserve=float(np.clip((RESERVE_SOFT_N - min(f.min() - 0.1, 10.0 - f.max())) / (RESERVE_SOFT_N - 0.3), 0.0, 1.0))); a_prev = a
        r = -sum(W[n] * v for n, v in c.items()) * DT_C / T_NORM
        for n, v in c.items(): comp[n] += W[n] * v * DT_C / T_NORM
        if k == len(ep.rows) - 1:
            r += 1.0 if success else -1.0
            if ep.abort is not None: r -= C_MAX * max(0.0, T_MAX - ep.pl.d.time) / T_NORM
        R += r; Rd += r * G ** k
    return R, Rd, comp
def episode(s, who, ck):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_learned import LearnedController
    from ocrl.am3_rl_control import DirectController
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from am3_rl_audit_equiv import Pol
    from am3_run import free_waypoints
    P = dict(np.load(MODEL))
    if who == "N": from ocrl.am3_ctrl_n import NMPC; c = NMPC("full")
    elif who == "C": c = LearnedController(P, bias=True)
    elif who == "POL": c = DirectController(P, Pol(P))
    else:
        pol = load_policy_only(ck)
        if os.environ.get("OCRL_STOCH"): import torch; torch.manual_seed(int(os.environ.get("OCRL_STOCH_SEED", "0")) * 100003 + int(s["seed"])); _pr = pol.predict; pol.predict = lambda o, deterministic=True: _pr(o, deterministic=False)          # sample from the Gaussian policy (training-time behaviour)
        c = DirectController(P, pol)
    wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    ep = Episode(c, s["path"], seed=s["seed"], mismatch=s.get("mismatch") or {}, T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); m = metrics(ep); ok = bool(passes(m, CRIT)["all"]); return ep, m, ok
def job(j):
    from ocrl.am3_rl_control import ControlEnv
    from am3_rl_audit_equiv import Pol
    s, who, ck, mode = j; ep, m, ok = episode(s, who, ck); R, Rd, comp = reward_of(ep, ok)
    if mode == "validate":
        env = ControlEnv(MODEL, sampler=lambda rng: s); pol = Pol(dict(np.load(MODEL))); obs, _ = env.reset(seed=0); Re = 0.0
        while True:
            obs, r, te, tr, info = env.step(pol.predict(obs)[0]); Re += r
            if te or tr: break
        return s["id"], R, Re
    tr = m.get("trace", {}); return dict(id=s["id"], who=who, ok=ok, ret=round(R, 3), disc=round(Rd, 3), comp={k: round(v, 3) for k, v in comp.items() if v > 0.0005}, pad_rms=round(m["pad_vs_reference"]["rms_mm"], 2), trace_rms=tr.get("track_rms_mm"), abort=str(ep.abort[1]) if ep.abort else None)
if __name__ == "__main__":
    mode = sys.argv[2]; from ocrl.am3_rl_control import make_scenario; from multiprocessing import Pool
    rng = np.random.default_rng(777); S = {}
    for k in range(4):
        for i in range(20): s = make_scenario(rng, tuple(1.0 if j == k else 0.0 for j in range(4))); s["id"] = f"k{k}_{i}"; S[s["id"]] = s
    if mode == "validate":
        ids = ["k0_0", "k1_1", "k2_2", "k3_3", "k3_6", "k2_4"]
        with Pool(6, maxtasksperchild=1) as p: res = p.map(job, [(S[i], "POL", None, mode) for i in ids], chunksize=1)
        for i, R, Re in res: print(i, "trajectory-reward %.9f  env-reward %.9f  diff %.2e" % (R, Re, abs(R - Re)))
    elif mode == "suite":          # paired return of C and PPO checkpoints on all 80 scenarios: suite CKPT [CKPT ...]
        cks = [os.path.join(HERE, "..", c) for c in sys.argv[3:]]; jobs = [(S[i], "C", None, mode) for i in S] + [(S[i], "PPO", c, mode) for c in cks for i in S]
        with Pool(8, maxtasksperchild=1) as p: res = p.map(job, jobs, chunksize=1)
        for r in res: r["ck"] = None
        n = len(S); C = {r["id"]: r for r in res[:n]}
        for ci, c in enumerate(cks):
            R = {r["id"]: r for r in res[n * (ci + 1): n * (ci + 2)]}; d = np.array([R[i]["disc"] - C[i]["disc"] for i in S]); k = np.array([int(i[1]) for i in S]); print("==", os.path.basename(c))
            for kk in range(4): m = k == kk; print(f"  kind {kk}: mean discounted return C {np.mean([C[i]['disc'] for i in S if int(i[1]) == kk]):.3f} PPO {np.mean([R[i]['disc'] for i in S if int(i[1]) == kk]):.3f}  paired diff mean {d[m].mean():+.4f}  PPO better in {int((d[m] > 1e-3).sum())}, worse in {int((d[m] < -1e-3).sum())} of {int(m.sum())}; success C {sum(C[i]['ok'] for i in S if int(i[1]) == kk)} PPO {sum(R[i]['ok'] for i in S if int(i[1]) == kk)}; aborts C {sum(C[i]['abort'] is not None for i in S if int(i[1]) == kk)} PPO {sum(R[i]['abort'] is not None for i in S if int(i[1]) == kk)}")
            print("  largest drops:", sorted(((round(d[j], 2), i) for j, i in enumerate(S)))[:4], " largest gains:", sorted(((round(d[j], 2), i) for j, i in enumerate(S)))[-3:])
    else:
        ck, ids = os.path.join(HERE, "..", sys.argv[3]), sys.argv[4:]
        with Pool(8, maxtasksperchild=1) as p: res = p.map(job, [(S[i], w, ck, mode) for i in ids for w in ("N", "C", "PPO")], chunksize=1)
        for r in res: print(r)
