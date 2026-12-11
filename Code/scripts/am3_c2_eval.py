"""Track C evaluation: N and the learned controller C on the same scenarios (identical start, seed, noise, acceptance v2), per-scenario metrics and pass/fail.
Usage: am3_c2_eval.py OUT MODEL.npz POOL [POOL ...] [--workers 8]   (POOL = config/am3_domain_<POOL>.json) -> results/am3_ctrlC/OUT.json"""
import sys, os, json, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
def run1(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_learned import LearnedController
    from ocrl.am3_ctrl_n import NMPC
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from am3_run import free_waypoints
    s, who, model = job; c = NMPC("full") if who == "N" else LearnedController(dict(np.load(model)), bias=bool(os.environ.get("OCRL_BIAS_FEATURES")))
    wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    ep = Episode(c, s["path"], seed=s["seed"], T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); m = metrics(ep); p = passes(m, CRIT)
    return dict(id=s["id"], path=s["path"], who=who, ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], abort=str(ep.abort[1]) if ep.abort else None, base_max_mm=m["base"]["max_mm"], pad_rms_mm=m["pad_vs_reference"]["rms_mm"],
                trace_rms_mm=m.get("trace", {}).get("track_rms_mm"), peak_Fn=m["contact"]["peak_Fn_N"], tilt_max=m["attitude"]["tilt_max_deg"], reserve_min=min(m["actuation"]["rotor_reserve_up_N"], m["actuation"]["rotor_reserve_down_N"]))
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("model"); ap.add_argument("pools", nargs="+"); ap.add_argument("--workers", type=int, default=8); a = ap.parse_args()
    S = [s for p in a.pools for s in json.load(open(os.path.join(HERE, "..", "config", f"am3_domain_{p}.json")))["scenarios"]]
    from multiprocessing import Pool
    with Pool(a.workers, maxtasksperchild=1) as p: res = p.map(run1, [(s, w, a.model) for s in S for w in ("N", "C")], chunksize=1)
    R = {(r["id"], r["who"]): r for r in res}; print("scenarios", len(S), "N pass", sum(R[(s["id"], "N")]["ok"] for s in S), "C pass", sum(R[(s["id"], "C")]["ok"] for s in S))
    for s in S:
        n, c = R[(s["id"], "N")], R[(s["id"], "C")]; print(s["id"].ljust(14), s["path"].ljust(20), "N", "ok " if n["ok"] else "FAIL", "C", "ok  " if c["ok"] else "FAIL", c["failed"] if not c["ok"] else "", "| trace rms N/C %s/%s mm  peakF %.2f/%.2f N  base_max %.1f/%.1f mm" % tuple(["-" if v is None else f"{v:.2f}" for v in (n["trace_rms_mm"], c["trace_rms_mm"])] + [n["peak_Fn"], c["peak_Fn"], n["base_max_mm"], c["base_max_mm"]]))
    json.dump(res, open(os.path.join(HERE, "..", "results", "am3_ctrlC", a.out + ".json"), "w"), indent=1)
