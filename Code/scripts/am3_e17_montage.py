"""Compilation video of nominal N on a list of scenarios (config/am3_montage_fail.json or _pass.json): per scenario one clip (overview above, pad-wall side view below, label with mismatch values and outcome), clips concatenated into one mp4 in Media_results/<TAG>/.
Usage: am3_e17_montage.py TAG LISTFILE"""
import sys, os, json, subprocess, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, ".."))
from am3_run import run
from am3_compare import ENC, TRAJ, MEDIA
from ocrl.am3_record import Recorder
from ocrl.am3_task import make_path
NAMES = dict(kf_scale="thrust", motor_tau_scale="lag", k_scale="k", c_scale="c", mu_scale="mu")
tag, lst = sys.argv[1], sys.argv[2]; S = json.load(open(lst)); out = os.path.join(MEDIA, tag); shutil.rmtree(out, ignore_errors=True); os.makedirs(out); clips = []; info = []
for n, s in enumerate(S):
    mm = s.get("mismatch") or {}; imu = mm.get("imu"); imu_txt = ("IMU error " + json.dumps(imu).replace(chr(34), "")) if imu else ""; txt = ", ".join(f"{NAMES.get(k, k)} x{v:.2f}" for k, v in mm.items() if not isinstance(v, (dict, list))) + ((f"payload {mm['payload']['kg'] * 1000:.0f} g at hand" if "payload" in mm else "") if mm else "")
    fr = os.path.join(out, f"frames_{n:02d}"); rec = Recorder(fr, {"N": "N: coupled NMPC, 50 Hz", "NB": "N + learned attitude-bias correction, 50 Hz", "C": "C: learned controller (no NMPC), 50 Hz", "CB": "C (bias-trained learned controller, no NMPC), 50 Hz", "L": "L: NMPC + learned correction, 50 Hz"}[s.get("ctrl", "N").split(":")[0]], f"{s['label']}   [{s['id']}]", TRAJ.get(s["path"], s["path"]), path=None if s["path"].startswith("free") else make_path(s["path"])[0], rate_label=s.get("ctrl", "N").split(":")[0] + ", 50 Hz | unknown mismatch: " + ("; ".join(x for x in (txt, imu_txt) if x) or "none"))
    ep, m = run(f"{tag}_{n:02d}", s.get("ctrl", "N"), s["path"], seed=s["seed"], record=rec, gap0=s["gap0"], dyz=tuple(s["dyz"]), mismatch=mm or None); info.append(dict(id=s["id"], label=s["label"], completed=m["completed"], abort=str(ep.abort), track_rms=m.get("trace", {}).get("track_rms_mm")))
    for cam in ("overview", "contact"): subprocess.run(ENC(os.path.join(fr, cam), os.path.join(out, f"c{n:02d}_{cam}.mp4")), check=True)
    clip = os.path.join(out, f"clip{n:02d}.mp4"); subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(out, f"c{n:02d}_overview.mp4"), "-i", os.path.join(out, f"c{n:02d}_contact.mp4"), "-filter_complex", "[0:v]scale=1280:720[a];[1:v]scale=1280:720[b];[a][b]vstack=inputs=2[v]", "-map", "[v]", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", clip], check=True)
    clips.append(clip); shutil.rmtree(fr); [os.remove(os.path.join(out, f"c{n:02d}_{c}.mp4")) for c in ("overview", "contact")]; print("clip", n, s["id"], info[-1], flush=True)
open(os.path.join(out, "list.txt"), "w").write("".join(f"file '{c}'\n" for c in clips)); subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(out, "list.txt"), "-c", "copy", os.path.join(out, f"{tag}.mp4")], check=True)
json.dump(info, open(os.path.join(out, "clips_info.json"), "w"), indent=1); print("DONE", os.path.join(out, f"{tag}.mp4"))
