"""Curved structure (proposal application: tanks, pipes, chimneys), nominal N (user decision 20 Nov 2026).  The plant wall becomes a convex vertical cylinder of radius R (nearest line = the flat wall plane, so the nominal start geometry is unchanged); N still assumes a flat wall.
Along a path of lateral half-width w the surface recedes by about w^2/(2R): R = 0.3 / 0.5 / 1.0 / 2.0 m.  Runs the shape set of config/am3_task_v1_shapes.json (run with OCRL_TASK_CONFIG=am3_task_v1_shapes.json) flat and curved, 2 noise seeds.
Outcome classes as in am3_e18_credible_sweep.py.  Usage: am3_e21_curved_wall.py [--workers 16] -> results/am3_rl/e21_curved_wall.json"""
import sys, os, json, argparse, collections
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
from am3_e18_credible_sweep import run
RS = (None, 2.0, 1.0, 0.5, 0.3)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=16); a = ap.parse_args()
    from ocrl.am3_task import TASK
    paths = sorted(TASK["paths"]); jobs = [(p, ({} if R is None else dict(wall_radius_m=R)), sd, "flat" if R is None else f"R{R}") for p in paths for R in RS for sd in (0, 1000)]
    with Pool(a.workers) as pool: res = pool.map(run, jobs, chunksize=1)
    json.dump(res, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e21_curved_wall.json"), "w"), indent=1)
    print("path | radius: classes over 2 seeds (HARD / COLLISION / TOL / PASS) | first failed criteria | peak force | contact fraction | track RMS")
    for p in paths:
        for R in RS:
            tag = "flat" if R is None else f"R{R}"; rr = [r for r in res if r["path"] == p and r["tag"] == tag]; c = collections.Counter(r["klass"] for r in rr)
            print(f"  {p:20s} {tag:6s} H{c['HARD']} C{c['COLLISION']} T{c['TOL']} P{c['PASS']} | {rr[0]['failed'][:3]} | F {max(r['peak_F'] for r in rr):.2f} | cf {min(r['contact_fraction'] for r in rr):.2f} | rms {max(r['track_rms'] or 0 for r in rr):.1f} | {rr[0]['abort'] or ''}")
