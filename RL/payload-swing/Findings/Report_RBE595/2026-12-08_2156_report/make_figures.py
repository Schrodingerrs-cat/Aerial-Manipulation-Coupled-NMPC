"""Figures for the RBE595 report, no-force-sensor revision (2026-12-08 21:56; first version 2026-12-04 15:30).  The first six figures are the with-sensor study, the rest read
Code/results/am3_write/bench/*_nofs_*.json (RL = R33 and Hybrid = HYBr, the policies fine-tuned on F-hat) and include a controller only when all 20 of its conditions are finished. Column width 3.5 in, 8 pt text. Data: Code/results/am3_write/2026-12-01_1943_final_table_lab.json."""
import json, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image

R = "/home/pinaka/arm_optimal/Aerial-Manipulation-Coupled-NMPC/"
F = R + "Findings/Report_RBE595/2026-12-08_2156_report/figures/"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Liberation Serif", "Nimbus Roman No9 L"], "font.size": 8, "axes.linewidth": 0.6,
                     "pdf.fonttype": 42, "savefig.dpi": 300})
W = 3.5
T = json.load(open(R + "Code/results/am3_write/2026-12-01_1943_final_table_lab.json"))
CTRL = [("N", "N"), ("NDF", "NDF"), ("R21", "RL"), ("L2W", "L2W"), ("L9W22", "L9W22"), ("NDA", "NDA"), ("NDAWF", "NDAW+F"), ("L9W22A", "Hybrid")]
CASES = [("nominal", "nominal"), ("payload100g", "payload 100 g"), ("payload200g", "payload 200 g"), ("kf90", "thrust 90 %"), ("kf85", "thrust 85 %"),
         ("damping3x", "joint damping ×3"), ("motor_lag15", "motor lag ×1.5"), ("motor_slow", "motor lag ×2"), ("motor_lag3", "motor lag ×3"),
         ("gust_y", "gust"), ("wind_sine", "slow wind"), ("approach_fast", "fast approach"), ("wall_soft", "wall stiffness ×0.5"),
         ("wall_stiff", "wall stiffness ×3"), ("wall_slippery", "wall friction ×0.5"), ("wall_grippy", "wall friction ×2"), ("combo", "combined")]

# 1 task still: drone view, cropped
im = Image.open(F + "raw_task_end.png"); im.crop((0, 130, 1280, 690)).save(F + "fig_task.png")

# 2 soft-wall comparison: wall view of the three panels
im = Image.open(F + "raw_soft_end.png")
fig, ax = plt.subplots(3, 1, figsize=(W, 3.3))
for a, (i, lab) in zip(ax, [(0, "NMPC + observer (NDF): 17.9 mm"), (1, "NMPC + lag estimate (NDA): 17.9 mm"), (2, "Hybrid (L9W22 on NDA): 1.4 mm")]):
    a.imshow(im.crop((1280 * i, 860, 1280 * i + 1280, 1150))); a.set_axis_off(); a.set_title(lab, fontsize=8, pad=2)
fig.tight_layout(pad=0.2); fig.savefig(F + "fig_softwall.png"); plt.close(fig)

# 3 completion heat map: runs completed (colour) and trace RMS mm (text)
C = np.array([[T[c][k]["completed"] for c, _ in CTRL] for k, _ in CASES], float)
fig, ax = plt.subplots(figsize=(W, 4.1))
from matplotlib.colors import LinearSegmentedColormap
cm = LinearSegmentedColormap.from_list("soft", ["#f2b8bf", "#fbe7a6", "#cfe8cf"])
ax.imshow(C / 15, cmap=cm, vmin=0, vmax=1, aspect="auto")
for i, (k, _) in enumerate(CASES):
    for j, (c, _) in enumerate(CTRL):
        d = T[c][k]; s = "fail" if d["completed"] == 0 else f"{d['rms_mm']:.1f}" + ("" if d["completed"] == 15 else f"\n{d['completed']}/15")
        ax.text(j, i, s, ha="center", va="center", fontsize=6.3, color="k", linespacing=0.85)
ax.set_xticks(range(len(CTRL)), [n for _, n in CTRL], rotation=35, ha="right"); ax.set_yticks(range(len(CASES)), [n for _, n in CASES])
ax.tick_params(length=0); ax.set_xticks(np.arange(-.5, len(CTRL)), minor=True); ax.set_yticks(np.arange(-.5, len(CASES)), minor=True)
ax.grid(which="minor", color="w", lw=1); ax.tick_params(which="minor", length=0)
for s in ax.spines.values(): s.set_visible(False)
fig.tight_layout(pad=0.2); fig.savefig(F + "fig_heatmap.pdf"); plt.close(fig)

# 4 accuracy on five hard conditions (failed = hatched bar at the top)
SEL = [("nominal", "nominal"), ("payload200g", "200 g"), ("motor_lag3", "lag ×3"), ("wall_soft", "soft wall"), ("combo", "combined")]
SC = [("N", "N"), ("NDF", "NDF"), ("R21", "RL"), ("L9W22", "L9W22"), ("NDA", "NDA"), ("L9W22A", "Hybrid")]
col = ["#9e9e9e", "#5b7fa6", "#e3a33b", "#7aa96d", "#3b4f7a", "#ab192d"]
fig, ax = plt.subplots(figsize=(W, 1.9)); bw = 0.13; top = 6.0
for j, (c, n) in enumerate(SC):
    for i, (k, _) in enumerate(SEL):
        d = T[c][k]; x = i + (j - 2.5) * bw
        if d["completed"] == 0: ax.bar(x, top, bw, color="none", edgecolor=col[j], hatch="////", lw=0.5)
        else:
            v = d["rms_mm"]; ax.bar(x, min(v, top), bw, color=col[j], label=n if i == 0 else None)
            if v > top: ax.text(x, top + 0.08, f"{v:.0f}", ha="center", va="bottom", fontsize=5.5, rotation=90)
ax.bar(0, 0, 0, color="none", edgecolor="k", hatch="////", lw=0.5, label="failed")
ax.set_xticks(range(len(SEL)), [n for _, n in SEL]); ax.set_ylabel("trace RMS error (mm)"); ax.set_ylim(0, top + 1.0)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(ncol=7, fontsize=6.5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.2), handlelength=1, columnspacing=0.8)
fig.tight_layout(pad=0.2); fig.savefig(F + "fig_accuracy.pdf"); plt.close(fig)

# 5 controller architecture
fig, ax = plt.subplots(figsize=(W, 1.9)); ax.set_xlim(0, 10); ax.set_ylim(0, 5.4); ax.set_axis_off()
def blk(x, y, w, h, t, fc):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=fc, ec="k", lw=0.6)); ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=6.5)
def arr(x1, y1, x2, y2): ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="-|>", lw=0.7, color="k"))
blk(0.0, 3.0, 2.2, 1.6, "letter\nreference", "#eeeeee")
blk(3.0, 3.0, 3.0, 1.6, "coupled NMPC\n(contact model, 50 Hz)", "#f6d9dd")
blk(7.2, 3.0, 2.8, 1.6, "drone + arm\n(simulation)", "#eeeeee")
blk(0.0, 0.2, 2.3, 1.5, "force estimate\n(arm joints)", "#f3e6c8")
blk(2.55, 0.2, 2.3, 1.5, "observer + filter\n(D, F)", "#dde6f2")
blk(5.1, 0.2, 2.3, 1.5, "motor-lag\nestimate (A)", "#dde6f2")
blk(7.65, 0.2, 2.35, 1.5, "learned correction\n(L, PPO)", "#ddeede")
arr(2.2, 3.8, 3.0, 3.8); arr(6.0, 3.8, 7.2, 3.8)
ax.text(6.6, 4.75, "commands", ha="center", fontsize=6)
for x, xt in ((1.15, 3.4), (3.7, 4.1), (6.25, 4.9), (8.8, 5.6)): arr(x, 1.7, xt, 3.0)
ax.text(9.0, 2.35, "measurements\n(no force sensor)\nto all four blocks", ha="center", fontsize=6)
fig.savefig(F + "fig_arch.pdf", bbox_inches="tight", pad_inches=0.02); plt.close(fig)

# 6 lag estimate convergence (Code/results/am3_write/nda/2026-11-28_1430_lagcheck.txt)
pct = [2, 5, 10, 25, 50, 75, 100]
est = {"×1": [0.95, 0.95, 1.0, 1.0, 1.0, 1.0, 1.0], "×1.5": [1.4, 1.45, 1.45, 1.45, 1.5, 1.5, 1.5], "×2": [1.9, 1.9, 1.95, 1.95, 2.0, 2.0, 2.0],
       "×3": [2.85, 2.85, 3.0, 2.9, 3.0, 3.0, 3.0]}
fig, ax = plt.subplots(figsize=(W, 1.5))
for (k, v), c in zip(est.items(), ["#9e9e9e", "#5b7fa6", "#e3a33b", "#ab192d"]):
    ax.plot(pct, v, "o-", ms=3, color=c, lw=1, label=f"true lag {k}"); ax.axhline(float(k[1:]), color=c, lw=0.5, ls=":")
ax.set_xscale("log"); ax.set_xticks(pct, [str(p) for p in pct]); ax.set_xlabel("episode elapsed (%), 59 s episode"); ax.set_ylabel("estimated lag scale")
ax.legend(fontsize=6.5, frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.25)); ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(pad=0.2); fig.savefig(F + "fig_lag.pdf"); plt.close(fig)

# ---------------------------------------------------------------- no force sensor (2026-12-08)
import os, shutil, statistics
B = R + "Code/results/am3_write/bench/"
CASES20 = CASES + [("wall_k02", "wall stiffness ×0.2"), ("wall_k6", "wall stiffness ×6"), ("wall_k10", "wall stiffness ×10")]
CASES20 = [(k, n.replace("payload", "added load")) for k, n in CASES20]
def nofs(c, pre="2026-12-08_1838_nofs_"):
    out = {}
    for k, _ in CASES20:
        f = B + pre + c + "_lab" + ("" if k == "nominal" else "_" + k) + ".json"
        if not os.path.exists(f): return None
        d = json.load(open(f)); s = d["summary"]; out[k] = dict(completed=s["completed"], rms_mm=s["trace_rms_mean"], peak=[r["F_peak_N"] for r in d["rows"] if r["completed"]])
    return out
# (bench name, label, ideal-sensor counterpart or None); RL and Hybrid are the policies fine-tuned on F-hat
ALL = [("N", "N", "N"), ("NDF", "NDF", "NDF"), ("NDA", "NDA", "NDA"), ("NDAWF", "NDAW+F", "NDAWF"), ("R33", "RL", None), ("L2", "L2", "L2"), ("L2W", "L2W", "L2W"), ("L9W22", "L9W22", "L9W22"), ("HYBr", "Hybrid", "L9W22A")]
PRE = {"R33": "2026-12-09_0701_nofs_", "HYBr": "2026-12-08_2242_nofs_"}
S = {c: nofs(c, *([PRE[c]] if c in PRE else [])) for c, _, _ in ALL}; HAVE = [(c, n, o) for c, n, o in ALL if S[c]]; print("no-sensor table has:", [c for c, _, _ in HAVE])

# 7 heat map without the force sensor
C = np.array([[S[c][k]["completed"] for c, _, _ in HAVE] for k, _ in CASES20], float)
fig, ax = plt.subplots(figsize=(W, 4.7)); ax.imshow(C / 15, cmap=cm, vmin=0, vmax=1, aspect="auto")
for i, (k, _) in enumerate(CASES20):
    for j, (c, _, _) in enumerate(HAVE):
        d = S[c][k]; s = "fail" if d["completed"] == 0 else f"{d['rms_mm']:.1f}" + ("" if d["completed"] == 15 else f"\n{d['completed']}/15")
        ax.text(j, i, s, ha="center", va="center", fontsize=6.3, color="k", linespacing=0.85)
ax.set_xticks(range(len(HAVE)), [n for _, n, _ in HAVE], rotation=35, ha="right"); ax.set_yticks(range(len(CASES20)), [n for _, n in CASES20])
ax.tick_params(length=0); ax.set_xticks(np.arange(-.5, len(HAVE)), minor=True); ax.set_yticks(np.arange(-.5, len(CASES20)), minor=True)
ax.grid(which="minor", color="w", lw=1); ax.tick_params(which="minor", length=0)
for s in ax.spines.values(): s.set_visible(False)
fig.tight_layout(pad=0.2); fig.savefig(F + "fig_heatmap_nofs.pdf"); plt.close(fig)

# 8 with and without the sensor, the 17 shared conditions: runs completed, and median error over conditions completed both ways
PAIR = [h for h in HAVE if h[2]]
fig, ax = plt.subplots(1, 2, figsize=(W, 1.7)); x = np.arange(len(PAIR)); bw = 0.38
k17 = [k for k, _ in CASES]
a = [sum(T[o][k]["completed"] for k in k17) for _, _, o in PAIR]; b = [sum(S[c][k]["completed"] for k in k17) for c, _, _ in PAIR]
ax[0].bar(x - bw / 2, a, bw, color="#9e9e9e", label="ideal force sensor"); ax[0].bar(x + bw / 2, b, bw, color="#257de0", label="joint-torque estimate"); ax[0].set_ylabel("runs completed (of 255)")
med = lambda c, o, w: statistics.median([(T[o][k]["rms_mm"], S[c][k]["rms_mm"])[w] for k in k17 if T[o][k]["completed"] == 15 and S[c][k]["completed"] == 15])
ax[1].bar(x - bw / 2, [med(c, o, 0) for c, _, o in PAIR], bw, color="#9e9e9e"); ax[1].bar(x + bw / 2, [med(c, o, 1) for c, _, o in PAIR], bw, color="#257de0"); ax[1].set_ylabel("median trace error (mm)")
for q in ax: q.set_xticks(x, [n for _, n, _ in PAIR], rotation=40, ha="right", fontsize=6.5); q.spines[["top", "right"]].set_visible(False)
fig.legend(ncol=2, fontsize=6.5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.02)); fig.tight_layout(pad=0.3, rect=(0, 0, 1, 0.93)); fig.savefig(F + "fig_sensor.pdf"); plt.close(fig)

# 9 peak contact force without the sensor: every completed run of every condition
fig, ax = plt.subplots(figsize=(W, 1.6))
pk = [[p for k, _ in CASES20 for p in S[c][k]["peak"]] for c, _, _ in HAVE]
ax.boxplot(pk, whis=(5, 95), widths=0.5, flierprops=dict(marker=".", ms=2), medianprops=dict(color="#ab192d")); ax.axhline(4, color="k", lw=0.5, ls=":")
ax.set_xticks(range(1, len(HAVE) + 1), [n for _, n, _ in HAVE], fontsize=6.5); ax.set_ylabel("peak normal force (N)"); ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(pad=0.2); fig.savefig(F + "fig_peak.pdf"); plt.close(fig)
for c, n, _ in HAVE: q = [p for k, _ in CASES20 for p in S[c][k]["peak"]]; print(n, "runs", len(q), "median peak", round(statistics.median(q), 2), "share > 4 N", round(100 * sum(p > 4 for p in q) / len(q), 1), "max", round(max(q), 1))

# 10 true and estimated force in one run (the chart rendered next to the video, NMPC writing "MPC")
shutil.copy(R + "Media_results/2026-12-08_2137_deck_N_mpc/N_chart.png", F + "fig_force.png")

# 11 five runs with different texts: last frame of each clip, wall view, and a table of what each run was (figures/texts_table.tex, \input by main.tex)
import subprocess, re
RUNS = [("2026-12-09_0719_deck_HYBr_hi", "HYBr", "HI", "Hybrid", "nominal"), ("2026-12-08_2137_deck_N_abcd", "N", "ABCD", "N", "nominal"), ("2026-12-08_2137_deck_N_mpc", "N", "MPC", "N", "nominal"),
        ("2026-12-09_0719_deck_HYBr_load_robotics", "HYBr", "ROBOTICS", "Hybrid", "added load 200 g"), ("2026-12-08_2137_deck_N_blind_rbe", "N", "RBE", "N", "wall 20 mm farther than told")]
rows = []; H = 2.75; hs = (W * 0.495) * 260 / 540 / H; hw = W * 260 / 960 / H; fig = plt.figure(figsize=(W, H))          # two rows of short texts, the long text across the bottom
POS = {0: (0.0, 1 - hs), 1: (0.505, 1 - hs), 2: (0.0, 1 - 2 * hs - 0.012), 4: (0.505, 1 - 2 * hs - 0.012)}
for i, (d, c, text, name, cond) in enumerate(RUNS):
    D = R + f"Media_results/{d}/"; png = f"/tmp/claude-1000/s/289319111572/scratchpad/rep/end_{d}.png"
    if not os.path.exists(D + "README.txt"): print("missing", d); continue
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-sseof", "-0.4", "-i", D + c + ".mp4", "-frames:v", "1", png], check=True)
    im = Image.open(png); wide = i == 3; box = (0, 640, 960, 900) if wide else (330, 640, 870, 900)                     # lower-left panel of the clip = view from behind the vehicle (the side view hides more of the text)
    ax = fig.add_axes([0.0, 0.0, 1.0, hw] if wide else [*POS[i], 0.495, hs])
    ax.imshow(im.crop(box)); ax.set_axis_off(); ax.text(0.02, 0.95, "(" + "abcde"[i] + ")", transform=ax.transAxes, va="top", fontsize=8)
    m = re.search(r"completed=(\w+).*?strokes=(\d+)/(\d+), trace_rms_mm=([\d.]+).*?F_peak_N=([\d.]+)", open(D + "README.txt").read(), re.S)
    rows.append(f"({'abcde'[i]}) & {text} & {name} & {cond} & {m.group(2)}/{m.group(3)} & {float(m.group(4)):.2f} & {float(m.group(5)):.1f}\\\\")
fig.savefig(F + "fig_texts.png", dpi=300); plt.close(fig)
open(F + "texts_table.tex", "w").write("\n".join(rows) + "\n"); print("\n".join(rows))
print("done")
