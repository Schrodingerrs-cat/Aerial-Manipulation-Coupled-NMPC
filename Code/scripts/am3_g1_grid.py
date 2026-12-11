"""Robustness grid for the final controllers (out-of-distribution sweeps), identical conditions per cell.
 arm : free-arm motions, amplitude x speed (free_osc<A>_T<T>) and scaled loop (free_s<k>_T<T>), two starts; controllers N, C (c1_v1)
 bias: pitch bias -4..+4 deg x path x start gap; controllers N, teacher (N + true bias removed), NB (learned estimator b1_v4), CB (bias student c3_v6 best)
Each episode runs in its own process with a timeout (a hung solver call scores as failure).  Usage: am3_g1_grid.py arm|bias OUT [--workers 8] -> results/am3_grid/OUT.json"""
import sys, os, json, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
MODELS = dict(C="results/am3_ctrlC/c1_v1/model.npz", CB="results/am3_ctrlC/c3_v6/model_best.npz", NB="results/am3_biasB/b1_v4/model.npz")
def run1(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_bias import BiasEstimatingNMPC
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from am3_run import make_ctrl, free_waypoints
    s, who = job; mm = s.get("mismatch") or {}
    c = BiasEstimatingNMPC(None, "oracle", 0.0, mm.get("imu", {}), s["seed"]) if who == "teacher" else make_ctrl("N" if who == "N" else f"{who}:{MODELS[who]}")
    wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    ep = Episode(c, s["path"], seed=s["seed"], mismatch=mm or None, T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (0.0, 1.04))).run(); m = metrics(ep); p = passes(m, CRIT)
    return dict(id=s["id"], who=who, ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], abort=str(ep.abort[1]) if ep.abort else None, base_max=m["base"]["max_mm"], peak_Fn=m["contact"]["peak_Fn_N"], tilt=m["attitude"]["tilt_max_deg"])
def cells(kind):
    out = []; seed = 0
    if kind == "arm":
        for g in (0.05, 0.08):
            for A in (0.02, 0.04, 0.06, 0.08):
                for T in (0.3, 0.5, 0.8, 1.2): seed += 1; out.append(dict(id=f"osc{A}_T{T}_g{g}", path=f"free_osc{A}_T{T}", seed=seed, gap0=g, kind="osc", p1=A, p2=T))
            for k in (0.7, 1.0, 1.5, 2.0):
                for T in (0.7, 1.0, 1.4): seed += 1; out.append(dict(id=f"loop{k}_T{T}_g{g}", path=f"free_s{k}_T{T}", seed=seed, gap0=g, kind="loop", p1=k, p2=T))
    else:
        for g in (0.05, 0.08):
            for path in ("line", "line_T1", "circle", "circle_T4", "rounded_triangle"):
                for b in (-4, -3, -2, -1, -0.5, 0, 0.5, 1, 2, 3, 4): seed += 1; out.append(dict(id=f"{path}_p{b:+g}_g{g}", path=path, seed=seed, gap0=g, kind=path, p1=b, p2=g, mismatch=dict(imu=dict(att_bias_deg=[0, b, 0])) if b else {}))
    return out
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("kind", choices=["arm", "bias"]); ap.add_argument("out"); ap.add_argument("--workers", type=int, default=8); a = ap.parse_args()
    S = cells(a.kind); W = ("N", "C") if a.kind == "arm" else ("N", "teacher", "NB", "CB"); jobs = [(s, w) for s in S for w in W]
    from multiprocessing import Pool
    pool = Pool(a.workers, maxtasksperchild=1); hs = [pool.apply_async(run1, (j,)) for j in jobs]; res = []
    for j, h in zip(jobs, hs):
        try: res.append(h.get(timeout=900))
        except Exception: res.append(dict(id=j[0]["id"], who=j[1], ok=False, failed=["solver_hang"], abort="hang", base_max=None, peak_Fn=None, tilt=None))
    pool.terminate(); R = {(r["id"], r["who"]): r for r in res}
    print(a.kind, "cells", len(S), {w: sum(R[(s["id"], w)]["ok"] for s in S) for w in W}, flush=True)
    keyf = (lambda s: (s["kind"], s["p2"])) if a.kind == "arm" else (lambda s: (s["kind"], s["p1"]))
    groups = sorted({keyf(s) for s in S}, key=str)
    for g in groups:
        sub = [s for s in S if keyf(s) == g]; print("  ", g, {w: f"{sum(R[(s['id'], w)]['ok'] for s in sub)}/{len(sub)}" for w in W}, flush=True)
    os.makedirs(os.path.join(HERE, "..", "results", "am3_grid"), exist_ok=True); json.dump(dict(cells=S, results=res), open(os.path.join(HERE, "..", "results", "am3_grid", a.out + ".json"), "w"), indent=1)
