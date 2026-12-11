"""Search for credible failures of nominal N (user decision 20 Nov 2026): failures that occur while N flies sensibly, in feasible tasks, without our injected extremes.  Run with OCRL_TASK_CONFIG=am3_task_v1_speeds.json.
Phase A: every path/duration, NO mismatch, 2 noise seeds.  Phase B: for the path/durations that N passes clean, mild contact mismatch (sampler draw shrunk toward nominal by 0.3 / 0.6 / 1.0, 6 draws each).
Outcome classes (acceptance v2 criteria): HARD = loss of control/abort, tilt > 15 deg, force peak > 4 N, contact fraction < 0.95 or > 2 losses (contact lost); COLLISION = unexpected contact (arm hits the wall), reported but not counted as a credible failure;
TOL = only tracking criteria (path RMS, coverage, endpoint) fail; PASS.  Usage: am3_e18_credible_sweep.py [--workers 16] -> results/am3_rl/e18_credible_sweep.json"""
import sys, os, json, argparse, collections, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
def klass(failed, abort):
    if abort or any(k in failed for k in ("tilt", "force_peak", "contact_fraction", "recovery", "rotor_reserve")): return "HARD"
    if "no_unexpected_contact" in failed: return "COLLISION"
    return "TOL" if failed else "PASS"
def run(job):
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    path, mm, seed, tag = job; ep = Episode(make_ctrl("N"), path, seed=seed, mismatch=mm or None, T_max=40.0, x0=initial_state(0.06, (0.0, 1.04))).run(); m = metrics(ep); p = passes(m, CRIT); failed = [k for k, v in p.items() if not v and k != "all"]
    return dict(path=path, tag=tag, seed=seed, mismatch=mm, ok=bool(p["all"]), failed=failed, klass=klass(failed, ep.abort), abort=ep.abort[1] if ep.abort else None, track_rms=m.get("trace", {}).get("track_rms_mm"), base_max=m["base"]["max_mm"], tilt_max=m["attitude"]["tilt_max_deg"], peak_F=m["contact"]["peak_Fn_N"],
                contact_fraction=m["contact"]["valid_fraction"], losses=m["contact"]["losses"], reserve_min=min(m["actuation"]["rotor_reserve_up_N"], m["actuation"]["rotor_reserve_down_N"]), tau_util=max(m["actuation"]["tau_util_max"]))
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=16); a = ap.parse_args()
    from ocrl.am3_task import TASK
    from ocrl.am3_mismatch import sample_mismatch
    from ocrl.am3_curriculum import scale_mismatch
    paths = sorted(TASK["paths"]); pool = Pool(a.workers); A = pool.map(run, [(p, {}, sd, "clean") for p in paths for sd in (0, 1000)], chunksize=1)
    print("PHASE A (no mismatch): path | seed0 class | seed1000 class | track RMS | peak F | tilt | rotor reserve | joint torque util"); okp = []
    for p in paths:
        r = [x for x in A if x["path"] == p]; print(f"  {p:22s} {r[0]['klass']:9s} {r[1]['klass']:9s} rms {r[0]['track_rms']:.2f} F {r[0]['peak_F']:.2f} tilt {r[0]['tilt_max']:.1f} reserve {r[0]['reserve_min']:.2f} tau {r[0]['tau_util']:.2f}", r[0]["failed"][:4])
        if all(x["klass"] == "PASS" for x in r): okp.append(p)
    rng = np.random.default_rng(2024); jobs = []
    for p in okp:
        for s in (0.3, 0.6, 1.0):
            for k in range(6): jobs.append((p, scale_mismatch(sample_mismatch(rng, "contact"), s), int(rng.integers(1, 10 ** 6)), f"s{s}"))
    B = pool.map(run, jobs, chunksize=1); print("PHASE B (mild contact mismatch): path | scale | HARD / COLLISION / TOL / PASS (of 6)")
    for p in okp:
        for s in (0.3, 0.6, 1.0):
            c = collections.Counter(x["klass"] for x in B if x["path"] == p and x["tag"] == f"s{s}"); print(f"  {p:22s} {s}: HARD {c['HARD']} COLL {c['COLLISION']} TOL {c['TOL']} PASS {c['PASS']}")
    json.dump(dict(A=A, B=B), open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", os.environ.get("OCRL_SWEEP_OUT", "e18_credible_sweep.json")), "w"), indent=1)
