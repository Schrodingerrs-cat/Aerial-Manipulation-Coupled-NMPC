"""Track C on the bias cases: a learned controller (student) that sees only raw measurements (+ attitude and contact-force-residual history) imitates N running with the TRUE attitude bias removed (privileged teacher), DAgger.
Scenarios: clean and biased 50/50 (pitch U(-3,3) 0.8, roll U(-3,3) 0.3, pitch drift U(-0.1,0.1) 0.3), same path families and starts as c1.  Only scenarios the teacher passes are imitated.
Evaluation each round (learner only): the clean dev list (retention, 16) and 24 held-out biased scenarios, with N and the teacher as baselines.
Usage: am3_c3_bias_student.py TAG [--rounds 12 --eps 64 --workers 8] -> results/am3_ctrlC/TAG/{model.npz, log.json}"""
import sys, os, json, argparse, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from am3_c1_dagger import scen, train
_EXP = None
def pmap(jobs, workers, timeout=900):          # one episode can hang inside the solver (seen at 38 min, one worker at 100% CPU): time it out, score it as failed, and rebuild the pool every call so hung workers are killed
    from multiprocessing import Pool
    pool = Pool(workers, maxtasksperchild=1); hs = [pool.apply_async(run_episode, (j,)) for j in jobs]; out = []
    for j, h in zip(jobs, hs):
        try: out.append(h.get(timeout=timeout))
        except Exception: out.append(dict(id=j[0]["id"], who=j[3], ok=False, failed=["solver_hang"], abort="hang", X=np.zeros((0, 1)), Y=np.zeros((0, 1))))
    pool.terminate(); return out
def scen_bias(rng, n, tag, p_bias=0.5, boost=0.0):          # boost: fraction of scenarios forced to the fast circle (circle_T4), the path the learned controllers trace least precisely
    out = scen(rng, n, tag)
    for s in out:
        if boost and rng.random() < boost: s["path"] = "circle_T4"          # no random draw when boost is 0, so earlier test sets are reproduced
    for s in out:
        if rng.random() < p_bias:
            if s["path"].startswith("free"): s["path"] = "line"          # the bias is only observable/relevant in contact; clean free-arm scenarios stay
            imu = dict(att_bias_deg=[float(rng.uniform(-3, 3)) if rng.random() < 0.3 else 0.0, float(rng.uniform(-3, 3)) if rng.random() < 0.8 else 0.0, 0.0])
            if rng.random() < 0.3: imu["att_drift_deg_s"] = [0.0, float(rng.uniform(-0.1, 0.1)), 0.0]
            s["mismatch"] = dict(imu=imu)
    return out
def run_episode(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_learned import LearnedController
    from ocrl.am3_ctrl_n import NMPC
    from ocrl.am3_ctrl_bias import BiasEstimatingNMPC
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from am3_run import free_waypoints
    global _EXP
    s, P, beta, who = job; mm = s.get("mismatch") or {}; imu = mm.get("imu", {})
    if who == "N": c = NMPC("full")
    elif who == "teacher": c = BiasEstimatingNMPC(None, "oracle", 0.0, imu, s["seed"])
    else:
        collect = who == "collect"
        if collect and _EXP is None: _EXP = BiasEstimatingNMPC(None, "oracle", 0.0, {}, 0)
        if collect: _EXP.imu = imu
        c = LearnedController(P, _EXP if collect else None, beta, seed=s["seed"], bias=True)
    wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    ep = Episode(c, s["path"], seed=s["seed"], mismatch=mm or None, T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); m = metrics(ep); p = passes(m, CRIT); col = who == "collect"
    return dict(id=s["id"], who=who, ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], abort=str(ep.abort[1]) if ep.abort else None, X=np.array([d[0] for d in c.data]) if col else None, Y=np.array([d[1] for d in c.data]) if col else None)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("--rounds", type=int, default=12); ap.add_argument("--eps", type=int, default=64); ap.add_argument("--workers", type=int, default=8); ap.add_argument("--epochs", type=int, default=30); ap.add_argument("--wd", type=float, default=1e-4); ap.add_argument("--test-n", type=int, default=24); ap.add_argument("--p-bias", type=float, default=0.5); ap.add_argument("--boost", type=float, default=0.0); a = ap.parse_args()
    import torch; torch.set_num_threads(a.workers)
    out = os.path.join(HERE, "..", "results", "am3_ctrlC", a.tag); os.makedirs(out, exist_ok=True); rng = np.random.default_rng(7002)
    clean_dev = json.load(open(os.path.join(HERE, "..", "config", "am3_domain_dev.json")))["scenarios"]; test = [s for s in scen_bias(np.random.default_rng(8009), 4 * a.test_n, "bt", 1.0) if s["mismatch"]["imu"]["att_bias_deg"][1] or s["mismatch"]["imu"]["att_bias_deg"][0] or "att_drift_deg_s" in s["mismatch"]["imu"]][:a.test_n]
    base = {w: pmap([(s, None, 0.0, w) for s in test], a.workers) for w in ("N", "teacher")}; print("biased test: N", sum(r["ok"] for r in base["N"]), "teacher", sum(r["ok"] for r in base["teacher"]), "of", len(test), flush=True)
    X = Y = P = None; train_set = None; log = []
    for r in range(a.rounds + 1):
        t0 = time.time(); beta = 1.0 if r == 0 else max(0.0, 0.5 - 0.25 * (r - 1))
        if r == 0: S = scen_bias(rng, 2 * a.eps, "tr", a.p_bias, a.boost)
        else: S = [dict(s, seed=s["seed"] + 977 * r) for s in (train_set[i] for i in rng.integers(0, len(train_set), a.eps))]
        res = pmap([(s, P, beta, "collect") for s in S], a.workers)
        if r == 0: train_set = [s for s, x in zip(S, res) if x["ok"]]; print("teacher passes", len(train_set), "of", len(S), flush=True)
        keep = [x for x in res if len(x["X"]) and (r > 0 or x["ok"])]; Xn = np.concatenate([x["X"] for x in keep]); Yn = np.concatenate([x["Y"] for x in keep]); X = Xn if X is None else np.concatenate([X, Xn]); Y = Yn if Y is None else np.concatenate([Y, Yn]); P, loss = train(X, Y, a.epochs, torch, a.wd)
        ev_b = pmap([(s, P, 0.0, "student") for s in test], a.workers); ev_c = pmap([(s, P, 0.0, "student") for s in clean_dev], a.workers)
        log.append(dict(round=r, beta=beta, samples=len(X), loss=loss, biased_pass=sum(e["ok"] for e in ev_b), biased_n=len(ev_b), clean_pass=sum(e["ok"] for e in ev_c), clean_n=len(ev_c), biased_failed=[(e["id"], e["failed"][:3]) for e in ev_b if not e["ok"]], clean_failed=[(e["id"], e["failed"][:3]) for e in ev_c if not e["ok"]], s=time.time() - t0))
        print(json.dumps({k: v for k, v in log[-1].items() if k != "biased_failed"}), flush=True); np.savez(os.path.join(out, "model.npz"), **P); np.savez(os.path.join(out, f"model_r{r:02d}.npz"), **P); json.dump(dict(log=log, base_N=[(x["id"], x["ok"]) for x in base["N"]], base_teacher=[(x["id"], x["ok"]) for x in base["teacher"]]), open(os.path.join(out, "log.json"), "w"), indent=1)
