"""Audit gates E1 and E2 (2026-11-06), diagnostic only, no controller/plant/evaluator change.
E1  no-op mismatch equivalence: N with mismatch=None vs mismatch={payload kg=1e-9 at the XML attachment position}, same seed/initial state/path.  Compares model arrays after reset and the closed-loop rows (x, u_cmd, u_app) for 3 s;
    then N with kg=1e-9 at the 60 payload scenarios' hand offsets (full episode) against the mismatch-free pass result.
E2  hover mass / offset sweep (first 5 s: hover and position phases, wall not yet touched): masses 0/30/50/75/100 g x hand offsets x 2 noise seeds; base error vs time, first crossing of 10 / 20 mm, steady offset over t in [4, 5] s,
    tilt, mean total thrust vs plant weight, controller model mass, COM displacement.
Usage: am3_e12_payload.py [--workers 16]   -> results/am3_rl/e1_noop.json, e2_sweep.json"""
import sys, os, json, argparse, hashlib, numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
OUT = os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl"); XML_POS = [0.0, 0.02, -0.064]
def episode(path, seed, mm, T, gap0=0.06, dyz=(0.0, 0.0)):
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    return Episode(make_ctrl("N"), path, seed=seed, mismatch=mm, T_max=T, x0=initial_state(gap0, (dyz[0], 1.04 + dyz[1])))
def model_arrays(ep):
    m = ep.pl.m; return {k: np.array(getattr(m, k)).copy() for k in ("body_mass", "body_inertia", "body_ipos", "body_pos", "body_subtreemass", "geom_solref", "geom_solimp", "geom_friction", "dof_damping", "geom_size")} | {"timestep": np.array([m.opt.timestep]), "com0": ep.pl.d.subtree_com[1].copy()}
def e1_pair(job):
    path, seed = job; A = episode(path, seed, None, 3.0); B = episode(path, seed, {"payload": {"kg": 1e-9, "pos_hand_m": XML_POS}}, 3.0); mA, mB = model_arrays(A), model_arrays(B); A.run(); B.run()
    n = min(len(A.rows), len(B.rows)); d = lambda k: float(max(np.abs(np.asarray(A.rows[i][k]) - np.asarray(B.rows[i][k])).max() for i in range(n)))
    return dict(path=path, seed=seed, rows=(len(A.rows), len(B.rows)), model_diff={k: float(np.abs(mA[k] - mB[k]).max()) for k in mA}, max_row_diff={k: d(k) for k in ("x", "u_cmd", "u_app")}, status_equal=all(A.rows[i]["info"].get("status") == B.rows[i]["info"].get("status") for i in range(n)))
def e1_scen(s):
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from ocrl.am3_task import BASE
    mm = {"payload": {"kg": 1e-9, "pos_hand_m": s["mismatch"]["payload"]["pos_hand_m"]}}; ep = episode(s["path"], s["seed"], mm, 40.0, s["gap0"], s["dyz"]).run(); p = passes(metrics(ep), CRIT)
    X = np.array([r["x"] for r in ep.rows]); t = np.array([r["t"] for r in ep.rows]); b = 1e3 * np.linalg.norm(X[:, 0:3] - BASE, axis=1)
    return dict(id=s["id"], path=s["path"], ok=bool(p["all"]), failed=[k for k, v in p.items() if not v and k != "all"], abort=ep.abort[1] if ep.abort else None, base_max_first3s_mm=float(b[t < 3].max()))
def e2_run(job):
    from ocrl.am3_task import BASE
    from ocrl.am3_plant import KF
    kg, off, seed = job; mm = None if kg == 0 else {"payload": {"kg": kg, "pos_hand_m": [0.0, off[0], off[1]]}}; ep = episode("line", seed, mm, 5.0); com0 = ep.pl.com(); ep.run()
    t = np.array([r["t"] for r in ep.rows]); X = np.array([r["x"] for r in ep.rows]); U = np.array([r["u_app"] for r in ep.rows]); b = 1e3 * np.linalg.norm(X[:, 0:3] - BASE, axis=1); z = 1e3 * (X[:, 2] - BASE[2])
    tilt = np.degrees(2 * np.arcsin(np.minimum(1, np.hypot(X[:, 4], X[:, 5])))); thrust = (KF * U[:, :4] ** 2).sum(1); first = lambda thr: float(t[np.argmax(b > thr)]) if (b > thr).any() else None; ph = [r["phase"] for r in ep.rows]
    w = t >= 4.0
    return dict(kg=kg, off=list(off), seed=seed, base_max_mm=float(b.max()), t_first_10mm=first(10), t_first_20mm=first(20), steady_offset_mm=float(b[w].mean()), steady_z_mm=float(z[w].mean()), tilt_max_deg=float(tilt.max()), thrust_mean_last1s_N=float(thrust[w].mean()),
                plant_weight_N=float(ep.pl.mass * 9.81), ctrl_model_mass_kg=float(getattr(ep.ctrl.form.pr, "m_tot", np.nan)), plant_mass_kg=float(ep.pl.mass), com_x_mm=float(1e3 * (ep.pl.com() - com0)[0]), phases=sorted(set(ph), key=ph.index), abort=ep.abort[1] if ep.abort else None)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=16); a = ap.parse_args(); pool = Pool(a.workers)
    sc = [s for s in json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_mm_train.json")))["scenarios"] if s["family"] == "payload"]
    pairs = pool.map(e1_pair, [(p, sd) for p in ("line", "circle", "rounded_triangle") for sd in (0, 1)], chunksize=1); json.dump(dict(pairs=pairs), open(os.path.join(OUT, "e1_noop_pairs.json"), "w"), indent=1)
    for r in pairs: print("E1 pair", r["path"], r["seed"], "rows", r["rows"], "model_diff max", max(r["model_diff"].values()), {k: v for k, v in r["model_diff"].items() if v > 0}, "row_diff", r["max_row_diff"], "status_equal", r["status_equal"], flush=True)
    res = pool.map(e1_scen, sc, chunksize=1); json.dump(res, open(os.path.join(OUT, "e1_noop_scen.json"), "w"), indent=1); print("E1 scenarios (kg=1e-9 at payload offsets): pass", sum(r["ok"] for r in res), "/", len(res), "max base first 3 s mm", max(r["base_max_first3s_mm"] for r in res), "failed", [r["failed"] for r in res if not r["ok"]][:5], flush=True)
    jobs = [(kg, off, sd) for kg in (0, 0.03, 0.05, 0.075, 0.10) for off in ((0.0, -0.06), (0.0, -0.02), (-0.05, -0.04), (0.05, -0.04)) for sd in (0, 1)]
    sw = pool.map(e2_run, jobs, chunksize=1); json.dump(sw, open(os.path.join(OUT, "e2_sweep.json"), "w"), indent=1)
    print("E2: kg off seed | base_max t10 t20 steady_off steady_z tilt thrust/weight model_mass plant_mass com_x phases")
    for r in sw: print(r["kg"], r["off"], r["seed"], "|", f"{r['base_max_mm']:.1f}", r["t_first_10mm"] and round(r["t_first_10mm"], 2), r["t_first_20mm"] and round(r["t_first_20mm"], 2), f"{r['steady_offset_mm']:.1f} {r['steady_z_mm']:+.1f} {r['tilt_max_deg']:.2f} {r['thrust_mean_last1s_N']:.2f}/{r['plant_weight_N']:.2f} {r['ctrl_model_mass_kg']:.3f} {r['plant_mass_kg']:.3f} {r['com_x_mm']:+.2f}", r["phases"], r["abort"])
