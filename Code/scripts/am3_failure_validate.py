"""Failure-case validation of N on the training pool (CLAUDE.md, 'Controller Failure Cases').  Per scenario: N with 3 sensor-noise seeds under the true mismatch, and N with no mismatch (same path, initial condition, seed).
Classes (observed behaviour only, no cause is asserted beyond these rules):
  pass         N passes all noise seeds
  implementation  N fails the mismatch-free run: not a mismatch effect, excluded
  limit        failing runs reached an actuator limit (rotor reserve criterion or joint torque utilisation >= 0.98).  Cause or consequence of the failure is NOT decided here (loss of control saturates rotors too): feasibility unproven, kept for the D comparison
  marginal     N fails in 1 of 3 seeds: not reproducible
  candidate    N fails in >= 2 of 3 seeds, mismatch-free run passes, no actuator limit: observed N failure, still to be compared with D and attributed
Usage: am3_failure_validate.py [--ctrl N|D] [--only <validation json whose scenarios of --classes are re-run> --classes candidate,limit] [--cap-pass <max scenarios of class pass>] [--pool <config file>] [--families payload,contact,propulsion] [--per 0 (=all)] [--workers 16] [--out failure_validation]"""
import sys, os, json, argparse, collections
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
SEEDS = tuple(1000 * i for i in range(int(os.environ.get("OCRL_NSEEDS", 3))))

def run1(job):
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    s, off, clean, name = job; mm = {} if clean else s["mismatch"]
    ep = Episode(make_ctrl(name), s["path"], seed=s["seed"] + off, mismatch=mm, T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); m = metrics(ep); p = passes(m, CRIT)
    ph = ep.rows[-1]["phase"] if ep.rows else None
    return dict(id=s["id"], off=off, clean=clean, ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], abort=ep.abort[1] if ep.abort else None, t_end=float(ep.rows[-1]["t"]) if ep.rows else 0.0, phase_end=ph,
                tau_util=float(max(m["actuation"]["tau_util_max"])), rotor_limit=not p["rotor_reserve"])

def classify(rs):
    A = [r for r in rs if not r["clean"]]; C = [r for r in rs if r["clean"]][0]; nf = sum(not r["ok"] for r in A)
    if nf == 0: return "pass"
    if not C["ok"]: return "implementation"
    if any(r["rotor_limit"] or r["tau_util"] >= 0.98 for r in A if not r["ok"]): return "limit"
    return "marginal" if nf == 1 else "candidate"

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--families", default="payload,contact,propulsion"); ap.add_argument("--per", type=int, default=0); ap.add_argument("--workers", type=int, default=16); ap.add_argument("--out", default="failure_validation"); ap.add_argument("--ctrl", default="N"); ap.add_argument("--pool", default="am3_domain_mm_train.json"); ap.add_argument("--classes", default="candidate,limit"); ap.add_argument("--cap-pass", type=int, default=0); ap.add_argument("--only", default=""); a = ap.parse_args()
    sc = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", a.pool)))["scenarios"]; seen = collections.Counter(); pick = []
    for s in sc:
        if s["family"] not in a.families.split(","): continue
        if a.per and seen[s["family"]] >= a.per: continue
        seen[s["family"]] += 1; pick.append(s)
    if a.only:
        cls = {o["id"]: o["cls"] for o in json.load(open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", a.only + ".json")))}; keep, npass = [], 0
        for s in pick:
            c = cls.get(s["id"])
            if c in a.classes.split(",") and (c != "pass" or not a.cap_pass or npass < a.cap_pass): keep.append(s); npass += c == "pass"
        pick = keep
    jobs = [(s, o, False, a.ctrl) for s in pick for o in SEEDS] + [(s, 0, True, a.ctrl) for s in pick]
    with Pool(a.workers) as p: res = p.map(run1, jobs, chunksize=1)
    by = collections.defaultdict(list)
    for r in res: by[r["id"]].append(r)
    out = []
    for s in pick: rs = by[s["id"]]; out.append(dict(id=s["id"], family=s["family"], path=s["path"], mismatch=s["mismatch"], cls=classify(rs), runs=rs))
    tab = collections.Counter((o["family"], o["cls"]) for o in out); print(json.dumps({f"{f}/{c}": n for (f, c), n in sorted(tab.items())}, indent=0))
    json.dump(out, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", a.out + ".json"), "w"), indent=1)
