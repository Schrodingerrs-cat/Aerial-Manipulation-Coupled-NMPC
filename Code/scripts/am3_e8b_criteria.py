"""Audit gate S5 follow-up (2026-11-06): failing acceptance criteria of the best time-varying schedules found by am3_e8_tv_oracle.py (full episodes), for the scenarios whose full run did not pass.  Usage: am3_e8b_criteria.py"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
from multiprocessing import Pool
def run(r):
    from am3_e8_tv_oracle import episode
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    sc = {x["id"]: x for x in json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_mm_train.json")))["scenarios"]}[r["id"]]
    ep = episode(sc, np.array(r["best_levels"]).ravel(), 40.0); m = metrics(ep); p = passes(m, CRIT)
    return dict(id=r["id"], failed=[k for k, v in p.items() if not v and k != "all"], track_rms_mm=m.get("trace", {}).get("track_rms_mm"), coverage=m.get("trace", {}).get("coverage_5mm"), endpoint_mm=m.get("trace", {}).get("endpoint_err_mm"), base_max=m["base"]["max_mm"], contact_fraction=m["contact"]["valid_fraction"], abort=ep.abort[1] if ep.abort else None)
if __name__ == "__main__":
    d = [r for r in json.load(open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e8_tv_oracle.json"))) if not r["best_full_episode"]["ok"]]
    with Pool(len(d)) as p: res = p.map(run, d)
    json.dump(res, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e8b_criteria.json"), "w"), indent=1)
    for r in res: print(json.dumps(r))
