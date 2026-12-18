"""Screening for sensorless contact (2026-12-08): each controller with the force sensor and with each force estimate (ocrl/am3_sensorless.VARIANTS), one sentence, lab noise, seed 0.
Usage: am3_sensorless_screen.py NAME [--procs 20] [--text "HELLO WPI"] [--fs sensor mo_joint ...] [--cases nominal ...] [--ctrl N NDA ...]   -> results/am3_write/sensorless/NAME.jsonl"""
import sys, os, json, argparse, traceback
from stable_baselines3 import PPO          # torch must load before acados
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, ".."))
import am3_write_bench as B

RL = os.path.join(HERE, "..", "results", "am3_rl")
CTRL = dict(N=("N", None), NDF=("NDF:0.5", None), NDA=("NDA", None), NDAWF=("NDAW", 0.6), R21=(os.path.join(HERE, "..", "checkpoints", "R21_write15drjt_fromR19_s0", "model_final.zip"), None),
            HYB=("NDAL:" + os.path.join(RL, "2026-11-23_1827_L9W_lag22_lab_fromL9W_s0", "model_final.zip"), None),
            HYBr=("NDAL:" + os.path.join(RL, "2026-12-08_1737_L9W22_nofs_mo_joint_k10_fromL9W22_s0", "model_final.zip"), None),          # hybrid policy retrained on the joint force estimate
            R32=(os.path.join(RL, "2026-12-08_2038_R32_nofs_k10_measobs_lab_fromR21_s0", "model_final.zip"), None),                     # pure RL retrained on the estimate, measured observations only
            R21m=(os.path.join(RL, "2026-12-09_0851_R21m_measobs_eval", "model_final.zip"), None),
            R33=(os.path.join(RL, "2026-12-09_0701_R33_lagobs_nofs_k10_measobs_lab_fromR32_s0", "model_final.zip"), None))          # R32 + identified motor lag as input, lag randomised to 3.5x                      # R21 weights unchanged, pen position from the measured state
KEYS = ("wall_found_mm", "touches", "completed", "abort", "strokes", "trace_rms_mm", "contact", "drag", "F_mean_N", "F_rms_err_N", "F_peak_N", "contact_losses", "Fhat_rms_err_N", "Fhat_bias_contact_N", "recoveries", "wall_s")


def one(j):
    name, fs, case, text, seed = j; B.FSENSE = None if fs == "sensor" else fs.replace("+blind", ""); B.BLIND = fs.endswith("+blind"); c, force = CTRL.get(name, (name, None))
    try: m = B.run((c, text, seed, "lab", None, None if case == "nominal" else case, None, force)); return dict(ctrl=name, fs=fs, case=case, text=text, seed=seed, **{k: m.get(k) for k in KEYS})
    except Exception: return dict(ctrl=name, fs=fs, case=case, text=text, seed=seed, completed=False, abort="exception: " + traceback.format_exc()[-400:])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("name"); ap.add_argument("--procs", type=int, default=20); ap.add_argument("--text", nargs="+", default=["HELLO WPI"]); ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--fs", nargs="+", default=["sensor", "mo_joint", "mo_all", "model"]); ap.add_argument("--cases", nargs="+", default=["nominal", "payload200g", "wall_k02", "wall_stiff", "motor_slow", "wind_sine"])
    ap.add_argument("--ctrl", nargs="+", default=list(CTRL)); a = ap.parse_args()
    out = os.path.join(HERE, "..", "results", "am3_write", "sensorless"); os.makedirs(out, exist_ok=True); f = open(os.path.join(out, a.name + ".jsonl"), "w")
    jobs = [(c, fs, case, t, s) for c in a.ctrl for case in a.cases for fs in a.fs for t in a.text for s in range(a.seeds)]
    with Pool(a.procs) as p:
        for r in p.imap_unordered(one, jobs, chunksize=1): f.write(json.dumps(r) + "\n"); f.flush(); print(r, flush=True)
