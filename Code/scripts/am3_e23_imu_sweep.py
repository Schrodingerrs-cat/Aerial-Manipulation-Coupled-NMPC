"""Where does a controller fail under IMU/estimator error?  (user decision 24 Nov 2026.)  Plant unchanged; the measured state carries the error (am3_episode.Sensors.imu_error), identical for every controller.
Sets (each on line, circle, rounded_triangle, noise seed 0; signs +-):  A attitude bias roll/pitch/yaw {0.5,1,2,3,5} deg;  B gyro bias per axis {0.01,0.03,0.05,0.1} rad/s;  C velocity bias per axis {0.01,0.03,0.05,0.1} m/s;
D drift: attitude drift roll/pitch {0.1,0.3,1.0} deg/s, velocity drift per axis {0.005,0.01,0.02} m/s^2;  E contact-triggered attitude error (roll/pitch {1,2,3} deg, ramp 0.1 s, held or decaying with tau 2 s).
Outcome classes as in am3_e18_credible_sweep.py.  Usage: am3_e23_imu_sweep.py [--ctrl N|D_tuned] [--workers 16] -> results/am3_rl/e23_imu_<ctrl>.json"""
import sys, os, json, argparse, collections
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
from am3_e18_credible_sweep import klass
AX = "xyz"
def scenarios():
    S = [("clean", 0.0, {})]
    for ai, a in enumerate(("roll", "pitch", "yaw")):
        for m in (0.5, 1, 2, 3, 5):
            for sg in (1, -1): v = [0, 0, 0]; v[ai] = sg * m; S.append((f"A att bias {a}", sg * m, dict(att_bias_deg=v)))
    for ai in range(3):
        for m in (0.01, 0.03, 0.05, 0.1):
            for sg in (1, -1): v = [0, 0, 0]; v[ai] = sg * m; S.append((f"B gyro bias {AX[ai]}", sg * m, dict(gyro_bias=v))); S.append((f"C vel bias {AX[ai]}", sg * m, dict(vel_bias=v)))
    for ai, a in enumerate(("roll", "pitch")):
        for m in (0.1, 0.3, 1.0):
            for sg in (1, -1): v = [0, 0, 0]; v[ai] = sg * m; S.append((f"D att drift {a} deg/s", sg * m, dict(att_drift_deg_s=v)))
    for ai in range(3):
        for m in (0.005, 0.01, 0.02):
            for sg in (1, -1): v = [0, 0, 0]; v[ai] = sg * m; S.append((f"D vel drift {AX[ai]} m/s2", sg * m, dict(vel_drift=v)))
    for ai, a in enumerate(("roll", "pitch")):
        for m in (1, 2, 3):
            for sg in (1, -1):
                for tau in (None, 2.0): v = [0, 0, 0]; v[ai] = sg * m; S.append((f"E contact {a} tau={tau}", sg * m, dict(contact_event=dict(att_deg=v, t_ramp=0.1, tau_decay=tau))))
    return S
def run(job):
    from am3_run import make_ctrl
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    ctrl, path, name, mag, imu = job; ep = Episode(make_ctrl(ctrl), path, seed=0, mismatch=dict(imu=imu) if imu else None, T_max=40.0, x0=initial_state(0.06, (0.0, 1.04))).run(); m = metrics(ep); p = passes(m, CRIT); failed = [k for k, v in p.items() if not v and k != "all"]
    return dict(ctrl=ctrl, path=path, name=name, mag=mag, imu=imu, ok=bool(p["all"]), failed=failed, klass=klass(failed, ep.abort), abort=ep.abort[1] if ep.abort else None, track_rms=m.get("trace", {}).get("track_rms_mm"), base_max=m["base"]["max_mm"], tilt_max=m["attitude"]["tilt_max_deg"], peak_F=m["contact"]["peak_Fn_N"], contact_fraction=m["contact"]["valid_fraction"], reserve=min(m["actuation"]["rotor_reserve_up_N"], m["actuation"]["rotor_reserve_down_N"]))
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--ctrl", default="N"); ap.add_argument("--workers", type=int, default=16); a = ap.parse_args(); S = scenarios()
    with Pool(a.workers) as p: R = p.map(run, [(a.ctrl, path, n, m, imu) for path in ("line", "circle", "rounded_triangle") for n, m, imu in S], chunksize=1)
    json.dump(R, open(os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl", f"e23_imu_{a.ctrl}.json"), "w"), indent=1)
    print("clean:", [r["klass"] for r in R if r["name"] == "clean"]); fam = lambda n: n.rsplit(" ", 1)[0] if n[0] in "ABCD" and n.split()[-1] in ("x", "y", "z", "roll", "pitch", "yaw") else n
    print("set | |magnitude|: HARD/COLL/TOL/PASS over axes x signs x paths")
    groups = sorted({(r["name"].split()[0] + " " + " ".join(r["name"].split()[1:3])) for r in R if r["name"] != "clean"})
    for g in groups:
        for m in sorted({abs(r["mag"]) for r in R if r["name"].startswith(g)}):
            c = collections.Counter(r["klass"] for r in R if r["name"].startswith(g) and abs(r["mag"]) == m); print(f"  {g:28s} {m:6}: H{c['HARD']} C{c['COLLISION']} T{c['TOL']} P{c['PASS']}")
