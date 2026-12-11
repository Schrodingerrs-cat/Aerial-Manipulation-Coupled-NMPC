"""Track B test: N, N + oracle debias and N + learned attitude-bias estimator on identical random scenarios (path family, start, pitch bias U(-3,3) 0.8 + pitch drift 0.3), larger and independent of the training/held-out draws.
Usage: am3_b3_eval.py OUT MODEL.npz [--n 120 --workers 8 --seed 6006] -> results/am3_biasB/OUT.json"""
import sys, os, json, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from am3_b1_bias import scen, run_episode
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("model"); ap.add_argument("--n", type=int, default=120); ap.add_argument("--workers", type=int, default=8); ap.add_argument("--seed", type=int, default=6006); a = ap.parse_args()
    S = scen(np.random.default_rng(a.seed), a.n, "x", True); P = dict(np.load(a.model)); from multiprocessing import Pool
    with Pool(a.workers, maxtasksperchild=1) as p: res = p.map(run_episode, [(s, m, P, 0.0) for s in S for m in ("N", "oracle", "est")], chunksize=1)
    R = {(r["id"], r["mode"]): r for r in res}; big = [s for s in S if abs(s["mismatch"].get("imu", {}).get("att_bias_deg", [0, 0, 0])[1]) >= 0.25 or "att_drift_deg_s" in s["mismatch"].get("imu", {})]
    for name, sub in (("all", S), ("bias >= 0.25 deg or drift", big)):
        print(name, len(sub), {m: sum(R[(s["id"], m)]["ok"] for s in sub) for m in ("N", "oracle", "est")})
    print("est failures:", [(s["id"], s["path"], s["mismatch"].get("imu", {}), R[(s["id"], "est")]["failed"][:3]) for s in S if not R[(s["id"], "est")]["ok"]][:12])
    json.dump([{k: v for k, v in r.items() if k not in ("X", "Y")} for r in res], open(os.path.join(HERE, "..", "results", "am3_biasB", a.out + ".json"), "w"), indent=1)
