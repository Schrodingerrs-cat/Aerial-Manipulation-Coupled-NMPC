"""Audit gate S5 / handoff item 4 (2026-11-06): bounded time-varying two-channel correction witness search (privileged oracle, diagnostic only).  d(t) is piecewise constant over K segments of 0.5 s, each channel in [-1, 1] x D_MAX = [0.5 N, 0.10 Nm],
applied through the production path (CorrectedNMPC + ExternalCorrector, per-cycle rate limit D_RATE, clip D_MAX).  Search: zero + constant starts + random samples, then Gaussian local refinement of the best ten.  Screening objective on a short window
(payload scenarios: first 6 s; others: whole episode): J = 1000*[abort or acceptance fail] + base_max_mm + 5*tilt_max_deg (+ path RMS mm for whole episodes).  The best correction is then re-run for the full episode and scored with acceptance v2.
FAILURE TO FIND A WITNESS IS INCONCLUSIVE (finite random search).  Usage: am3_e8_tv_oracle.py ID[,ID...] [--n0 80] [--refine 60] [--workers 16] -> results/am3_rl/e8_tv_oracle.json"""
import sys, os, json, argparse, zlib, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
K, SEG = 8, 25          # 8 segments of 25 control cycles (0.5 s)
class Schedule:
    def __init__(self, lev): self.lev, self.k = np.asarray(lev).reshape(K, 2), 0
    def reset(self): self.k = 0
    def update(self, xm, Fm, us_applied, contact, **ctx):
        from ocrl.am3_nmpc import D_MAX
        i = min(self.k // SEG, K - 1); self.k += 1; return self.lev[i] * D_MAX
def episode(s, lev, T):
    from ocrl.am3_ctrl_corr import CorrectedNMPC
    from ocrl.am3_episode import Episode, initial_state
    return Episode(CorrectedNMPC(Schedule(lev), "tv"), s["path"], seed=s["seed"], mismatch=s["mismatch"], T_max=T, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run()
def score(job):
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from ocrl.am3_task import BASE
    s, lev, T, whole = job; ep = episode(s, lev, T); R = ep.rows; X = np.array([r["x"] for r in R]); b = 1e3 * np.linalg.norm(X[:, 0:3] - BASE, axis=1); tilt = np.degrees(2 * np.arcsin(np.minimum(1, np.hypot(X[:, 4], X[:, 5])))); ok = False; extra = 0.0
    aborted = ep.abort is not None and not (not whole and ep.abort[1] == "task deadline")
    if whole:
        m = metrics(ep); p = passes(m, CRIT); ok = bool(p["all"]); extra = m.get("trace", {}).get("track_rms_mm", 0.0) if "trace" in m else 0.0
    else: ok = (not aborted) and b.max() < 20 and tilt.max() < 15
    return dict(J=float(1000 * (aborted or not ok) + b.max() + 5 * tilt.max() + extra), ok=bool(ok), base_max=float(b.max()), tilt_max=float(tilt.max()), abort=ep.abort[1] if ep.abort else None)
def search(args):
    s, n0, nref, pool = args; whole = s["family"] != "payload"; T = 40.0 if whole else 6.0; rng = np.random.default_rng(zlib.crc32(s["id"].encode()))
    cand = [np.zeros(2 * K)] + [np.tile(c, K) for c in ([0.5, 0], [-0.5, 0], [0, 0.5], [0, -0.5], [1, 0], [-1, 0], [0, 1], [0, -1])] + [rng.uniform(-1, 1, 2 * K) for _ in range(n0)]
    res = [score((s, c, T, whole)) for c in cand]; order = np.argsort([r["J"] for r in res])
    for b in order[:10]:
        for _ in range(max(1, nref // 10)): c = np.clip(cand[b] + rng.normal(0, 0.3, 2 * K), -1, 1); cand.append(c); res.append(score((s, c, T, whole)))
    best = int(np.argmin([r["J"] for r in res])); full = score((s, cand[best], 40.0, True)); zero = res[0]
    return dict(id=s["id"], family=s["family"], path=s["path"], kg=s["mismatch"].get("payload", {}).get("kg"), n_eval=len(res), zero=zero, best_screen=res[best], best_levels=cand[best].reshape(K, 2).round(2).tolist(), best_full_episode=full, n_screen_ok=sum(r["ok"] for r in res))
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("ids"); ap.add_argument("--n0", type=int, default=80); ap.add_argument("--refine", type=int, default=60); a = ap.parse_args()
    sc = {x["id"]: x for x in json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_mm_train.json")))["scenarios"]}
    panel = [sc[i] for i in a.ids.split(",")]
    with Pool(min(len(panel), 16)) as p: out = p.map(search, [(s, a.n0, a.refine, None) for s in panel], chunksize=1)
    json.dump(out, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e8_tv_oracle.json"), "w"), indent=1)
    for r in out: print(r["id"], r["family"], r["path"], "kg", r["kg"], "evals", r["n_eval"], "| zero:", "ok" if r["zero"]["ok"] else "FAIL", f"base {r['zero']['base_max']:.1f} tilt {r['zero']['tilt_max']:.1f}", "| best screen:", "ok" if r["best_screen"]["ok"] else "FAIL", f"base {r['best_screen']['base_max']:.1f} tilt {r['best_screen']['tilt_max']:.1f}", "| screen-ok count", r["n_screen_ok"], "| best full episode:", "PASS" if r["best_full_episode"]["ok"] else "FAIL", r["best_full_episode"]["abort"])
