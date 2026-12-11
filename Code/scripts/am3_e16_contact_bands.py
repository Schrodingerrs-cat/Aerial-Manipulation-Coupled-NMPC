"""Difficulty bands for the contact-mismatch curriculum (user decision 11 Nov 2026).  Samples fresh contact-family scenarios (config ranges of am3_mismatch.sample_mismatch: k x0.6-1.6, c x0.5-2, mu x0.5-2; random path, start gap and offsets, noise seed; rng seed 4242, disjoint from the train/dev/test lists)
and runs nominal N on each: acceptance v2 pass, failing criteria, path-tracking RMS, base maximum, contact fraction.  Output feeds the stage boundaries (bands by N's path RMS) and the dependence of the error on the mismatch.
Usage: am3_e16_contact_bands.py [--n 300] [--workers 16] -> results/am3_rl/e16_contact_bands.json"""
import sys, os, json, argparse, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
def run(s):
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    ep = Episode(make_ctrl("N"), s["path"], seed=s["seed"], mismatch=s["mismatch"], T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); m = metrics(ep); p = passes(m, CRIT)
    return dict(id=s["id"], path=s["path"], mismatch=s["mismatch"], ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], track_rms=m.get("trace", {}).get("track_rms_mm"), base_max=m["base"]["max_mm"], contact_fraction=m["contact"]["valid_fraction"], abort=ep.abort[1] if ep.abort else None)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=300); ap.add_argument("--workers", type=int, default=16); a = ap.parse_args()
    from ocrl.am3_mismatch import sample_scenario
    rng = np.random.default_rng(4242); sc = [sample_scenario(rng, i, f"band_{i:03d}", int(rng.integers(1, 10 ** 6)), fam="contact") for i in range(a.n)]
    with Pool(a.workers) as p: res = p.map(run, sc, chunksize=1)
    json.dump(dict(scenarios=sc, results=res), open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e16_contact_bands.json"), "w"), indent=1)
    rms = np.array([r["track_rms"] if r["track_rms"] is not None else np.nan for r in res]); print("N pass", sum(r["ok"] for r in res), "/", len(res), "| scenarios without trace metrics", int(np.isnan(rms).sum()))
    edges = [0, 3, 5, 8, 12, 1e9]
    for lo, hi in zip(edges[:-1], edges[1:]):
        for path in ("line", "circle", "rounded_triangle"): print(f"path RMS {lo:>4}-{hi:<8} {path:17s} n {int(np.sum((rms >= lo) & (rms < hi) & np.array([r['path'] == path for r in res])))}")
    X = np.array([[np.log(r["mismatch"]["k_scale"]), np.log(r["mismatch"]["c_scale"]), np.log(r["mismatch"]["mu_scale"])] for r in res]); ok = ~np.isnan(rms)
    print("corr(path RMS, log k / log c / log mu):", [round(float(np.corrcoef(X[ok, j], rms[ok])[0, 1]), 2) for j in range(3)])
    print("median path RMS by path:", {pa: round(float(np.nanmedian([r["track_rms"] if r["track_rms"] is not None else np.nan for r in res if r["path"] == pa])), 2) for pa in ("line", "circle", "rounded_triangle")})
