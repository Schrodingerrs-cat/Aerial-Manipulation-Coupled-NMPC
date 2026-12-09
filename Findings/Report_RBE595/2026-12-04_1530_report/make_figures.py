"""Figures for the RBE595 report (2026-12-04 15:30). Column width 3.5 in, 8 pt text. Data: Code/results/am3_write/2026-12-01_1943_final_table_lab.json."""
import json, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image

R = "/home/pinaka/arm_optimal/Aerial-Manipulation-Coupled-NMPC/"
F = R + "Findings/Report_RBE595/2026-12-04_1530_report/figures/"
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
blk(0.0, 0.2, 3.1, 1.5, "observer + filter\n(D, F)", "#dde6f2")
blk(3.45, 0.2, 3.1, 1.5, "motor-lag estimate\n(A)", "#dde6f2")
blk(6.9, 0.2, 3.1, 1.5, "learned correction\n(L, PPO)", "#ddeede")
arr(2.2, 3.8, 3.0, 3.8); arr(6.0, 3.8, 7.2, 3.8)
ax.text(6.6, 4.75, "commands", ha="center", fontsize=6)
for x in (1.55, 5.0, 8.45): arr(x, 1.7, min(max(x, 3.3), 5.7), 3.0)
ax.text(9.0, 2.3, "measurements to\nall three blocks", ha="center", fontsize=6)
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
print("done")
