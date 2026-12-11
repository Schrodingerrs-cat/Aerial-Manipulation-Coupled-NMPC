"""Wind-gust ladder for nominal N (user decision 20 Nov 2026), no plant change: base disturbance force from the existing mechanism (am3_plant._disturb: world force on the base, axis 0 = wall normal, 1/2 = lateral/vertical).
Sine gusts (start 2 s, 0.5 / 1 / 2 Hz) and step gusts (start 7 s, in the trace, 1 s and 2 s) with amplitude 1 / 2 / 3 N (7 / 13 / 20 % of the weight 14.9 N), signs both ways for the step gusts, on line, circle and rounded_triangle.
Outcome classes as in am3_e18_credible_sweep.py (HARD / COLLISION / TOL / PASS).  Usage: am3_e20_gusts.py [--workers 16] -> results/am3_rl/e20_gusts.json"""
import sys, os, json, argparse, collections, itertools
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
from am3_e18_credible_sweep import run
AX = {0: "normal", 1: "lateral", 2: "vertical"}
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=16); a = ap.parse_args(); jobs = []
    for path in ("line", "circle", "rounded_triangle"):
        jobs.append((path, {}, 0, "clean"))
        for ax, amp, f in itertools.product(AX, (1.0, 2.0, 3.0), (0.5, 1.0, 2.0)): jobs.append((path, dict(disturbance=[dict(kind="sine", axis=ax, amp=amp, t0=2.0, freq=f)]), 0, f"sine {AX[ax]} {amp}N {f}Hz"))
        for ax, amp, dur in itertools.product(AX, (1.0, 2.0, 3.0, -1.0, -2.0, -3.0), (1.0, 2.0)): jobs.append((path, dict(disturbance=[dict(kind="step", axis=ax, amp=amp, t0=7.0, dur=dur)]), 0, f"step {AX[ax]} {amp}N {dur}s"))
    with Pool(a.workers) as p: R = p.map(run, jobs, chunksize=1)
    json.dump(R, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", "e20_gusts.json"), "w"), indent=1)
    for path in ("line", "circle", "rounded_triangle"):
        print(path, "clean:", [r["klass"] for r in R if r["path"] == path and r["tag"] == "clean"])
        for kind in ("sine", "step"):
            for ax in AX.values():
                for amp in ((1.0, 2.0, 3.0) if kind == "sine" else (1.0, 2.0, 3.0)):
                    c = collections.Counter(r["klass"] for r in R if r["path"] == path and r["tag"].startswith(f"{kind} {ax} ") and (f" {amp}N" in r["tag"] or f" -{amp}N" in r["tag"])); print(f"  {kind:5s} {ax:8s} |amp| {amp} N: HARD {c['HARD']} COLL {c['COLLISION']} TOL {c['TOL']} PASS {c['PASS']}")
    hard = [r for r in R if r["klass"] == "HARD"]; print("HARD failures:", len(hard), "of", len(R)); [print("  ", r["path"], r["tag"], r["failed"][:4], r["abort"] or "", "peakF %.2f tilt %.1f" % (r["peak_F"], r["tilt_max"])) for r in hard[:40]]
