"""RL audit: the cases the imitation controller C (c3_v6) misses or that PPO loses.  For each case and controller (N, C, PPO checkpoint): closed-loop metrics against the acceptance thresholds, then the controller's command sequence is replayed open-loop through ControlEnv to score it with the training reward (return, discounted return, cost components).
Usage: am3_rl_audit_cases.py TAG PPO_CKPT [IDS ...]   (ids from the seed-777 suite, default k2_4 k2_16 k2_19 k3_6)"""
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
MODEL = os.path.join(HERE, "..", "results", "am3_ctrlC", "c3_v6", "model_best.npz")
def run(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_learned import LearnedController
    from ocrl.am3_rl_control import DirectController, ControlEnv, MID, HALF
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from am3_run import free_waypoints
    s, who, ck = job; P = dict(np.load(MODEL))
    if who == "N": from ocrl.am3_ctrl_n import NMPC; c = NMPC("full")
    elif who == "C": c = LearnedController(P, bias=True)
    else: from stable_baselines3 import PPO; c = DirectController(P, PPO.load(ck, device="cpu"))
    wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    ep = Episode(c, s["path"], seed=s["seed"], mismatch=s.get("mismatch") or {}, T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); m = metrics(ep); p = passes(m, CRIT)
    U = np.array([r["u_cmd"] for r in ep.rows]); env = ControlEnv(MODEL, sampler=lambda rng: s); env.reset(seed=0); G = float(np.exp(-0.02 / 30.0)); R = Rd = 0.0
    for k, u in enumerate(U):
        _, r, te, tr, info = env.step(np.clip((u - MID) / HALF, -1, 1)); R += r; Rd += r * G ** k
        if te or tr: break
    tr_ = m.get("trace", {}); comp = {k[5:]: round(v, 3) for k, v in info.items() if k.startswith("comp_") and v > 0.0005}
    return dict(id=s["id"], who=who, ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], base_max=round(m["base"]["max_mm"], 2), pad_rms=round(m["pad_vs_reference"]["rms_mm"], 2), trace_rms=None if "track_rms_mm" not in tr_ else round(tr_["track_rms_mm"], 2), coverage=tr_.get("coverage_5mm"), peakF=round(m["contact"]["peak_Fn_N"], 2), tilt=round(m["attitude"]["tilt_max_deg"], 1),
                abort=str(ep.abort[1]) if ep.abort else None, ret=round(R, 2), ret_disc=round(Rd, 2), steps=len(U), env_reason=info["reason"], comp=comp)
if __name__ == "__main__":
    tag, ck, ids = sys.argv[1], sys.argv[2], sys.argv[3:] or ["k2_4", "k2_16", "k2_19", "k3_6"]
    from ocrl.am3_rl_control import make_scenario; from multiprocessing import Pool
    rng = np.random.default_rng(777); S = {}
    for k in range(4):
        for i in range(20): s = make_scenario(rng, tuple(1.0 if j == k else 0.0 for j in range(4))); s["id"] = f"k{k}_{i}"; S[s["id"]] = s
    with Pool(8, maxtasksperchild=1) as p: res = p.map(run, [(S[i], w, os.path.join(HERE, "..", ck)) for i in ids for w in ("N", "C", "PPO")], chunksize=1)
    for r in res: print(r)
