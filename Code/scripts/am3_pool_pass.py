"""Evaluator pass rate of N (no correction) on a stratified sample of the training pool, by family and path, with the failing criteria.  Usage: [OCRL_D_SCALE=2] am3_pool_pass.py [--ctrl N|D] [--families payload,contact] [--per 4] [--workers 8] [--out pool_pass] -> results/am3_rl/<out>.json"""
import sys, os, json, argparse, collections, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
CTRL = "N"
def _init(c):
    global CTRL; CTRL = c
def run(s):
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    ep = Episode(make_ctrl(CTRL), s["path"], seed=s["seed"], mismatch=s["mismatch"], T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); p = passes(metrics(ep), CRIT)
    return dict(id=s["id"], family=s["family"], path=s["path"], ok=p["all"], failed=[k for k, v in p.items() if not v and k != "all"], abort=ep.abort[1] if ep.abort else None)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--per", type=int, default=4); ap.add_argument("--workers", type=int, default=8); ap.add_argument("--ctrl", default="N"); ap.add_argument("--families", default=""); ap.add_argument("--out", default="pool_pass"); a = ap.parse_args(); CTRL = a.ctrl
    sc = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_mm_train.json")))["scenarios"]; seen = collections.Counter(); pick = []
    for s in sc:
        k = (s["family"], s["path"])
        if a.families and s["family"] not in a.families.split(","): continue
        if seen[k] < a.per: seen[k] += 1; pick.append(s)
    with Pool(a.workers, initializer=_init, initargs=(a.ctrl,)) as p: res = p.map(run, pick, chunksize=1)
    by = collections.defaultdict(list)
    for r in res: by[r["family"]].append(r["ok"])
    print({f: f"{sum(v)}/{len(v)}" for f, v in by.items()}, "total", f"{sum(r['ok'] for r in res)}/{len(res)}"); print(collections.Counter(k for r in res for k in r["failed"]))
    json.dump(res, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", a.out + ".json"), "w"), indent=1)
