"""Diagnostic (privileged, never a deployed input): can ANY constant two-channel correction d = (F_hat_n, tau_pitch) within D_MAX make N pass the payload scenarios?  Per scenario a 7 x 7 grid of constant d over [-D_MAX, D_MAX] on the same N, same noise seed.
Reports per scenario: pass at d = 0, number of passing grid points, best grid point, and the failing criteria at the best point.  Many passes -> the span can represent the error (D/L failing is estimation/learning); none -> span inadequate (representation limit).
Usage: am3_oracle_span.py [--pool FILE] [--only VALIDATION_JSON --classes candidate,limit] [--families payload] [--n 0 (=all)] [--grid 5] [--out NAME] [--workers 16]"""
import sys, os, json, argparse, collections, itertools, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
def run(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_corr import CorrectedNMPC
    from ocrl.am3_rl import ExternalCorrector, CRIT
    from ocrl.am3_nmpc import D_MAX
    from ocrl.am3_eval import metrics, passes
    s, ga, gb = job; ext = ExternalCorrector(); ext.next_d = np.array([ga, gb]) * D_MAX; ctrl = CorrectedNMPC(ext, "oracle")
    ep = Episode(ctrl, s["path"], seed=s["seed"], mismatch=s["mismatch"], T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); ctrl_ok = passes(metrics(ep), CRIT)
    return dict(id=s["id"], g=[ga, gb], ok=bool(ctrl_ok["all"]), failed=[k for k, v in ctrl_ok.items() if not v and k != "all"], abort=ep.abort[1] if ep.abort else None)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--pool", default="am3_domain_mm_train.json"); ap.add_argument("--only", default=""); ap.add_argument("--classes", default="candidate,limit"); ap.add_argument("--families", default="payload"); ap.add_argument("--n", type=int, default=0); ap.add_argument("--grid", type=int, default=5); ap.add_argument("--out", default="oracle_span"); ap.add_argument("--workers", type=int, default=16); a = ap.parse_args()
    sc = [s for s in json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", a.pool)))["scenarios"] if s["family"] in a.families.split(",")]
    if a.only: cls = {o["id"]: o["cls"] for o in json.load(open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", a.only + ".json")))}; sc = [s for s in sc if cls.get(s["id"]) in a.classes.split(",")]
    sc = sc[:a.n] if a.n else sc; G = np.linspace(-1, 1, a.grid)
    jobs = [(s, float(ga), float(gb)) for s in sc for ga, gb in itertools.product(G, G)]
    with Pool(a.workers) as p: res = p.map(run, jobs, chunksize=1)
    json.dump(res, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", a.out + ".json"), "w"), indent=1)
    print("scenarios", len(sc), "with >= 1 passing constant correction:", sum(any(x["ok"] for x in res if x["id"] == s["id"]) for s in sc))
    for s in sc:
        r = [x for x in res if x["id"] == s["id"]]; z = [x for x in r if x["g"] == [0.0, 0.0]][0]; okp = [x["g"] for x in r if x["ok"]]
        print(s["id"], s["path"], f"{s['mismatch'].get('payload', {}).get('kg', '-')} kg", "d=0:", "pass" if z["ok"] else "FAIL", "| passing grid points:", f"{len(okp)}/{a.grid ** 2}", "e.g.", okp[:2], "| failed@0:", z["failed"][:3], z["abort"] and z["abort"][:25])
