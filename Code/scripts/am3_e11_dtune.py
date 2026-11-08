"""Fair tuning of the classical corrector D (user decision 7 Nov 2026).  Knobs: global scale of the state process noise (q_scale), scale of the correction random-walk process noise (qd_scale), measurement noise scale (r_scale).  Tuning budget: the grid below,
evaluated once each (noise seed 0) on the DEVELOPMENT list (config/am3_domain_mm_dev.json, 20 scenarios) plus mismatch-free runs; the configuration chosen on development is then confirmed on the VALIDATION list (am3_domain_mm_val.json, 20) and nothing else.
Selection rule (fixed before running): maximise passes among N-failing development scenarios subject to zero new failures among N-passing development scenarios; ties -> smaller qd_scale.  Reports NIS by phase (mean, expected 23), paired N->D transitions, mismatch-free pass.
Usage: am3_e11_dtune.py [--workers 16] -> results/am3_rl/e11_dtune.json"""
import sys, os, json, itertools, argparse, collections, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
GRID = [(q, qd, r) for q in (0.3, 1.0) for qd in (0.3, 1.0, 3.0, 10.0) for r in (1.0, 3.0)]
def ctrl_for(cfg):
    from ocrl.am3_ctrl_corr import CorrectedNMPC, ZeroCorrector
    from ocrl.am3_ekf import ClassicalCorrector
    n = CorrectedNMPC(ZeroCorrector(), "D"); rp = os.path.join(os.path.dirname(__file__), "..", "results", "am3_predictor", "ekf_residuals.json"); e = json.load(open(rp))
    qs = np.r_[[e["p"]["sigma_mad"]] * 3, [e["att"]["sigma_mad"]] * 3, [e["v"]["sigma_mad"]] * 3, [e["w"]["sigma_mad"]] * 3, [e["q"]["sigma_mad"]] * 3, [e["qd"]["sigma_mad"]] * 3, [e["Om"]["sigma_mad"]] * 4]
    q, qd, r = cfg; n.corrector = ClassicalCorrector(n.form.pr, n.form.step_d, q_state=qs * q, q_d=(0.01 * qd, 0.001 * qd), r_scale=r); return n
def run(job):
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    s, cfg, clean = job; c = make_ctrl("N") if cfg is None else ctrl_for(cfg); mm = {} if clean else s["mismatch"]
    ep = Episode(c, s["path"], seed=s["seed"], mismatch=mm, T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); p = passes(metrics(ep), CRIT); nis = {}
    if cfg is not None and getattr(c.corrector, "nis", None):
        ph = [r["phase"] for r in ep.rows][1:]; v = c.corrector.nis[:len(ph)]
        for k in dict.fromkeys(ph): nis[k] = float(np.mean([x for x, y in zip(v, ph) if y == k]))
    return dict(id=s["id"], family=s["family"], cfg=cfg, clean=clean, ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], nis=nis)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=16); a = ap.parse_args(); L = lambda n: json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", n)))["scenarios"]; dev, val = L("am3_domain_mm_dev.json"), L("am3_domain_mm_val.json")
    pool = Pool(a.workers); out = {}
    def table(sc, cfgs):
        jobs = [(s, c, cl) for s in sc for c in cfgs for cl in ((False, True) if c is not None else (False, True))]; res = pool.map(run, jobs, chunksize=1); T = collections.defaultdict(dict)
        for r in res: T[json.dumps(r["cfg"])][(r["id"], r["clean"])] = r
        return T
    dT = table(dev, [None] + GRID); N = dT[json.dumps(None)]; nf = [s["id"] for s in dev if not N[(s["id"], False)]["ok"]]; npass = [s["id"] for s in dev if N[(s["id"], False)]["ok"]]; rows = []
    for cfg in GRID:
        D = dT[json.dumps(list(cfg))]; fixed = sum(D[(i, False)]["ok"] for i in nf); broke = sum(not D[(i, False)]["ok"] for i in npass); clean = sum(D[(s["id"], True)]["ok"] for s in dev)
        rows.append(dict(cfg=cfg, fixed=fixed, n_fail=len(nf), broke=broke, n_pass=len(npass), clean_pass=clean)); print("dev", cfg, "fixed", f"{fixed}/{len(nf)}", "broke", f"{broke}/{len(npass)}", "mismatch-free", f"{clean}/{len(dev)}", flush=True)
    ok = [r for r in rows if r["broke"] == 0] or rows; best = sorted(ok, key=lambda r: (-r["fixed"], r["cfg"][1]))[0]["cfg"]; print("selected on development:", best, flush=True)
    vT = table(val, [None, best]); Nv, Dv = vT[json.dumps(None)], vT[json.dumps(list(best))]; vn = [s["id"] for s in val if not Nv[(s["id"], False)]["ok"]]; vp = [s["id"] for s in val if Nv[(s["id"], False)]["ok"]]
    print("validation: N-fail", len(vn), "fixed by D", sum(Dv[(i, False)]["ok"] for i in vn), "| N-pass", len(vp), "broken by D", sum(not Dv[(i, False)]["ok"] for i in vp), "| mismatch-free D pass", sum(Dv[(s["id"], True)]["ok"] for s in val), "/", len(val))
    nis = collections.defaultdict(list)
    for r in Dv.values():
        for k, v in r["nis"].items(): nis[k].append(v)
    print("validation NIS by phase (mean over scenarios, expected 23):", {k: round(float(np.mean(v)), 1) for k, v in nis.items()})
    json.dump(dict(grid=rows, selected=best, dev_N_fail=nf, dev_N_pass=npass, val_N_fail=vn, val_N_pass=vp, val_D={f"{k[0]}|{k[1]}": v for k, v in Dv.items()}, val_N={f"{k[0]}|{k[1]}": v for k, v in Nv.items()}), open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e11_dtune.json"), "w"), indent=1)
