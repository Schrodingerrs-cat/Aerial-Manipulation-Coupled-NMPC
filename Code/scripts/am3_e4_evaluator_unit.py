"""Audit gate E4 (2026-11-06): synthetic unit cases for the pass logic `am3_eval.passes` (acceptance v2).  Pure logic, no simulation.  Complements the closed-loop counterexamples of am3_check_eval.py.
Findings recorded in Findings/Audits/2026-11-06_AUDIT.md; no evaluator change."""
import sys, os, copy
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ocrl.am3_eval import passes
from ocrl.am3_rl import CRIT
base = dict(abort=None, completed=True, path="line", base=dict(max_mm=2.0), attitude=dict(tilt_max_deg=3.0), final_gap_mm=60.0, trace=dict(track_rms_mm=1.0, coverage_5mm=1.0, endpoint_err_mm=1.0),
            contact=dict(valid_fraction=1.0, peak_Fn_N=2.0, unexpected=[], losses=0), actuation=dict(rotor_reserve_down_N=1.0, rotor_reserve_up_N=1.0), solver=dict(failures=0, fallback=0, retries=0))
CASES = [("clean", {}, True), ("solver failures=3 fallback=0", dict(solver=dict(failures=3, fallback=0)), None), ("solver failures=3 fallback=3", dict(solver=dict(failures=3, fallback=3)), False), ("force spike 6 N", dict(contact=dict(peak_Fn_N=6.0)), False),
         ("base excursion 25 mm", dict(base=dict(max_mm=25.0)), False), ("tilt 20 deg", dict(attitude=dict(tilt_max_deg=20.0)), False), ("unexpected contact", dict(contact=dict(unexpected=[["l3", "wall"]])), False), ("3 contact losses", dict(contact=dict(losses=3)), False),
         ("rotor reserve 0.1 N", dict(actuation=dict(rotor_reserve_down_N=0.1)), False), ("path RMS 5 mm", dict(trace=dict(track_rms_mm=5.0)), False), ("coverage 0.5", dict(trace=dict(coverage_5mm=0.5)), False), ("endpoint 8 mm", dict(trace=dict(endpoint_err_mm=8.0)), False),
         ("contact fraction 0.5", dict(contact=dict(valid_fraction=0.5)), False), ("aborted", dict(abort=(3.0, "x"), completed=False), False), ("retreat gap 20 mm", dict(final_gap_mm=20.0), False)]
bad = 0
for name, upd, expect in CASES:
    m = copy.deepcopy(base)
    for k, v in upd.items(): m[k].update(v) if isinstance(m[k], dict) else m.__setitem__(k, v)
    got = passes(m, CRIT)["all"]; flag = "" if expect is None or got == expect else "  <-- UNEXPECTED"; bad += bool(flag); print(f"{name:34s} all={got}{flag}")
print("unexpected:", bad)
