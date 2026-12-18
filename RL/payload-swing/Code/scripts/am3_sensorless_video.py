"""Writing video with a synchronized chart on the side (2026-12-08): wall push force (true and what the controller is given), contact (true and believed), pen error, over time,
with a cursor at the current video time.  Raw output (user rule, 2026-12-08): no text drawn on the video; the chart carries axis labels and a legend only.  Run details go to README.txt.  --fsense replaces the force sensor by an estimate (ocrl/am3_sensorless.VARIANTS); without it the chart shows the sensor reading.
Writes Media_results/<TAG>/<NAME>.mp4 (video | chart), <NAME>_chart.png and README.txt.
Usage: am3_sensorless_video.py TAG TEXT --ctrl N [NDA HYB ...] [--fsense mo_joint] [--case nominal] [--noise lab] [--height 0.05] [--speed 0.05] [--takeoff]"""
import sys, os, shutil, subprocess, argparse, time
import numpy as np
from stable_baselines3 import PPO          # torch must load before acados and the renderer
from PIL import Image, ImageDraw
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, ".."))
from am3_compare import ENC, MEDIA
from am3_write_video import WriteRecorder, VIEWS
from am3_write_eval import write_metrics, make
from am3_write_mismatch import CASES
from am3_write_bench import RealSensors, LabSensors
from am3_sensorless_screen import CTRL
from ocrl.am3_write import WriteEpisode
from ocrl.am3_takeoff import TakeoffWriteEpisode
from ocrl.am3_task import CP

class RawRecorder(WriteRecorder):
    def _hud(self, *a): pass          # no overlay text on the frames


INK, MUTED, GRID, TRUE, EST, BEL, SHADE = "#1f1f1f", "#6b6b6b", "#e4e4e4", "#3f3f46", "#257de0", "#f47230", "#f1f1f1"
SIZE = (1000, 1440)
import am3_write_video as _V; XW0 = _V.XW


def chart(ep, est_label, png):
    R = ep.rows; t = np.array([r["t"] for r in R]); F = np.array([r["F"] for r in R]); Fm = np.array([r["Fm"] for r in R]); bel = np.array([float(r["contact"]) for r in R]); tr = np.array([r["phase"] == "trace" for r in R])
    e = np.array([1e3 * np.linalg.norm(r["pad"][1:] - r["ref"]["p"][1:]) if r["phase"] == "trace" else np.nan for r in R])
    plt.rcParams.update({"font.size": 15, "font.family": "DejaVu Sans", "axes.edgecolor": GRID, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK})
    fig, ax = plt.subplots(3, 1, figsize=(SIZE[0] / 100, SIZE[1] / 100), dpi=100, sharex=True, gridspec_kw=dict(height_ratios=[3, 1.3, 2], hspace=0.28, left=0.11, right=0.97, top=0.985, bottom=0.05))
    edges = np.flatnonzero(np.diff(np.r_[0, tr.astype(int), 0])); spans = [(t[a], t[min(b, len(t) - 1)]) for a, b in zip(edges[::2], edges[1::2])]
    for a in ax:
        for s in spans: a.axvspan(*s, color=SHADE, lw=0)
        a.grid(axis="y", color=GRID, lw=1); a.set_axisbelow(True); a.spines[["top", "right"]].set_visible(False); a.tick_params(length=0)
    ax[0].plot(t, F, color=TRUE, lw=2, label="true (simulator)"); ax[0].plot(t, Fm, color=EST, lw=2, label=est_label)
    ax[0].axhline(CP["F_on_N"], color=MUTED, lw=1, ls=(0, (4, 3)), label="touch threshold")
    ax[0].set_ylim(-0.3, max(1.8, min(3.0, float(np.nanmax(F)) * 1.25))); ax[0].set_ylabel("push force on the wall (N)"); ax[0].legend(loc="upper left", frameon=False, fontsize=13, ncol=3, borderaxespad=0.1)
    ax[1].fill_between(t, 0, (F > 0.08).astype(float), step="post", color=TRUE, alpha=0.25, lw=0, label="true"); ax[1].step(t, bel, where="post", color=BEL, lw=2, label="detected")
    ax[1].set_ylim(-0.1, 1.6); ax[1].set_yticks([0, 1]); ax[1].set_yticklabels(["off", "on"]); ax[1].set_ylabel("contact"); ax[1].legend(loc="upper left", frameon=False, fontsize=13, ncol=2, borderaxespad=0.1)
    ax[2].plot(t, e, color=EST, lw=2); ax[2].set_ylim(0, max(4.0, min(20.0, float(np.nanmax(e)) * 1.1) if np.isfinite(e).any() else 4.0)); ax[2].set_ylabel("pen error (mm)"); ax[2].set_xlabel("time (s)"); fig.align_ylabels(ax); fig.canvas.draw()
    px = lambda tt: float(ax[0].transData.transform((tt, 0))[0]); y0 = SIZE[1] - ax[0].get_window_extent().y1; y1 = SIZE[1] - ax[2].get_window_extent().y0
    fig.savefig(png, dpi=100); plt.close(fig); return px, int(y0), int(y1)


def main(a):
    out = os.path.join(MEDIA, a.tag); shutil.rmtree(out, ignore_errors=True); os.makedirs(out); lines = []; fs = a.fsense
    for name in a.ctrl:
        c, force = CTRL.get(name, (name, None)); src = f"no force sensor ({fs})" if fs else "force sensor"
        rec = RawRecorder(os.path.join(out, "frames", name), f"{name}, {src}: writing \"{a.text}\"" + ("" if a.case == "nominal" else f" [{a.case}]"), a.tag, a.text, cams=VIEWS, path=None, rate_label="")
        mm = dict(CASES[a.case]); off = mm.pop("wall_off", None)
        ep = (TakeoffWriteEpisode if a.takeoff else WriteEpisode)(make(c), a.text, height=a.height, v_write=a.speed, mismatch=mm, f_ref=force, seed=a.seed)
        if a.noise == "real": ep.sens = RealSensors(a.seed)
        if a.noise == "lab": ep.sens = LabSensors(a.seed)
        if fs: from ocrl.am3_sensorless import VirtualForce, VARIANTS; ep.sens = VirtualForce(ep.sens, ep, **VARIANTS[fs])
        if off is not None:                                                                         # unknown wall: found by touch; ink and reference are drawn on the real wall
            from ocrl.am3_sensorless import blind
            import am3_write_video as V
            blind(ep, off); V.XW = XW0 + off
        rec.attach(ep); t0 = time.time(); ep.run(); m = write_metrics(ep); rec.renderer.close()
        lines.append(f"{name} ({src}): " + ", ".join(f"{k}={v}" for k, v in m.items()) + f", recoveries={len(ep.task.recoveries)}  (wall {time.time() - t0:.0f} s)"); print(lines[-1], flush=True)
        png = os.path.join(out, f"{name}_chart.png"); px, y0, y1 = chart(ep, "estimate" if fs else "sensor", png)
        base = Image.open(png).convert("RGB"); cd = os.path.join(out, "frames", name, "chart"); os.makedirs(cd)
        for i in range(rec.n):
            im = base.copy(); x = px(i * rec.dt); ImageDraw.Draw(im).line([(x, y0), (x, y1)], fill=(31, 31, 31), width=3); im.save(os.path.join(cd, f"{i:05d}.png"))
        for v in VIEWS + ("chart",): subprocess.run(ENC(os.path.join(out, "frames", name, v), os.path.join(out, f"{name}_{v}.mp4")), check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(out, f"{name}_{VIEWS[0]}.mp4"), "-i", os.path.join(out, f"{name}_{VIEWS[1]}.mp4"), "-i", os.path.join(out, f"{name}_chart.mp4"),
                        "-filter_complex", "[0:v][1:v]vstack=inputs=2[l];[l][2:v]hstack=inputs=2,scale=-2:1080[v]", "-map", "[v]", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", os.path.join(out, f"{name}.mp4")], check=True)
        for v in VIEWS + ("chart",): os.remove(os.path.join(out, f"{name}_{v}.mp4"))
    shutil.rmtree(os.path.join(out, "frames"))
    open(os.path.join(out, "README.txt"), "w").write(f"text \"{a.text}\", letter height {a.height} m, pen speed {a.speed} m/s, mismatch: {a.case}, sensor noise: {a.noise}, seed {a.seed}, force source: {fs or 'force sensor'}" + (", take-off from the launch stand (ocrl/am3_takeoff.py)" if a.takeoff else "") + ".\n"
        "Left: video 1.0x (red = ink, green = reference).  Right: push force (true vs given to the controller), contact (true vs believed), pen error; the vertical line is the current video time; grey bands = pen down, drawing.\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("text"); ap.add_argument("--ctrl", nargs="+", default=["N"]); ap.add_argument("--fsense", default=None); ap.add_argument("--case", default="nominal", choices=sorted(CASES))
    ap.add_argument("--noise", choices=("real", "lab", "nominal"), default="lab"); ap.add_argument("--height", type=float, default=0.05); ap.add_argument("--speed", type=float, default=0.05); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--takeoff", action="store_true"); main(ap.parse_args())
