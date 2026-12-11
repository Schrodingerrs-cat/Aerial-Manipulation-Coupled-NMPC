"""Fixed-suite evaluation, no exploration noise: N, C (imported c3_v6) and RL checkpoints on the same scenarios (4 kinds x n, seed 777; identical start, noise seed, acceptance v2).
Usage: am3_rl_eval.py TAG WHO [WHO ...] [--n 20] [--model results/am3_ctrlC/c3_v6/model_best.npz]   WHO = N | C | PPO:path.zip | SAC:path.zip   -> results/am3_rlC/eval_TAG.json"""
import sys, os, json, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
def run1(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_learned import LearnedController
    from ocrl.am3_rl_control import DirectController
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from am3_run import free_waypoints
    s, who, model = job; P = dict(np.load(model))
    if who == "N": from ocrl.am3_ctrl_n import NMPC; c = NMPC("full")
    elif who == "C": c = LearnedController(P, bias=True)
    else:
        from stable_baselines3 import PPO, SAC; c = DirectController(P, (PPO if who.startswith("PPO") else SAC).load(who.split(":", 1)[1], device="cpu"))
    wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    ep = Episode(c, s["path"], seed=s["seed"], mismatch=s.get("mismatch") or {}, T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); m = metrics(ep); p = passes(m, CRIT)
    return dict(id=s["id"], kind=s["kind"], path=s["path"], who=who, ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], abort=str(ep.abort[1]) if ep.abort else None, base_max_mm=m["base"]["max_mm"], pad_rms_mm=m["pad_vs_reference"]["rms_mm"], peak_Fn=m["contact"]["peak_Fn_N"], tilt_max=m["attitude"]["tilt_max_deg"])
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("who", nargs="+"); ap.add_argument("--n", type=int, default=20); ap.add_argument("--model", default="results/am3_ctrlC/c3_v6/model_best.npz"); ap.add_argument("--workers", type=int, default=8); ap.add_argument("--seed", type=int, default=777, help="777 = selection suite, 999 = untouched final suite (do not select checkpoints on it)"); a = ap.parse_args()
    from ocrl.am3_rl_control import make_scenario; from multiprocessing import Pool
    rng = np.random.default_rng(a.seed); S = []
    for k in range(4):
        for i in range(a.n): s = make_scenario(rng, tuple(1.0 if j == k else 0.0 for j in range(4))); s["id"] = f"k{k}_{i}"; S.append(s)
    with Pool(a.workers, maxtasksperchild=1) as p: res = p.map(run1, [(s, w, os.path.join(HERE, "..", a.model)) for s in S for w in a.who], chunksize=1)
    for w in a.who: print(w.ljust(40), {k: f"{sum(r['ok'] for r in res if r['who'] == w and r['kind'] == k)}/{a.n}" for k in range(4)})
    json.dump(res, open(os.path.join(HERE, "..", "results", "am3_rlC", f"eval_{a.tag}_seed{a.seed}.json"), "w"), indent=1)
