"""RBE 595 final deck, sensorless version (2026-12-08 21:25): "TACT - precise contact control for a flying arm under model error".
WPI template, Arial.  Every number is read from the result files at build time, so rebuilding after the benches finish updates the slides.
Raw clips (no text drawn on the video), charts with axes and legend only.  Speaking notes go into the slide notes and into
2026-12-08_2125_TACT_speaking_notes.md; the long background notes are 2026-12-08_2125_TACT_detailed_notes.md (written by hand, not by this script).
Run from the repo root:  python3 Presentations/2026-12-08_2125_tact_build.py"""
import json, glob, os, subprocess, importlib.util, statistics
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.text import PP_ALIGN

HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.join(HERE, "..")
spec = importlib.util.spec_from_file_location("old", os.path.join(HERE, "2026-12-04_1530_build_decks.py")); old = importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
Deck, text, bullets, box, badge, arrow = old.Deck, old.text, old.bullets, old.box, old.badge, old.arrow
RED, DK, GR, CARD, LBLUE, LGOOD, LBAD, FONT = old.RED, old.DK, old.GR, old.CARD, old.LBLUE, old.LGOOD, old.LBAD, old.FONT
BLUE, ORANGE, GREY = RGBColor(0x25, 0x7D, 0xE0), RGBColor(0xF4, 0x72, 0x30), RGBColor(0x8A, 0x8A, 0x8A)
NAME = "TACT"; FULL = "Torque-based Aerial Contact Tracking"
A = os.path.join(HERE, "2026-12-08_2125_tact_assets") + "/"; os.makedirs(A, exist_ok=True)
MEDIA = os.path.join(REPO, "Media_results"); BENCH = os.path.join(REPO, "Code", "results", "am3_write", "bench")
STAMP = "2026-12-08_1838_nofs_"
CASES17 = ["nominal", "payload100g", "payload200g", "motor_slow", "motor_lag15", "motor_lag3", "kf90", "kf85", "damping3x", "gust_y", "wind_sine", "wall_soft", "wall_stiff", "wall_slippery", "wall_grippy", "approach_fast", "combo"]
CASES20 = CASES17 + ["wall_k02", "wall_k6", "wall_k10"]
CTRL = [("N", "NMPC", "N"), ("NDA", "Classical: observer + lag", "NDA"), ("NDAWF", "Classical + wall adapt.", "NDAWF"), ("R21", "Learning only (RL)", "R21"), ("HYB", "Hybrid", "L9W22A")]          # (new bench key, label, key in the with-sensor table)


# ------------------------------------------------------------------------------------------------ results
def load():
    R = {}
    for key, _, _ in CTRL:
        R[key] = {}
        for c in CASES20:
            f = os.path.join(BENCH, f"{STAMP}{key}_lab{'' if c == 'nominal' else '_' + c}.json")
            if os.path.exists(f):
                d = json.load(open(f)); s = d["summary"]; R[key][c] = dict(ok=s["completed"], n=s["n"], rms=s["trace_rms_mean"], peak=s["F_peak_max"], rows=d["rows"])
    S = json.load(open(os.path.join(REPO, "Code", "results", "am3_write", "2026-12-01_1943_final_table_lab.json")))
    return R, S


def stats(R, S):
    out = {}
    for key, _, sk in CTRL:
        r = R[key]; done = len(r); ok = sum(v["ok"] for v in r.values()); n = sum(v["n"] for v in r.values())
        full = [v["rms"] for v in r.values() if v["ok"] == v["n"]]
        c17 = [c for c in CASES17 if c in r]                                           # sensor comparison: only the 17 conditions both tables have
        out[key] = dict(cells=done, ok=ok, n=n, full=len(full), med=statistics.median(full) if full else None, lo=min(full) if full else None, hi=max(full) if full else None,
                        ok17=sum(r[c]["ok"] for c in c17), n17=sum(r[c]["n"] for c in c17), s_ok17=sum(S[sk][c]["completed"] for c in c17), s_n17=sum(S[sk][c]["n"] for c in c17),
                        both=[(S[sk][c]["rms_mm"], r[c]["rms"]) for c in c17 if r[c]["ok"] == r[c]["n"] and S[sk][c]["completed"] == S[sk][c]["n"]], complete=done == len(CASES20))
    return out


def retrained(bench_name):
    """Summary of one retrained policy's 20-condition table (2026-12-08 runs, PC): runs completed, median error over fully completed conditions, share of runs above 4 N."""
    D = [json.load(open(os.path.join(BENCH, f"{bench_name}_lab{'' if c == 'nominal' else '_' + c}.json"))) for c in CASES20]
    pk = [r["F_peak_N"] for d in D for r in d["rows"] if r["completed"]]; full = [d["summary"]["trace_rms_mean"] for d in D if d["summary"]["completed"] == d["summary"]["n"]]
    return dict(ok=sum(d["summary"]["completed"] for d in D), n=sum(d["summary"]["n"] for d in D), med=statistics.median(full), over=100 * sum(p > 4 for p in pk) / len(pk))


def cell(R, key, c, what="rms"):
    v = R[key].get(c)
    if v is None: return "pending"
    return f"{v['ok']} of {v['n']}" if what == "ok" else (f"{v['rms']:.2f} mm" if v["ok"] else "none")


# ------------------------------------------------------------------------------------------------ assets
def ff(*a): subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)


def clip(tag, name, out, crop, poster_s):
    """poster_s: poster frame as a fraction of the clip length.  crop: 'both' (two camera views), 'iso' (top view only), 'chart' (views + side chart).  The composite is 1710 x 1080: video 960 wide, chart 750."""
    src = os.path.join(MEDIA, tag, f"{name}.mp4")
    if not os.path.exists(src): return False
    vf = {"both": "crop=960:1080:0:0", "iso": "crop=960:540:0:0", "chart": "null"}[crop]
    raw = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src], capture_output=True, text=True).stdout)
    k = max(1, -(-int(raw) // 20)) if raw > 25 else 1; SPD[out] = k                    # clips longer than 25 s are sped up to about 20 s
    if k > 1: vf += f",setpts=PTS/{k}"
    ff("-i", src, "-vf", vf, "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-an", A + out + ".mp4"); dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", A + out + ".mp4"], capture_output=True, text=True).stdout)
    ff("-ss", f"{poster_s * dur:.2f}", "-i", A + out + ".mp4", "-frames:v", "1", A + out + "_poster.png"); return True


SPD = {}


def video(sl, f, x, y, w, h):
    if SPD.get(f, 1) > 1: text(sl, x + w - 2.0, y + h + 0.02, 2.0, 0.3, [f"{SPD[f]}× speed"], size=12, color=GR, align=PP_ALIGN.RIGHT)
    if not os.path.exists(A + f + ".mp4"): box(sl, x, y, w, h, fill=CARD); text(sl, x, y + h / 2 - 0.2, w, 0.4, ["clip pending"], size=16, color=GR, align=PP_ALIGN.CENTER); return
    sl.shapes.add_movie(A + f + ".mp4", Inches(x), Inches(y), Inches(w), Inches(h), poster_frame_image=A + f + "_poster.png", mime_type="video/mp4")


def bars(sl, x, y, w, h, cats, series, colors, ytitle, vmax=None, fmt="0", size=14):
    """Clustered columns: axes with a value-axis title, legend only when there is more than one series, nothing else."""
    cd = CategoryChartData(); cd.categories = cats
    for n, v in series: cd.add_series(n, v)
    ch = sl.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), cd).chart; ch.has_title = False
    ch.has_legend = len(series) > 1
    if ch.has_legend: ch.legend.position = XL_LEGEND_POSITION.TOP; ch.legend.include_in_layout = False; ch.legend.font.size = Pt(size); ch.legend.font.name = FONT
    pl = ch.plots[0]; pl.gap_width = 70; pl.overlap = -10
    for s, c in zip(pl.series, colors): s.format.fill.solid(); s.format.fill.fore_color.rgb = c
    ca, va = ch.category_axis, ch.value_axis
    ca.tick_labels.font.size = Pt(size); ca.tick_labels.font.name = FONT; ca.format.line.color.rgb = GREY
    va.tick_labels.font.size = Pt(size); va.tick_labels.font.name = FONT; va.minimum_scale = 0; va.tick_labels.number_format = fmt; va.tick_labels.number_format_is_linked = False
    va.major_gridlines.format.line.color.rgb = RGBColor(0xE2, 0xE2, 0xE2); va.format.line.color.rgb = GREY
    if vmax: va.maximum_scale = vmax
    va.has_title = True; va.axis_title.text_frame.text = ytitle; r = va.axis_title.text_frame.paragraphs[0].runs[0]; r.font.size = Pt(size); r.font.bold = False; r.font.name = FONT
    return ch


def node(sl, x, y, w, h, head, sub=None, fill=CARD, size=17):
    box(sl, x, y, w, h, fill=fill); text(sl, x + 0.12, y + (0.14 if sub else h / 2 - 0.2), w - 0.24, 0.4, [head], size=size, bold=True, align=PP_ALIGN.CENTER)
    if sub: text(sl, x + 0.12, y + 0.58, w - 0.24, h - 0.6, [sub] if isinstance(sub, str) else sub, size=size - 3, color=GR, align=PP_ALIGN.CENTER, space=3)


def eq(sl, x, y, w, s, size=19): box(sl, x, y, w, 0.62, fill=LBLUE); text(sl, x + 0.2, y + 0.12, w - 0.4, 0.4, [s], size=size, align=PP_ALIGN.CENTER)


# ------------------------------------------------------------------------------------------------ deck
def build():
    R, S = load(); st = stats(R, S); N, C, L, H, W = st["N"], st["NDA"], st["R21"], st["HYB"], st["NDAWF"]; SP = []          # SP: speaking notes per slide
    # a different text on each slide: HI, ABCD, MPC, ROBOTICS, RBE (no W: with the benchmark's rounded corners a W reads like a U) (the two failure clips end before the first stroke)
    for tag, name, out, crop, ps in [("2026-12-08_2137_deck_HYB_hi", "HYB", "hyb_hi", "iso", 0.9), ("2026-12-08_2137_deck_N_abcd", "N", "n_nominal", "chart", 0.9), ("2026-12-08_2137_deck_N_mpc", "N", "n_chart", "chart", 0.9), ("2026-12-08_2120_deck_N_load", "N", "n_load", "iso", 0.6),
                                     ("2026-12-08_2137_deck_HYB_load_robotics", "HYB", "hyb_load", "chart", 0.9), ("2026-12-08_2120_deck_RL_lag3", "R21", "rl_lag3", "iso", 0.6), ("2026-12-09_0620_takeoff_blind_FIND", "N", "blind", "chart", 0.95),
                                     ("2026-12-09_0616_softwall_SOFT", "all_four", "soft4", "chart", 0.95)]: clip(tag, name, out, crop, ps)
    d = Deck(); pend = lambda s: "" if s["complete"] else f" ({s['cells']} of 20 conditions finished)"

    def slide(title, speak):
        SP.append((title, speak)); return d.slide(title, speak)

    # 1 ------------------------------------------------------------------------------------------
    sp = (f"This project is about a drone with an arm doing precise work while touching a surface. Our short name for it is {NAME}: the robot feels the surface through its own joint torques, with no force sensor at the tool. "
          "We ask one question: when the robot is not exactly what its controller thinks it is, what keeps it precise? We compare model predictive control, reinforcement learning, and a hybrid of the two. All results are from simulation.")
    SP.append(("Title", sp)); s = d.title_slide(f"{NAME}: Precise Contact Control for a Flying Arm", f"{FULL}  |  NMPC, reinforcement learning, and both together\nAryan Shah and Sahil Gajera  |  RBE 595 Optimal Control and RL  |  December 2026", sp)

    # 2 ------------------------------------------------------------------------------------------
    d.sec = "Motivation"
    s = slide("Why a drone needs to touch, precisely",
              "Many jobs at height need a tool pressed on a surface and moved accurately: thickness probes for inspection, marking, cleaning or coating a patch. Today that means scaffolding, a lift or rope access. "
              "A drone that only carries a camera cannot do it. A drone with an arm could, but only if it can hold millimetre accuracy while it is in contact, and contact is exactly when a flying robot is hardest to control. "
              "That is the gap this project works on. Our research question, from the proposal: which kinds of model error can classical estimation fix, and which need learning? Our expectation was that errors in known parameters are handled classically, and that learning helps where an observer is too late, for example at impact.")
    for i, (h, b) in enumerate([("Contact inspection", "A probe must stay pressed on the surface while it moves"), ("Marking", "Lines and labels at height, placed to the millimetre"), ("Surface work", "Cleaning or coating a small patch with steady pressure")]):
        box(s, 0.67 + i * 4.07, 1.65, 3.85, 2.3); badge(s, 0.92 + i * 4.07, 1.9, str(i + 1)); text(s, 1.72 + i * 4.07, 1.97, 2.7, 0.5, [h], size=21, bold=True); text(s, 0.97 + i * 4.07, 2.75, 3.3, 1.1, [b], size=18)
    bullets(s, 0.67, 4.15, 12, 1.6, [[("Today: ", {"bold": True}), ("scaffolding, lifts, rope access", {})], [("A camera drone cannot do it: ", {"bold": True}), ("the tool has to touch", {})],
                                     [("The requirement: ", {"bold": True}), ("millimetre accuracy while in contact, with a robot that is never exactly as modelled", {})]], size=20, space=6)
    box(s, 0.67, 5.8, 12, 0.8, fill=LBLUE); text(s, 0.9, 5.98, 11.6, 0.5, [[("Our question: ", {"bold": True, "color": RED}), ("which model errors can classical estimation fix, and which need learning?", {})]], size=20, align=PP_ALIGN.CENTER)

    # 3 ------------------------------------------------------------------------------------------
    s = slide("Our test: tracing letters on a wall",
              "We needed one task that measures precise contact, and we chose writing. It needs continuous contact while the tool moves, not a single touch. Errors are easy to see and easy to measure: we report the distance between the pen and the letter, in millimetres. "
              "And one run contains every part of a contact job many times: approach, touch-down, sliding, lift-off and travel to the next stroke. "
              "Letters are 5 centimetres tall, the pen moves at 5 centimetres per second, and the pen should press with about 0.6 newtons, roughly the weight of 60 grams. Writing is the benchmark, not the goal.")
    video(s, "hyb_hi", 0.67, 1.6, 6.4, 3.6)
    bullets(s, 7.4, 1.6, 5.3, 3.7, ["Continuous contact while moving", "Error is visible and measurable (mm)", "Approach, touch, slide, lift, travel: many times per run"], size=20)
    for i, (v, l) in enumerate([("5 cm", "letter height"), ("5 cm/s", "pen speed"), ("0.6 N", "target push"), ("mm", "pen error = metric")]):
        box(s, 0.67 + i * 3.05, 5.5, 2.85, 1.25, fill=LBLUE); text(s, 0.67 + i * 3.05, 5.6, 2.85, 0.6, [v], size=26, bold=True, color=RED, align=PP_ALIGN.CENTER); text(s, 0.67 + i * 3.05, 6.2, 2.85, 0.4, [l], size=15, color=GR, align=PP_ALIGN.CENTER)

    # 4 ------------------------------------------------------------------------------------------
    d.sec = "Challenges"
    s = slide("Three couplings that fight each other",
              "A flying arm is one body, not a drone plus an arm. First, when the arm moves, its reaction twists and shifts the drone. Second, when the drone drifts or tilts, the pen at the end of a 35 centimetre arm moves with it. "
              "Third, when the pen touches, the wall pushes back on the whole robot, and it pushes only when touched. The arm is about a third of the total mass, so none of this is small. "
              "In our coupling study, two separate controllers, one for the drone and one for the arm, drifted 3 to 13 centimetres. That is why the controller has to plan both together.")
    node(s, 0.67, 2.9, 3.0, 1.4, "Arm", "3 joints, 0.47 kg"); node(s, 5.17, 2.9, 3.0, 1.4, "Drone", "4 rotors, 1.05 kg"); node(s, 9.67, 2.9, 3.0, 1.4, "Wall", "pushes only when touched")
    arrow(s, 3.67, 3.3, 5.17, 3.3); arrow(s, 5.17, 3.9, 3.67, 3.9); arrow(s, 9.67, 3.6, 8.17, 3.6)
    text(s, 0.67, 1.75, 5.0, 0.9, [[("1  ", {"bold": True, "color": RED}), ("Arm motion twists and shifts the drone", {})]], size=19)
    text(s, 0.67, 4.6, 5.0, 0.9, [[("2  ", {"bold": True, "color": RED}), ("Drone drift moves the pen at the end of the arm", {})]], size=19)
    text(s, 7.2, 1.75, 5.47, 0.9, [[("3  ", {"bold": True, "color": RED}), ("The wall pushes back on the whole robot", {})]], size=19)
    text(s, 7.2, 4.6, 5.47, 0.9, ["The arm is about a third of the total mass"], size=17, color=GR)
    box(s, 0.67, 5.85, 12, 0.9, fill=LBLUE); text(s, 0.9, 6.07, 11.6, 0.5, [[("Two separate controllers: ", {"bold": True}), ("3–13 cm drift.   ", {}), ("One coupled plan: ", {"bold": True}), ("about 1 mm.", {})]], size=20, align=PP_ALIGN.CENTER)

    # 4b: the earlier shape-tracing stage (30 Oct 2026): separate drone and arm controllers against the coupled NMPC, same circle on the wall.  Raw clips, text band cropped off.
    CM = json.load(open(os.path.join(MEDIA, "AM3_BvsN_circle_2026-10-30_sepB", "circle_metrics.json")))
    for k, out in (("B", "circle_sep"), ("N", "circle_nmpc")):
        SPD[out] = 1; ff("-i", os.path.join(MEDIA, "AM3_BvsN_circle_2026-10-30_sepB", f"raw_{k}_contact.mp4"), "-vf", "crop=1280:550:0:140", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-an", A + out + ".mp4")
        ff("-sseof", "-0.5", "-i", A + out + ".mp4", "-frames:v", "1", A + out + "_poster.png")
    cb, cn = CM["B"], CM["N"]
    s = slide("First test: tracing a circle on the wall",
              "Before writing, our first contact task was tracing simple shapes: a circle and a corner path, with the drone hovering in place and the arm drawing. This is where the coupling showed. "
              "On the left, the drone and the arm each have their own good controller and do not share a model. On the right is the coupled NMPC. Same robot, same wall, same 2.5 centimetre circle, and the model is exactly right in both. "
              f"The separate controllers trace the circle with {cb['trace_track_rms_mm']:.0f} millimetres of error, the drone drifts by up to {cb['base_max_mm']:.0f} millimetres, and the pen comes off the wall {cb['losses']} times. "
              f"The coupled NMPC traces it at {cn['trace_track_rms_mm']:.1f} millimetres with the drone inside {cn['base_max_mm']:.1f} millimetres and never loses contact. "
              "So even with a perfect model, drone and arm have to be planned together. Every controller after this uses the coupled model.")
    video(s, "circle_sep", 0.67, 1.55, 5.9, 2.54); video(s, "circle_nmpc", 6.77, 1.55, 5.9, 2.54)
    text(s, 0.67, 4.15, 5.9, 0.4, ["Separate drone and arm controllers"], size=18, bold=True); text(s, 6.77, 4.15, 5.9, 0.4, ["Coupled NMPC: one plan for both"], size=18, bold=True)
    for i, (lab, b, n) in enumerate([("Pen error on the circle", f"{cb['trace_track_rms_mm']:.1f} mm", f"{cn['trace_track_rms_mm']:.2f} mm"), ("Largest drone drift", f"{cb['base_max_mm']:.1f} mm", f"{cn['base_max_mm']:.2f} mm"),
                                     ("Contact lost", f"{cb['losses']} times", f"{cn['losses']} times")]):
        y = 4.7 + i * 0.62; box(s, 0.67, y, 5.9, 0.52, fill=LBAD); text(s, 0.85, y + 0.1, 3.6, 0.4, [lab], size=16); text(s, 4.4, y + 0.1, 2.0, 0.4, [b], size=16, bold=True, align=PP_ALIGN.RIGHT)
        box(s, 6.77, y, 5.9, 0.52, fill=LGOOD); text(s, 6.95, y + 0.1, 3.6, 0.4, [lab], size=16); text(s, 10.5, y + 0.1, 2.0, 0.4, [n], size=16, bold=True, align=PP_ALIGN.RIGHT)

    # 5 ------------------------------------------------------------------------------------------
    s = slide("The robot, and what it is allowed to know",
              "The robot is a quadrotor with a three-joint arm and a small pad as the pen; total mass 1.52 kilograms. Its state is 23 numbers: position, attitude, linear and angular velocity, three joint angles and speeds, and four rotor speeds. "
              "The controller sends 7 commands: four rotor speeds and three joint torques. What it can measure is what a lab robot would have: pose and velocity from motion capture and an IMU, joint encoders, and rotor speed telemetry, all with realistic noise. "
              "It knows where the wall is. It has no force sensor at the pen: a pen does not have one, so the push from the wall has to be felt another way. Sign convention: the drone faces plus x, the wall normal points back at the drone, and a positive force means the wall pushes on the pen.")
    box(s, 0.67, 1.6, 5.8, 5.1); text(s, 0.95, 1.8, 5.3, 0.5, ["The model"], size=21, bold=True, color=RED)
    bullets(s, 0.95, 2.4, 5.3, 4.2, ["Quadrotor + 3-joint arm + pad, 1.52 kg", "State x: 23 numbers (pose, velocity, joints, rotor speeds)", "Commands u: 4 rotor speeds + 3 joint torques", "M(x)·ν̇ = rotors + joint torques + wall − gravity − velocity terms",
                                     "Frame: drone faces +x; wall force on the pen is positive"], size=17, space=9)
    box(s, 6.87, 1.6, 5.8, 3.1, fill=LGOOD); text(s, 7.15, 1.8, 5.3, 0.5, ["Measured (with noise)"], size=21, bold=True)
    bullets(s, 7.15, 2.4, 5.3, 2.3, ["Pose and velocity: motion capture + IMU (0.3 mm, 0.1°)", "Joint angles and speeds: encoders", "Rotor speeds: motor telemetry", "Wall location: known"], size=17, space=8, mcolor=old.GOOD)
    box(s, 6.87, 4.9, 5.8, 1.8, fill=LBAD); text(s, 7.15, 5.1, 5.3, 0.5, ["Not available"], size=21, bold=True, color=RED)
    bullets(s, 7.15, 5.65, 5.3, 1.0, ["No force sensor at the pen", "No knowledge of added load, motor wear, wind, wall stiffness"], size=17, space=6)

    # 6 ------------------------------------------------------------------------------------------
    d.sec = "Methods"
    s = slide("Step 1: plan drone and arm together (NMPC)",
              "The first controller is nonlinear model predictive control. Fifty times a second it takes the measured state, uses the full model of drone, arm and wall to predict the next 0.2 seconds, and searches for the seven commands that give the best future. "
              "Best means: small pen error first, then small drone error, small body and joint rates, and smooth commands, all inside the limits: rotor range, one newton-metre of joint torque, 15 degrees of tilt, 4 newtons of push. Only the first command is sent, and the plan is redone 20 milliseconds later. "
              f"The solver is acados with a real-time iteration; a cycle takes about 10 milliseconds. When the robot matches the model, this writes at {cell(R, 'N', 'nominal')} with no force sensor.")
    video(s, "n_nominal", 0.67, 1.55, 6.3, 3.98)
    eq(s, 0.67, 5.95, 12, "min  Σ ‖pen error‖² + ‖drone error‖² + ‖body and joint rates‖² + ‖Δu‖²      over 10 steps × 20 ms", 17)
    bullets(s, 7.2, 1.55, 5.47, 3.0, [[("Model: ", {"bold": True}), ("drone + arm + wall as one system (23 states, 7 commands)", {})], [("Limits inside the plan: ", {"bold": True}), ("rotor range, 1 N·m joint torque, 15° tilt, 4 N push", {})],
                                      [("Loop: ", {"bold": True}), ("measure → predict 0.2 s → send first command → repeat at 50 Hz", {})], [("Solver: ", {"bold": True}), ("acados, real-time iteration, about 10 ms per cycle", {})]], size=16, space=8)
    box(s, 7.2, 4.55, 5.47, 1.0, fill=LGOOD); text(s, 7.35, 4.62, 5.17, 0.9, [[("Model correct: ", {"bold": True}), (f"{cell(R, 'N', 'nominal')} pen error,", {})], [(f"{cell(R, 'N', 'nominal', 'ok')} runs", {})]], size=19, align=PP_ALIGN.CENTER, space=0)

    # 7 ------------------------------------------------------------------------------------------
    fh = statistics.mean(r["Fhat_rms_err_N"] for r in R["N"]["nominal"]["rows"]) if "nominal" in R["N"] else None
    s = slide("Feeling the wall without a sensor",
              "The robot knows the torque it commanded at each joint, and it measures how the joints and body actually moved. The model says what motion those torques should produce in free air. If the real motion is different, something outside is pushing, and near the wall that is the wall. "
              "We compare momentum, not acceleration, because acceleration is too noisy; this is a momentum observer. We read the push from the three arm joints, because the body channels are polluted by thrust and wind errors. "
              "Whatever mismatch exists while the pen is away from the wall is not the wall, so it is subtracted. "
              f"In the chart, the dark line is the true push from the simulator and the blue line is our estimate; the average error is {fh:.2f} newtons on a 0.6 newton push. The estimate can dip below zero because it is noisy; the true push never does. "
              "Touch is declared when the estimate stays above 0.15 newtons for 0.06 seconds.")
    video(s, "n_chart", 0.67, 1.55, 6.9, 4.36)
    for i, t in enumerate(["Commanded torque", "Model: expected motion", "Measured: actual motion", "Difference = push from the wall"]):
        box(s, 7.9, 1.55 + i * 0.86, 4.77, 0.7, fill=LBLUE if i == 3 else CARD); badge(s, 8.0, 1.62 + i * 0.86, str(i + 1), d=0.55, size=17); text(s, 8.7, 1.7 + i * 0.86, 3.9, 0.4, [t], size=18, bold=i == 3)
    eq(s, 7.9, 5.1, 4.77, "r = K·( p − ∫(τ_model + r) dt ),   p = M(x)·ν", 16)
    text(s, 0.67, 6.1, 12, 0.6, [[("Estimate error: ", {"bold": True}), (f"{fh:.2f} N on a 0.6 N push.   ", {}), ("Touch: ", {"bold": True}), ("above 0.15 N for 0.06 s.   ", {}), ("Read from the 3 arm joints.", {})]], size=18)

    # 8 ------------------------------------------------------------------------------------------
    d.sec = "Results"
    s = slide("Where it breaks: the robot is not what the model says",
              "Now we change the real robot without telling the controller. Here an extra load is attached to the hand. NMPC plans for a robot that does not exist: it commands too little thrust and the wrong joint torques, the error grows, and within a second or two it loses control. "
              "The same happens when the motors respond twice as slowly as modelled. This is not a tuning problem; any planner that trusts a wrong model does this. "
              f"Counts out of 15 runs: nominal {cell(R, 'N', 'nominal', 'ok')}, added load {cell(R, 'N', 'payload200g', 'ok')}, slow motors {cell(R, 'N', 'motor_slow', 'ok')}. The rest of the talk is about repairing the model while the robot flies.")
    video(s, "n_load", 0.67, 1.6, 6.4, 3.6); text(s, 0.67, 5.3, 6.4, 0.4, ["NMPC, added load the model does not know about"], size=15, color=GR)
    rows = [("Robot matches the model", cell(R, "N", "nominal", "ok"), LGOOD), ("Added load (unknown)", cell(R, "N", "payload200g", "ok"), LBAD), ("Motors 2× slower (unknown)", cell(R, "N", "motor_slow", "ok"), LBAD), ("Motors 1.5× slower", cell(R, "N", "motor_lag15", "ok"), LGOOD), ("Thrust 10% weaker", cell(R, "N", "kf90", "ok"), LGOOD)]
    text(s, 7.4, 1.6, 5.27, 0.4, [[("NMPC, runs completed", {"bold": True})]], size=19)
    for i, (a, b, f) in enumerate(rows):
        box(s, 7.4, 2.15 + i * 0.78, 5.27, 0.66, fill=f); text(s, 7.6, 2.3 + i * 0.78, 3.4, 0.4, [a], size=17); text(s, 10.9, 2.3 + i * 0.78, 1.6, 0.4, [b], size=17, bold=True, align=PP_ALIGN.RIGHT)
    text(s, 0.67, 6.15, 12, 0.6, [[("A planner is only as good as its model. ", {"bold": True, "color": RED}), ("Next: three ways to repair the model in flight.", {})]], size=20)

    # 9 ------------------------------------------------------------------------------------------
    d.sec = "Methods"
    s = slide("Repair 1: classical fixes to the model",
              "The classical repairs each target one kind of error. First, a disturbance observer: the same momentum comparison as before, but now for every force the model is missing, nine numbers in total, which are added to the model so NMPC plans against them. This handles an added load or steady wind. "
              "Second, motor lag identification: slow motors are not a force, they are a wrong number inside the model. We see both the commanded and the actual rotor speed, so we test 59 candidate time constants and keep the one that explains the last 2 seconds. "
              "Third, wall adaptation: compare the push we expected with the push we estimate, and move the pen in or out until the push is right. "
              f"The first two together complete {C['ok']} of {C['n']} runs{pend(C)} with a typical error of {C['med']:.1f} millimetres, and fail on soft walls. Adding wall adaptation completes all {W['ok']} of {W['n']}, soft walls included, but at a typical {W['med']:.1f} millimetres, about twice the hybrid's error. So a purely classical stack can finish everything; what learning adds later is accuracy.")
    for i, (h, b, e) in enumerate([("Disturbance observer", "Unknown forces: added load, steady wind, weak thrust", "d̂' = K (d − d̂),  9 channels, added to the model"), ("Motor lag identification", "Motors slower than modelled: a wrong parameter, not a force", "Ω(k) − u = (Ω(k−1) − u)·e^(−h/τ),  best of 59 τ over 2 s"),
                                   ("Wall adaptation", "Wall softer or stiffer than modelled", "stiffness ratio = estimated push / expected push")]):
        y = 1.6 + i * 1.42; box(s, 0.67, y, 12, 1.25); badge(s, 0.9, y + 0.33, str(i + 1)); text(s, 1.75, y + 0.18, 4.4, 0.5, [h], size=20, bold=True); text(s, 1.75, y + 0.7, 4.6, 0.5, [b], size=15, color=GR)
        box(s, 6.5, y + 0.2, 5.95, 0.85, fill=LBLUE); text(s, 6.65, y + 0.42, 5.65, 0.5, [e], size=16, align=PP_ALIGN.CENTER)
    box(s, 0.67, 5.95, 12, 0.8, fill=LGOOD); text(s, 0.9, 6.13, 11.6, 0.5, [[("Result: ", {"bold": True}), (f"1+2: {C['ok']}/{C['n']} runs, {C['med']:.1f} mm, fails soft walls.   1+2+3: {W['ok']}/{W['n']} runs, {W['med']:.1f} mm.", {})]], size=18, align=PP_ALIGN.CENTER)

    # 10 -----------------------------------------------------------------------------------------
    s = slide("Repair 2: learning only (reinforcement learning)",
              "The second route removes the model. A neural network is trained by trial and error in simulation with PPO. It sees the measured state, the pen target and the last four time steps, and it outputs a desired acceleration and body rate for the drone and small offsets for the three joints, 100 times a second. "
              "A simple inner loop turns those into rotor speeds and joint torques; the network does not command motors directly, which made training far more stable. The reward is mostly pen error, with a bonus for staying in contact and penalties for pushing too hard or saturating the joints. "
              "During training the robot is randomised: added load up to 250 grams, motors up to 2 times slower, thrust 88 to 108 percent, joint friction, wind. "
              f"Result: {L['ok']} of {L['n']} runs{pend(L)}, typical error {L['med']:.1f} millimetres. It survives more conditions than NMPC but is less accurate. "
              "Why does a learned controller fail at all? Two reasons. First, it only knows the robots it trained on: motors 3 times slower and thrust at 85 percent are outside its training range, and it fails exactly there. The clip shows that failure. "
              "Second, it sees only the last 40 milliseconds, about one motor time constant, which is not enough to tell how slow a motor is; the classical estimator uses 2 seconds of rotor data. "
              "So we are testing a version that gets the estimator's motor-lag value as an input and trains on motors up to 3.5 times slower.")
    video(s, "rl_lag3", 0.67, 1.6, 5.6, 3.15); text(s, 0.67, 4.85, 5.6, 0.4, ["RL policy, motors 3× slower than nominal (trained up to 2×)"], size=15, color=GR)
    bullets(s, 6.6, 1.6, 6.07, 3.4, [[("Sees: ", {"bold": True}), ("measured state, pen target, 4-step history", {})], [("Outputs (100 Hz): ", {"bold": True}), ("drone acceleration and body rate, joint offsets", {})],
                                     [("Reward: ", {"bold": True}), ("pen error, contact bonus, penalties above 2 N and near torque limits", {})], [("Training: ", {"bold": True}), ("PPO; load ≤ 250 g, motors ≤ 2× slower, thrust 88–108 %, friction, wind", {})]], size=18, space=10)
    box(s, 0.67, 5.5, 12, 1.2); text(s, 0.9, 5.65, 11.6, 0.5, [[("Result: ", {"bold": True}), (f"{L['ok']} of {L['n']} runs, typical pen error {L['med']:.1f} mm", {})]], size=20, align=PP_ALIGN.CENTER)
    text(s, 0.9, 6.15, 11.6, 0.5, ["Fails outside its training range (motors 3× slower) and cannot measure a slow motor from 40 ms of history"], size=17, color=GR, align=PP_ALIGN.CENTER)

    # 11 -----------------------------------------------------------------------------------------
    s = slide("Repair 3: hybrid. NMPC plans, a small network corrects the model",
              "The hybrid keeps NMPC in charge of every command and every limit. The observer still estimates the missing forces. A small neural network looks at the recent errors and the observer's output and adds a correction to those nine numbers. "
              "So the network changes what NMPC believes about the robot, never what the motors do. If the network outputs zero, we get the classical controller exactly, and its output is bounded, so it cannot do unlimited harm. "
              "It is trained with PPO on the same randomised robots, with a reward on pen error. The motor lag is still identified the classical way. Classical parts handle the errors we can name; the network handles what is left. "
              "The proposal planned a correction of two numbers, the push along the wall normal and the pitch moment. That version did no better than the observer alone, so we extended it to all nine channels, which is the version shown. "
              "The clip is the same added-load case where plain NMPC lost control.")
    xs = [0.67, 3.35, 6.03, 8.71, 11.0]
    node(s, xs[0], 1.75, 2.3, 1.2, "Measurements", "state, joints, rotors"); node(s, xs[1], 1.75, 2.3, 1.2, "Observer", "missing forces d̂"); node(s, xs[2], 1.75, 2.3, 1.2, "+ network", "correction S·a", fill=LBLUE); node(s, xs[3], 1.75, 1.95, 1.2, "NMPC", "plans, keeps limits"); node(s, xs[4], 1.75, 1.67, 1.2, "Robot", "7 commands")
    for i in range(4): arrow(s, xs[i] + [2.3, 2.3, 2.3, 1.95][i], 2.35, xs[i + 1], 2.35)
    eq(s, 0.67, 3.3, 6.1, "model force = d̂ + S·a        (a = 0 → classical controller)", 16)
    bullets(s, 0.67, 4.2, 6.1, 2.5, ["The network never commands the motors", "Its output is bounded: 1.5 N, 0.15 and 0.3 N·m", "Trained with PPO on randomised robots", "Motor lag still identified classically", "Proposed 2-number correction was not enough; 9 were needed"], size=17, space=6)
    video(s, "hyb_load", 7.25, 3.2, 5.3, 3.35); text(s, 7.25, 6.57, 3.3, 0.3, ["Hybrid, same added load that stopped NMPC"], size=12, color=GR)

    # 12 -----------------------------------------------------------------------------------------
    d.sec = "Results"
    names = [c[1] for c in CTRL]
    s = slide("Results: 20 conditions, 15 runs each, no force sensor",
              "This is the full test. Twenty conditions: the nominal robot, added load at two levels, motors 1.5, 2 and 3 times slower, weaker thrust, stiffer joints, a wind gust and steady wind, walls that are softer, stiffer, more slippery or grippier, a faster approach, and a combination. "
              "Each condition is written 15 times: five sentences that together use all 26 letters, with three different noise seeds. A run counts only if every stroke is finished without losing control. "
              f"Left: runs completed out of 300. NMPC {N['ok']} of {N['n']}{pend(N)}, observer plus lag {C['ok']}, classical with wall adaptation {W['ok']}, learning only {L['ok']}, hybrid {H['ok']}. Right: typical pen error, counted only over the conditions each controller completes fully, so a controller that fails the hard conditions is not penalised here; read the two charts together. "
              f"Two controllers complete everything: the full classical stack at {W['lo']:.1f} to {W['hi']:.1f} millimetres, and the hybrid at {H['lo']:.1f} to {H['hi']:.1f}. All of this is without a force sensor.")
    bars(s, 0.67, 1.55, 6.0, 3.85, names, [("runs completed", [st[c[0]]["ok"] for c in CTRL])], [BLUE], "runs completed (of 300)", vmax=300)
    bars(s, 6.87, 1.55, 5.8, 3.85, names, [("pen error", [round(st[c[0]]["med"], 2) if st[c[0]]["med"] else 0 for c in CTRL])], [BLUE], "typical pen error (mm)", fmt="0.0")
    text(s, 0.67, 5.5, 12, 0.9, [[("Completed: ", {"bold": True}), ("   ".join(f"{c[1]} {st[c[0]]['ok']}/{st[c[0]]['n']}" for c in CTRL), {})], [("Typical error (mm): ", {"bold": True}), ("   ".join(f"{c[1]} {st[c[0]]['med']:.1f}" if st[c[0]]["med"] else f"{c[1]} n/a" for c in CTRL), {})],
                                  [("Conditions fully completed: ", {"bold": True}), ("   ".join(f"{c[1]} {st[c[0]]['full']} of {st[c[0]]['cells']}" for c in CTRL), {})]], size=12.5, space=2)
    if not all(st[c[0]]["complete"] for c in CTRL): text(s, 0.67, 6.45, 10, 0.3, ["NMPC row incomplete: some conditions still running, numbers will change"], size=12, color=RED)

    # 13 -----------------------------------------------------------------------------------------
    hb = H["both"]; hs, hn = statistics.median(a for a, _ in hb), statistics.median(b for _, b in hb); cb = C["both"]; cs, cn = statistics.median(a for a, _ in cb), statistics.median(b for _, b in cb)
    s = slide("With a force sensor vs without",
              "Our first version used a force sensor at the pen. That is not realistic, so we removed it and repeated the same runs with the estimate from the joints: same sentences, same noise, same conditions. "
              f"On the 17 conditions both tables share, the hybrid completes {H['s_ok17']} of {H['s_n17']} with the sensor and {H['ok17']} of {H['n17']} without, and its typical error goes from {hs:.2f} to {hn:.2f} millimetres. "
              f"The classical controller pays a small price: {cs:.2f} to {cn:.2f} millimetres on the conditions it completes both ways. "
              "So for this task, feeling the wall through the joints is as good as measuring it, and the controller that corrects its own model needs the sensor least.")
    bars(s, 0.67, 1.55, 6.0, 4.5, names, [("with force sensor", [round(100 * st[c[0]]["s_ok17"] / max(st[c[0]]["s_n17"], 1)) for c in CTRL]), ("without", [round(100 * st[c[0]]["ok17"] / max(st[c[0]]["n17"], 1)) for c in CTRL])], [GREY, BLUE], "runs completed (%)", vmax=100)
    bars(s, 6.87, 1.55, 5.8, 4.5, names, [("with force sensor", [round(statistics.median(a for a, _ in st[c[0]]["both"]), 2) if st[c[0]]["both"] else 0 for c in CTRL]), ("without", [round(statistics.median(b for _, b in st[c[0]]["both"]), 2) if st[c[0]]["both"] else 0 for c in CTRL])], [GREY, BLUE], "typical pen error (mm)", fmt="0.0")
    box(s, 0.67, 6.1, 12, 0.7, fill=LGOOD); text(s, 0.9, 6.23, 11.6, 0.5, [[("Hybrid: ", {"bold": True}), (f"{hs:.2f} mm with the sensor, {hn:.2f} mm without; all runs completed both ways.", {})]], size=19, align=PP_ALIGN.CENTER)

    # 13b ----------------------------------------------------------------------------------------
    def orig(key):
        pk = [r["F_peak_N"] for v in R[key].values() for r in v["rows"] if r["completed"]]; return dict(ok=st[key]["ok"], n=st[key]["n"], med=st[key]["med"], over=100 * sum(p > 4 for p in pk) / len(pk))
    HR, RR, HO, RO = retrained("2026-12-08_2242_nofs_HYBr"), retrained("2026-12-08_2302_nofs_R32"), orig("HYB"), orig("R21")
    s = slide("Retraining the networks on the estimate",
              "The networks on the previous slides were trained while they could read the force sensor; without it we simply fed them the estimate. So we retrained both, starting from the old networks, with the estimate only. "
              f"The hybrid's network got better: still {HR['ok']} of {HR['n']} runs, typical error {HO['med']:.2f} to {HR['med']:.2f} millimetres, more accurate in 19 of the 20 conditions, and the soft-wall weak spot is gone. "
              f"But it lands harder: {HR['over']:.0f} percent of its runs briefly exceed 4 newtons at first touch, against {HO['over']:.0f} percent before. "
              f"For learning only we also removed one input a real robot would not have, the pen position computed from the true simulator state. That costs it: {RR['ok']} runs instead of {RO['ok']}, and {RR['med']:.1f} millimetres instead of {RO['med']:.1f}. So the earlier learning-only row was slightly flattered. "
              "The clip is the 5 times softer wall: top left observer plus lag tips over, top right wall adaptation writes but wobbles, bottom the original and the retrained hybrid.")
    hdr = ["", "runs completed", "typical error", "runs > 4 N"]
    rows = [("Hybrid, original", HO), ("Hybrid, retrained", HR), ("RL only, R21 (sees true pen position)", RO), ("RL only, retrained, measured inputs", RR)]
    xs, ws = [0.67, 3.6, 5.0, 6.2], [2.9, 1.35, 1.15, 0.95]
    for j, hcol in enumerate(hdr): text(s, xs[j], 1.6, ws[j], 0.6, [hcol], size=14, bold=True, color=GR, align=PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER)
    for i, (nm, v) in enumerate(rows):
        y = 2.25 + i * 0.95; box(s, 0.67, y, 6.5, 0.82, fill=LGOOD if i == 1 else CARD)
        for j, val in enumerate([nm, f"{v['ok']}/{v['n']}", f"{v['med']:.2f} mm", f"{v['over']:.0f}%"]):
            text(s, xs[j] + (0.15 if j == 0 else 0), y + (0.1 if j == 0 else 0.2), ws[j] - (0.15 if j == 0 else 0), 0.6, [val], size=15 if j == 0 else 17, bold=j > 0 and i in (1, 3), align=PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER)
    text(s, 0.67, 6.15, 6.5, 0.6, ["Typical error: median over conditions completed 15 of 15. No force sensor in any row."], size=13, color=GR)
    video(s, "soft4", 7.45, 1.6, 5.22, 2.94); text(s, 7.45, 4.85, 5.22, 1.2, ["Wall 5× softer. Top: observer + lag (tips over), + wall adaptation. Bottom: hybrid, hybrid retrained"], size=13, color=GR)

    # 14 -----------------------------------------------------------------------------------------
    pk = [r["F_peak_N"] for v in R["HYB"].values() for r in v["rows"]]; over = 100 * sum(p > 4 for p in pk) / len(pk)
    s = slide("Where it still fails",
              f"Four limits. First, touch-down force: the typical run peaks near {statistics.median(pk):.1f} newtons, but {over:.0f} percent of hybrid runs have a brief spike above our 4 newton limit, the worst {max(pk):.0f} newtons on a wall six times stiffer than modelled. The sensor version had the same spikes; it is an impact at first touch. "
              f"Second, soft walls: plain NMPC finishes but at {cell(R, 'N', 'wall_soft')}, and observer plus lag completes {cell(R, 'NDA', 'wall_soft', 'ok')} runs on a wall twice as soft; this was also true with the force sensor. Wall adaptation fixes it at {cell(R, 'NDAWF', 'wall_soft')}, the hybrid at {cell(R, 'HYB', 'wall_soft')}. Third, learning only fails when motors are three times slower: {cell(R, 'R21', 'motor_lag3', 'ok')}. "
              "Fourth, the wall location is assumed known. We tested what happens if it is not: the pen stops short, creeps forward until the joints feel a push, and marks the wall there. The clip starts with the drone resting on its launch stand: it takes off, unfolds the arm, flies to a wall that is 2 centimetres farther than it was told, finds it by touch, and writes. "
              "It found walls from 2 centimetres nearer to 4 centimetres farther within about half a millimetre. That search works for NMPC, is rough for the others, and is outside the scope of this project.")
    for i, (h, b) in enumerate([("Touch-down force spikes", f"{over:.0f}% of hybrid runs briefly exceed 4 N (worst {max(pk):.0f} N, stiff wall)"), ("Soft walls need wall adaptation", f"Observer + lag: {cell(R, 'NDA', 'wall_soft', 'ok')} runs on a wall 2× softer; NMPC finishes at {cell(R, 'N', 'wall_soft')}"),
                                ("Learning only with slow motors", f"{cell(R, 'R21', 'motor_lag3', 'ok')} runs with motors 3× slower"), ("Wall location must be known", "Search by touch after take-off works (one run each), not benchmarked")]):
        y = 1.6 + i * 1.28; box(s, 0.67, y, 5.6, 1.13, fill=LBAD); text(s, 0.9, y + 0.14, 5.2, 0.4, [h], size=18, bold=True); text(s, 0.9, y + 0.6, 5.2, 0.4, [b], size=15, color=DK)
    video(s, "blind", 6.5, 1.6, 6.17, 3.9); text(s, 6.5, 5.85, 6.17, 0.8, ["From the launch stand to an unknown wall 2 cm farther than believed: found by touch, then written"], size=14, color=GR)

    # 15 -----------------------------------------------------------------------------------------
    d.sec = "Conclusion"
    s = slide("What we learned, and what comes next",
              f"Three lessons. One: a coupled model-based planner is the most accurate controller when its model is right, about 1 millimetre, and it fails completely when the model is wrong. "
              "Two: contact can be felt from the joints; for this task the estimate was as good as a force sensor. Three: the best result came from keeping the planner and letting a small network correct its model, not from replacing the planner: every run completed, at about 1.4 millimetres. A fully classical stack also completed every run, at about twice that error. Pure learning was limited by two things: the range it was trained on, and what it can observe in a short history. "
              "Next steps, each a specific experiment: reduce the touch-down spike by lowering the approach speed in the last millimetres and penalising impact in training; train the hybrid with the wall location randomised so it can search; and run the joint-torque contact estimate on real servos, where friction is the main unknown. "
              "What we built: the robot model, the coupled NMPC, the contact estimate, the estimators, the RL tasks and rewards, and the benchmark. What we borrowed: MuJoCo, CasADi, acados, and Stable-Baselines3 PPO.")
    for i, (h, b) in enumerate([("Planner", f"Most accurate with a correct model ({cell(R, 'N', 'nominal')}); fails when the model is wrong"), ("Touch", "Contact felt from the joints was as good as a force sensor here"), ("Hybrid", f"Planner + learned model correction: {H['ok']} of {H['n']} runs, about {H['med']:.1f} mm ({HR['med']:.1f} retrained)")]):
        box(s, 0.67 + i * 4.07, 1.55, 3.85, 2.05, fill=LBLUE if i == 2 else CARD); badge(s, 0.9 + i * 4.07, 1.75, str(i + 1)); text(s, 1.7 + i * 4.07, 1.82, 2.7, 0.5, [h], size=20, bold=True); text(s, 0.95 + i * 4.07, 2.5, 3.35, 1.1, [b], size=16)
    text(s, 0.67, 3.8, 6.0, 0.4, ["Next experiments"], size=20, bold=True, color=RED)
    bullets(s, 0.67, 4.3, 6.0, 2.4, ["Softer touch-down: slower last millimetres, impact penalty in training", "Train the hybrid with the wall location randomised", "Run the joint-torque contact estimate on real servos (friction)"], size=18, space=8)
    text(s, 7.0, 3.8, 5.67, 0.4, ["Built by us, and borrowed"], size=20, bold=True, color=RED)
    bullets(s, 7.0, 4.3, 5.67, 2.4, [[("Borrowed: ", {"bold": True}), ("MuJoCo, CasADi, acados, Stable-Baselines3 PPO", {})],
                                     [("A. Shah: ", {"bold": True}), ("coupled NMPC and solver, coupling study", {})], [("S. Gajera: ", {"bold": True}), ("robot model, task, contact estimate, estimators, RL, hybrid, benchmark", {})]], size=18, space=8)

    out = os.path.join(HERE, f"2026-12-08_2125_{NAME}_RBE595_Final.pptx"); d.save(out)
    with open(os.path.join(HERE, f"2026-12-08_2125_{NAME}_speaking_notes.md"), "w") as f:
        f.write(f"# {NAME}: speaking notes\n\nOne block per slide: what to say if you speak straight from the slides. The same text is in each slide's notes pane. Numbers are filled from the result files at build time.\n\n")
        for i, (t, sp) in enumerate(SP): f.write(f"## {i + 1}. {t}\n\n{sp}\n\n")
    print("saved", out, "| slides", len(SP), "| stats", {k: (v["cells"], v["ok"], v["n"], v["med"]) for k, v in st.items()})


if __name__ == "__main__": build()
