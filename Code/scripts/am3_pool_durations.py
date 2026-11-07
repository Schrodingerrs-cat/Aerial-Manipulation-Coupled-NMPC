"""Task completion time of N (no correction) over a sample of the training pool: one scenario per (family, path) pair.  Usage: am3_pool_durations.py [--per 1] -> results/am3_rl/pool_durations.json"""
import sys, os, json, argparse, collections, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
from am3_run import make_ctrl
from ocrl.am3_episode import Episode, initial_state
ap = argparse.ArgumentParser(); ap.add_argument("--per", type=int, default=1); a = ap.parse_args()
sc = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_mm_train.json")))["scenarios"]; seen = collections.Counter(); out = []
for s in sc:
    key = (s["family"], s["path"])
    if seen[key] >= a.per: continue
    seen[key] += 1; ep = Episode(make_ctrl("N"), s["path"], seed=s["seed"], mismatch=s["mismatch"], T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run()
    r = dict(id=s["id"], family=s["family"], path=s["path"], done=ep.task.phase == "done", t_done=getattr(ep.task, "t_done", None), t_end=ep.rows[-1]["t"], abort=ep.abort, failed=ep.task.failed); out.append(r); print(r, flush=True)
os.makedirs(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl"), exist_ok=True); json.dump(out, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "pool_durations.json"), "w"), indent=1, default=str)
