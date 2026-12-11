"""Track B: learn the attitude-bias estimator (DAgger from the oracle) and evaluate N + learned correction against N and N + oracle debias on identical random held-out conditions.
Scenarios: random path family, random start (gap0, dyz), attitude bias on each axis with prob 0.5 (roll/pitch U(-3,3) deg, yaw U(-5,5)), pitch drift with prob 0.3 (U(-0.1,0.1) deg/s).
Usage: am3_b1_bias.py TAG [--rounds 8 --eps 64 --workers 16] -> results/am3_biasB/TAG/{model.npz, log.json}"""
import sys, os, json, argparse, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
PATHS = ("line", "line_fast", "line_T1", "circle", "circle_T4", "rounded_triangle", "rounded_triangle_T5")
def scen(rng, n, tag, pitch_only=False):          # pitch_only: roll/yaw bias are unobservable with a normal-force sensor on a flat wall (b1_v1 estimation error), so not a failure family
    out = []
    for i in range(n):
        imu = {}; b = [0.0, float(rng.uniform(-3, 3)) if rng.random() < 0.8 else 0.0, 0.0] if pitch_only else [float(rng.uniform(-3, 3)) if rng.random() < 0.5 else 0.0, float(rng.uniform(-3, 3)) if rng.random() < 0.5 else 0.0, float(rng.uniform(-5, 5)) if rng.random() < 0.5 else 0.0]
        if any(b): imu["att_bias_deg"] = b
        if rng.random() < 0.3: imu["att_drift_deg_s"] = [0.0, float(rng.uniform(-0.1, 0.1)), 0.0]
        out.append(dict(id=f"{tag}_{i}", path=PATHS[i % len(PATHS)], seed=int(rng.integers(1, 10 ** 6)), gap0=float(rng.uniform(0.05, 0.08)), dyz=[float(rng.uniform(-0.01, 0.01)), float(rng.uniform(-0.01, 0.01))], mismatch=dict(imu=imu) if imu else {}))
    return out
def run_episode(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_n import NMPC
    from ocrl.am3_ctrl_bias import BiasEstimatingNMPC
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    s, mode, P, beta = job; imu = s["mismatch"].get("imu", {}); c = NMPC("full") if mode == "N" else BiasEstimatingNMPC(P, mode, beta, imu, s["seed"])
    ep = Episode(c, s["path"], seed=s["seed"], mismatch=s["mismatch"], T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); p = passes(metrics(ep), CRIT); est = mode in ("est", "oracle")
    return dict(id=s["id"], mode=mode, ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], abort=str(ep.abort[1]) if ep.abort else None, X=np.array([d[0] for d in c.data]) if est else None, Y=np.array([d[1] for d in c.data]) if est else None,
                err=np.abs(np.array(c.err)).mean(0).tolist() if est and len(c.err) else None, b=np.abs(np.array(s["mismatch"].get("imu", {}).get("att_bias_deg", [0, 0, 0]))).tolist())
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("--rounds", type=int, default=8); ap.add_argument("--eps", type=int, default=64); ap.add_argument("--workers", type=int, default=16); ap.add_argument("--epochs", type=int, default=30); ap.add_argument("--test-n", type=int, default=42); ap.add_argument("--pitch-only", action="store_true"); ap.add_argument("--wd", type=float, default=0.0); a = ap.parse_args()
    import torch; torch.set_num_threads(a.workers); from multiprocessing import Pool; from am3_c1_dagger import train
    out = os.path.join(HERE, "..", "results", "am3_biasB", a.tag); os.makedirs(out, exist_ok=True); rng = np.random.default_rng(9009); test = scen(np.random.default_rng(8008), a.test_n, "te", a.pitch_only); pool = Pool(a.workers, maxtasksperchild=1); X = Y = P = None; log = []
    base = {m: pool.map(run_episode, [(s, m, None, 0.0) for s in test], chunksize=1) for m in ("N", "oracle")}; print("held-out: N", sum(r["ok"] for r in base["N"]), "oracle", sum(r["ok"] for r in base["oracle"]), "of", len(test), flush=True)
    for r in range(a.rounds + 1):
        t0 = time.time(); beta = 1.0 if r == 0 else max(0.0, 0.5 - 0.25 * (r - 1)); res = pool.map(run_episode, [(s, "est" if r else "oracle", P, beta) for s in scen(rng, a.eps, f"r{r}", a.pitch_only)], chunksize=1)
        Xn = np.concatenate([x["X"] for x in res]); Yn = np.concatenate([x["Y"] for x in res]); X = Xn if X is None else np.concatenate([X, Xn]); Y = Yn if Y is None else np.concatenate([Y, Yn]); P, loss = train(X, Y, a.epochs, torch, a.wd)
        ev = pool.map(run_episode, [(s, "est", P, 0.0) for s in test], chunksize=1); E = np.array([e["err"] for e in ev if e["err"]]); Bt = np.array([e["b"] for e in ev if e["err"]])
        log.append(dict(round=r, beta=beta, samples=len(X), loss=loss, test_pass=sum(e["ok"] for e in ev), test_n=len(ev), est_err_deg_mean=E.mean(0).tolist(), true_abs_bias_mean=Bt.mean(0).tolist(), failed=[(e["id"], e["failed"][:3]) for e in ev if not e["ok"]], s=time.time() - t0))
        print(json.dumps({k: v for k, v in log[-1].items() if k != "failed"}), flush=True); np.savez(os.path.join(out, "model.npz"), **P); json.dump(dict(log=log, base_N=[(x["id"], x["ok"]) for x in base["N"]], base_oracle=[(x["id"], x["ok"]) for x in base["oracle"]]), open(os.path.join(out, "log.json"), "w"), indent=1)
