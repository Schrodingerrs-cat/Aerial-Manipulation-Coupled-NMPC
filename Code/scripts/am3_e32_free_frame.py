"""Audit check: do free-arm results depend on the waypoint frame?  free_waypoints(kind, gap0=0.06) builds waypoints at the default start gap; harnesses called it without the scenario gap0.
Runs N and C on every free-arm scenario of the dev/val/heldout lists twice: (a) default frame (as in all earlier harnesses), (b) frame at the scenario's own gap0.  Prints pass/fail, base_max and gap0."""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
def run1(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from am3_run import make_ctrl, free_waypoints
    s, who, frame = job; c = make_ctrl("N" if who == "N" else "C:results/am3_ctrlC/c1_v1/model.npz")
    wp, seg = free_waypoints(s["path"], s["gap0"] if frame == "own" else 0.06)
    ep = Episode(c, s["path"], seed=s["seed"], T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); m = metrics(ep); p = passes(m, CRIT)
    return s["id"], who, frame, round(s["gap0"], 4), bool(p["all"]), round(m["base"]["max_mm"], 1), round(m["attitude"]["tilt_max_deg"], 1)
if __name__ == "__main__":
    S = [s for f in ("dev", "val", "heldout2") for s in json.load(open(os.path.join(HERE, "..", "config", f"am3_domain_{f}.json")))["scenarios"] if s["path"].startswith("free")]
    jobs = [(s, w, fr) for s in S for w in ("N", "C") for fr in ("default", "own")]
    from multiprocessing import Pool
    with Pool(8, maxtasksperchild=1) as p: res = p.map(run1, jobs, chunksize=1)
    for r in sorted(res): print(r)
