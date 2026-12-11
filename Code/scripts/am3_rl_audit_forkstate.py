"""Audit of the J(theta=1) discrepancy between two jobs (+0.278 vs +0.250 on the same scenario list).  Hypothesis: workers forked from a main process that has already set up a free-arm scenario (module-level task state is patched by free_waypoints / the RL environment) inherit that state.
A: evaluate theta = 1 (deterministic) on the 24 scenarios (seed 31337, clean wall + free arm in range) with a Pool forked from a CLEAN main process.  B: the same after the main process has created a ControlEnv and reset it on a free-arm scenario.  Prints scenario ids/kinds, per-scenario returns, the max difference, the task-state values, and hashes of scenario lists, model and code.
Usage: am3_rl_audit_forkstate.py TAG"""
import sys, os, hashlib, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from multiprocessing import Pool
from am3_rl_es import suite
from am3_rl_scalar_landscape import job, MODEL
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
S = suite(31337, 24, mix=(0.5, 0.5, 0.0, 0.0)); print("scenario list hash", hashlib.sha256(json.dumps([[s["id"], s["path"], s["seed"], round(s["gap0"], 9), [round(x, 9) for x in s["dyz"]]] for s in S]).encode()).hexdigest()[:12], "| model", sha(MODEL), "| code", {f: sha(os.path.join(HERE, f)) for f in ("am3_rl_scalar_landscape.py", "am3_rl_scalar_step.py", "am3_rl_es.py")}, flush=True)
def evaluate():
    with Pool(8, maxtasksperchild=1) as p: return np.array([r[0] for r in p.map(job, [("det", s, 1.0, 0) for s in S], chunksize=1)])
from ocrl.am3_task import TASK; print("main-process task state before:", {k: TASK[k] for k in ("hover_s",) if k in TASK}, flush=True)
A = evaluate()
from ocrl.am3_rl_control import ControlEnv; env = ControlEnv(MODEL, sampler=lambda rng: [s for s in S if s["path"].startswith("free")][0]); env.reset(seed=0); env.step(np.zeros(7))
print("main-process task state after creating a free-arm ControlEnv:", {k: TASK[k] for k in ("hover_s",) if k in TASK}, flush=True)
B = evaluate(); d = B - A; kinds = ["free" if s["path"].startswith("free") else "wall" for s in S]
print(f"A (clean fork) mean {A.mean():+.4f}   B (fork after free-arm setup) mean {B.mean():+.4f}   max |difference| {np.abs(d).max():.4f}")
for s, k, a, b in zip(S, kinds, A, B): print(f"  {s['id']:12s} {k}  A {a:+.4f}  B {b:+.4f}  diff {b - a:+.4f}")
