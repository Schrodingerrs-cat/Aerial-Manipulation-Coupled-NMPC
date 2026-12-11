"""Bias student vs N and the privileged teacher (N + true-bias removal) on independent random biased scenarios (clean free-arm scenarios are not included here; see am3_c2_eval for the clean lists).
Biased scenarios: path family, random start, pitch bias U(-3,3) 0.8 / roll U(-3,3) 0.3 / pitch drift 0.3, restricted to bias or drift >= 0.25 deg.  Usage: am3_c4_eval.py OUT MODEL.npz [--n 120 --workers 8 --seed 6007] -> results/am3_ctrlC/OUT.json"""
import sys, os, json, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from am3_c3_bias_student import scen_bias, pmap
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("model"); ap.add_argument("--n", type=int, default=120); ap.add_argument("--workers", type=int, default=8); ap.add_argument("--seed", type=int, default=6007); a = ap.parse_args()
    big = lambda s: (lambda i: max(abs(i["att_bias_deg"][0]), abs(i["att_bias_deg"][1])) >= 0.25 or "att_drift_deg_s" in i)(s["mismatch"]["imu"])
    S = [s for s in scen_bias(np.random.default_rng(a.seed), 3 * a.n, "y", 1.0) if big(s)][:a.n]; P = dict(np.load(a.model))
    res = pmap([(s, P if w == "student" else None, 0.0, w) for s in S for w in ("N", "teacher", "student")], a.workers)
    R = {(r["id"], r["who"]): r for r in res}; print("biased scenarios", len(S), {w: sum(R[(s["id"], w)]["ok"] for s in S) for w in ("N", "teacher", "student")})
    print("student failures:", [(s["id"], s["path"], s["mismatch"]["imu"], R[(s["id"], "student")]["failed"][:3]) for s in S if not R[(s["id"], "student")]["ok"]][:12])
    json.dump([{k: v for k, v in r.items() if k not in ("X", "Y")} for r in res], open(os.path.join(HERE, "..", "results", "am3_ctrlC", a.out + ".json"), "w"), indent=1)
