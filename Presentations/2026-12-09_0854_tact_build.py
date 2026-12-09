"""RBE 595 final deck, story order (2026-12-09 08:54): drones fly -> drones that work -> aerial manipulation -> scope -> model -> related work -> geometric
controller -> coupled NMPC -> its fixes -> RL -> pros and cons -> hybrid -> results -> limits.  Follows Sahil's outline; no force sensor anywhere (an ideal sensor
appears only as one reference line on the results slide).  WPI template, Arial.  Numbers are read from the result files at build time.  Raw clips, charts with axes and
legend only.  Speaking notes (casual, first person) go into the slide notes and 2026-12-09_0854_TACT_speaking_notes.md.
Run from the repo root:  python3 Presentations/2026-12-09_0854_tact_build.py"""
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
BLUE, GREY = RGBColor(0x25, 0x7D, 0xE0), RGBColor(0x8A, 0x8A, 0x8A)
NAME = "TACT"; FULL = "Torque-based Aerial Contact Tracking"; STAMP_OUT = "2026-12-09_0854"
A = os.path.join(HERE, f"{STAMP_OUT}_tact_assets") + "/"; os.makedirs(A, exist_ok=True)
MEDIA = os.path.join(REPO, "Media_results"); BENCH = os.path.join(REPO, "Code", "results", "am3_write", "bench")
STAMP = "2026-12-08_1838_nofs_"
CASES17 = ["nominal", "payload100g", "payload200g", "motor_slow", "motor_lag15", "motor_lag3", "kf90", "kf85", "damping3x", "gust_y", "wind_sine", "wall_soft", "wall_stiff", "wall_slippery", "wall_grippy", "approach_fast", "combo"]
CASES20 = CASES17 + ["wall_k02", "wall_k6", "wall_k10"]
# pure RL row: R33 (R32 + identified motor lag as input, lag randomised to 3.5x), no force sensor, measured inputs.  The other versions appear on the "what we tried" slide.
RL_BENCH = "2026-12-09_0701_nofs_R33"
RL_VERSIONS = [("R21m", "2026-12-09_0851_nofs_R21m"), ("R32", "2026-12-08_2302_nofs_R32"), ("R33", RL_BENCH)]
CTRL = [("N", "NMPC", STAMP + "N"), ("NDF", "+ observer", STAMP + "NDF"), ("NDA", "+ observer + lag", STAMP + "NDA"), ("NDAWF", "+ wall adapt.", STAMP + "NDAWF"),
        ("RL", "RL only", RL_BENCH), ("HYB", "Hybrid", "2026-12-08_2242_nofs_HYBr")]          # (key, label, result files); hybrid fine-tuned on the joint estimate
CLIPS = {"hyb_hi": ("2026-12-09_0719_deck_HYBr_hi", "HYBr", "iso", 0.9), "n_nominal": ("2026-12-08_2137_deck_N_abcd", "N", "chart", 0.9), "n_chart": ("2026-12-08_2137_deck_N_mpc", "N", "chart", 0.9),
         "n_load": ("2026-12-08_2120_deck_N_load", "N", "iso", 0.6), "hyb_load": ("2026-12-09_0719_deck_HYBr_load_robotics", "HYBr", "chart", 0.9),
         "blind": ("2026-12-09_0620_takeoff_blind_FIND", "N", "chart", 0.95)}
for f in sorted(glob.glob(os.path.join(MEDIA, "*_deck_R33_rl"))): CLIPS["rl_ok"] = (os.path.basename(f), "R33", "iso", 0.9)
for f in sorted(glob.glob(os.path.join(MEDIA, "*_deck_R33_lag3"))): CLIPS["rl_fail"] = (os.path.basename(f), "R33", "iso", 0.6)


# ------------------------------------------------------------------------------------------------ results
def load():
    R = {}
    for key, _, bench in CTRL:
        R[key] = {}
        for c in CASES20:
            f = os.path.join(BENCH, f"{bench}_lab{'' if c == 'nominal' else '_' + c}.json")
            if os.path.exists(f): d = json.load(open(f)); s = d["summary"]; R[key][c] = dict(ok=s["completed"], n=s["n"], rms=s["trace_rms_mean"], rows=d["rows"])
    return R


def rl_version(bench):
    """runs completed and median error over fully completed conditions, or None until all 20 conditions exist"""
    fs = [os.path.join(BENCH, f"{bench}_lab{'' if c == 'nominal' else '_' + c}.json") for c in CASES20]
    if not all(os.path.exists(f) for f in fs): return None
    ss = [json.load(open(f))["summary"] for f in fs]; full = [x["trace_rms_mean"] for x in ss if x["completed"] == x["n"]]
    return dict(ok=sum(x["completed"] for x in ss), n=sum(x["n"] for x in ss), med=statistics.median(full), slow=ss[CASES20.index("motor_slow")]["completed"], lag3=ss[CASES20.index("motor_lag3")]["completed"])


def stats(R):
    out = {}
    for key, _, _ in CTRL:
        r = R[key]; full = [v["rms"] for v in r.values() if v["ok"] == v["n"]]
        out[key] = dict(cells=len(r), ok=sum(v["ok"] for v in r.values()), n=sum(v["n"] for v in r.values()), full=len(full), complete=len(r) == len(CASES20),
                        med=statistics.median(full) if full else None, lo=min(full) if full else None, hi=max(full) if full else None)
    return out


def cell(R, key, c, what="rms"):
    v = R[key].get(c)
    if v is None: return "pending"
    return f"{v['ok']} of {v['n']}" if what == "ok" else (f"{v['rms']:.2f} mm" if v["ok"] else "none")


# ------------------------------------------------------------------------------------------------ assets
def ff(*a): subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)
def dur(f): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout)
SPD = {}


def clip(out, tag, name, crop, poster_s):
    """crop: 'iso' (top camera view of the 960 x 1080 render), 'chart' (views + side chart).  Clips longer than 25 s are sped up to about 20 s."""
    src = os.path.join(MEDIA, tag, f"{name}.mp4")
    if not os.path.exists(src): return
    vf = {"iso": "crop=960:540:0:0", "chart": "null"}[crop]; k = max(1, -(-int(dur(src)) // 20)) if dur(src) > 25 else 1; SPD[out] = k
    if k > 1: vf += f",setpts=PTS/{k}"
    ff("-i", src, "-vf", vf, "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-an", A + out + ".mp4")
    ff("-ss", f"{poster_s * dur(A + out + '.mp4'):.2f}", "-i", A + out + ".mp4", "-frames:v", "1", A + out + "_poster.png")


def raw(out, src, vf, poster="end"):
    """An older recording with its text band cropped off (raw video only)."""
    SPD[out] = 1; ff("-i", src, "-vf", vf, "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-an", A + out + ".mp4")
    ff(*(["-sseof", "-0.5"] if poster == "end" else ["-ss", str(poster)]), "-i", A + out + ".mp4", "-frames:v", "1", A + out + "_poster.png")


def video(sl, f, x, y, w, h):
    if SPD.get(f, 1) > 1: text(sl, x + w - 2.0, y + h + 0.02, 2.0, 0.3, [f"{SPD[f]}× speed"], size=12, color=GR, align=PP_ALIGN.RIGHT)
    if not os.path.exists(A + f + ".mp4"): box(sl, x, y, w, h, fill=CARD); text(sl, x, y + h / 2 - 0.2, w, 0.4, ["clip pending"], size=16, color=GR, align=PP_ALIGN.CENTER); return
    sl.shapes.add_movie(A + f + ".mp4", Inches(x), Inches(y), Inches(w), Inches(h), poster_frame_image=A + f + "_poster.png", mime_type="video/mp4")


def bars(sl, x, y, w, h, cats, series, colors, ytitle, vmax=None, fmt="0", size=14):
    cd = CategoryChartData(); cd.categories = cats
    for n, v in series: cd.add_series(n, v)
    ch = sl.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), cd).chart; ch.has_title = False; ch.has_legend = len(series) > 1
    if ch.has_legend: ch.legend.position = XL_LEGEND_POSITION.TOP; ch.legend.include_in_layout = False; ch.legend.font.size = Pt(size); ch.legend.font.name = FONT
    pl = ch.plots[0]; pl.gap_width = 70; pl.overlap = -10
    for s, c in zip(pl.series, colors): s.format.fill.solid(); s.format.fill.fore_color.rgb = c
    ca, va = ch.category_axis, ch.value_axis
    ca.tick_labels.font.size = Pt(size); ca.tick_labels.font.name = FONT; ca.format.line.color.rgb = GREY
    va.tick_labels.font.size = Pt(size); va.tick_labels.font.name = FONT; va.minimum_scale = 0; va.tick_labels.number_format = fmt; va.tick_labels.number_format_is_linked = False
    va.major_gridlines.format.line.color.rgb = RGBColor(0xE2, 0xE2, 0xE2); va.format.line.color.rgb = GREY
    if vmax: va.maximum_scale = vmax
    va.has_title = True; va.axis_title.text_frame.text = ytitle; r = va.axis_title.text_frame.paragraphs[0].runs[0]; r.font.size = Pt(size); r.font.bold = False; r.font.name = FONT


def node(sl, x, y, w, h, head, sub=None, fill=CARD, size=17):
    box(sl, x, y, w, h, fill=fill); text(sl, x + 0.1, y + (0.14 if sub else h / 2 - 0.2), w - 0.2, 0.4, [head], size=size, bold=True, align=PP_ALIGN.CENTER)
    if sub: text(sl, x + 0.1, y + 0.58, w - 0.2, h - 0.6, [sub] if isinstance(sub, str) else sub, size=size - 3, color=GR, align=PP_ALIGN.CENTER, space=3)


def eq(sl, x, y, w, s, size=19): box(sl, x, y, w, 0.62, fill=LBLUE); text(sl, x + 0.2, y + 0.12, w - 0.4, 0.4, [s], size=size, align=PP_ALIGN.CENTER)
def card(sl, x, y, w, h, i, head, body, fill=CARD, size=17):
    box(sl, x, y, w, h, fill=fill); badge(sl, x + 0.2, y + 0.2, str(i)); text(sl, x + 0.95, y + 0.25, w - 1.1, 0.5, [head], size=size + 2, bold=True); text(sl, x + 0.25, y + 0.95, w - 0.45, h - 1.0, body, size=size, space=4)
def band(sl, y, runs, fill=LBLUE, size=19): box(sl, 0.67, y, 12, 0.8, fill=fill); text(sl, 0.9, y + 0.17, 11.6, 0.5, [runs], size=size, align=PP_ALIGN.CENTER)


# ------------------------------------------------------------------------------------------------ deck
def build():
    R = load(); st = stats(R); N, F, C, W, L, H = (st[k] for k in ("N", "NDF", "NDA", "NDAWF", "RL", "HYB")); SP = []
    for out, (tag, name, crop, ps) in CLIPS.items(): clip(out, tag, name, crop, ps)
    LOOP = os.path.join(MEDIA, "AM3_LOOP_BvsN_hover_armonly_2026-10-27"); LS = json.load(open(os.path.join(LOOP, "summary.json")))
    raw("geo_B", os.path.join(LOOP, "raw_B_traj_iso.mp4"), "crop=640:328:0:72"); raw("geo_N", os.path.join(LOOP, "raw_N_traj_iso.mp4"), "crop=640:328:0:72,trim=0:13.6,setpts=PTS-STARTPTS")
    CIR = os.path.join(MEDIA, "AM3_BvsN_circle_2026-10-30_sepB"); CM = json.load(open(os.path.join(CIR, "circle_metrics.json")))
    for k, out in (("B", "circle_sep"), ("N", "circle_nmpc")): raw(out, os.path.join(CIR, f"raw_{k}_contact.mp4"), "crop=1280:550:0:140")
    d = Deck(); rl_src = "R33: no force sensor, measured inputs, motor-lag estimate as an extra input"; V = {k: rl_version(b) for k, b in RL_VERSIONS}

    def slide(title, speak):
        SP.append((title, speak)); return d.slide(title, speak)

    # 1 title ------------------------------------------------------------------------------------
    sp = (f"Hello everyone! I'm Sahil, and this is Aryan. Our project is called {NAME}, {FULL}. In short: we put an arm on a drone and taught it to write on a wall, precisely, while it is flying. "
          "We'll tell you how we got there, what worked, what didn't, and what we learned along the way. Everything you'll see is in simulation.")
    SP.append(("Title", sp)); d.title_slide(f"{NAME}: Precise Contact Control for a Flying Arm", f"{FULL}  |  NMPC, reinforcement learning, and a hybrid of both\nAryan Shah and Sahil Gajera  |  RBE 595 Optimal Control and RL  |  December 2026", sp)

    # 2 drones own the sky ----------------------------------------------------------------------
    d.sec = "Motivation"
    s = slide("Drones own the sky. Next: drones that work",
              "Let's start with something you all know: drones are already everywhere in the air. They deliver packages, they film, they map fields and they inspect bridges with cameras. But almost all of them do one thing: they fly and they look. "
              "Now imagine the same drone could also do something with its hands. Pick up a package, press a probe against a wall to check its thickness, write or mark something at height, or drop something exactly where it's needed. "
              "That would make the airspace a lot more useful, and it would replace scaffolding, lifts and rope access for many jobs. That's what aerial manipulation is about: a drone that interacts with the world instead of only flying through it.")
    text(s, 0.67, 1.6, 5.8, 0.5, ["Today: they fly and look"], size=22, bold=True, color=GR)
    for i, (h, b) in enumerate([("Delivery", "carry a package from A to B"), ("Filming and mapping", "cameras, surveys, farms"), ("Visual inspection", "look at bridges and power lines")]):
        node(s, 0.67, 2.25 + i * 1.25, 5.8, 1.05, h, b, fill=CARD, size=19)
    text(s, 6.87, 1.6, 5.8, 0.5, ["Next: they touch and work"], size=22, bold=True, color=RED)
    for i, (h, b) in enumerate([("Pick and place", "grab, carry, drop exactly"), ("Contact inspection", "press a probe on a surface"), ("Write and mark", "labels and lines at height")]):
        node(s, 6.87, 2.25 + i * 1.25, 5.8, 1.05, h, b, fill=LBLUE, size=19)
    band(s, 6.05, [("Aerial manipulation: ", {"bold": True, "color": RED}), ("give the drone an arm, and make it precise", {})])

    # 3 aerial manipulation ---------------------------------------------------------------------
    s = slide("Aerial manipulation: a drone with an arm",
              "So the idea is simple: attach a robot arm to a drone. The hard part is precision. A flying arm is one body, not a drone plus an arm. "
              "When the arm moves, it twists and pushes the drone. When the drone drifts or tilts, the pen at the end of a 35 centimetre arm moves with it. And when the pen touches the wall, the wall pushes back on the whole robot. "
              "Our arm is about a third of the total mass, so none of this is small. If you control the drone and the arm separately, they fight each other. That's the problem we wanted to solve: millimetre accuracy while touching a surface, on a robot that is never exactly what you modelled.")
    node(s, 0.67, 2.9, 3.0, 1.4, "Arm", "3 joints, 0.47 kg"); node(s, 5.17, 2.9, 3.0, 1.4, "Drone", "4 rotors, 1.05 kg"); node(s, 9.67, 2.9, 3.0, 1.4, "Wall", "pushes only when touched")
    arrow(s, 3.67, 3.3, 5.17, 3.3); arrow(s, 5.17, 3.9, 3.67, 3.9); arrow(s, 9.67, 3.6, 8.17, 3.6)
    text(s, 0.67, 1.75, 5.0, 0.9, [[("1  ", {"bold": True, "color": RED}), ("Arm motion twists and shifts the drone", {})]], size=19)
    text(s, 0.67, 4.6, 5.0, 0.9, [[("2  ", {"bold": True, "color": RED}), ("Drone drift moves the pen at the end of the arm", {})]], size=19)
    text(s, 7.2, 1.75, 5.47, 0.9, [[("3  ", {"bold": True, "color": RED}), ("The wall pushes back on the whole robot", {})]], size=19)
    text(s, 7.2, 4.6, 5.47, 0.9, ["The arm is about a third of the total mass"], size=17, color=GR)
    band(s, 5.9, [("Goal: ", {"bold": True, "color": RED}), ("millimetre accuracy while in contact, on a robot that is never exactly as modelled", {})])

    # 4 scope -------------------------------------------------------------------------------------
    s = slide("Our project scope",
              "Here's the plan we followed, and it's also the plan for this talk. First, build a model of the whole system: drone, arm and wall. Second, control it with a state-of-the-art model-based method, nonlinear model predictive control, NMPC. "
              "Third, break it on purpose: we test 20 conditions where the real robot differs from the model, like an extra load, slower motors, wind or a softer wall. Fourth, try the learning route, reinforcement learning, and test it the same way. "
              "Both have pros and cons, so fifth, we combine them into a hybrid. And finally we compare all of them on the same benchmark. One question runs through all of it: which model errors can classical estimation fix, and which need learning? "
              "And one more thing: there is no force sensor at the pen. The robot has to feel the wall through its own arm joints.")
    steps = [("Model", "drone + arm + wall"), ("NMPC", "plan both together"), ("Stress test", "20 model errors"), ("RL", "learn instead"), ("Hybrid", "NMPC + learned fix"), ("Compare", "same benchmark")]
    for i, (h, b) in enumerate(steps):
        x = 0.67 + i * 2.05; node(s, x, 1.9, 1.8, 1.45, h, b, fill=LBLUE if i in (1, 3, 4) else CARD, size=18)
        if i < 5: arrow(s, x + 1.8, 2.62, x + 2.05, 2.62)
        text(s, x, 1.5, 1.8, 0.35, [str(i + 1)], size=16, bold=True, color=RED, align=PP_ALIGN.CENTER)
    bullets(s, 0.67, 3.8, 12, 1.8, [[("Test task: ", {"bold": True}), ("write letters on a wall with a pen held by the arm", {})], [("No force sensor: ", {"bold": True}), ("the push from the wall is felt through the arm joints", {})],
                                     [("Everything in simulation: ", {"bold": True}), ("MuJoCo physics, realistic sensor noise", {})]], size=20, space=8)
    band(s, 5.9, [("Our question: ", {"bold": True, "color": RED}), ("which model errors can classical estimation fix, and which need learning?", {})])

    # 5 the model ---------------------------------------------------------------------------------
    d.sec = "Background"
    s = slide("Our robot model",
              "This is our robot. It's a quadrotor of about one kilogram with a three-joint arm of about half a kilogram, and a small pad at the end that acts as the pen. Total 1.52 kilograms. The model is our own, from earlier lab work. "
              "Everything runs in the MuJoCo physics simulator. A few assumptions to keep it honest and simple: the arm has three active joints and the wrist is locked, because we only need the pen position. The wall is flat and its location is known. Motors respond with a small lag. "
              "The controller can only use what a real lab robot would have: motion capture and an IMU for the drone, encoders on the joints, and the rotor speeds, all with realistic noise. It does not know about added loads, worn motors, wind or how stiff the wall is, and it has no force sensor at the pen.")
    box(s, 0.67, 1.6, 5.8, 5.1); text(s, 0.95, 1.8, 5.3, 0.5, ["The robot (simulated in MuJoCo)"], size=21, bold=True, color=RED)
    bullets(s, 0.95, 2.4, 5.3, 4.2, ["Quadrotor 1.05 kg + 3-joint arm 0.47 kg = 1.52 kg", "Arm reach about 35 cm, pad as the pen", "Wrist locked: only the pen position matters", "Flat wall, location known", "Motors respond with a small lag",
                                     "23 states, 7 commands (4 rotors, 3 joint torques)"], size=17, space=8)
    box(s, 6.87, 1.6, 5.8, 3.1, fill=LGOOD); text(s, 7.15, 1.8, 5.3, 0.5, ["Measured (with noise)"], size=21, bold=True)
    bullets(s, 7.15, 2.4, 5.3, 2.3, ["Pose and velocity: motion capture + IMU (0.3 mm, 0.1°)", "Joint angles and speeds: encoders", "Rotor speeds: motor telemetry"], size=17, space=8, mcolor=old.GOOD)
    box(s, 6.87, 4.9, 5.8, 1.8, fill=LBAD); text(s, 7.15, 5.1, 5.3, 0.5, ["Not known to the controller"], size=21, bold=True, color=RED)
    bullets(s, 7.15, 5.65, 5.3, 1.0, ["No force sensor at the pen", "Added load, motor wear, wind, wall stiffness"], size=17, space=6)

    # 6 related work ------------------------------------------------------------------------------
    s = slide("What others have done",
              "A quick look at what's been done before. Most contact work with drones uses a special drone with tilted rotors, which can push sideways without tilting, and the arm is often just a rigid rod or probe sticking out, with a force sensor at the tip. Bodie and colleagues and Tognon and colleagues did contact inspection this way. "
              "A recent preprint by Liu and colleagues is the closest to us: a normal quadrotor with a one-joint arm, a contact-aware MPC, and no force sensor. "
              "On the learning side, people have learned the error of a model and used it inside MPC, like Torrente and colleagues, or added a learned correction on top of a classical controller, which is residual RL from Johannink and colleagues. "
              "What we do differently: a normal quadrotor with a three-joint arm, no force sensor, and a side-by-side comparison of NMPC, RL and a hybrid under the same 20 kinds of model error.")
    card(s, 0.67, 1.55, 3.85, 3.55, 1, "Rigid probe", ["Fully actuated drone (tilted rotors)", "Arm = fixed rod or probe", "Force sensor at the tip", "Bodie 2021; Tognon 2019"])
    card(s, 4.74, 1.55, 3.85, 3.55, 2, "Contact-aware MPC", ["Normal quadrotor + 1-joint arm", "MPC with contact force, no force sensor", "Liu 2026 (preprint)"])
    card(s, 8.81, 1.55, 3.85, 3.55, 3, "Learning", ["Learned model error inside MPC (Torrente 2021)", "Residual RL on a classical controller (Johannink 2019)"])
    box(s, 0.67, 5.35, 12, 1.4, fill=LBLUE); text(s, 0.9, 5.5, 11.6, 0.5, [[("Ours: ", {"bold": True, "color": RED}), ("normal quadrotor + 3-joint arm, no force sensor,", {})]], size=19, align=PP_ALIGN.CENTER)
    text(s, 0.9, 5.98, 11.6, 0.5, ["NMPC vs RL vs hybrid, compared under the same 20 model errors"], size=19, align=PP_ALIGN.CENTER)

    # 7 the task ----------------------------------------------------------------------------------
    s = slide("Our test: writing letters on a wall",
              "To measure precise contact we picked one task: writing. It's a nice test because the pen has to stay in contact while it moves, not just touch once. The error is easy to see and easy to measure: the distance between the pen and the letter, in millimetres. "
              "And every run has all the parts of a real contact job, many times over: approach, touch-down, sliding, lift-off, and travel to the next stroke. "
              "The letters are 5 centimetres tall, the pen moves at 5 centimetres per second, and it should press with about 0.6 newtons, roughly the weight of 60 grams. Writing is our benchmark, not the end goal.")
    video(s, "hyb_hi", 0.67, 1.6, 6.4, 3.6)
    bullets(s, 7.4, 1.6, 5.3, 3.7, ["Continuous contact while moving", "Error is visible and measurable (mm)", "Approach, touch, slide, lift, travel: many times per run"], size=20)
    for i, (v, l) in enumerate([("5 cm", "letter height"), ("5 cm/s", "pen speed"), ("0.6 N", "target push"), ("mm", "pen error = metric")]):
        box(s, 0.67 + i * 3.05, 5.5, 2.85, 1.25, fill=LBLUE); text(s, 0.67 + i * 3.05, 5.6, 2.85, 0.6, [v], size=26, bold=True, color=RED, align=PP_ALIGN.CENTER); text(s, 0.67 + i * 3.05, 6.2, 2.85, 0.4, [l], size=15, color=GR, align=PP_ALIGN.CENTER)

    # 8 geometric controller ----------------------------------------------------------------------
    d.sec = "Approach"
    b, n = LS["B"], LS["N"]
    s = slide("Starting point: fly it with a geometric controller",
              "We started the classic way. The drone gets a geometric controller, the standard controller for quadrotors, and the arm gets its own joint controller. With the arm held still, the drone hovered fine, so step one worked. "
              f"Then we moved the arm in a loop, with the drone just trying to hover. On the left: the drone controller does not know what the arm is doing, so every arm motion is a surprise. It starts wobbling, the wobble grows, and after {b['t_end']:.1f} seconds it tips over {b['tilt_max_deg']:.0f} degrees and the safety stop ends the run. "
              f"On the right, the same arm motion with one controller that plans drone and arm together using the full model: the drone stays within {n['base_track_max_mm']:.1f} millimetres the whole time. That told us right away that we needed a coupled controller.")
    video(s, "geo_B", 0.67, 1.55, 5.9, 3.02); video(s, "geo_N", 6.77, 1.55, 5.9, 3.02)
    text(s, 0.67, 4.65, 5.9, 0.4, ["Geometric controller + separate arm"], size=17, bold=True); text(s, 6.77, 4.65, 5.9, 0.4, ["One coupled controller (NMPC)"], size=17, bold=True)
    for i, (lab, x, y) in enumerate([("Hover, arm still", "works", "works"), ("Arm moving in a loop", f"tips over at {b['t_end']:.1f} s", f"drone within {n['base_track_max_mm']:.1f} mm")]):
        yy = 5.15 + i * 0.62; box(s, 0.67, yy, 5.9, 0.52, fill=LGOOD if i == 0 else LBAD); text(s, 0.85, yy + 0.1, 3.0, 0.4, [lab], size=16); text(s, 3.4, yy + 0.1, 3.0, 0.4, [x], size=16, bold=True, align=PP_ALIGN.RIGHT)
        box(s, 6.77, yy, 5.9, 0.52, fill=LGOOD); text(s, 6.95, yy + 0.1, 3.0, 0.4, [lab], size=16); text(s, 9.5, yy + 0.1, 3.0, 0.4, [y], size=16, bold=True, align=PP_ALIGN.RIGHT)
    text(s, 0.67, 6.45, 12, 0.4, ["Clips show the first 13.6 s (the coupled run continues to 33 s)"], size=13, color=GR)

    # 9 circle ------------------------------------------------------------------------------------
    cb, cn = CM["B"], CM["N"]
    s = slide("First test on the wall: tracing a circle",
              "Next we put the pen on the wall. Our first contact task was a small circle, 2.5 centimetres, with the drone hovering in place and the arm drawing. Same robot, same wall, and the model is exactly right in both. "
              f"On the left, separate drone and arm controllers: {cb['trace_track_rms_mm']:.0f} millimetres of error, the drone drifts by up to {cb['base_max_mm']:.0f} millimetres, and the pen comes off the wall {cb['losses']} times. "
              f"On the right, the coupled NMPC: {cn['trace_track_rms_mm']:.1f} millimetres, the drone stays inside {cn['base_max_mm']:.1f} millimetres, and it never loses contact. "
              "So even with a perfect model, drone and arm have to be planned together. Every controller from here on uses the coupled model.")
    video(s, "circle_sep", 0.67, 1.55, 5.9, 2.54); video(s, "circle_nmpc", 6.77, 1.55, 5.9, 2.54)
    text(s, 0.67, 4.15, 5.9, 0.4, ["Separate drone and arm controllers"], size=18, bold=True); text(s, 6.77, 4.15, 5.9, 0.4, ["Coupled NMPC: one plan for both"], size=18, bold=True)
    for i, (lab, x, y) in enumerate([("Pen error on the circle", f"{cb['trace_track_rms_mm']:.1f} mm", f"{cn['trace_track_rms_mm']:.2f} mm"), ("Largest drone drift", f"{cb['base_max_mm']:.1f} mm", f"{cn['base_max_mm']:.2f} mm"), ("Contact lost", f"{cb['losses']} times", f"{cn['losses']} times")]):
        yy = 4.7 + i * 0.62; box(s, 0.67, yy, 5.9, 0.52, fill=LBAD); text(s, 0.85, yy + 0.1, 3.6, 0.4, [lab], size=16); text(s, 4.4, yy + 0.1, 2.0, 0.4, [x], size=16, bold=True, align=PP_ALIGN.RIGHT)
        box(s, 6.77, yy, 5.9, 0.52, fill=LGOOD); text(s, 6.95, yy + 0.1, 3.6, 0.4, [lab], size=16); text(s, 10.5, yy + 0.1, 2.0, 0.4, [y], size=16, bold=True, align=PP_ALIGN.RIGHT)

    # 10 NMPC -------------------------------------------------------------------------------------
    s = slide("The coupled controller: NMPC",
              "So how does the NMPC work? Fifty times a second it takes the measured state, uses the full model of drone, arm and wall to predict the next 0.2 seconds, and searches for the seven commands, four rotor speeds and three joint torques, that give the best future. "
              "Best means: small pen error first, then small drone error, small body and joint rates, and smooth commands, all inside the limits: rotor range, one newton-metre of joint torque, 15 degrees of tilt, 4 newtons of push. Only the first command is sent, and the plan is redone 20 milliseconds later. "
              f"The solver is acados with a real-time iteration; a cycle takes about 10 milliseconds. When the robot matches the model, it writes like this, at {cell(R, 'N', 'nominal')}, without a force sensor.")
    video(s, "n_nominal", 0.67, 1.55, 6.3, 3.98)
    eq(s, 0.67, 5.95, 12, "min  Σ ‖pen error‖² + ‖drone error‖² + ‖body and joint rates‖² + ‖Δu‖²      over 10 steps × 20 ms", 17)
    bullets(s, 7.2, 1.55, 5.47, 3.0, [[("Model: ", {"bold": True}), ("drone + arm + wall as one system", {})], [("Limits inside the plan: ", {"bold": True}), ("rotor range, 1 N·m joint torque, 15° tilt, 4 N push", {})],
                                      [("Loop: ", {"bold": True}), ("measure → predict 0.2 s → send first command → repeat at 50 Hz", {})], [("Solver: ", {"bold": True}), ("acados, about 10 ms per cycle", {})]], size=16, space=8)
    box(s, 7.2, 4.55, 5.47, 1.0, fill=LGOOD); text(s, 7.35, 4.62, 5.17, 0.9, [[("Model correct: ", {"bold": True}), (f"{cell(R, 'N', 'nominal')} pen error,", {})], [(f"{cell(R, 'N', 'nominal', 'ok')} runs", {})]], size=19, align=PP_ALIGN.CENTER, space=0)

    # 11 sensorless -------------------------------------------------------------------------------
    fh = statistics.mean(r["Fhat_rms_err_N"] for r in R["N"]["nominal"]["rows"])
    s = slide("Feeling the wall without a force sensor",
              "A pen doesn't have a force sensor, so how does the robot know it's touching the wall? It feels it through its own arm. The robot knows what torque it commanded at each joint and measures how the joints actually moved. The model says what motion those torques should give in free air. If the real motion is different, something is pushing, and near the wall that's the wall. "
              "We compare momentum instead of acceleration, because acceleration is too noisy. This is called a momentum observer. We read it from the three arm joints only, because the drone's own channels are polluted by thrust and wind errors. "
              f"In the chart, the dark line is the true push from the simulator and the blue line is our estimate: the average error is {fh:.2f} newtons on a 0.6 newton push. Touch is declared when the estimate stays above 0.15 newtons for 0.06 seconds. Every controller you'll see today uses this estimate.")
    video(s, "n_chart", 0.67, 1.55, 6.9, 4.36)
    for i, t in enumerate(["Commanded torque", "Model: expected motion", "Measured: actual motion", "Difference = push from the wall"]):
        box(s, 7.9, 1.55 + i * 0.86, 4.77, 0.7, fill=LBLUE if i == 3 else CARD); badge(s, 8.0, 1.62 + i * 0.86, str(i + 1), d=0.55, size=17); text(s, 8.7, 1.7 + i * 0.86, 3.9, 0.4, [t], size=18, bold=i == 3)
    eq(s, 7.9, 5.1, 4.77, "r = K·( p − ∫(τ_model + r) dt ),   p = M(x)·ν", 16)
    text(s, 0.67, 6.1, 12, 0.6, [[("Estimate error: ", {"bold": True}), (f"{fh:.2f} N on a 0.6 N push.   ", {}), ("Touch: ", {"bold": True}), ("above 0.15 N for 0.06 s.   ", {}), ("Read from the 3 arm joints.", {})]], size=18)

    # 12 where it breaks --------------------------------------------------------------------------
    s = slide("Where NMPC breaks: a wrong model",
              "Now the fun part: we change the real robot without telling the controller. Here we hang an extra load on the hand. The NMPC plans for a robot that doesn't exist: too little thrust, wrong joint torques, the error grows, and within a second or two it loses control. "
              "Same story when the motors respond twice as slowly as the model says. This isn't a tuning problem; any planner that trusts a wrong model does this. "
              f"Out of 15 runs each: nominal {cell(R, 'N', 'nominal', 'ok')}, added load {cell(R, 'N', 'payload200g', 'ok')}, slow motors {cell(R, 'N', 'motor_slow', 'ok')}. Over all 20 conditions it completes {N['ok']} of {N['n']} runs. So the next question is: how do we fix the model while the robot is flying?")
    video(s, "n_load", 0.67, 1.6, 6.4, 3.6); text(s, 0.67, 5.3, 6.4, 0.4, ["NMPC, added load the model does not know about"], size=15, color=GR)
    rows = [("Robot matches the model", cell(R, "N", "nominal", "ok"), LGOOD), ("Added load 200 g (unknown)", cell(R, "N", "payload200g", "ok"), LBAD), ("Motors 2× slower (unknown)", cell(R, "N", "motor_slow", "ok"), LBAD), ("Motors 1.5× slower", cell(R, "N", "motor_lag15", "ok"), LGOOD), ("Thrust 10% weaker", cell(R, "N", "kf90", "ok"), LGOOD)]
    text(s, 7.4, 1.6, 5.27, 0.4, [[("NMPC, runs completed", {"bold": True})]], size=19)
    for i, (a, v, f) in enumerate(rows):
        box(s, 7.4, 2.15 + i * 0.78, 5.27, 0.66, fill=f); text(s, 7.6, 2.3 + i * 0.78, 3.4, 0.4, [a], size=17); text(s, 10.9, 2.3 + i * 0.78, 1.6, 0.4, [v], size=17, bold=True, align=PP_ALIGN.RIGHT)
    text(s, 0.67, 6.15, 12, 0.6, [[("A planner is only as good as its model. ", {"bold": True, "color": RED}), ("Next: fix the model in flight.", {})]], size=20)

    # 13 fix 1: disturbance observer --------------------------------------------------------------
    pairs = [("payload100g", "Load 100 g"), ("payload200g", "Load 200 g"), ("kf85", "Thrust −15 %"), ("motor_lag15", "Motors 1.5× slower")]
    s = slide("NMPC fix 1: a disturbance observer",
              "The first fix is a disturbance observer. It's the same momentum trick as before, but now for every force and moment the model is missing: three forces and three moments on the drone, and one torque on each arm joint, nine numbers in total. "
              "Those nine numbers are added to the model, so the NMPC plans against them. Think of it as: the model is wrong by some unknown push, so estimate the push and include it. "
              f"That fixes errors that behave like a force: with the extra load, NMPC went from {cell(R, 'N', 'payload200g', 'ok')} to {cell(R, 'NDF', 'payload200g', 'ok')} runs. "
              f"But it's not free, and this surprised us. On the nominal robot the error went up from {cell(R, 'N', 'nominal')} to {cell(R, 'NDF', 'nominal')}, because the estimate is noisy. And with motors only 1.5 times slower it now fails, {cell(R, 'NDF', 'motor_lag15', 'ok')} runs, where plain NMPC was fine: a slow motor isn't a force, so the observer misreads it as a push and fights it. "
              f"It also loses the soft walls. So overall it completes {F['ok']} of {F['n']}, a bit fewer than plain NMPC. It fixes one kind of error and creates others; the next fix deals with the motors.")
    eq(s, 0.67, 1.6, 6.0, "d̂' = K (d − d̂),   9 channels, added to the model", 17)
    bullets(s, 0.67, 2.45, 6.0, 2.4, [[("Estimates: ", {"bold": True}), ("3 forces + 3 moments on the drone, 1 torque per arm joint", {})], [("Fixes: ", {"bold": True}), ("anything that acts like a push: load, weak thrust, wind", {})],
                                      [("Cost: ", {"bold": True}), (f"noisier (nominal {cell(R, 'N', 'nominal')} → {cell(R, 'NDF', 'nominal')}); misreads slow motors as a push", {})]], size=17, space=8)
    bars(s, 6.87, 1.55, 5.8, 4.2, [p[1] for p in pairs], [("NMPC", [R["N"][c]["ok"] if c in R["N"] else 0 for c, _ in pairs]), ("+ observer", [R["NDF"][c]["ok"] if c in R["NDF"] else 0 for c, _ in pairs])], [GREY, BLUE], "runs completed (of 15)", vmax=15)
    band(s, 5.95, [("Trade-off: ", {"bold": True}), (f"loads fixed; slow motors and soft walls lost (NMPC {N['ok']}/{N['n']} → {F['ok']}/{F['n']} runs)", {})], fill=LBLUE, size=17)

    # 14 fixes 2 and 3 ----------------------------------------------------------------------------
    s = slide("NMPC fixes 2 and 3: motor lag and wall stiffness",
              "Fix two is motor lag identification. We can see both the commanded and the actual rotor speed, so we test 59 candidate motor time constants and keep the one that best explains the last 2 seconds. The NMPC then plans with the right motor speed. "
              f"With the observer plus lag identification it completes {C['ok']} of {C['n']} runs, motors 2 times slower included: {cell(R, 'NDA', 'motor_slow', 'ok')}. What's left is soft walls: it presses into a wall that gives way, {cell(R, 'NDA', 'wall_soft', 'ok')} runs on a wall twice as soft. "
              f"Fix three is wall adaptation: compare the push we expected with the push we feel, estimate how stiff the wall really is, and adjust how deep the pen goes. With all three the classical stack completes all {W['ok']} of {W['n']} runs, but at a typical {W['med']:.1f} millimetres, about twice the hybrid you'll see later. So a fully classical controller can finish everything; it's just not very precise.")
    for i, (h, b, e) in enumerate([("Motor lag identification", "Motors slower than modelled: a wrong parameter", "Ω(k) − u = (Ω(k−1) − u)·e^(−h/τ),  best of 59 τ over 2 s"), ("Wall adaptation", "Wall softer or stiffer than modelled", "stiffness = felt push / expected push → adjust depth")]):
        y = 1.6 + i * 1.42; box(s, 0.67, y, 12, 1.25); badge(s, 0.9, y + 0.33, str(i + 2)); text(s, 1.75, y + 0.18, 4.4, 0.5, [h], size=20, bold=True); text(s, 1.75, y + 0.7, 4.6, 0.5, [b], size=15, color=GR)
        box(s, 6.5, y + 0.2, 5.95, 0.85, fill=LBLUE); text(s, 6.65, y + 0.42, 5.65, 0.5, [e], size=16, align=PP_ALIGN.CENTER)
    prog = [("N", "NMPC"), ("NDF", "+ observer"), ("NDA", "+ lag"), ("NDAWF", "+ wall")]
    for i, (k, lab) in enumerate(prog):
        x = 0.67 + i * 3.05; v = st[k]; box(s, x, 4.6, 2.85, 1.45, fill=LGOOD if v["ok"] == v["n"] else CARD)
        text(s, x, 4.68, 2.85, 0.4, [lab], size=16, color=GR, align=PP_ALIGN.CENTER); text(s, x, 5.08, 2.85, 0.5, [f"{v['ok']}/{v['n']}"], size=24, bold=True, color=RED, align=PP_ALIGN.CENTER)
        text(s, x, 5.6, 2.85, 0.4, [f"typical {v['med']:.1f} mm"], size=15, align=PP_ALIGN.CENTER)
        if i < 3: arrow(s, x + 2.85, 5.3, x + 3.05, 5.3)
    text(s, 0.67, 6.2, 12, 0.5, [[("Classical stack: ", {"bold": True}), (f"completes every run, but about {W['med']:.1f} mm, twice the hybrid's error", {})]], size=18)

    # 15 RL setup ---------------------------------------------------------------------------------
    s = slide("Route 2: reinforcement learning",
              "The other route is to drop the model and learn. A neural network is trained by trial and error in simulation with PPO. It sees the measured state, the pen target and the last four time steps, and 100 times a second it outputs a desired acceleration and body rate for the drone, plus small offsets for the three joints. "
              "A simple inner loop turns those into rotor speeds and joint torques. We tried letting the network command the motors directly, and training was much less stable, so we kept the inner loop. "
              "The reward is mostly pen error, a bonus for staying in contact, and penalties for pushing too hard or saturating the joints. And during training we randomise the robot: added load up to 250 grams, slower motors, thrust from 88 to 108 percent, joint friction, and wind. That's how it learns to be robust. "
              f"The version you see here also gets one extra input, the motor lag estimated by the classical method, and was trained on motors up to 3.5 times slower. Without a force sensor it completes {L['ok']} of {L['n']} runs at about {L['med']:.1f} millimetres.")
    video(s, "rl_ok", 0.67, 1.6, 5.6, 3.15); text(s, 0.67, 4.85, 5.6, 0.4, ["RL policy writing, nominal robot, no force sensor"], size=15, color=GR)
    bullets(s, 6.6, 1.6, 6.07, 3.4, [[("Sees: ", {"bold": True}), ("measured state, pen target, 4-step history", {})], [("Outputs (100 Hz): ", {"bold": True}), ("drone acceleration and body rate, joint offsets", {})],
                                     [("Reward: ", {"bold": True}), ("pen error, contact bonus, penalties above 2 N and near torque limits", {})], [("Randomised robots: ", {"bold": True}), ("load ≤ 250 g, motors ≤ 3.5× slower, thrust 88–108 %, friction, wind", {})], [("Extra input: ", {"bold": True}), ("motor lag from the classical estimator", {})]], size=17, space=8)
    band(s, 5.75, [("Result, no force sensor: ", {"bold": True}), (f"{L['ok']} of {L['n']} runs, typical pen error {L['med']:.1f} mm", {})], fill=LGOOD)
    text(s, 0.67, 6.6, 12, 0.3, [f"Policy: {rl_src}"], size=12, color=GR)

    # 16 RL explored ------------------------------------------------------------------------------
    fmt = lambda v: f"{v['ok']}/{v['n']} runs, {v['med']:.1f} mm" if v else "evaluating"
    r21, r32, r33 = V["R21m"], V["R32"], V["R33"]
    rlv = [("1  Trained with an ideal force signal", "", "base policy", CARD), ("2  Same policy, force felt through the joints", fmt(r21), f"motors 2× slower: {r21['slow']}/15" if r21 else "no retraining", LGOOD),
           ("3  Fine-tuned 8 M more steps on the joint force", fmt(r32), f"worse; motors 2× slower: {r32['slow']}/15", LBAD), ("4  + motor-lag input, motors up to 3.5× slower", fmt(r33), f"best RL; motors 2× slower: {r33['slow']}/15", LBLUE)]
    s = slide("RL: what we tried, and where it fails",
              "Here's the RL journey, step by step. Step one: we trained the policy with an ideal force signal, a clean signal to learn from. Step two: we simply swapped in the force felt through the joints, nothing else changed, and it kept writing"
              + (f", {r21['ok']} of {r21['n']} runs at about {r21['med']:.1f} millimetres. " if r21 else ". ") +
              f"So removing the sensor was not the problem. Step three: we fine-tuned it on the joint estimate for another 8 million steps, expecting it to get better. It got worse: {r32['med']:.1f} millimetres, and it lost every run with motors 2 times slower. Lesson: more training is not automatically better. "
              f"Step four: we gave it the motor lag from the classical estimator as an extra input and trained on motors up to 3.5 times slower. That's our best RL: {r33['ok']} of {r33['n']} runs at {r33['med']:.1f} millimetres, and motors 2 times slower are fixed, {r33['slow']} of 15. "
              f"But motors 3 times slower still fail, {r33['lag3']} of 15, even though that's inside its new training range; the clip shows it losing control. The classical controller handles that case, so it's learnable in principle; our guess is that PPO optimises the average robot, and those hard robots are a small slice of training. We haven't fixed that yet.")
    for i, (a, v, c, f) in enumerate(rlv):
        y = 1.6 + i * 0.86; box(s, 0.67, y, 7.0, 0.76, fill=f); text(s, 0.85, y + 0.16, 4.1, 0.45, [a], size=15)
        text(s, 4.6, y + 0.05, 2.95, 0.35, [v], size=15, bold=True, align=PP_ALIGN.RIGHT); text(s, 4.6, y + 0.4, 2.95, 0.3, [c], size=12, color=GR, align=PP_ALIGN.RIGHT)
    video(s, "rl_fail", 7.95, 1.6, 4.72, 2.66); text(s, 7.95, 4.3, 4.72, 0.4, ["Best RL, motors 3× slower: loses control"], size=14, color=GR)
    bullets(s, 0.67, 5.2, 12, 1.6, [[("Removing the sensor was not the problem: ", {"bold": True}), ("step 2 still writes", {})], [("More training is not always better: ", {"bold": True}), ("step 3 got worse", {})],
                                     [("Still open: ", {"bold": True}), (f"motors 3× slower fail ({r33['lag3']}/15) even inside the training range", {})]], size=17, space=5)

    # 17 pros and cons ----------------------------------------------------------------------------
    s = slide("NMPC or RL? Both have pros and cons",
              f"So where are we? NMPC is the most precise controller we have when the model is right, about {cell(R, 'N', 'nominal')}, it respects every limit, and you can see exactly why it does what it does. But it trusts its model completely, and when the model is wrong it falls out of the sky: {N['ok']} of {N['n']} runs. "
              f"RL survives more of the model errors, {L['ok']} of {L['n']}, because it was trained on many different robots. But it's less precise, around {L['med']:.1f} millimetres, it still fails some hard cases like motors 3 times slower, and there's no guarantee on limits. "
              "So the obvious question: can we keep the planner, with its precision and its limits, and use learning only for the part of the model the planner gets wrong? That's the hybrid.")
    for j, (head, pro, con, fill) in enumerate([("NMPC (model-based)", [f"Most precise when the model is right ({cell(R, 'N', 'nominal')})", "Keeps every limit: tilt, torque, push", "Explainable: a plan you can inspect"], ["Trusts the model completely", f"Wrong model → loses control ({N['ok']}/{N['n']} runs)"], LBLUE),
                                                ("RL (learned)", [f"Survives more model errors ({L['ok']}/{L['n']} runs)", "Trained on many random robots"], [f"Less precise (about {L['med']:.1f} mm)", "Fails some hard cases (motors 3× slower)", "No guarantee on limits"], CARD)]):
        x = 0.67 + j * 6.2; box(s, x, 1.55, 5.8, 4.2, fill=fill); text(s, x + 0.25, 1.7, 5.3, 0.5, [head], size=22, bold=True, color=RED)
        bullets(s, x + 0.25, 2.3, 5.3, 1.8, ["+  " + p for p in pro], size=17, space=5, mcolor=old.GOOD); bullets(s, x + 0.25, 4.1, 5.3, 1.6, ["−  " + c for c in con], size=17, space=5)
    band(s, 5.95, [("Idea: ", {"bold": True, "color": RED}), ("keep the planner, and learn only what its model gets wrong", {})])

    # 18 hybrid -----------------------------------------------------------------------------------
    s = slide("The hybrid: NMPC + a learned model fix",
              "Here's the hybrid. NMPC is still in charge of every command and every limit. The disturbance observer still estimates the missing forces, and the motor lag is still identified the classical way. "
              "On top of that, a small neural network looks at the recent errors and the observer's output and adds a correction to those nine force numbers. So the network changes what NMPC believes about the robot, never what the motors do. "
              "If the network outputs zero, you get the classical controller exactly, and its output is bounded, so it can't do unlimited harm. It's trained with PPO on the same random robots, first with an ideal force signal, then fine-tuned on the joint estimate. "
              "We first tried a correction of only two numbers, as in our proposal; that was no better than the observer alone, so we went to all nine. The clip is the same added load that made plain NMPC crash.")
    xs = [0.67, 3.35, 6.03, 8.71, 11.0]
    node(s, xs[0], 1.75, 2.3, 1.2, "Measurements", "state, joints, rotors"); node(s, xs[1], 1.75, 2.3, 1.2, "Observer", "missing forces d̂"); node(s, xs[2], 1.75, 2.3, 1.2, "+ network", "correction S·a", fill=LBLUE); node(s, xs[3], 1.75, 1.95, 1.2, "NMPC", "plans, keeps limits"); node(s, xs[4], 1.75, 1.67, 1.2, "Robot", "7 commands")
    for i in range(4): arrow(s, xs[i] + [2.3, 2.3, 2.3, 1.95][i], 2.35, xs[i + 1], 2.35)
    eq(s, 0.67, 3.3, 6.1, "model force = d̂ + S·a        (a = 0 → classical controller)", 16)
    bullets(s, 0.67, 4.2, 6.1, 2.5, ["The network never commands the motors", "Its output is bounded: 1.5 N, 0.15 and 0.3 N·m", "PPO on random robots; fine-tuned on the joint estimate", "Motor lag still identified classically", "2-number correction was not enough; 9 were needed"], size=17, space=6)
    video(s, "hyb_load", 7.25, 3.2, 5.3, 3.35); text(s, 7.25, 6.57, 3.3, 0.3, ["Hybrid, same added load that stopped NMPC"], size=12, color=GR)

    # 19 results ----------------------------------------------------------------------------------
    d.sec = "Results"
    names = [c[1] for c in CTRL]
    s = slide("Results: 20 conditions × 15 runs, no sensor",
              "Here's everything side by side. Twenty conditions: the nominal robot, added load, motors 1.5, 2 and 3 times slower, weaker thrust, stiffer joints, a gust and steady wind, softer, stiffer, slippery or grippy walls, a faster approach, and a combination. Each one is written 15 times. A run only counts if every stroke is finished without losing control. "
              f"On the left, runs completed out of 300: NMPC {N['ok']}, plus observer {F['ok']}, plus lag {C['ok']}, plus wall adaptation {W['ok']}, RL only {L['ok']}, hybrid {H['ok']}. On the right, the typical pen error, over the conditions each controller fully completes, so read the two together. "
              f"Two controllers complete everything: the full classical stack at about {W['med']:.1f} millimetres, and the hybrid at about {H['med']:.1f}, the best of all. And for reference: with an ideal force sensor instead of our joint estimate, the hybrid was about the same, 1.4 millimetres. So feeling the wall through the joints was good enough.")
    bars(s, 0.67, 1.55, 6.0, 3.95, names, [("runs completed", [st[c[0]]["ok"] for c in CTRL])], [BLUE], "runs completed (of 300)", vmax=300, size=13)
    bars(s, 6.87, 1.55, 5.8, 3.95, names, [("pen error", [round(st[c[0]]["med"], 2) if st[c[0]]["med"] else 0 for c in CTRL])], [BLUE], "typical pen error (mm)", fmt="0.0", size=13)
    text(s, 0.67, 5.5, 12, 0.5, [[("Completed: ", {"bold": True}), ("   ".join(f"{c[1]} {st[c[0]]['ok']}" for c in CTRL), {})], [("Typical error (mm): ", {"bold": True}), ("   ".join(f"{c[1]} {st[c[0]]['med']:.1f}" for c in CTRL), {})]], size=13, space=2)
    band(s, 5.98, [("Hybrid: ", {"bold": True}), (f"{H['ok']}/{H['n']} runs, {H['lo']:.1f}–{H['hi']:.1f} mm.   ", {}), ("Reference with an ideal force sensor: about 1.4 mm", {"color": GR})], fill=LGOOD, size=17)

    # 20 where it fails ---------------------------------------------------------------------------
    pk = [r["F_peak_N"] for v in R["HYB"].values() for r in v["rows"]]; over = 100 * sum(p > 4 for p in pk) / len(pk)
    s = slide("Limitations: where it still fails",
              f"We want to be honest about where this still fails. One: touch-down. A typical run peaks around {statistics.median(pk):.1f} newtons, but {over:.0f} percent of hybrid runs have a short spike above our 4 newton limit when the pen first hits the wall, the worst {max(pk):.0f} newtons on a very stiff wall. The pen arrives at up to 5 centimetres per second, and that's an impact. "
              f"Two: soft walls need wall adaptation; plain NMPC finishes at {cell(R, 'N', 'wall_soft')}. Three: RL alone still fails when motors are 3 times slower, even though it trained on that. "
              "Four: we assume we know where the wall is. We did try the case where we don't: the drone starts on its launch stand, takes off, flies to a wall that's 2 centimetres farther than it thinks, creeps forward until the joints feel a push, and writes there. That works, but it's a demo, not part of the benchmark. "
              "And of course, all of this is simulation.")
    for i, (h, b) in enumerate([("Touch-down force spikes", f"{over:.0f}% of hybrid runs briefly exceed 4 N (worst {max(pk):.0f} N, stiff wall)"), ("Soft walls need wall adaptation", f"Plain NMPC finishes a 2× softer wall at {cell(R, 'N', 'wall_soft')}"),
                                ("RL only: slow motors", f"{cell(R, 'RL', 'motor_lag3', 'ok')} runs with motors 3× slower"), ("Wall location must be known", "Search by touch after take-off works (demo), not benchmarked"), ("Simulation only", "Real servos have friction the model does not")]):
        y = 1.55 + i * 1.03; box(s, 0.67, y, 5.6, 0.92, fill=LBAD); text(s, 0.9, y + 0.08, 5.2, 0.4, [h], size=17, bold=True); text(s, 0.9, y + 0.47, 5.2, 0.4, [b], size=14, color=DK)
    video(s, "blind", 6.5, 1.6, 6.17, 3.9); text(s, 6.5, 5.85, 6.17, 0.8, ["From the launch stand to a wall 2 cm farther than believed: found by touch, then written"], size=14, color=GR)

    # 21 conclusion -------------------------------------------------------------------------------
    d.sec = "Conclusion"
    s = slide("What we learned, and what comes next",
              f"To wrap up, three things we learned. One: a coupled planner is the most precise controller when its model is right, and it fails completely when it isn't. Two: you don't need a force sensor at the pen; feeling the wall through the arm joints was as good as an ideal sensor here. "
              f"Three: the best result came from keeping the planner and letting a small network fix its model, not from replacing the planner: every run completed, at about {H['med']:.1f} millimetres. A fully classical stack also finished everything, at about twice the error, and RL alone was less precise and still failed the hardest robots. "
              "Next, we'd soften the touch-down by slowing the last few millimetres and penalising impact in training, train the hybrid to find the wall by itself, and try the joint-torque estimate on real servos. "
              "Aryan built the coupled NMPC and the solver; I built the robot model, the task, the contact estimate, the estimators, RL and the hybrid. Thanks a lot for listening, and we're happy to take questions!")
    for i, (h, b) in enumerate([("Planner", f"Most precise with a correct model ({cell(R, 'N', 'nominal')}); fails when the model is wrong"), ("Touch", "Feeling the wall through the joints was as good as an ideal force sensor here"), ("Hybrid", f"Planner + learned model fix: {H['ok']} of {H['n']} runs, about {H['med']:.1f} mm")]):
        box(s, 0.67 + i * 4.07, 1.55, 3.85, 2.05, fill=LBLUE if i == 2 else CARD); badge(s, 0.9 + i * 4.07, 1.75, str(i + 1)); text(s, 1.7 + i * 4.07, 1.82, 2.7, 0.5, [h], size=20, bold=True); text(s, 0.95 + i * 4.07, 2.5, 3.35, 1.1, [b], size=16)
    text(s, 0.67, 3.8, 6.0, 0.4, ["Next"], size=20, bold=True, color=RED)
    bullets(s, 0.67, 4.3, 6.0, 2.4, ["Softer touch-down: slower last millimetres, impact penalty", "Hybrid that finds the wall by itself", "Joint-torque contact estimate on real servos"], size=18, space=8)
    text(s, 7.0, 3.8, 5.67, 0.4, ["Who did what"], size=20, bold=True, color=RED)
    bullets(s, 7.0, 4.3, 5.67, 2.4, [[("A. Shah: ", {"bold": True}), ("coupled NMPC and solver, coupling study", {})], [("S. Gajera: ", {"bold": True}), ("robot model, task, contact estimate, estimators, RL, hybrid, benchmark", {})],
                                     [("Borrowed: ", {"bold": True}), ("MuJoCo, CasADi, acados, Stable-Baselines3", {})]], size=17, space=8)
    text(s, 0.67, 6.45, 12, 0.4, ["Thank you! Questions?"], size=22, bold=True, color=RED, align=PP_ALIGN.CENTER)

    out = os.path.join(HERE, f"{STAMP_OUT}_{NAME}_RBE595_Final.pptx"); d.save(out)
    with open(os.path.join(HERE, f"{STAMP_OUT}_{NAME}_speaking_notes.md"), "w") as f:
        f.write(f"# {NAME}: speaking notes\n\nOne block per slide, casual and first person. The same text is in each slide's notes pane. Numbers are filled from the result files at build time. RL row: {rl_src}.\n\n")
        for i, (t, sp) in enumerate(SP): f.write(f"## {i + 1}. {t}\n\n{sp}\n\n")
    print("saved", out, "| slides", len(SP), "| RL:", RL_BENCH, "| stats", {k: (v["cells"], v["ok"], v["n"], round(v["med"], 2) if v["med"] else None) for k, v in st.items()})


if __name__ == "__main__": build()
