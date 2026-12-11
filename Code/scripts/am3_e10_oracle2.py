"""Task-aware bounded two-channel correction witness search, full episodes (user decision 7 Nov 2026, privileged oracle, diagnostic only).  d(phase) = constant in each task phase (10 phases x 2 channels, each in [-1, 1] x D_MAX = [0.5 N, 0.10 Nm]),
applied through the production path (CorrectedNMPC, clip D_MAX, rate limit D_RATE).  Objective (full 40 s episode, acceptance v2): J = 100 * (number of failed criteria) + path-tracking RMS mm (100 if no trace) + base_max mm + 2 * tilt_max deg.
Rounds, all (scenario, candidate) evaluations pooled for load balance: (1) zero, 8 constants, N0 random; (2) refine the best 5 per scenario with Gaussian perturbations; (3) verify the best 3 distinct candidates per scenario on the scenario seed and on
noise seeds +1000 and +2000.  A winner = full acceptance PASS on all three seeds.  Failure to find one is inconclusive.
Usage: am3_e10_oracle2.py TAG ID[,ID...] [--n0 40] [--refine 6] [--workers 16] -> results/am3_rl/e10_TAG.json"""
import sys, os, json, argparse, zlib, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
PHASES = ["hover", "position", "approach", "recover", "settle", "settle_resume", "trace", "endhold", "release", "retreat"]
class PhaseSchedule:
    def __init__(self, lev): self.lev = np.asarray(lev, float).reshape(len(PHASES), 2)
    def reset(self): pass
    def update(self, xm, Fm, us_applied, contact, task=None, **ctx):
        from ocrl.am3_nmpc import D_MAX
        ph = task.phase if task is not None else "hover"; return self.lev[PHASES.index(ph)] * D_MAX if ph in PHASES else np.zeros(2)
def evaluate(job):
    from ocrl.am3_ctrl_corr import CorrectedNMPC
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    s, lev, off = job; ep = Episode(CorrectedNMPC(PhaseSchedule(lev), "oracle"), s["path"], seed=s["seed"] + off, mismatch=s["mismatch"], T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run()
    m = metrics(ep); p = passes(m, CRIT); failed = [k for k, v in p.items() if not v and k != "all"]; tr = m.get("trace", {}).get("track_rms_mm", 100.0)
    return dict(J=float(100 * len(failed) + tr + m["base"]["max_mm"] + 2 * m["attitude"]["tilt_max_deg"]), ok=bool(p["all"]), failed=failed, track_rms=float(tr), base_max=float(m["base"]["max_mm"]), tilt_max=float(m["attitude"]["tilt_max_deg"]), contact_fraction=float(m["contact"]["valid_fraction"]) if not np.isnan(m["contact"]["valid_fraction"]) else None, abort=ep.abort[1] if ep.abort else None)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("ids"); ap.add_argument("--n0", type=int, default=40); ap.add_argument("--refine", type=int, default=6); ap.add_argument("--workers", type=int, default=16); ap.add_argument("--pool", default="am3_domain_mm_train.json"); a = ap.parse_args()
    sc = {x["id"]: x for x in json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", a.pool)))["scenarios"]}; panel = [sc[i] for i in a.ids.split(",")]; nd = 2 * len(PHASES); pool = Pool(a.workers); C = {}; R = {}
    for s in panel:
        rng = np.random.default_rng(zlib.crc32(s["id"].encode())); C[s["id"]] = [np.zeros(nd)] + [np.tile(c, len(PHASES)) for c in ([0.5, 0], [-0.5, 0], [0, 0.5], [0, -0.5], [1, 0], [-1, 0], [0, 1], [0, -1])] + [rng.uniform(-1, 1, nd) for _ in range(a.n0)]
    def run_round(items):
        jobs = [(sc[i], c, 0) for i, c in items]; res = pool.map(evaluate, jobs, chunksize=1)
        for (i, c), r in zip(items, res): R.setdefault(i, []).append((c, r))
    run_round([(s["id"], c) for s in panel for c in C[s["id"]]]); print("round 1 done", flush=True)
    items = []
    for s in panel:
        rng = np.random.default_rng(zlib.crc32(s["id"].encode()) + 1); best = sorted(R[s["id"]], key=lambda t: t[1]["J"])[:5]
        items += [(s["id"], np.clip(c + rng.normal(0, 0.3, nd), -1, 1)) for c, _ in best for _ in range(a.refine)]
    run_round(items); print("round 2 done", flush=True)
    ver = []
    for s in panel:
        top = []
        for c, r in sorted(R[s["id"]], key=lambda t: t[1]["J"]):
            if all(np.abs(c - t).max() > 1e-9 for t in top): top.append(c)
            if len(top) == 3: break
        ver += [(s["id"], k, c, off) for k, c in enumerate(top) for off in (1000, 2000)]
    vres = pool.map(evaluate, [(sc[i], c, off) for i, k, c, off in ver], chunksize=1); out = []
    for s in panel:
        i = s["id"]; allr = sorted(R[i], key=lambda t: t[1]["J"]); zero = R[i][0][1]; cands = []
        for k in range(3):
            base = allr[k]; vs = [vr for (vi, vk, vc, voff), vr in zip(ver, vres) if vi == i and vk == k]
            if not vs: continue
            cands.append(dict(levels=base[0].reshape(len(PHASES), 2).round(2).tolist(), seed0=base[1], seed1000=vs[0], seed2000=vs[1], n_pass=int(base[1]["ok"]) + int(vs[0]["ok"]) + int(vs[1]["ok"])))
        out.append(dict(id=i, family=s["family"], path=s["path"], kg=s["mismatch"].get("payload", {}).get("kg"), n_eval=len(R[i]), zero=zero, n_ok_screen=sum(r["ok"] for c, r in R[i]), candidates=cands, best_n_pass=max([c["n_pass"] for c in cands] + [0])))
    json.dump(dict(phases=PHASES, results=out), open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", f"e10_{a.tag}.json"), "w"), indent=1)
    for r in out: print(r["id"], r["family"], r["path"], "evals", r["n_eval"], "| zero:", "ok" if r["zero"]["ok"] else "FAIL " + ",".join(r["zero"]["failed"][:3]), "| screen-ok", r["n_ok_screen"], "| best candidate seeds passed (of 3):", r["best_n_pass"], "| best J", f"{r['candidates'][0]['seed0']['J']:.1f}" if r["candidates"] else None)
