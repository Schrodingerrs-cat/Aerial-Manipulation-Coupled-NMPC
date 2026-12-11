"""N on heldout2_07 through the two harnesses (am3_run.run as used by the video montage vs the Episode call of am3_c2_eval) to find why they disagree."""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from multiprocessing import Pool
S = [s for s in json.load(open(os.path.join(HERE, "..", "config", "am3_domain_heldout2.json")))["scenarios"] if s["id"] == "heldout2_07"][0]
def a(_):
    from am3_run import run
    ep, m = run("harness_a", "N", S["path"], seed=S["seed"], gap0=S["gap0"], dyz=tuple(S["dyz"]), outdir=os.path.join(HERE, "..", "results", "am3_runs", "harness_a")); from ocrl.am3_task import BASE; e = np.linalg.norm(np.array([r["x"][0:3] for r in ep.rows]) - BASE, axis=1); t = np.array([r["t"] for r in ep.rows]); k = int(e.argmax()); print("t of max base error", t[k], "phase", ep.rows[k]["phase"], "first >5 mm at", t[np.argmax(e > 5e-3)] if (e > 5e-3).any() else None, flush=True); return "run()", m["base"]["max_mm"], m["attitude"]["tilt_max_deg"], m["t_end"], str(ep.abort)
def b(_):
    from am3_c2_eval import run1
    r = run1((S, "N", None)); return "c2_eval.run1", r["base_max_mm"], r["tilt_max"], None, r["abort"]
if __name__ == "__main__":
    for f in (a, b):
        with Pool(1, maxtasksperchild=1) as p: print(p.map(f, [0])[0], flush=True)
