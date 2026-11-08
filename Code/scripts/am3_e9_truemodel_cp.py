"""True-model positive controls for contact and propulsion mismatch (user decision 7 Nov 2026), diagnostic only, versioned predictor change (AMPred3 contact k/c/mu, kf_scale, tau_scale from the scenario's mismatch via truth_kwargs).
Per scenario: nominal N vs true-model N on the identical plant, initial state and noise seed; acceptance v2 flags.  Usage: am3_e9_truemodel_cp.py ID[,ID...] [--workers 14] -> results/am3_rl/e9_truemodel_cp.json"""
import sys, os, json, argparse
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
def run(job):
    from ocrl.am3_ctrl_n import NMPC
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    s, tm = job; ep = Episode(NMPC(truth=s["mismatch"] if tm else None, name="N_true" if tm else "N"), s["path"], seed=s["seed"], mismatch=s["mismatch"], T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); m = metrics(ep); p = passes(m, CRIT)
    return dict(id=s["id"], family=s["family"], path=s["path"], mismatch=s["mismatch"], true_model=tm, ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], track_rms=m.get("trace", {}).get("track_rms_mm"), base_max=m["base"]["max_mm"], contact_fraction=m["contact"]["valid_fraction"], abort=ep.abort[1] if ep.abort else None)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("ids"); ap.add_argument("--workers", type=int, default=14); a = ap.parse_args()
    sc = {x["id"]: x for x in json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_mm_train.json")))["scenarios"]}
    with Pool(a.workers) as p: res = p.map(run, [(sc[i], tm) for i in a.ids.split(",") for tm in (False, True)], chunksize=1)
    json.dump(res, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e9_truemodel_cp.json"), "w"), indent=1)
    for r in res: print(r["id"], r["family"], r["path"], "TRUE" if r["true_model"] else "nom ", "PASS" if r["ok"] else "FAIL", f"track {r['track_rms']} base {r['base_max']:.1f}", r["abort"] or "", r["failed"][:4], json.dumps(r["mismatch"]))
