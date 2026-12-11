"""Wide bias family for the cloned correction: attitude bias on one axis (roll/pitch/yaw), both signs, line and circle paths.  Train magnitudes 0.1/0.25/0.35 deg, held-out test magnitudes 0.15/0.3 deg.
Label per case = best constant correction on a grid: zero if the zero action passes the acceptance, else the centroid of the passing cells (nearest passing cell if the centroid itself fails); no passing cell -> no label (this interface cannot fix it).
Usage: am3_e29_labels.py [--workers 16] -> config/am3_domain_imu_wide_{train,test}.json (scenarios with "label"), results/am3_rl/e29_labels.json"""
import sys, os, json, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
AF = (-1.0, -0.5, -0.375, -0.25, -0.125, 0.0, 0.25, 0.5); AT = (-0.5, -0.25, 0.0, 0.25, 0.5)
def cases(mags, split):
    out = []
    for path in ("line", "circle"):
        for ax, an in enumerate(("roll", "pitch", "yaw")):
            for sg in (-1, 1):
                for m in mags:
                    b = [0.0, 0.0, 0.0]; b[ax] = sg * m; out.append(dict(id=f"{split}_{path}_{an}_{sg * m:+.2f}", family="imu", path=path, seed=0, gap0=0.06, dyz=[0.0, 0.0], mismatch=dict(imu=dict(att_bias_deg=b))))
    return out
def rollout(job):
    from ocrl.am3_rl import CorrectionEnv
    sc, aF, aT = job; env = CorrectionEnv(seed=0, pool=[sc], reward="ordered2"); env.reset(); done = False
    while not done: _, _, te, tr, info = env.step(np.array([aF, aT])); done = te or tr
    return bool(info["success"])
def label(cells):                      # cells: {(aF, aT): ok}
    if cells[(0.0, 0.0)]: return [0.0, 0.0]
    P = np.array([k for k, v in cells.items() if v])
    if not len(P): return None
    c = P.mean(0); return (c if cells.get((float(c[0]), float(c[1])), False) else P[np.argmin(((P - c) ** 2).sum(1))]).tolist()
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=16); a = ap.parse_args()
    S = cases((0.1, 0.25, 0.35), "train") + cases((0.15, 0.3), "test"); S.append(dict(id="clean", family="imu", path="line", seed=0, gap0=0.06, dyz=[0.0, 0.0], mismatch={}))
    jobs = [(s, f, t) for s in S for f in AF for t in AT]
    from multiprocessing import Pool
    with Pool(a.workers) as p: res = p.map(rollout, jobs, chunksize=1)
    R = {}
    for (s, f, t), ok in zip(jobs, res): R.setdefault(s["id"], {})[(f, t)] = ok
    rep = []
    for s in S: s["label"] = label(R[s["id"]]); s["n_pass"] = int(sum(R[s["id"]].values())); s["zero_passes"] = bool(R[s["id"]][(0.0, 0.0)]); rep.append({k: s[k] for k in ("id", "label", "n_pass", "zero_passes")}); print(rep[-1], flush=True)
    for split in ("train", "test"):
        sc = [s for s in S if s["id"].startswith(split) and s["label"] is not None]
        if split == "train": sc.append(S[-1])
        json.dump(dict(name=f"imu_wide_{split}", note="e29: wide attitude-bias family; label = constant correction (action units); cases without a passing cell removed", scenarios=sc), open(os.path.join(HERE, "..", "config", f"am3_domain_imu_wide_{split}.json"), "w"), indent=1)
    json.dump(rep, open(os.path.join(HERE, "..", "results", "am3_rl", "e29_labels.json"), "w"), indent=1)
