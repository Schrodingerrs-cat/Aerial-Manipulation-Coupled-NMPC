"""Reward-flow grid: what do the sparse and shaped rewards say about simple fixed policies?  Policies: zero (= N), constant action +-0.3 / +-1 on each correction channel, Gaussian noise sigma 0.1 / 0.3 / 1 (what an untrained SAC emits).
Scenarios: nominal line (no mismatch), 6 targets and 6 retention scenarios of pool v2.  Per episode: success, length, abort, sum of each normalised cost component, terminal reward, discounted return at several horizons T_discount (sparse and shaped).
Output results/am3_rl/reward_grid.json and a summary table.  Usage: am3_reward_grid.py [--workers 16]"""
import sys, os, json, argparse, collections, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
POLS = [("zero", None, 0)] + [(f"const{c}{s:+.1f}", c, s) for c in (0, 1) for s in (-1.0, -0.3, 0.3, 1.0)] + [(f"noise{sg}", "noise", sg) for sg in (0.1, 0.3, 1.0)]
TD = (5, 10, 30, 100)
REWARD = os.environ.get("OCRL_REWARD", "shaped")          # shaped | ordered
def run(job):
    from ocrl.am3_rl import CorrectionEnv
    sc, (name, kind, par), rep = job; env = CorrectionEnv(seed=rep, pool=[sc], reward=REWARD); rng = np.random.default_rng(rep + 1); o, _ = env.reset(); rs = []; done = False
    while not done:
        a = np.zeros(2) if kind is None else rng.normal(0, par, 2) if kind == "noise" else (np.eye(2)[kind] * par)
        o, r, te, tr, info = env.step(a); rs.append(r); done = te or tr
    rs = np.array(rs); term = float(rs[-1]) if (te) else 0.0; ok = bool(info["success"]); n = len(rs); out = dict(scenario=sc["id"], role=sc.get("role", "nominal"), family=sc["family"], policy=name, rep=rep, ok=ok, steps=n, abort=env.ep.abort[1] if env.ep.abort else None,
        comp={k[5:]: float(v) for k, v in info.items() if k.startswith("comp_")}, terminal=1.0 if ok else -1.0 if te else 0.0)
    for T in TD: g = np.exp(-0.02 / T); w = g ** np.arange(n); out[f"G_shaped_{T}"] = float((w * rs).sum()); out[f"G_sparse_{T}"] = float(g ** (n - 1) * out["terminal"])
    return out
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=16); ap.add_argument("--reps", type=int, default=2); a = ap.parse_args()
    C = os.path.join(os.path.dirname(__file__), "..", "config"); pool = json.load(open(os.path.join(C, os.environ.get("OCRL_POOL", "am3_domain_mm_train_v2.json"))))["scenarios"]
    sc = [dict(id="nominal_line", family="none", path="line", seed=7, gap0=0.06, dyz=[0.0, 0.0], mismatch={})] + [s for r in ("target", "retention") for s in [x for x in pool if x["role"].startswith(r)][:6]]
    jobs = [(s, p, rep) for s in sc for p in POLS for rep in range(a.reps if p[1] == "noise" else 1)]
    with Pool(a.workers) as p: res = p.map(run, jobs, chunksize=1)
    json.dump(res, open(os.path.join(C, "..", "results", "am3_rl", f"reward_grid_{REWARD}.json" if REWARD != "shaped" else "reward_grid.json"), "w"), indent=1)
    by = collections.defaultdict(list)
    for r in res: by[(r["role"], r["policy"])].append(r)
    print(f"{'role':10s} {'policy':14s} n  succ  len  | cost sums: base  pad  loss force tilt effort | G_shaped T=5/30/100 | G_sparse T=30")
    for (role, pol), L in sorted(by.items()):
        m = lambda f: np.mean([f(r) for r in L]); c = lambda k: m(lambda r: r["comp"].get(k, 0.0))
        print(f"{role:10s} {pol:14s} {len(L)}  {m(lambda r: r['ok']):.2f} {m(lambda r: r['steps']):5.0f} | {c('base'):.2f} {c('pad'):.2f} {c('loss'):.2f} {c('force'):.2f} {c('tilt'):.2f} {c('effort'):.2f} | {m(lambda r: r['G_shaped_5']):+.2f} {m(lambda r: r['G_shaped_30']):+.2f} {m(lambda r: r['G_shaped_100']):+.2f} | {m(lambda r: r['G_sparse_30']):+.3f}")
