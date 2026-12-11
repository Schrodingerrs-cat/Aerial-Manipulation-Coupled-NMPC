"""Measurement-side correction oracle: N fed the measured attitude with the TRUE bias removed (attitude bias and drift known exactly).  Reach of the measurement-side interface: if N passes, a learned estimate of the bias is a regression problem with the true bias as target.
Usage: am3_e30_oracle_debias.py OUT POOL [--seeds 3 --workers 8]; pool = scenarios with mismatch.imu (config/am3_domain_<POOL>.json); compares N (no correction) and N+oracle debias on identical conditions."""
import sys, os, json, argparse, collections, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
def run1(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_n import NMPC
    from ocrl.am3_ekf_bias import quat_mul, rotvec_quat
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    s, off, oracle = job; imu = s["mismatch"].get("imu", {})
    class Oracle(NMPC):
        def compute(self, t, xm, Fm, task):
            b = np.radians(np.array(imu.get("att_bias_deg", [0, 0, 0]), float) + np.array(imu.get("att_drift_deg_s", [0, 0, 0]), float) * t); x = xm.copy(); x[3:7] = quat_mul(xm[3:7], rotvec_quat(-b)); return super().compute(t, x, Fm, task)
    c = Oracle("full") if oracle else NMPC("full")
    ep = Episode(c, s["path"], seed=s["seed"] + off, mismatch=s["mismatch"], T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); p = passes(metrics(ep), CRIT)
    return dict(id=s["id"], oracle=oracle, off=off, ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], abort=str(ep.abort[1]) if ep.abort else None)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("pool"); ap.add_argument("--seeds", type=int, default=3); ap.add_argument("--workers", type=int, default=8); a = ap.parse_args()
    S = json.load(open(os.path.join(HERE, "..", "config", f"am3_domain_{a.pool}.json")))["scenarios"]; jobs = [(s, 1000 * k, o) for s in S for k in range(a.seeds) for o in (False, True)]
    from multiprocessing import Pool
    with Pool(a.workers) as p: res = p.map(run1, jobs, chunksize=1)
    by = collections.defaultdict(list)
    for r in res: by[(r["id"], r["oracle"])].append(r)
    for s in S: print(s["id"].ljust(28), "N %d/%d" % (sum(r["ok"] for r in by[(s["id"], False)]), a.seeds), "| debiased %d/%d" % (sum(r["ok"] for r in by[(s["id"], True)]), a.seeds), sorted({k for r in by[(s["id"], True)] for k in r["failed"]}), flush=True)
    json.dump(res, open(os.path.join(HERE, "..", "results", "am3_rl", a.out + ".json"), "w"), indent=1)
