"""Final decks 2026-12-04 15:30 on the WPI weekly-progress template (Arial, WPI crimson): RBE595 optimal-control deck and RBE594 capstone deck.
Run: python3 Presentations/2026-12-04_1530_build_decks.py   (template copy and assets in Presentations/2026-12-04_1530_assets/)"""
import json, copy
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.oxml.ns import qn

ROOT = "/home/pinaka/arm_optimal/"
A = ROOT + "Aerial-Manipulation-Coupled-NMPC/Presentations/2026-12-04_1530_assets/"
TEMPLATE = "/home/pinaka/Downloads/temp/Weekly_Progress_Aerial_Manipulator 1.pptx"
RED, DK, GR, CARD, WHITE = RGBColor(0xAB, 0x19, 0x2D), RGBColor(0x27, 0x26, 0x26), RGBColor(0x6D, 0x6D, 0x6D), RGBColor(0xF2, 0xF2, 0xF2), RGBColor(0xFF, 0xFF, 0xFF)
GOOD, BAD = RGBColor(0x2E, 0x7D, 0x32), RGBColor(0xAB, 0x19, 0x2D)
LGOOD, LBAD, LBLUE = RGBColor(0xE3, 0xF1, 0xE4), RGBColor(0xF8, 0xE1, 0xE4), RGBColor(0xE6, 0xEC, 0xF5)
FONT = "Arial"


class Deck:
    def __init__(self):
        self.prs = Presentation(TEMPLATE); self.L = {l.name: l for l in self.prs.slide_layouts}
        ids = self.prs.slides._sldIdLst
        for s in list(ids): self.prs.part.drop_rel(s.get(qn("r:id"))); ids.remove(s)

    def title_slide(self, title, sub, notes):
        sl = self.prs.slides.add_slide(self.L["Title Slide"]); sl.shapes.title.text = title
        sl.placeholders[1].text = sub; sl.notes_slide.notes_text_frame.text = notes; return sl

    sec = None

    def slide(self, title, notes):
        sl = self.prs.slides.add_slide(self.L["Title Only"]); sl.shapes.title.text = title; sl.notes_slide.notes_text_frame.text = notes
        n = len(self.prs.slides._sldIdLst)
        text(sl, 0.67, 7.0, 4.0, 0.35, [[(str(n), {"bold": True, "color": RED}), (f"   {self.sec}" if self.sec else "", {"color": GR})]], size=13)
        return sl

    def save(self, f): self.prs.save(f)


def text(sl, x, y, w, h, paras, size=20, color=DK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space=8):
    """paras: list of str, or list of runs [(str, {size, bold, color, italic})] per paragraph."""
    tb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0; tf.vertical_anchor = anchor
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph(); para.alignment = align; para.space_after = Pt(space)
        for r in (p if isinstance(p, list) else [(p, {})]):
            t, o = r if isinstance(r, tuple) else (r, {})
            run = para.add_run(); run.text = t; f = run.font; f.name = FONT; f.size = Pt(o.get("size", size)); f.bold = o.get("bold", bold)
            f.italic = o.get("italic", False); f.color.rgb = o.get("color", color)
    return tb


def bullets(sl, x, y, w, h, items, size=20, mark="•", mcolor=RED, space=12):
    paras = [[(mark + "  ", {"color": mcolor, "bold": True, "size": size})] + ([(t, {})] if isinstance(t, str) else t) for t in items]
    return text(sl, x, y, w, h, paras, size=size, space=space)


def box(sl, x, y, w, h, fill=CARD, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    s = sl.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h)); s.fill.solid(); s.fill.fore_color.rgb = fill
    if line is None: s.line.fill.background()
    else: s.line.color.rgb = line; s.line.width = Pt(1.5)
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE: s.adjustments[0] = 0.06
    return s


def badge(sl, x, y, label, d=0.6, fill=RED, size=20):
    c = box(sl, x, y, d, d, fill=fill, shape=MSO_SHAPE.OVAL); tf = c.text_frame; tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER; r = p.add_run(); r.text = label; r.font.size = Pt(size); r.font.bold = True; r.font.color.rgb = WHITE; r.font.name = FONT


def arrow(sl, x1, y1, x2, y2, color=RED):
    c = sl.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)); c.line.color.rgb = color; c.line.width = Pt(3)
    ln = c.line._get_or_add_ln(); ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))


def card(sl, x, y, w, h, n, head, body, fill=CARD, size=18):
    box(sl, x, y, w, h, fill=fill); badge(sl, x + 0.25, y + 0.25, n)
    text(sl, x + 1.0, y + 0.28, w - 1.2, 0.6, [head], size=size + 2, bold=True)
    text(sl, x + 0.3, y + 1.05, w - 0.6, h - 1.2, [body] if isinstance(body, str) else body, size=size, color=DK)


def video(sl, f, x, y, w, h):
    return sl.shapes.add_movie(A + f, Inches(x), Inches(y), Inches(w), Inches(h), poster_frame_image=A + f.replace(".mp4", "_poster.png"), mime_type="video/mp4")


def pic(sl, f, x, y, w=None, h=None):
    return sl.shapes.add_picture(A + f, Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)


def bar_chart(sl, x, y, w, h, cats, vals, colors, title, fmt='0.0', vmax=None, horizontal=False, size=16):
    cd = CategoryChartData(); cd.categories = cats; cd.add_series(title, vals)
    kind = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    ch = sl.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd).chart
    ch.has_title = True; ch.chart_title.text_frame.text = title
    tp = ch.chart_title.text_frame.paragraphs[0]; tp.runs[0].font.size = Pt(size); tp.runs[0].font.bold = True; tp.runs[0].font.name = FONT; tp.runs[0].font.color.rgb = DK
    ch.has_legend = False; pl = ch.plots[0]; pl.gap_width = 60; pl.has_data_labels = True
    dl = pl.data_labels; dl.number_format = fmt; dl.number_format_is_linked = False; dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = Pt(size); dl.font.bold = True; dl.font.name = FONT
    for i, c in enumerate(colors):
        pt = pl.series[0].points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = c
    ca, va = ch.category_axis, ch.value_axis
    ca.tick_labels.font.size = Pt(size - 2); ca.tick_labels.font.name = FONT; ca.format.line.color.rgb = GR
    va.visible = False; va.has_major_gridlines = False; va.minimum_scale = 0
    if vmax: va.maximum_scale = vmax
    if horizontal: ca.reverse_order = True
    return ch


def line_chart(sl, x, y, w, h, cats, series, colors, title, size=16):
    cd = CategoryChartData(); cd.categories = cats
    for n, v in series: cd.add_series(n, v)
    ch = sl.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(x), Inches(y), Inches(w), Inches(h), cd).chart
    ch.has_title = True; ch.chart_title.text_frame.text = title
    r = ch.chart_title.text_frame.paragraphs[0].runs[0]; r.font.size = Pt(size); r.font.bold = True; r.font.name = FONT
    ch.has_legend = True; ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False; ch.legend.font.size = Pt(size - 2); ch.legend.font.name = FONT
    for s, c in zip(ch.plots[0].series, colors):
        s.format.line.color.rgb = c; s.format.line.width = Pt(3.5); s.smooth = False
        s.marker.format.fill.solid(); s.marker.format.fill.fore_color.rgb = c; s.marker.format.line.color.rgb = c; s.marker.size = 9
    ca, va = ch.category_axis, ch.value_axis
    ca.tick_labels.font.size = Pt(size - 2); ca.tick_labels.font.name = FONT
    va.tick_labels.font.size = Pt(size - 2); va.tick_labels.font.name = FONT; va.minimum_scale = 0; va.maximum_scale = 100
    va.major_gridlines.format.line.color.rgb = RGBColor(0xDD, 0xDD, 0xDD); va.tick_labels.number_format = '0"%"'; va.tick_labels.number_format_is_linked = False
    return ch


def caption(sl, x, y, w, s, size=15): return text(sl, x, y, w, 0.5, [s], size=size, color=GR)


# =============================================================================== RBE595 optimal control deck
def optimal():
    d = Deck(); T = json.load(open(ROOT + "Aerial-Manipulation-Coupled-NMPC/Code/results/am3_write/2026-12-01_1943_final_table_lab.json"))
    d.title_slide("Teaching a Drone to Write on a Wall",
                  "NMPC, reinforcement learning, and both together\nAryan Shah and Sahil Gajera  |  RBE 595 Optimal Control and RL  |  December 2026",
                  "Aryan built the vehicle model and the coupled NMPC; Sahil built the writing task, RL, estimators and benchmark. We compare three ways to control a flying robot that writes on a wall: model predictive control, reinforcement learning, "
                  "and a mix where learning corrects the model. We will show where each works and where each breaks.")

    d.sec = "Motivation"
    s = d.slide("The goal: write a sentence while flying",
                "This is our best controller writing HELLO WPI, in simulation, at twice real speed. Three things happen at once: the drone "
                "flies next to the wall, the arm moves the pen along each letter, and the pen presses lightly, about 0.6 newtons, the weight "
                "of a 60 gram object. Everything in this talk is about doing that when the model of the robot is wrong.")
    video(s, "o_goal.mp4", 0.67, 1.55, 4.4, 4.95); caption(s, 0.67, 6.55, 4.6, "Best controller, simulation, 2× speed")
    card(s, 5.6, 1.6, 7.0, 1.45, "1", "Fly", "Hold the drone steady next to the wall")
    card(s, 5.6, 3.25, 7.0, 1.45, "2", "Reach", "Move a 3-joint arm along every letter")
    card(s, 5.6, 4.9, 7.0, 1.45, "3", "Press", "Keep a light touch on the wall, about the weight of 60 g")

    d.sec = "Challenges"
    s = d.slide("Why this is hard",
                "First, coupling: the arm and the drone push on each other, so every arm motion disturbs the drone. A controller that treats them "
                "separately drifted 3 to 13 centimetres; ours stayed within a millimetre. Second, contact: the wall pushes back only when "
                "touched, and very stiffly. Third, unknowns: payload, worn motors, wind and how soft the wall is are never known exactly.")
    card(s, 0.67, 1.7, 3.85, 4.4, "1", "Coupling", ["Every arm move pushes the drone back.", "", [("Ignoring this, the drone drifted 3–13 cm. Our coupled model: under 1 mm.", {"color": GR, "size": 16})]])
    card(s, 4.74, 1.7, 3.85, 4.4, "2", "Contact", ["The wall pushes back only when touched, and very stiffly.", "", [("Too hard: the pen digs in. Too soft: no ink.", {"color": GR, "size": 16})]])
    card(s, 8.81, 1.7, 3.85, 4.4, "3", "Unknowns", ["Payload, worn motors, wind and wall softness are never known exactly.", "", [("We test 17 such errors.", {"color": GR, "size": 16})]])

    d.sec = "Motivation"
    s = d.slide("Our question",
                "The proposal asked one question: which mistakes in the model need learning, and which can classical control already fix? "
                "We split mistakes two ways: wrong numbers, like mass or motor speed, versus wrong physics, like contact or air; and slow versus "
                "fast. These are the guesses we made in the proposal. We come back to this table at the end.")
    text(s, 0.67, 1.5, 12, 0.9, [[("Which model mistakes need learning, and which can classical control fix?", {"bold": True, "size": 22, "color": RED})]])
    gx, gy, cw, ch = 3.2, 2.95, 4.6, 1.55
    text(s, gx, gy - 0.55, cw, 0.5, ["Wrong numbers (mass, motor speed)"], size=17, bold=True, align=PP_ALIGN.CENTER)
    text(s, gx + cw + 0.2, gy - 0.55, cw, 0.5, ["Wrong physics (contact, air)"], size=17, bold=True, align=PP_ALIGN.CENTER)
    for i, (row, g) in enumerate([("Slow", ["Classical", "Classical, probably"]), ("Fast", ["Classical, mostly", "Learning"])]):
        text(s, 0.67, gy + i * (ch + 0.2) + 0.55, 2.3, 0.6, [row], size=20, bold=True, align=PP_ALIGN.RIGHT)
        for j, t in enumerate(g):
            b = box(s, gx + j * (cw + 0.2), gy + i * (ch + 0.2), cw, ch, fill=LBLUE)
            text(s, gx + j * (cw + 0.2), gy + i * (ch + 0.2) + 0.5, cw, 0.6, [t], size=20, align=PP_ALIGN.CENTER)
    caption(s, 3.2, 6.35, 9.4, "Proposal's guesses. The answer is on slide 15.", 16)

    d.sec = "Methods"
    s = d.slide("Three ways to control the robot",
                "NMPC plans the next 0.2 seconds with a physics model of the drone, arm and wall, and re-plans 50 times a second. It is precise "
                "if the model is right. Reinforcement learning trains a neural network by trial and error in simulation, with randomised errors "
                "so that it becomes robust; it needs no model when running, but is less precise. The mix keeps NMPC in charge of every command, "
                "and lets a learned policy or a classical estimator correct NMPC's model while it runs.")
    for i, (n, h, b) in enumerate([("A", "NMPC", "Plans 0.2 s ahead with a physics model, 50 times a second, by minimizing a cost.\n\nPrecise, if the model is right."),
                                   ("B", "Reinforcement learning", "A neural network learns by trial and error in simulation, maximizing a reward.\n\nRobust, but less precise."),
                                   ("C", "NMPC + correction", "NMPC still plans every command; an estimator or a learned policy fixes its model while it runs.")]):
        card(s, 0.67 + i * 4.07, 1.6, 3.85, 4.1, n, h, b, fill=[CARD, CARD, LBLUE][i])
    text(s, 0.67, 5.95, 12, 0.9, [[("We built: ", {"bold": True}), ("drone-arm-wall model, coupled NMPC, estimators, RL tasks and rewards, benchmark.   ", {}),
                                   ("Borrowed: ", {"bold": True}), ("MuJoCo, CasADi, acados solver, Stable-Baselines3 PPO.", {})]], size=16, color=GR)

    s = d.slide("How each fix corrects NMPC's model",
                "Three fixes, all of which change only NMPC's model, never its commands. The observer compares how the robot's momentum actually "
                "changed with what the model predicted; the difference is a missing push, which it adds to the model. The motor estimate fits the "
                "motor time constant to the measured rotor speeds: a slower motor approaches its command more slowly, and we pick the time constant "
                "that explains that best. The learned correction is a policy whose action adds an extra push on nine channels. If its action is zero, "
                "we get the observer version exactly.")
    rows = [("Observer", "Momentum the model can't explain = a missing push", "d̂  →  added to the model's forces"),
            ("Motor estimate", "A slow motor reaches its command slowly", "Ω(k) − u = (Ω(k−1) − u)·e^(−h/τ)  →  best-fit τ"),
            ("Learned correction", "A policy adds an extra push on 9 channels", "d = d̂ + S·a     (a = 0 gives the observer)")]
    for i, (h, b, e) in enumerate(rows):
        y = 1.65 + i * 1.6; box(s, 0.67, y, 12, 1.4, fill=LBLUE if i == 2 else CARD); badge(s, 0.9, y + 0.4, str(i + 1))
        text(s, 1.75, y + 0.22, 3.6, 0.5, [h], size=21, bold=True); text(s, 1.75, y + 0.78, 4.6, 0.5, [b], size=16, color=GR)
        text(s, 6.2, y + 0.48, 6.4, 0.6, [e], size=18, color=RED, bold=True)
    text(s, 0.67, 6.5, 12, 0.5, [[("NMPC still computes every command; only its model changes.", {"bold": True})]], size=18)

    s = d.slide("A fair test",
                "Every controller writes the same five sentences with three sensor-noise seeds, so 15 runs per condition. We test 17 conditions "
                "in four groups. A run counts if every letter is written without losing control, and we measure how far the pen strays from the "
                "letter, in millimetres. Some conditions, like motors three times slower, are outside anything the learned controllers trained on.")
    text(s, 0.67, 1.55, 12, 0.6, [[("Same 5 sentences  ×  3 noise seeds  =  15 runs for every controller and condition", {"bold": True, "size": 20})]])
    for i, (h, b) in enumerate([("Body", "Extra payload 100 g, 200 g\nWeaker thrust\nStiffer arm joints"), ("Motors", "Slower to respond:\n1.5×, 2×, 3×"),
                                ("Air", "Sudden gust\nSteady wind\nFast approach"), ("Wall", "Softer, stiffer\nSlippery, grippy")]):
        box(s, 0.67 + i * 3.05, 2.4, 2.85, 2.9, fill=CARD); text(s, 0.87 + i * 3.05, 2.55, 2.5, 0.5, [h], size=22, bold=True, color=RED)
        text(s, 0.87 + i * 3.05, 3.2, 2.5, 2.0, b.split("\n"), size=18, space=6)
    bullets(s, 0.67, 5.6, 12, 1.2, ["Pass: every letter written without losing control", "Score: how far the pen strays from the letter (mm)"], size=18, space=6)

    d.sec = "Results"
    s = d.slide("Step 1 — NMPC: most precise, if its model is right",
                "On the nominal wall, NMPC's pen strays 1.2 millimetres on average, the best of all controllers. Pure RL strays 1.9. But NMPC "
                "fails 5 of the 17 conditions completely: any payload, motors two or three times slower, and the combined case. With a payload "
                "the arm sags, so the model predicts the wrong arm and the plan is wrong.")
    bar_chart(s, 0.67, 1.6, 5.4, 4.6, ["NMPC", "Pure RL"], [T["N"]["nominal"]["rms_mm"], T["R21"]["nominal"]["rms_mm"]], [RED, GR],
              "Pen error, nominal case (mm, 15 runs each)", vmax=2.5)
    text(s, 6.6, 1.8, 6.0, 0.6, [[("But it fails 5 of 17 conditions", {"bold": True, "size": 24, "color": RED})]])
    bullets(s, 6.6, 2.6, 6.0, 3.2, ["Any extra payload (100 g or 200 g)", "Motors 2× or 3× slower than modelled", "Payload + slow motors + gust together",
                                    [("Why: the payload makes the arm sag, so the model predicts the wrong arm and plans the wrong move.", {"color": GR})]], size=20, mark="✗")

    s = d.slide("Step 2 — Pure RL is robust, but less precise",
                "Pure RL, trained with random payloads, motors and wind, survives contact surprises such as a soft wall that NMPC cannot. But its "
                "pen error is about 1.6 times NMPC's on the nominal case. It finishes only 7 of 15 runs with a 200 gram payload, because its "
                "arm swing saturates the shoulder motor, and it fails every run with motors three times slower. Training from scratch with SAC "
                "never learned to touch the wall at all.")
    box(s, 0.67, 1.6, 5.9, 4.7, fill=LGOOD); text(s, 0.97, 1.8, 5.4, 0.5, [[("Good", {"bold": True, "size": 24, "color": GOOD})]])
    bullets(s, 0.97, 2.5, 5.4, 3.6, ["Survives contact surprises: writes on a soft wall", "Never presses too hard", "No model needed while running"], mark="✓", mcolor=GOOD)
    box(s, 6.77, 1.6, 5.9, 4.7, fill=LBAD); text(s, 7.07, 1.8, 5.4, 0.5, [[("Not good", {"bold": True, "size": 24, "color": BAD})]])
    bullets(s, 7.07, 2.5, 5.4, 3.6, ["About 1.6× more pen error than NMPC", "Heavy payload (200 g): only 7 of 15 runs", "Motors 3× slower: every run fails",
                                     "Learning from scratch (SAC) never learned to touch the wall"], mark="✗")

    s = d.slide("Step 3 — Help NMPC with an observer (classical)",
                "A disturbance observer measures the push the model is missing, from the robot's momentum, and adds it to NMPC's model. It fixes "
                "every payload case: zero of 15 runs became 15 of 15. But a slow motor is not a push, so the observer cannot see it and every "
                "slow-motor case still fails. And on a soft wall it makes things worse, which we explain in a few slides.")
    text(s, 0.67, 1.55, 12, 0.9, ["The observer measures the push the model is missing, and adds it to NMPC's model."], size=22)
    for i, (mark, col, fill, h, b) in enumerate([("✓", GOOD, LGOOD, "Payload: fixed", "0 of 15 runs  →  15 of 15"),
                                                 ("✗", BAD, LBAD, "Slow motors: still fail", "A slow motor is not a push, so the observer cannot see it"),
                                                 ("✗", BAD, LBAD, "Soft wall: worse", "The pen digs in further (explained on slide 13)")]):
        box(s, 0.67 + i * 4.07, 2.6, 3.85, 3.4, fill=fill); text(s, 0.95 + i * 4.07, 2.8, 3.3, 0.7, [[(mark + "  " + h, {"bold": True, "size": 22, "color": col})]])
        text(s, 0.95 + i * 4.07, 3.7, 3.3, 2.2, [b], size=19)

    s = d.slide("Step 4 — Let RL correct the model",
                "The proposal's idea: a learned policy adds two correction terms to NMPC's model, a push into the wall and a tilt. It did no better "
                "than the observer: with a 200 gram payload the pen strayed 4.5 millimetres against the observer's 4.1. Giving the correction nine "
                "terms, covering every force and every joint, and training it on wall errors too, cut the error to 1.2 millimetres. The design "
                "of the correction mattered more than any tuning.")
    bar_chart(s, 0.67, 1.6, 6.6, 4.7, ["Observer", "RL correction\n2 terms (proposal)", "RL correction\n9 terms"],
              [T["NDF"]["payload200g"]["rms_mm"], T["L2"]["payload200g"]["rms_mm"], T["L9W"]["payload200g"]["rms_mm"]], [GR, GR, RED],
              "Pen error with a 200 g payload (mm, 15 runs each)", vmax=5.5)
    text(s, 7.7, 2.0, 5.0, 4, [[("Lesson", {"bold": True, "size": 24, "color": RED})],
                               "Give the correction enough terms to describe the error, and train it on that error.", "",
                               [("Two terms could not describe a joint or sideways error, so they could not fix it.", {"color": GR, "size": 18})]], size=20)

    s = d.slide("Surprise 1 — Slow motors need no learning",
                "Here the motors respond three times slower than the model thinks. Left, NMPC with the observer tips over in under a second. "
                "Middle, the learned correction also tips over. Right, NMPC that estimates the motor speed from the measured rotor speeds writes "
                "the whole sentence. We first concluded that slow motors need learning. That was wrong: the motor delay is a single number that "
                "the rotor-speed sensors reveal, and the estimate settles within about one second.")
    video(s, "o_lag3.mp4", 0.67, 1.5, 12.0, 4.5)
    for i, (t, c) in enumerate([("Observer: tips over", BAD), ("RL correction: tips over", BAD), ("Motor-speed estimate: writes", GOOD)]):
        text(s, 0.67 + i * 4.0, 6.05, 4.0, 0.4, [[(t, {"bold": True, "color": c})]], size=18, align=PP_ALIGN.CENTER)
    caption(s, 0.67, 6.5, 12, "Motors 3× slower than modelled (2× speed). The estimate settles in about 1 s; we had wrongly concluded this needed learning.", 15)

    s = d.slide("Surprise 2 — A soft wall makes NMPC scrawl",
                "Here the wall is half as stiff as the model thinks. Left and middle, the NMPC versions finish but scrawl: the pen strays about "
                "18 millimetres. The model expects a stiff wall, so NMPC pushes the pen about 9 millimetres deep to get the force it expects. The "
                "observer cannot see this mistake, because it uses the measured force by design. Right, the learned correction writes cleanly.")
    video(s, "o_soft.mp4", 0.67, 1.5, 12.0, 4.5)
    for i, (t, c) in enumerate([("Observer: scrawls", BAD), ("Motor-speed estimate: scrawls", BAD), ("+ learned correction: writes", GOOD)]):
        text(s, 0.67 + i * 4.0, 6.05, 4.0, 0.4, [[(t, {"bold": True, "color": c})]], size=18, align=PP_ALIGN.CENTER)
    caption(s, 0.67, 6.5, 12, "Wall half as stiff as modelled (2× speed). NMPC pushes the pen 9 mm deep to reach the force its model expects.", 15)

    s = d.slide("Best of both: estimate + learned correction",
                "Putting the two fixes together: NMPC plans, the classical estimate fixes the slow motors, and the learned correction fixes the "
                "wall and sharpens accuracy. It is the only controller that passes all 17 conditions with the lowest error, about 1.4 millimetres. "
                "With three extra wall tests it completed 300 of 300 runs. The classical-only version also passes everything but strays about "
                "2 millimetres, and needs a force loop to handle the soft wall.")
    names = [("N", "NMPC"), ("NDF", "+ observer"), ("R21", "Pure RL"), ("L9W22", "+ RL correction"), ("NDA", "+ motor estimate"), ("L9W22A", "Both")]
    full = [sum(1 for k in T[c] if T[c][k]["completed"] == 15) for c, _ in names]
    bar_chart(s, 0.67, 1.6, 7.4, 4.9, [n for _, n in names], full, [GR, GR, GR, GR, GR, RED], "Conditions passed, out of 17 (all 15 runs)", fmt="0", vmax=19, horizontal=True, size=15)
    text(s, 8.5, 1.9, 4.2, 4.5, [[("Both together", {"bold": True, "size": 24, "color": RED})],
                                 "Pass all 17 conditions", "Lowest pen error: about 1.4 mm", "300 of 300 runs, including 3 extra walls", "",
                                 [("Classical-only also passes all, but strays about 2 mm.", {"color": GR, "size": 17})]], size=20)

    d.sec = "Conclusion"
    s = d.slide("The answer to our question",
                "Back to the proposal's table. Slow wrong numbers, like a payload: classical is enough; learning only adds precision. Fast wrong "
                "numbers, like slow motors: classical, once the motor speed is estimated. Slow wrong physics, like a soft wall: this one needed "
                "learning. Fast wrong physics, like a gust: plain NMPC was actually best. So the real dividing line is not slow versus fast; it is "
                "whether an estimator can see the error.")
    gx, gy, cw, chh = 3.2, 2.0, 4.6, 1.75
    text(s, gx, gy - 0.5, cw, 0.5, ["Wrong numbers"], size=18, bold=True, align=PP_ALIGN.CENTER)
    text(s, gx + cw + 0.2, gy - 0.5, cw, 0.5, ["Wrong physics"], size=18, bold=True, align=PP_ALIGN.CENTER)
    cells = [[("Classical is enough; learning adds precision", LGOOD), ("Needs learning (soft wall)", LBLUE)],
             [("Classical, once the motor speed is estimated", LGOOD), ("Plain NMPC is best (gusts)", LGOOD)]]
    for i, row in enumerate(["Slow", "Fast"]):
        text(s, 0.67, gy + i * (chh + 0.2) + 0.6, 2.3, 0.6, [row], size=20, bold=True, align=PP_ALIGN.RIGHT)
        for j, (t, f) in enumerate(cells[i]):
            box(s, gx + j * (cw + 0.2), gy + i * (chh + 0.2), cw, chh, fill=f)
            text(s, gx + j * (cw + 0.25) + 0.2, gy + i * (chh + 0.2) + 0.45, cw - 0.4, 1.0, [t], size=19, align=PP_ALIGN.CENTER)
    text(s, 0.67, 6.0, 12, 0.7, [[("What matters is not slow vs fast, but whether an estimator can see the error.", {"bold": True, "size": 22, "color": RED})]], align=PP_ALIGN.CENTER)

    d.sec = "Results: limits"
    s = d.slide("Where it still fails",
                "Honest limits. On stiff walls the learned controllers press too lightly, about half the target force; the classical force loop "
                "does better there. Everything is in simulation, and our motor estimate assumes exactly the motor model the simulator uses, so it "
                "will be harder on hardware. The combined controller was never retrained on its new base, and pays a small accuracy cost with slow "
                "motors. And no learned controller survives motors three times slower on its own.")
    bullets(s, 0.67, 1.7, 12, 4.8, ["Stiff walls: the learned controllers press too lightly, about half the target force",
                                    "Simulation only: the motor estimate assumes the exact motor model the simulator uses",
                                    "The combined controller was not retrained on its new base: a small cost with slow motors",
                                    "No learned controller survives motors 3× slower on its own"], size=22, mark="✗", space=18)

    d.sec = "Conclusion and future work"
    s = d.slide("What we learned, and what's next",
                "Lessons: a failed experiment is not proof that something is impossible; two of our early 'impossible' cases, slow motors and the "
                "soft wall, were later solved. Design choices mattered more than tuning: two correction terms to nine. Pen accuracy and pressing "
                "force rank controllers differently, so both must be measured. And the coupled model is essential. Next, three experiments, each testing one explanation: retrain the correction on the motor-estimate base to see whether the small "
                "slow-motor cost disappears; add the force loop to the learned correction to see whether stiff-wall force error drops; and give the "
                "simulated motor a second-order response to see whether the motor estimate survives a wrong motor model.")
    box(s, 0.67, 1.6, 5.9, 4.9, fill=CARD); text(s, 0.97, 1.8, 5.4, 0.5, [[("What we learned", {"bold": True, "size": 24, "color": RED})]])
    bullets(s, 0.97, 2.55, 5.4, 3.9, ["A failure is not proof: two 'impossible' cases were later solved", "Design beat tuning: 2 → 9 correction terms",
                                      "Pen accuracy and pressing force rank controllers differently", "The coupled drone-arm model is essential"], size=18)
    box(s, 6.77, 1.6, 5.9, 4.9, fill=LBLUE); text(s, 7.07, 1.8, 5.4, 0.5, [[("Next", {"bold": True, "size": 24, "color": RED})]])
    bullets(s, 7.07, 2.55, 5.4, 3.9, [[("Retrain the correction on the motor-estimate base: ", {"bold": True}), ("does the small slow-motor cost vanish?", {})],
                                      [("Force loop + learned correction: ", {"bold": True}), ("does stiff-wall force error drop without losing accuracy?", {})],
                                      [("Give the motor a 2nd-order response: ", {"bold": True}), ("does the motor estimate still work when its model is wrong?", {})]], size=17, mark="→")

    d.title_slide("Thank you", "Questions?\nAryan: vehicle model, coupled NMPC, coupling study\nSahil: writing task, RL, estimators, learned correction, benchmark",
                  "Thank you. Who did what: Aryan built the vehicle model, the coupled NMPC and the coupling study; Sahil built the writing task, "
                  "the RL controllers, the estimators, the learned correction and the benchmark. Happy to take questions.")
    return d


# =============================================================================== RBE594 capstone deck
def capstone():
    d = Deck(); K = json.load(open(ROOT + "Capstone_Ashish_Sahil/Plots/AEGIS/data/k_descriptive.json"))
    d.title_slide("AEGIS: Carrying Unknown Parcels Through Gusty Wind",
                  "Payload-aware flight control for an aerial manipulator\nAshish Sukumar and Sahil Gajera  |  RBE 594 Capstone  |  December 2026",
                  "AEGIS stands for Adaptive Estimation and Gust-resilient Integrated Stabilization. It is our controller for a drone with an arm "
                  "that picks up a parcel of unknown weight and carries it through strong wind.")

    s = d.slide("The mission",
                "The mission has three parts. The drone picks up a parcel whose weight it does not know, between 0.2 and 0.4 kilograms, which is up "
                "to a quarter of the drone's own 1.5 kilograms. It carries the parcel through strong, changing gusts. And it must deliver it without "
                "shaking it loose. Everything is simulated in MuJoCo.")
    for i, (f, t) in enumerate([("c_pickup.png", "1  Pick up a parcel of unknown weight"), ("c_transport.png", "2  Carry it through strong gusts"),
                                ("c_place.png", "3  Deliver it without shaking it loose")]):
        pic(s, f, 0.67 + i * 4.07, 1.7, w=3.85); text(s, 0.67 + i * 4.07, 4.4, 3.85, 0.8, [[(t, {"bold": True})]], size=19)
    text(s, 0.67, 5.5, 12, 1.0, ["A 1.5 kg drone with a 4-joint arm. Parcels of 0.2–0.4 kg: up to a quarter of the drone's weight. Simulated in MuJoCo."], size=19, color=GR)

    s = d.slide("Why this is hard",
                "Three things make this hard. When the gripper closes, the weight, the balance point and the inertia all jump at the same instant. "
                "The parcel hangs off to one side, so wind turns the drone like a weathervane. And turning is a quadrotor's weakest move: it can "
                "only turn using the drag of its rotors, at most about a third of a newton-metre. In our tests, losing heading in gusts was the "
                "most common way missions failed.")
    card(s, 0.67, 1.7, 3.85, 3.0, "1", "The grasp", "Weight, balance point and inertia all jump the moment the gripper closes.")
    card(s, 4.74, 1.7, 3.85, 3.0, "2", "The wind", "The parcel hangs off to one side, so wind turns the drone like a weathervane.")
    card(s, 8.81, 1.7, 3.85, 3.0, "3", "Turning", "A quadrotor turns only through rotor drag, its weakest move.")
    text(s, 0.67, 5.2, 12, 0.6, [[("Losing heading in gusts was the most common way missions failed.", {"bold": True, "color": RED})]], size=21)

    s = d.slide("What counts as a delivery",
                "We count a mission as a delivery only if three things all hold. It finishes the 20 second mission without crashing. It stays within "
                "one metre of the planned path the whole time. And it never shakes the parcel harder than half of gravity for more than a twentieth "
                "of a second. That last rule stands in for 'the parcel did not slip', because the simulator holds the parcel rigidly.")
    for i, t in enumerate(["Finish the 20 s mission without crashing", "Stay within 1 m of the planned path", "Never shake the parcel harder than half of gravity (0.5 g) for more than 0.05 s"]):
        box(s, 0.67, 1.7 + i * 1.35, 12, 1.15, fill=CARD); badge(s, 0.92, 1.97 + i * 1.35, "✓", fill=GOOD)
        text(s, 1.8, 1.95 + i * 1.35, 10.6, 0.8, [t], size=22)
    caption(s, 0.67, 5.9, 12, "The third rule stands in for 'the parcel did not slip': the simulator holds the parcel rigidly.", 17)

    s = d.slide("AEGIS in one picture",
                "AEGIS does four things. It weighs the parcel using the arm's own joints. It protects the moment of the grasp with a temporary guess. "
                "It handles the wind: it measures the wind's push, turns the arm into the wind, and recovers its heading gradually. And it flies "
                "gently while carrying: it limits acceleration and damps the arm. Each piece is an established method; the contribution is making "
                "them work together, plus gradual heading recovery, which is new.")
    steps = [("1", "Weigh", "the parcel with the arm's joints"), ("2", "Protect", "the grasp with a short guess"),
             ("3", "Handle wind", "measure it, face into it, recover heading gradually"), ("4", "Fly gently", "limit acceleration, damp the arm")]
    for i, (n, h, b) in enumerate(steps):
        x = 0.67 + i * 3.1; box(s, x, 2.0, 2.7, 3.0, fill=LBLUE if n == "3" else CARD); badge(s, x + 1.05, 2.2, n)
        text(s, x + 0.15, 3.0, 2.4, 0.6, [h], size=22, bold=True, align=PP_ALIGN.CENTER); text(s, x + 0.15, 3.65, 2.4, 1.3, [b], size=17, align=PP_ALIGN.CENTER)
        if i < 3: arrow(s, x + 2.72, 3.5, x + 3.08, 3.5)
    text(s, 0.67, 5.5, 12, 1.0, [[("Each piece is an established method. The contribution is how they work together, plus ", {}), ("gradual heading recovery", {"bold": True, "color": RED}), (", which is new.", {})]], size=19)

    s = d.slide("Step 1 — Weigh the parcel with the arm",
                "The arm's joints already feel the parcel's weight. We subtract what the empty arm needs; what is left is the parcel. We calculate "
                "this in closed form from the arm's geometry, no learning and no guessing. Why not use the rotors? Because a motor that is 10 percent "
                "weaker looks exactly like a 170 gram parcel to a rotor-based estimate. The joints are not fooled: in that test our estimate moved "
                "by 0.2 grams. In flight it is 96 percent accurate, about 8 grams off, compared with 88 percent for our earlier Bayesian estimate, "
                "which the wind corrupted.")
    bullets(s, 0.67, 1.7, 6.9, 4.8, ["The arm's joints already feel the parcel. Subtract the empty arm; what is left is the parcel.",
                                     "Closed form from the arm's geometry: no learning, no guessing.",
                                     [("Why not the rotors? ", {"bold": True}), ("A 10 % weaker motor looks like a 170 g parcel to them. The joints are not fooled (0.2 g).", {})]], size=20, space=16)
    box(s, 8.0, 1.7, 4.67, 4.6, fill=CARD)
    text(s, 8.2, 1.95, 4.3, 1.2, [[("96 %", {"bold": True, "size": 60, "color": RED})]], align=PP_ALIGN.CENTER)
    text(s, 8.3, 3.3, 4.1, 2.9, ["accurate in flight: about 8 g off", "", [("Earlier Bayesian estimate: 88 %, corrupted by wind", {"color": GR, "size": 17})]], size=20, align=PP_ALIGN.CENTER)

    s = d.slide("Step 2 — Protect the grasp moment",
                "Right after the grasp the weight reading is still settling. If the arm reacts to it, it reaches out too early and swings the parcel. "
                "So for 0.6 seconds AEGIS assumes a middle-weight parcel, 0.3 kilograms, and then switches to the measured weight. In 2,240 test "
                "missions this delivered 88 percent of parcels, against 70 percent using the measured weight alone. Even telling the controller the "
                "exact weight did worse, 72 percent. Timing matters more than precision here.")
    bar_chart(s, 0.67, 1.6, 6.8, 4.9, ["Measured\nweight only", "Exact weight\n(told the answer)", "Temporary\n0.3 kg guess"],
              [1576 / 2240 * 100, 1610 / 2240 * 100, 1963 / 2240 * 100], [GR, GR, RED], "Parcels delivered in 2,240 test missions (%)", fmt='0"%"', vmax=105)
    text(s, 7.9, 1.9, 4.8, 4.5, ["Right after the grasp the weight reading is still settling.", "If the arm reacts, it reaches out too early and swings the parcel.",
                                 [("So: assume 0.3 kg for 0.6 s, then use the measured weight.", {"bold": True})], "",
                                 [("Even the exact weight did worse: timing matters more than precision.", {"color": GR, "size": 17})]], size=19)

    s = d.slide("Step 3 — Handle the wind",
                "Three things. A disturbance observer measures the wind's push from the drone's momentum. AEGIS turns the arm into the wind, so "
                "the wind straightens the drone instead of twisting it. And gradual heading recovery: never ask the drone to turn back more than 60 "
                "degrees at once, because the rotors cannot deliver that much turning. The plot shows the rule and a flight where it keeps the "
                "heading error small.")
    pic(s, "c_heading.png", 0.67, 1.55, w=12.0)
    bullets(s, 0.67, 5.85, 12, 1.0, [[("Measure the wind's push", {"bold": True}), ("   •   Face the arm into the wind   •   ", {}), ("Never ask to turn back more than 60° at once", {"bold": True, "color": RED})]], size=18, mark="")

    s = d.slide("Gradual heading recovery in action",
                "Same mission, same wind, same 0.4 kilogram parcel. Left is the same controller with a strict heading reference: it keeps demanding "
                "the full heading back, saturates its turning, and leaves its path at 19.5 seconds. Right is AEGIS with gradual recovery: it delivers. "
                "This one change added 6 percentage points of deliveries over 1,600 missions.")
    video(s, "c_aegis_vs_v4_heading.mp4", 2.58, 1.45, 8.18, 4.6)
    caption(s, 0.67, 6.2, 12, "Left: strict heading reference (leaves its path at 19.5 s).  Right: AEGIS (delivers).  Real speed.", 15)

    s = d.slide("A fair test",
                "To make the comparison fair: five rival controllers, L1 adaptive, NMPC, INDI, Neural-Fly and PID, run inside the same robot stack. "
                "Each got the same tuning effort as AEGIS: 40 settings, each tried on 60 missions. Then 1,600 new test missions that none of them "
                "were tuned on: five parcel weights, four wind levels, two paths. And the rules and statistics were written down before the test.")
    for i, (h, b) in enumerate([("5 rivals", "L1 adaptive, NMPC, INDI, Neural-Fly, PID, in the same robot stack"), ("Same tuning", "40 settings × 60 missions each, like AEGIS"),
                                ("1,600 new missions", "5 parcel weights × 4 wind levels × 2 paths, never used for tuning"), ("Rules fixed first", "Success rule and statistics written down before testing")]):
        x = 0.67 + (i % 2) * 6.1; y = 1.7 + (i // 2) * 2.4
        box(s, x, y, 5.9, 2.15, fill=CARD); badge(s, x + 0.25, y + 0.25, str(i + 1))
        text(s, x + 1.05, y + 0.3, 4.7, 0.6, [h], size=22, bold=True); text(s, x + 1.05, y + 0.95, 4.6, 1.2, [b], size=18)

    s = d.slide("Result — three in four parcels delivered",
                "AEGIS delivered 1,201 of 1,600 parcels, 75 percent. For each rival we show its best version, which for every rival was the one "
                "using our weighing. The best rival, NMPC with our weighing, delivered 62 percent. So AEGIS's lead is not only the weighing. "
                "Without gradual heading recovery, AEGIS drops to 69 percent: that one change is worth 6 points.")
    P = K["primary"]; rate = lambda k: P[k]["delivered"] / P[k]["n"] * 100
    names = [("V4-G", "AEGIS"), ("V4", "AEGIS, strict heading"), ("NMPC + DOB (tuned) + prior03_w", "NMPC"), ("L1 (tuned) + prior03_w", "L1 adaptive"),
             ("INDI (tuned) + prior03_w", "INDI"), ("Neural-Fly (tuned) + prior03_w", "Neural-Fly"), ("PID + I (tuned) + prior03_w", "PID")]
    bar_chart(s, 0.67, 1.55, 7.6, 5.0, [n for _, n in names], [rate(k) for k, _ in names], [RED, RGBColor(0xD9, 0x8C, 0x96)] + [GR] * 5,
              "Parcels delivered (%), best version of each rival", fmt='0"%"', vmax=100, horizontal=True, size=15)
    text(s, 8.6, 1.9, 4.1, 4.6, [[("75 %", {"bold": True, "size": 54, "color": RED})], "1,201 of 1,600 parcels", "",
                                 "Rivals here already use our weighing, so the lead is not only the weighing.", "",
                                 [("Gradual heading recovery alone: +6 points.", {"bold": True})]], size=19)

    s = d.slide("Same mission against L1 adaptive",
                "A zigzag path with a 0.3 kilogram parcel in strong gusts. Both controllers finish the path. But L1 shakes the parcel past the "
                "half-gravity limit, so it does not count as a delivery; AEGIS delivers. This is why we judge delivery, not just tracking.")
    video(s, "c_aegis_vs_l1.mp4", 2.58, 1.45, 8.18, 4.6)
    caption(s, 0.67, 6.2, 12, "Zigzag, 0.3 kg, strong gusts. Both finish; L1 shakes the parcel past the limit, AEGIS delivers. Real speed.", 15)

    s = d.slide("Where AEGIS helps, and where it doesn't",
                "In light wind every controller delivers more than 90 percent, so there is no advantage there. As the wind gets stronger, everyone "
                "drops, but AEGIS drops least: in the strongest wind it delivers 44 percent, about twice L1's 23 percent. By parcel weight: with the "
                "lightest parcel there is no real advantage, 74 against 71 percent against L1; with the heaviest it is 73 against 38 percent.")
    winds = ["1.5", "2.0", "2.5", "3.0"]; wlab = ["2.1", "2.8", "3.5", "4.1"]
    def by_wind(k): return [sum(K["cells"][k][f"{m}|{w}"][0] for m in ("0.20", "0.25", "0.30", "0.35", "0.40")) / sum(K["cells"][k][f"{m}|{w}"][1] for m in ("0.20", "0.25", "0.30", "0.35", "0.40")) * 100 for w in winds]
    line_chart(s, 0.67, 1.55, 7.4, 5.0, [f"{w} m/s" for w in wlab], [("AEGIS", by_wind("V4-G")), ("NMPC + our weighing", by_wind("NMPC + DOB (tuned) + prior03_w")), ("L1 adaptive", by_wind("L1 (tuned)"))],
               [RED, RGBColor(0x5B, 0x7F, 0xA6), GR], "Parcels delivered vs wind strength (RMS gust)")
    text(s, 8.5, 1.8, 4.2, 4.8, [[("Light wind", {"bold": True, "color": RED})], "Everyone delivers: no advantage", "",
                                 [("Strong wind", {"bold": True, "color": RED})], "AEGIS 44 % vs L1 23 %", "",
                                 [("Parcel weight", {"bold": True, "color": RED})], "0.2 kg: 74 % vs 71 % (no real gain)", "0.4 kg: 73 % vs 38 %"], size=19, space=4)

    s = d.slide("When AEGIS fails",
                "AEGIS does fail. In the strongest gusts it delivers fewer than half the parcels. The cause is physical: the wind's twist can exceed "
                "what the rotors can turn back, and gradual recovery cannot create turning power. In this clip both versions finish but shake the "
                "parcel too hard. And when we added 20 milliseconds of motor delay, every controller, AEGIS included, failed every mission.")
    video(s, "c_aegis_failure.mp4", 0.67, 1.55, 7.6, 4.28)
    caption(s, 0.67, 5.9, 7.6, "Both versions finish but shake the parcel past the limit. Real speed.", 15)
    bullets(s, 8.6, 1.7, 4.1, 4.8, ["Strongest gusts: fewer than half delivered", "The wind's twist can exceed what the rotors can turn back",
                                    "Recovery cannot create turning power", "With 20 ms of extra motor delay, every controller failed"], size=18, mark="✗")

    s = d.slide("What did not work",
                "Several ideas did not work, and each taught us something. Stiffer wind rejection tracked the path better but lost more parcels. "
                "Using the arm as a tail to help the drone turn gave no heading gain. A reinforcement-learning arm policy never beat the simple "
                "rules. And faster, more accurate weight estimates delivered fewer parcels, because the arm reacted too early. The one change that "
                "survived every test asks less of the weakest axis, not more.")
    for i, (h, b) in enumerate([("Stiffer wind rejection", "Tracked better, lost more parcels"), ("Arm as a tail", "No help with turning"),
                                ("RL for the arm", "Never beat the simple rules"), ("Faster weight estimate", "More accurate, fewer deliveries")]):
        x = 0.67 + (i % 2) * 6.1; y = 1.6 + (i // 2) * 2.05
        box(s, x, y, 5.9, 1.8, fill=LBAD); text(s, x + 0.3, y + 0.25, 5.3, 0.6, [[("✗  " + h, {"bold": True, "color": BAD})]], size=22)
        text(s, x + 0.75, y + 0.95, 5.0, 0.7, [b], size=19)
    text(s, 0.67, 5.9, 12, 0.7, [[("The winning change asks less of the weakest axis, not more.", {"bold": True, "color": RED})]], size=22, align=PP_ALIGN.CENTER)

    s = d.slide("Limits and next steps",
                "Limits: everything is simulation; the parcel is rigidly attached, so it cannot slip or swing; the rivals are our own versions of "
                "published methods; and the advantage holds in the range we tested, 0.2 to 0.4 kilograms in strong gusts. Next: hardware tests "
                "starting with the grasp and heading in a wind tunnel; a hanging parcel, where using the swing instead of fighting it moved a load "
                "2 metres in 1.6 seconds instead of 4.4 in our separate study; drone designs with more turning power; and weight updates that are "
                "slowed down during the grasp.")
    box(s, 0.67, 1.6, 5.9, 4.9, fill=CARD); text(s, 0.97, 1.8, 5.4, 0.5, [[("Limits", {"bold": True, "size": 24, "color": RED})]])
    bullets(s, 0.97, 2.55, 5.4, 3.9, ["Simulation only", "Parcel rigidly attached: no slip or swing", "Rivals are our versions of published methods",
                                      "Tested range: 0.2–0.4 kg, strong gusts"], size=19)
    box(s, 6.77, 1.6, 5.9, 4.9, fill=LBLUE); text(s, 7.07, 1.8, 5.4, 0.5, [[("Next", {"bold": True, "size": 24, "color": RED})]])
    bullets(s, 7.07, 2.55, 5.4, 3.9, ["Hardware: grasp and heading in a wind tunnel", "Hanging parcel: use its swing (2 m move in 1.6 s instead of 4.4 s)",
                                      "Drone designs with more turning power", "Slower weight updates during the grasp"], size=19, mark="→")

    d.title_slide("Thank you", "Questions?\nAshish Sukumar and Sahil Gajera", "Thank you. Happy to take questions.")
    return d


if __name__ == "__main__":
    out = ROOT + "Aerial-Manipulation-Coupled-NMPC/Presentations/"
    optimal().save(out + "2026-12-04_1530_RBE595_Drone_Writing_Final.pptx")
    capstone().save(out + "2026-12-04_1530_Capstone_AEGIS_Final.pptx")
    print("saved")
