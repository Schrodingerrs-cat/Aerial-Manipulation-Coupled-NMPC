"""Track C: learn the controller (imitate the coupled NMPC N with DAgger), gate = pass the scenarios N passes.
Round 0: N drives (expert data).  Round r: the learner drives with expert-mixing beta_r, N labels every visited state; data aggregated; the network is retrained; learner-only evaluation on the development list.
Usage: am3_c1_dagger.py TAG [--rounds 12 --eps 64 --workers 16] -> results/am3_ctrlC/TAG/{model.npz, log.json, data.npz}"""
import sys, os, json, argparse, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
PATHS = ("line", "line_fast", "line_T1", "circle", "circle_T4", "rounded_triangle", "rounded_triangle_T5", "free")
_EXP = None
def scen(rng, n, tag):          # 3/4 the eight standard path families, 1/4 free-arm motions with random amplitude/speed (any-trajectory coverage)
    out = []
    for i in range(n):
        path = PATHS[i % len(PATHS)] if i % 4 else (f"free_osc{rng.uniform(0.02, 0.07):.3f}_T{rng.uniform(0.4, 1.0):.2f}" if rng.random() < 0.5 else f"free_s{rng.uniform(0.7, 1.5):.2f}_T{rng.uniform(0.7, 1.2):.2f}")
        out.append(dict(id=f"{tag}_{i}", path=path, seed=int(rng.integers(1, 10 ** 6)), gap0=float(rng.uniform(0.05, 0.08)), dyz=[float(rng.uniform(-0.01, 0.01)), float(rng.uniform(-0.01, 0.01))]))
    return out
def run_episode(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_learned import LearnedController
    from ocrl.am3_ctrl_n import NMPC
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from am3_run import free_waypoints
    global _EXP
    s, P, beta, collect = job
    if collect and _EXP is None: _EXP = NMPC("full")
    c = LearnedController(P, _EXP if collect else None, beta, seed=s["seed"]); wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    ep = Episode(c, s["path"], seed=s["seed"], T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); m = metrics(ep); p = passes(m, CRIT)
    return dict(id=s["id"], path=s["path"], ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], abort=str(ep.abort[1]) if ep.abort else None,
                X=np.array([d[0] for d in c.data]) if collect else None, Y=np.array([d[1] for d in c.data]) if collect else None)
def train(X, Y, epochs, torch, wd=0.0):
    xm, xs = X.mean(0), np.maximum(X.std(0), 1e-3); ym, ys = Y.mean(0), Y.std(0) + 1e-6; Xt = torch.tensor(np.clip((X - xm) / xs, -10, 10), dtype=torch.float32); Yt = torch.tensor((Y - ym) / ys, dtype=torch.float32)
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 256), torch.nn.SiLU(), torch.nn.Linear(256, 256), torch.nn.SiLU(), torch.nn.Linear(256, 256), torch.nn.SiLU(), torch.nn.Linear(256, Y.shape[1]))
    opt = torch.optim.Adam(net.parameters(), 1e-3, weight_decay=wd); sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    for ep in range(epochs):
        perm = torch.randperm(len(Xt)); tot = 0
        for i in range(0, len(Xt), 1024):
            b = perm[i:i + 1024]; loss = ((net(Xt[b]) - Yt[b]) ** 2).mean(); opt.zero_grad(); loss.backward(); opt.step(); tot += loss.item() * len(b)
        sched.step()
    P = dict(n=4, xm=xm, xs=xs, ym=ym, ys=ys)
    for i, l in enumerate([m for m in net if isinstance(m, torch.nn.Linear)]): P[f"W{i}"] = l.weight.detach().numpy().T.copy(); P[f"b{i}"] = l.bias.detach().numpy().copy()
    return P, tot / len(Xt)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("--rounds", type=int, default=12); ap.add_argument("--eps", type=int, default=64); ap.add_argument("--workers", type=int, default=16); ap.add_argument("--epochs", type=int, default=30); ap.add_argument("--dev-n", type=int, default=16); a = ap.parse_args()
    import torch; torch.set_num_threads(a.workers); from multiprocessing import Pool
    out = os.path.join(HERE, "..", "results", "am3_ctrlC", a.tag); os.makedirs(out, exist_ok=True); rng = np.random.default_rng(7001); dev = json.load(open(os.path.join(HERE, "..", "config", "am3_domain_dev.json")))["scenarios"][:a.dev_n]
    X, Y, P, log = None, None, None, []; pool = Pool(a.workers, maxtasksperchild=1)          # fresh process per episode: free-arm task setup patches module state
    train_set = None
    for r in range(a.rounds + 1):
        t0 = time.time(); beta = 1.0 if r == 0 else max(0.0, 0.5 - 0.25 * (r - 1))
        if r == 0: S = scen(rng, 2 * a.eps, "tr")
        else: S = [dict(s, seed=s["seed"] + 977 * r) for s in (train_set[i] for i in rng.integers(0, len(train_set), a.eps))]
        res = pool.map(run_episode, [(s, P, beta, True) for s in S], chunksize=1)
        if r == 0: train_set = [s for s, x in zip(S, res) if x["ok"]]; print("expert passes", len(train_set), "of", len(S), flush=True); json.dump(train_set, open(os.path.join(out, "train_set.json"), "w"))          # only scenarios N itself passes are imitated
        keep = [x for x in res if len(x["X"]) and (r > 0 or x["ok"])]; Xn = np.concatenate([x["X"] for x in keep]); Yn = np.concatenate([x["Y"] for x in keep])
        X = Xn if X is None else np.concatenate([X, Xn]); Y = Yn if Y is None else np.concatenate([Y, Yn]); P, loss = train(X, Y, a.epochs, torch)
        ev = pool.map(run_episode, [(s, P, 0.0, False) for s in dev], chunksize=1); npass = sum(e["ok"] for e in ev)
        log.append(dict(round=r, beta=beta, samples=len(X), loss=loss, collect_pass=sum(x["ok"] for x in res), collect_n=len(res), dev_pass=npass, dev_n=len(dev), dev_failed=[(e["id"], e["failed"][:3], e["abort"]) for e in ev if not e["ok"]], s=time.time() - t0))
        print(json.dumps({k: v for k, v in log[-1].items() if k != "dev_failed"}), flush=True); np.savez(os.path.join(out, "model.npz"), **P); json.dump(log, open(os.path.join(out, "log.json"), "w"), indent=1)
    np.savez_compressed(os.path.join(out, "data.npz"), X=X, Y=Y)
