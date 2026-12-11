"""Imitation-initialised, return-based policy search (evolution strategies, antithetic) on the output layer of the imitation controller C (c3_v6).  No critic.  The deployed network still outputs all seven commands, no NMPC at run time.
Candidate = C with output-layer parameters theta + sigma*eps / theta - sigma*eps; fitness = mean discounted training reward (am3_rl_audit_reward_traj.reward_of: tracking costs, terminal +-1, abort cost) over the SAME fresh scenario batch (same sensor-noise seeds) for every candidate.
Fresh batches every iteration (seeds 31337+iter, extended-arm heavy plus clean/free/biased for retention); the development suite (seed 777, 80 scenarios) is evaluated every --dev-every iterations and is the only selection criterion; the seed-999 suite is never touched here.
Usage: am3_rl_es.py TAG calibrate | run [--iters 16 --pairs 10 --batch 16 --sigma S --lr 1.0 --workers 16 --dev-every 4]  -> results/am3_rlC/es_TAG/{es_log.csv, theta_iterNN.npy, config.json}"""
import sys, os, json, argparse, hashlib, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
MODEL = os.path.join(HERE, "..", "results", "am3_ctrlC", "c3_v6", "model_best.npz")
def split(P): return np.r_[P["W3"].ravel(), P["b3"].ravel()].astype(np.float64)
def with_theta(P, th): Q = dict(P); n = P["W3"].size; Q["W3"] = th[:n].reshape(P["W3"].shape); Q["b3"] = th[n:].reshape(P["b3"].shape); return Q
def run(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_learned import LearnedController
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from am3_run import free_waypoints
    from am3_rl_audit_reward_traj import reward_of
    th, s = job; P = dict(np.load(MODEL)); c = LearnedController(with_theta(P, th) if th is not None else P, bias=True); wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    ep = Episode(c, s["path"], seed=s["seed"], mismatch=s.get("mismatch") or {}, T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); ok = bool(passes(metrics(ep), CRIT)["all"]); R, Rd, _ = reward_of(ep, ok)
    return Rd, ok, ep.abort is not None, np.array([r["u_cmd"] for r in ep.rows])
def suite(seed, n, mix_per_kind=None, mix=None):
    from ocrl.am3_rl_control import make_scenario
    rng = np.random.default_rng(seed); S = []
    if mix_per_kind:
        for k in range(4):
            for i in range(mix_per_kind): s = make_scenario(rng, tuple(1.0 if j == k else 0.0 for j in range(4))); s["id"] = f"k{k}_{i}"; S.append(s)
    else:
        for i in range(n): s = make_scenario(rng, mix); s["id"] = f"s{seed}_{i}"; S.append(s)
    return S
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("mode", choices=["calibrate", "run"]); ap.add_argument("--iters", type=int, default=16); ap.add_argument("--pairs", type=int, default=10); ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--sigma", type=float, default=0.02); ap.add_argument("--lr", type=float, default=1.0); ap.add_argument("--workers", type=int, default=16); ap.add_argument("--dev-every", type=int, default=4); a = ap.parse_args()
    from multiprocessing import Pool
    P = dict(np.load(MODEL)); th0 = split(P); out = os.path.join(HERE, "..", "results", "am3_rlC", f"es_{a.tag}"); os.makedirs(out, exist_ok=True); pool = Pool(a.workers, maxtasksperchild=1)
    if a.mode == "calibrate":          # command change (physical units) and return change of random output-layer perturbations of several sizes
        S = suite(5, 0, mix_per_kind=1)[:4]; base = pool.map(run, [(None, s) for s in S], chunksize=1); rng = np.random.default_rng(0); eps = [rng.standard_normal(th0.size) for _ in range(3)]
        for sg in (0.005, 0.01, 0.02, 0.05, 0.1):
            res = pool.map(run, [(th0 + sg * e, s) for e in eps for s in S], chunksize=1); d, okc, ab = [], 0, 0
            for i, (Rd, ok, abort, U) in enumerate(res): b = base[i % len(S)]; n = min(len(U), len(b[3])); d.append(np.sqrt(((U[:n] - b[3][:n]) ** 2).mean(0))); okc += ok; ab += abort
            print(f"sigma {sg}: rms command change per channel (rotors rad/s, torques Nm) {np.round(np.mean(d, 0), 4).tolist()}  success {okc}/{len(res)} (base {sum(b[1] for b in base)}/{len(S)})  aborts {ab}  mean |return change| {np.mean([abs(r[0] - base[i % len(S)][0]) for i, r in enumerate(res)]):.4f}", flush=True)
        sys.exit()
    json.dump(dict(vars(a), sha256={f: hashlib.sha256(open(os.path.join(HERE, f), "rb").read()).hexdigest() for f in ("am3_rl_es.py", "am3_rl_audit_reward_traj.py")}, model_sha256=hashlib.sha256(open(MODEL, "rb").read()).hexdigest()), open(os.path.join(out, "config.json"), "w"), indent=1)
    dev = suite(777, 0, mix_per_kind=20); kind = np.array([int(s["id"][1]) for s in dev]); dev0 = pool.map(run, [(None, s) for s in dev], chunksize=1); Cd = np.array([r[0] for r in dev0]); Cok = np.array([r[1] for r in dev0])
    print("development suite, C:", [int(Cok[kind == k].sum()) for k in range(4)], flush=True); log = open(os.path.join(out, "es_log.csv"), "w"); log.write("iter,episodes,center_minus_C_mean,center_better,center_worse,fitness_mean,fitness_std,theta_step_norm\n"); th = th0.copy(); episodes = 0; rng = np.random.default_rng(1234)
    for it in range(a.iters):
        B = suite(31337 + it, a.batch, mix=(0.2, 0.1, 0.45, 0.25)); E = rng.standard_normal((a.pairs, th.size)); cands = [None, th] + [th + a.sigma * e for e in E] + [th - a.sigma * e for e in E]
        res = pool.map(run, [(c if c is not None else None, s) for c in cands for s in B], chunksize=1); episodes += len(res); F = np.array([np.mean([res[i * len(B) + j][0] for j in range(len(B))]) for i in range(len(cands))]); Cb = np.array([res[j][0] for j in range(len(B))]); cen = np.array([res[len(B) + j][0] for j in range(len(B))])
        Fp, Fm = F[2:2 + a.pairs], F[2 + a.pairs:]; sd = F[2:].std() + 1e-12; g = ((Fp - Fm) / (2 * sd)) @ E / a.pairs; step = a.lr * a.sigma * g; th = th + step
        log.write(f"{it},{episodes},{(cen - Cb).mean():.4f},{int((cen - Cb > 1e-3).sum())},{int((cen - Cb < -1e-3).sum())},{F[2:].mean():.4f},{sd:.4f},{np.linalg.norm(step):.4f}\n"); log.flush(); np.save(os.path.join(out, f"theta_iter{it:02d}.npy"), th)
        print(f"iter {it}: center(before step) minus C on the fresh batch {(cen - Cb).mean():+.4f} (better {int((cen - Cb > 1e-3).sum())}, worse {int((cen - Cb < -1e-3).sum())}); candidates mean {F[2:].mean():+.4f} std {sd:.4f}; step norm {np.linalg.norm(step):.4f}", flush=True)
        if (it + 1) % a.dev_every == 0 or it == a.iters - 1:
            r = pool.map(run, [(th, s) for s in dev], chunksize=1); episodes += len(r); D = np.array([x[0] for x in r]); ok = np.array([x[1] for x in r]); d = D - Cd
            print(f"  DEV after iter {it}: success by kind {[int(ok[kind == k].sum()) for k in range(4)]} (C {[int(Cok[kind == k].sum()) for k in range(4)]}); paired return diff by kind {[round(float(d[kind == k].mean()), 4) for k in range(4)]}; better/worse {int((d > 1e-3).sum())}/{int((d < -1e-3).sum())}; lost {[dev[i]['id'] for i in range(len(dev)) if Cok[i] and not ok[i]]} recovered {[dev[i]['id'] for i in range(len(dev)) if ok[i] and not Cok[i]]}", flush=True)
