#!/usr/bin/env python3
"""Operator pages of the PID auto-tuner: the loops with a small info / settings button beside every controller, a
TUNE marker on a loop under test, the tuner's event log; the info button loads that loop's pop-up page "Tuner<tag>"
(one per loop, the same drawing: the program copies loop T's values into Q<T>_*, buttons write Q<T>_* and Q<T>_CMD,
the program writes them back to the loop). Which page a browser shows is the browser's own: two browsers on the
pop-ups of two loops each see their own loop (G16; one shared selection variable would be shared by every browser).
The drawing is written with Q_* and P.qp turns that into the page's loop.

STYLE picks the pop-up's layout: 1 one tall card, 2 tabs "Values" / "Tuner" / "Trend", 3 values and tuner left,
trend right. The trend is drawn by the page from 120 points the program keeps per test (TuneTrend): per point a
coloured column up to the value and a column in the background colour up to just below it, so a dot is left."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
from pxhmi import Page                                # noqa: E402

STYLE = 3
CFG = json.load(open(os.path.join(HERE, "loops.json")))
LOOPS = CFG["loops"]
NTR, NLOG = 120, 6

PAGE, CARD, LINE, INK, DIM, FAINT = "#FFEEF1F4", "#FFFFFFFF", "#FFD9DEE3", "#FF1E252B", "#FF66707A", "#FFB7BFC7"
SLATE, TEAL, TEAL_L, OK, OK_L, AMBER, AMBER_L, RED, RED_L = ("#FF263340", "#FF0F8B8D", "#FFD7EFEF", "#FF2E9E5B",
    "#FFE1F3E8", "#FFE09A1A", "#FFFBEFD8", "#FFD2453B", "#FFFBE3E1")
BLUE, PLOT, VEIL, NONE = "#FF1F5FD0", "#FFF6F8FA", "#88000000", "#00FFFFFF"
M = "M."

STEPS = [(1, "Check"), (2, "Settle"), (3, "Relay"), (4, "Result")]
STEP_TEXT = {0: ("Idle", "Start asks once, then checks the loop"),
             1: ("1 Check", "Auto, PV good, output room for the relay"),
             2: ("2 Settle", "PV steady within 2 % for 30 s"),
             3: ("3 Relay", "3 cycles alike within 10 % (first one dropped)"),
             4: ("4 Result", "proposal ready: Apply, or Discard result"),
             9: ("9 Aborted", "nothing changed: Start again, or Clear")}
REASONS = {1: "Aborted by the operator", 2: "PV bad: the controller's own bad-value action rules",
           3: "PV left the guard band (set value +- 10 % of span)", 4: "No oscillation within the time limit",
           5: "Mode changed by the operator", 6: "Output held by an interlock or another function",
           7: "Cycles not repeatable", 8: "PV not steady before the test", 9: "Output too near its limit for the relay",
           10: "Swing under twice the hysteresis: no dead time, Ku not measurable",
           18: "A setting or an output limit is no number", 19: "Too noisy: a swing of 2 x hysteresis reaches the guard",
           20: "The tuner's memory was no number: thrown away"}
REFUSALS = {11: "Start refused: the controller is not in Auto", 12: "Start refused: PV bad",
            14: "Start refused: output too near its limit (relay below 2 %)", 15: "Start refused: output held",
            16: "Start refused: a loop of the same plant group is being tuned", 17: "Start refused: a test already runs",
            18: "Start refused: a setting or an output limit is no number",
            21: "Apply refused: span or direction changed since the test", 22: "Apply / Undo refused: the values do not fit"}
EVENTS = {1: "start", 2: "result", 3: "aborted", 4: "refused", 5: "applied", 6: "undone"}
RULES = [(1, "Calm PI"), (2, "Fast PI"), (3, "PID")]


class P:
    """pxhmi Page with short names, automatic ids and a visibility gate that every object takes"""

    def __init__(self, page, qp="Q_"):
        self.p, self.n, self.gate, self.qp = page, 0, None, qp

    def fix(self, s):
        """the drawing's Q_* names to this page's loop copy Q<T>_*"""
        return s.replace("M.Q_", "M." + self.qp) if isinstance(s, str) else s

    def fix2(self, tup):
        return (self.fix(tup[0]),) + tuple(tup[1:]) if tup else tup

    def id(self, pre="o"):
        self.n += 1
        return "%s%d" % (pre, self.n)

    def g(self, vis):
        parts = [x for x in (self.gate, vis) if x]
        return self.fix(" AND ".join("(%s)" % x for x in parts) if len(parts) > 1 else (parts[0] if parts else None))

    def r(self, x, y, w, h, fill=CARD, line=LINE, lw=1, radius=0, vis=None, fill_by=None, grow=None, axis="x"):
        self.p.rect(self.id("r"), x, y, w, h, fill=fill, line=line, line_width=lw, radius=radius,
                    visible=self.g(vis), fill_by=self.fix2(fill_by), grow=self.fix2(grow), axis=axis)

    def t(self, x, y, w, h, s, size=14, color=INK, weight=400, align="Left", vis=None):
        self.p.text(self.id("t"), x, y, w, h, s, size=size, color=color, weight=weight, align=align, visible=self.g(vis))

    def v(self, x, y, w, h, var, fmt="fixed1", size=14, color=INK, weight=700, align="Right", vis=None):
        self.p.value(self.id("v"), x, y, w, h, self.fix(M + var), fmt=fmt, size=size, color=color, weight=weight, align=align,
                     visible=self.g(vis))

    def e(self, x, y, w, h, fill=FAINT, line=NONE, lw=0, vis=None, fill_by=None):
        self.p.ellipse(self.id("e"), x, y, w, h, fill=fill, line=line, line_width=lw, visible=self.g(vis),
                       fill_by=self.fix2(fill_by))

    def b(self, x, y, w, h, s, write=None, step=None, size=13, vis=None, fill="#FFECEDED", lw=1, page=None):
        self.p.button(self.id("b"), x, y, w, h, s, write=self.fix2(write), step=self.fix2(step), size=size,
                      visible=self.g(vis), fill=fill, line_width=lw, page=page)


def card(q, x, y, w, h, title=None):
    q.r(x, y, w, h, fill=CARD, line=LINE, radius=10)
    if title:
        q.t(x + 16, y + 10, w - 32, 18, title.upper(), size=12, weight=700, color=DIM)


def two(q, x, y, var, size=13, color=INK):
    """a whole number 0..99 with a leading zero, 2 digits wide"""
    cw = size * 0.6 + 1
    q.t(x, y, cw, size + 4, "0", size=size, color=color, vis="M.%s < 10" % var)
    q.v(x + cw, y, cw + 1, size + 4, var, fmt=None, size=size, color=color, weight=400, align="Left", vis="M.%s < 10" % var)
    q.v(x, y, 2 * cw + 2, size + 4, var, fmt=None, size=size, color=color, weight=400, align="Left", vis="M.%s >= 10" % var)


# ------------------------------------------------------------------------------------------------ pop-up blocks
def header(q, x, y, w, lp):
    q.r(x, y, w, 58, fill=SLATE, line=SLATE, radius=10)
    q.r(x, y + 40, w, 18, fill=SLATE, line=SLATE, lw=0)
    q.t(x + 18, y + 9, 60, 26, "TIC " + lp["tag"], size=20, weight=700, color="#FFFFFFFF")
    q.t(x + 96, y + 14, w - 330, 20, lp["text"], size=15, color="#FFDDE3E8")
    q.r(x + w - 222, y + 15, 76, 28, fill=OK, line=OK, radius=14, vis="M.Q_MODE = 2")
    q.t(x + w - 222, y + 20, 76, 18, "AUTO", size=13, weight=700, color="#FFFFFFFF", align="Center", vis="M.Q_MODE = 2")
    q.r(x + w - 222, y + 15, 76, 28, fill=AMBER, line=AMBER, radius=14, vis="M.Q_MODE = 1")
    q.t(x + w - 222, y + 20, 76, 18, "MAN", size=13, weight=700, color="#FFFFFFFF", align="Center", vis="M.Q_MODE = 1")
    q.r(x + w - 222, y + 15, 76, 28, fill=AMBER, line=AMBER, radius=14, vis="M.Q_TUNE")
    q.t(x + w - 222, y + 20, 76, 18, "TUNE", size=13, weight=700, color=INK, align="Center", vis="M.Q_TUNE")
    q.b(x + w - 132, y + 14, 116, 30, "Close  x", page="Loops", size=13)


def values(q, x, y, w, compact=False):
    """tuning values: the large three, mode, Kp / Ti / Td editable, read-only facts. Height 262 (compact 228)."""
    cw = (w - 16) / 3.0
    bh, vs, rs = (58, 24, 33) if compact else (74, 28, 38)
    for i, (lab, var, unit, col) in enumerate((("PV", "Q_PV", "%", BLUE), ("Set value", "Q_SP", "%", OK),
                                              ("Output", "Q_OUT", "%", AMBER))):
        cx = x + i * (cw + 8)
        q.r(cx, y, cw, bh, fill=PLOT, line=LINE, radius=8)
        q.t(cx + 12, y + 6, cw - 24, 16, lab, size=12, color=DIM, weight=700)
        q.v(cx + 8, y + bh - vs - 12, cw - 48, vs + 8, var, size=vs, color=col)
        q.t(cx + cw - 36, y + bh - 28, 28, 20, unit, size=14, color=DIM)
    yy = y + bh + 12
    q.t(x, yy + 6, 70, 18, "Mode", size=13, color=DIM)
    q.r(x + 70, yy, 160, 32, fill="#FFE6EAEE", line=LINE, radius=16)
    q.r(x + 72, yy + 2, 78, 28, fill=AMBER, line=NONE, lw=0, radius=14, vis="M.Q_MODE = 1")
    q.r(x + 150, yy + 2, 78, 28, fill=OK, line=NONE, lw=0, radius=14, vis="M.Q_MODE = 2")
    q.t(x + 72, yy + 7, 78, 18, "Man", size=13, weight=700, color=INK, align="Center")
    q.t(x + 150, yy + 7, 78, 18, "Auto", size=13, weight=700, color=INK, align="Center")
    q.b(x + 72, yy + 2, 78, 28, " ", write=(M + "Q_CMD", "11"), fill=NONE, lw=0)
    q.b(x + 150, yy + 2, 78, 28, " ", write=(M + "Q_CMD", "12"), fill=NONE, lw=0)
    q.t(x + 250, yy + 7, w - 250, 18, "Direction: reverse (heating)", size=12, color=DIM, vis="NOT M.Q_DIR")
    q.t(x + 250, yy + 7, w - 250, 18, "Direction: direct (cooling)", size=12, color=DIM, vis="M.Q_DIR")
    yy += 44
    rows = (("Gain Kp", "Q_KP", "fixed2", "Q_KP100", (-10, -1, 1, 10), ("-0.1", "-", "+", "+0.1"), ""),
            ("Integral Ti", "Q_TI", "fixed0", "Q_TI1", (-10, -1, 1, 10), ("-10", "-", "+", "+10"), "s"),
            ("Derivative Td", "Q_TD", "fixed0", "Q_TD1", (-10, -1, 1, 10), ("-10", "-", "+", "+10"), "s"))
    for i, (lab, var, fmt, wvar, steps, labs, unit) in enumerate(rows):
        ry = yy + i * rs
        q.r(x, ry, w, rs - 4, fill=PLOT if i % 2 == 0 else CARD, line=NONE, lw=0, radius=6)
        q.t(x + 10, ry + 8, 120, 18, lab, size=13, color=INK)
        bx = x + w - 260
        q.b(bx, ry + 3, 44, 28, labs[0], step=(M + wvar, steps[0]), size=12, vis="NOT M.Q_TUNE")
        q.b(bx + 48, ry + 3, 34, 28, labs[1], step=(M + wvar, steps[1]), size=13, vis="NOT M.Q_TUNE")
        q.v(bx + 86, ry + 5, 70, 24, var, fmt=fmt, size=18)
        q.t(bx + 160, ry + 9, 16, 18, unit, size=12, color=DIM)
        q.b(bx + 178, ry + 3, 34, 28, labs[2], step=(M + wvar, steps[2]), size=13, vis="NOT M.Q_TUNE")
        q.b(bx + 216, ry + 3, 44, 28, labs[3], step=(M + wvar, steps[3]), size=12, vis="NOT M.Q_TUNE")
    yy += 3 * rs + 6
    q.t(x + 10, yy, 120, 16, "Output limits", size=12, color=DIM)
    q.v(x + 120, yy, 40, 16, "Q_OLO", fmt="fixed0", size=12, color=INK, weight=400)
    q.t(x + 164, yy, 30, 16, "...", size=12, color=DIM)
    q.v(x + 186, yy, 40, 16, "Q_OHI", fmt="fixed0", size=12, color=INK, weight=400, align="Left")
    q.t(x + 220, yy, 20, 16, "%", size=12, color=DIM)
    q.t(x + w - 250, yy, 100, 16, "Last tuning", size=12, color=DIM)
    q.t(x + w - 150, yy, 150, 16, "none", size=12, color=DIM, vis="M.Q_TY = 0")
    tx = x + w - 150
    q.v(tx, yy, 34, 16, "Q_TY", fmt=None, size=12, weight=400, align="Left", vis="M.Q_TY > 0")
    q.t(tx + 31, yy, 8, 16, "-", size=12, vis="M.Q_TY > 0")
    q.gate, g0 = q.g("M.Q_TY > 0"), q.gate
    two(q, tx + 38, yy, "Q_TMO", 12)
    q.t(tx + 54, yy, 8, 16, "-", size=12)
    two(q, tx + 61, yy, "Q_TDY", 12)
    two(q, tx + 86, yy, "Q_THH", 12)
    q.t(tx + 101, yy, 6, 16, ":", size=12)
    two(q, tx + 106, yy, "Q_TMI", 12)
    q.gate = g0


def tuner(q, x, y, w, compact=False):
    """the tuner: commands, steps, progress, measurement, rule, present / proposed, Apply / Undo. Height 330."""
    # commands
    q.b(x, y, 112, 34, "Start test", write=(M + "Q_ASK", "TRUE"), size=14, vis="NOT M.Q_TUNE AND NOT M.Q_ASK",
        fill=TEAL_L)
    q.b(x, y, 112, 34, "Abort", write=(M + "Q_CMD", "2"), size=14, vis="M.Q_TUNE", fill=RED_L)
    # step 4: the result is dropped (the tuning stays as it is); step 9: the abort message is cleared
    q.b(x + 118, y, 90, 34, "Discard result", write=(M + "Q_CMD", "2"), size=12, vis="M.Q_STEP = 4")
    q.b(x + 118, y, 90, 34, "Clear", write=(M + "Q_CMD", "2"), size=13, vis="M.Q_STEP = 9")
    # step chips
    cx0 = x + 214
    chw = (w - 214 - 3 * 6) / 4.0
    for i, (n, name) in enumerate(STEPS):
        cx = cx0 + i * (chw + 6)
        q.r(cx, y + 3, chw, 28, fill=CARD, line=FAINT, lw=1.5, radius=14,
            fill_by=("M.Q_STEP - %d" % n, [(-9, CARD), (0, TEAL), (1, OK_L)]))
        q.r(cx, y + 3, chw, 28, fill=CARD, line=FAINT, lw=1.5, radius=14, vis="M.Q_STEP = 9 OR M.Q_STEP = 0")
        q.t(cx, y + 9, chw, 16, name, size=12, weight=700, color=INK, align="Center")
    q.r(cx0, y + 3, w - 214, 28, fill=RED_L, line=RED, lw=1.5, radius=14, vis="M.Q_STEP = 9")
    q.t(cx0, y + 9, w - 214, 16, "Aborted", size=12, weight=700, color=RED, align="Center", vis="M.Q_STEP = 9")
    # step text, transition, step time
    yy = y + 44
    q.r(x, yy, w, 48 if compact else 52, fill=PLOT, line=LINE, radius=8)
    for n, (name, trans) in STEP_TEXT.items():
        q.t(x + 12, yy + 7, 110, 18, name, size=14, weight=700, vis="M.Q_STEP = %d" % n)
        q.t(x + 12, yy + 28, w - 120, 16, "next: " + trans, size=12, color=DIM, vis="M.Q_STEP = %d" % n)
    q.v(x + w - 112, yy + 8, 70, 20, "Q_STEPT", fmt="fixed0", size=16, vis="M.Q_STEP > 0")
    q.t(x + w - 38, yy + 10, 26, 18, "s", size=12, color=DIM, vis="M.Q_STEP > 0")
    q.t(x + 130, yy + 8, 80, 18, "cycle", size=13, color=DIM, vis="M.Q_STEP = 3")
    q.v(x + 168, yy + 7, 24, 20, "Q_GOOD", fmt=None, size=15, vis="M.Q_STEP = 3")
    q.t(x + 196, yy + 8, 40, 18, "of 3", size=13, color=DIM, vis="M.Q_STEP = 3")
    q.v(x + 130, yy + 7, 50, 20, "Q_SETT", fmt="fixed0", size=15, vis="M.Q_STEP = 2")
    q.t(x + 184, yy + 8, 80, 18, "of 30 s", size=13, color=DIM, vis="M.Q_STEP = 2")
    yy += 54 if compact else 58
    q.r(x, yy, w, 8, fill="#FFE6EAEE", line=NONE, lw=0, radius=4)
    q.r(x, yy, w, 8, fill=TEAL, line=NONE, lw=0, radius=4, grow=(M + "Q_PROG", 0, 100))
    # abort / refusal text
    yy += 14
    for n, s in REASONS.items():
        q.t(x, yy, w, 18, s, size=13, weight=700, color=RED, vis="M.Q_STEP = 9 AND M.Q_REASON = %d" % n)
    for n, s in REFUSALS.items():
        q.t(x, yy, w, 18, s, size=13, weight=700, color=RED, vis="M.Q_STEP <> 9 AND M.Q_REFUSED = %d" % n)
    # measurement
    yy += 24
    for i, (lab, var, fmt, unit) in enumerate((("Ku", "Q_KU", "fixed2", ""), ("Tu", "Q_TU", "fixed1", "s"),
                                              ("a", "Q_AMP", "fixed2", "%"), ("relay d", "Q_DZ", "fixed1", "%"))):
        mw = w / 4.0
        mx = x + i * mw
        q.t(mx, yy, 60, 16, lab, size=12, color=DIM, weight=700)
        q.v(mx, yy + 16, mw - 30, 24, var, fmt=fmt, size=18, align="Left", vis="M.Q_VALID")
        q.t(mx + mw - 34, yy + 20, 24, 18, unit, size=12, color=DIM, vis="M.Q_VALID")
    q.t(x + 26, yy, 120, 16, "(last result)", size=12, color=AMBER, weight=700, vis="M.Q_VALID AND M.Q_STEP <> 4")
    # rule
    yy += 44 if compact else 50
    q.t(x, yy + 7, 50, 18, "Rule", size=13, color=DIM)
    rw = (w - 56) / 3.0
    for i, (n, name) in enumerate(RULES):
        rx = x + 56 + i * rw
        q.r(rx, yy, rw - 4, 30, fill="#FFE6EAEE", line=LINE, radius=15, fill_by=("M.Q_RULE = %d" % n, [(0, "#FFE6EAEE"), (1, SLATE)]))
        q.t(rx, yy + 6, rw - 4, 18, name, size=13, weight=700, color=INK, align="Center", vis="M.Q_RULE <> %d" % n)
        q.t(rx, yy + 6, rw - 4, 18, name, size=13, weight=700, color="#FFFFFFFF", align="Center", vis="M.Q_RULE = %d" % n)
        q.b(rx, yy, rw - 4, 30, " ", write=(M + "Q_RULEW", str(n)), fill=NONE, lw=0)
    # present / proposed
    yy += 36 if compact else 40
    cols = (x + 10, x + 90, x + 180, x + 250)
    for cx, s in zip(cols[1:], ("present", "proposed", "change")):
        q.t(cx, yy, 96 if s != "change" else 76, 16, s, size=12, color=DIM, weight=700, align="Right")
    for i, (lab, a, b_, c, fmt) in enumerate((("Kp", "Q_KP", "Q_PKP", "Q_CHKP", "fixed2"), ("Ti  s", "Q_TI", "Q_PTI", "Q_CHTI", "fixed1"),
                                              ("Td  s", "Q_TD", "Q_PTD", "Q_CHTD", "fixed1"))):
        ry = yy + 20 + i * (24 if compact else 26)
        q.r(x, ry, w, 24, fill=PLOT if i % 2 == 0 else CARD, line=NONE, lw=0, radius=4)
        q.t(cols[0], ry + 4, 100, 18, lab, size=13)
        q.v(cols[1], ry + 3, 96, 18, a, fmt=fmt, size=14, weight=400)
        q.v(cols[2], ry + 3, 96, 18, b_, fmt=fmt, size=14, color=TEAL, vis="M.Q_VALID AND M.Q_STEP = 4")
        q.v(cols[3], ry + 3, 76, 18, c, fmt="fixed0", size=14, weight=400, vis="M.Q_VALID AND M.Q_STEP = 4")
        q.t(cols[3] + 80, ry + 4, 16, 18, "%", size=12, color=DIM, vis="M.Q_VALID AND M.Q_STEP = 4")
    q.t(cols[2] - 20, yy + 96, 220, 16, "clamped to the limits", size=12, color=AMBER, weight=700, vis="M.Q_CLAMP AND M.Q_STEP = 4")
    # the PID rule without D where the PV turns late after a relay switch (a long dead time)
    q.t(cols[2] - 20, yy + 112, 260, 16, "Td 0: long dead time (a D part would swing)", size=12, color=AMBER, weight=700,
        vis="M.Q_NOTD AND M.Q_STEP = 4 AND M.Q_RULE = 3")
    bx = x + w - 112
    q.b(bx, yy + 20, 112, 34, "Apply", write=(M + "Q_CMD", "3"), size=14, fill=OK_L, vis="M.Q_VALID AND M.Q_STEP = 4")
    q.b(bx, yy + 60, 112, 30, "Undo", write=(M + "Q_CMD", "4"), size=13, vis="M.Q_HASOLD AND NOT M.Q_TUNE")
    # what Undo puts back, so the operator sees it before pressing
    q.t(x, yy + 100, 60, 16, "Undo to", size=12, color=DIM, vis="M.Q_HASOLD AND NOT M.Q_TUNE")
    q.t(x + 56, yy + 100, 24, 16, "Kp", size=12, color=DIM, vis="M.Q_HASOLD AND NOT M.Q_TUNE")
    q.v(x + 76, yy + 99, 50, 16, "Q_OKP", fmt="fixed2", size=12, weight=700, align="Left", vis="M.Q_HASOLD AND NOT M.Q_TUNE")
    q.t(x + 130, yy + 100, 24, 16, "Ti", size=12, color=DIM, vis="M.Q_HASOLD AND NOT M.Q_TUNE")
    q.v(x + 148, yy + 99, 50, 16, "Q_OTI", fmt="fixed1", size=12, weight=700, align="Left", vis="M.Q_HASOLD AND NOT M.Q_TUNE")
    q.t(x + 196, yy + 100, 12, 16, "s", size=12, color=DIM, vis="M.Q_HASOLD AND NOT M.Q_TUNE")
    return yy + 120 - y


def trend(q, x, y, w, h):
    """PV minus set value (+- 10 % of span) above, output (Out0 +- 25 %) below; 120 points over the test"""
    q.r(x, y, w, h, fill=CARD, line=LINE, radius=8)
    q.t(x + 12, y + 8, 200, 16, "TREND OF THE TEST", size=12, weight=700, color=DIM)
    q.t(x + w - 180, y + 8, 110, 16, "window", size=12, color=DIM, align="Right")
    q.v(x + w - 66, y + 8, 40, 16, "Q_TRW", fmt="fixed0", size=12, weight=400)
    q.t(x + w - 22, y + 8, 14, 16, "s", size=12, color=DIM)
    # each point: a value column from the axis and a mask over it in the background colour up to (value - dot). Where
    # a column edge and a mask edge fall on the same place, the browser's anti-aliasing leaves a thin vertical line
    # from every point down to the axis (the page is scaled to its window): whole pixels, and masks 1 px wider
    cw = int((w - 56) // NTR)
    gw = cw * NTR
    gx = int(x + 44 + ((w - 56) - gw) / 2)
    h1 = (h - 50) * 0.6
    h2 = (h - 50) - h1 - 8
    y1, y2 = y + 30, y + 30 + h1 + 8
    for (gy, gh, var, lo, hi, col, dot, labs) in (
            (y1, h1, "Q_E%d", -10.0, 10.0, BLUE, 0.5, ("+10", "PV-SP", "-10")),
            (y2, h2, "Q_U%d - M.Q_OUT0", -25.0, 25.0, AMBER, 1.5, ("+25", "Out0", "-25"))):
        q.r(gx, gy, gw, gh, fill=PLOT, line=LINE)
        gy, gh = int(gy), int(gh)
        for i in range(1, NTR + 1):                  # all value columns first, then all masks over them
            q.r(gx + (i - 1) * cw, gy, cw, gh, fill=col, line=NONE, lw=0, grow=(M + var % i, lo, hi), axis="y",
                vis="M.Q_TRN >= %d" % i)
        for i in range(1, NTR + 1):                  # a mask 1 px wider on each side: no column edge on a mask edge
            q.r(gx + (i - 1) * cw - (1 if i > 1 else 0), gy, cw + (1 if i > 1 else 0) + (1 if i < NTR else 0), gh,
                fill=PLOT, line=NONE, lw=0,
                grow=(M + var % i + " - %g" % dot, lo, hi), axis="y", vis="M.Q_TRN >= %d" % i)
        q.r(gx, gy + gh / 2.0, gw, 1, fill=OK if var.startswith("Q_E") else FAINT, line=NONE, lw=0)
        q.t(x + 2, gy - 2, 40, 14, labs[0], size=11, color=DIM, align="Right")
        if gh >= 44:
            q.t(x + 2, gy + gh / 2.0 - 7, 40, 14, labs[1], size=10, color=OK if var.startswith("Q_E") else DIM, align="Right")
        q.t(x + 2, gy + gh - 12, 40, 14, labs[2], size=11, color=DIM, align="Right")
    q.t(gx, y + h - 18, 300, 14, "blue: PV minus set value, % of span   amber: output", size=11, color=DIM)


def ask(q, x, y, w):
    """the start question (once)"""
    q.r(x - 30, y - 24, w + 60, 198, fill="#66202830", line=NONE, lw=0, radius=12, vis="M.Q_ASK")   # shade behind
    q.r(x, y, w, 150, fill=CARD, line=TEAL, lw=2, radius=10, vis="M.Q_ASK")
    q.gate, g0 = q.g("M.Q_ASK"), q.gate
    q.t(x + 18, y + 14, w - 36, 20, "Start a relay test on this loop?", size=16, weight=700)
    q.t(x + 18, y + 44, 200, 18, "The output will step +-", size=13, color=DIM)
    q.v(x + 168, y + 44, 40, 18, "Q_D0", fmt="fixed0", size=13)
    q.t(x + 212, y + 44, 200, 18, "% round its present value,", size=13, color=DIM)
    q.t(x + 18, y + 66, 260, 18, "the test aborts if the PV leaves +-", size=13, color=DIM)
    q.v(x + 236, y + 66, 40, 18, "Q_SWING", fmt="fixed1", size=13)
    q.t(x + 280, y + 66, 140, 18, "% of span.", size=13, color=DIM)
    q.b(x + 18, y + 100, 130, 34, "Start test", write=(M + "Q_CMD", "1"), size=14, fill=TEAL_L)
    q.b(x + 160, y + 100, 100, 34, "Cancel", write=(M + "Q_ASK", "FALSE"), size=13)
    q.gate = g0


# ------------------------------------------------------------------------------------------------ the pop-up
def popup(q, lp):
    q.gate = None
    if STYLE == 1:                                   # one tall card
        x, y, w = 370, 6, 540
        card(q, x, y, w, 788)
        header(q, x, y, w, lp)
        values(q, x + 16, y + 68, w - 32, compact=True)
        q.r(x + 16, y + 308, w - 32, 1, fill=LINE, line=NONE, lw=0)
        th = tuner(q, x + 16, y + 316, w - 32, compact=True)
        trend(q, x + 16, y + 316 + th, w - 32, 788 - 316 - th - 10)
        ask(q, x + 60, y + 316, w - 120)
    elif STYLE == 2:                                 # tabs
        x, y, w = 330, 90, 620
        card(q, x, y, w, 590)
        header(q, x, y, w, lp)
        for i, name in enumerate(("Values", "Tuner", "Trend")):
            tx = x + 16 + i * 150
            q.r(tx, y + 70, 144, 34, fill="#FFE6EAEE", line=LINE, radius=8,
                fill_by=("M.Q_TAB = %d" % (i + 1), [(0, "#FFE6EAEE"), (1, SLATE)]))
            q.t(tx, y + 78, 144, 18, name, size=14, weight=700, color=INK, align="Center", vis="M.Q_TAB <> %d" % (i + 1))
            q.t(tx, y + 78, 144, 18, name, size=14, weight=700, color="#FFFFFFFF", align="Center", vis="M.Q_TAB = %d" % (i + 1))
            q.b(tx, y + 70, 144, 34, " ", write=(M + "Q_TAB", str(i + 1)), fill=NONE, lw=0)
        q.r(x + w - 150, y + 78, 134, 20, fill=AMBER, line=NONE, lw=0, radius=10, vis="M.Q_TUNE AND M.Q_TAB <> 2")
        q.t(x + w - 150, y + 80, 134, 16, "test running", size=12, weight=700, color=INK, align="Center",
            vis="M.Q_TUNE AND M.Q_TAB <> 2")
        g0 = q.gate
        q.gate = ((g0 + " AND ") if g0 else "") + "M.Q_TAB = 1"
        values(q, x + 20, y + 124, w - 40)
        q.gate = ((g0 + " AND ") if g0 else "") + "M.Q_TAB = 2"
        tuner(q, x + 20, y + 124, w - 40)
        q.gate = ((g0 + " AND ") if g0 else "") + "M.Q_TAB = 3"
        trend(q, x + 20, y + 124, w - 40, 450)
        q.gate = g0
        ask(q, x + 80, y + 200, w - 160)
    else:                                            # values and tuner left, trend right
        x, y, w = 30, 62, 1220                       # below the page's title bar (56 px): nothing cut off
        card(q, x, y, w, 732)
        header(q, x, y, w, lp)
        values(q, x + 18, y + 72, 560)
        q.r(x + 18, y + 340, 560, 1, fill=LINE, line=NONE, lw=0)
        tuner(q, x + 18, y + 352, 560)
        trend(q, x + 600, y + 72, w - 618, 644)
        ask(q, x + 70, y + 330, 440)
    q.gate = None


# ------------------------------------------------------------------------------------------------ the plant page
def loop_card(q, k, lp, x, y, w, h):
    T = lp["tag"]
    card(q, x, y, w, h, "Loop %s" % T)
    q.t(x + 16, y + 30, w - 32, 18, lp["text"], size=13, color=DIM)
    py = y + 210                                    # the pipe
    q.r(x + 24, py, w - 48, 8, fill="#FF9AA5B1", line=NONE, lw=0)
    q.p.valve(q.id("vl"), x + 110, py + 4, M + T + "_OUT", size=20)
    # transmitter on a stub, controller bubble, signal lines (thin rects)
    tx, ty = x + w - 110, py - 70
    q.r(tx - 1, ty + 22, 2, 48, fill=DIM, line=NONE, lw=0)
    q.e(tx - 22, ty - 22, 44, 44, fill=CARD, line=INK, lw=1.5)
    q.t(tx - 22, ty - 9, 44, 18, "TT", size=13, weight=700, align="Center")
    cx, cy = x + w / 2.0, y + 100
    q.r(x + 110, cy, cx - 30 - x - 110, 1, fill=DIM, line=NONE, lw=0)
    q.r(x + 110, cy, 1, py - 40 - cy, fill=DIM, line=NONE, lw=0)
    q.r(cx + 30, cy, tx - cx - 30, 1, fill=DIM, line=NONE, lw=0)
    q.r(tx, cy, 1, ty - 22 - cy, fill=DIM, line=NONE, lw=0)
    q.e(cx - 30, cy - 30, 60, 60, fill=CARD, line=INK, lw=1.5)
    q.r(cx - 30, cy, 60, 1, fill=INK, line=NONE, lw=0)
    q.t(cx - 30, cy - 22, 60, 18, "TIC", size=13, weight=700, align="Center")
    q.t(cx - 30, cy + 4, 60, 18, T, size=13, weight=700, align="Center")
    # the info / settings button: the same symbol beside every controller
    ix, iy = cx + 40, cy - 34
    q.e(ix, iy, 26, 26, fill=TEAL, line=NONE, lw=0)
    q.t(ix, iy + 3, 26, 20, "i", size=16, weight=700, color="#FFFFFFFF", align="Center")
    q.b(ix - 4, iy - 4, 34, 34, " ", page=popup_name(lp), fill=NONE, lw=0)
    # TUNE marker
    q.r(cx - 104, cy - 34, 62, 24, fill=AMBER, line=NONE, lw=0, radius=12, vis="M.%s_TUNE" % T)
    q.t(cx - 104, cy - 30, 62, 16, "TUNE", size=12, weight=700, color=INK, align="Center", vis="M.%s_TUNE" % T)
    # values
    vy = y + h - 96
    for i, (lab, var, col) in enumerate((("PV", "_PV", BLUE), ("SP", "_SP", OK), ("Out", "_OUT", AMBER))):
        vx = x + 16 + i * (w - 32) / 3.0
        q.t(vx, vy, 60, 16, lab, size=12, color=DIM, weight=700)
        q.v(vx, vy + 16, 70, 28, T + var, size=22, color=col, align="Left")
    q.t(x + 16, y + h - 34, 40, 16, "Mode", size=12, color=DIM)
    q.t(x + 58, y + h - 34, 60, 16, "Auto", size=12, weight=700, color=OK, vis="M.%s_MODE = 2" % T)
    q.t(x + 58, y + h - 34, 60, 16, "Man", size=12, weight=700, color=AMBER, vis="M.%s_MODE = 1" % T)
    q.t(x + 130, y + h - 34, 30, 16, "Kp", size=12, color=DIM)
    q.v(x + 150, y + h - 34, 50, 16, T + "_KP", fmt="fixed2", size=12, weight=700, align="Left")
    q.t(x + 210, y + h - 34, 30, 16, "Ti", size=12, color=DIM)
    q.v(x + 228, y + h - 34, 50, 16, T + "_TI", fmt="fixed0", size=12, weight=700, align="Left")
    q.t(x + 270, y + h - 34, 12, 16, "s", size=12, color=DIM)


def log_card(q, x, y, w, h):
    card(q, x, y, w, h, "Tuner log (newest first, controller clock UTC)")
    for i in range(1, NLOG + 1):
        ry = y + 36 + (i - 1) * 30
        q.r(x + 12, ry, w - 24, 26, fill=PLOT if i % 2 else CARD, line=NONE, lw=0, radius=4, vis="M.L%d_EV > 0" % i)
        q.gate = "M.L%d_EV > 0" % i
        two(q, x + 24, ry + 5, "L%d_DY" % i, 13)
        q.t(x + 41, ry + 5, 6, 18, ".", size=13)
        two(q, x + 46, ry + 5, "L%d_MO" % i, 13)
        two(q, x + 80, ry + 5, "L%d_HH" % i, 13)
        q.t(x + 96, ry + 5, 6, 18, ":", size=13)
        two(q, x + 101, ry + 5, "L%d_MI" % i, 13)
        for k, lp in enumerate(LOOPS, 1):
            q.t(x + 140, ry + 5, 80, 18, "TIC " + lp["tag"], size=13, weight=700, vis="M.L%d_LP = %d" % (i, k))
        for n, s in EVENTS.items():
            q.t(x + 220, ry + 5, 90, 18, s, size=13, weight=700, color={3: RED, 4: RED, 2: OK, 5: TEAL}.get(n, INK),
                vis="M.L%d_EV = %d" % (i, n))
        for ev, table in ((3, REASONS), (4, REFUSALS)):           # an abort and a refusal may share a number (18)
            for n, s in table.items():
                q.t(x + 310, ry + 5, w - 330, 18, s.replace("Start refused: ", ""), size=13, color=DIM,
                    vis="M.L%d_RS = %d AND M.L%d_EV = %d" % (i, n, i, ev))
        q.gate = None


def info_xy(k):
    """page coordinates of the centre of loop k's info button on the page Loops (for pxe.sh tap)"""
    n = len(LOOPS)
    cw = (1280 - 24 * (n + 1)) / float(n)
    cx = 24 + (k - 1) * (cw + 24) + cw / 2.0
    return round(cx + 53), 76 + 100 - 21


CLOSE_XY = (30 + 1220 - 74, 62 + 29)                 # the Close button of a pop-up page, layout 3


def popup_name(lp):
    return "Tuner" + lp["tag"]


def popup_page(lp):
    """the pop-up of one loop, a page of its own"""
    p = Page(popup_name(lp), 1280, 800, fill=PAGE)
    q = P(p, qp="Q%s_" % lp["tag"])
    q.r(0, 0, 1280, 56, fill=SLATE, line=SLATE, lw=0)
    q.t(24, 14, 900, 28, "PID auto-tuner  ·  loop " + lp["tag"], size=20, weight=700, color="#FFFFFFFF")
    popup(q, lp)
    return p


def pages():
    p = Page("Loops", 1280, 800, fill=PAGE)
    q = P(p)
    q.r(0, 0, 1280, 56, fill=SLATE, line=SLATE, lw=0)
    q.t(24, 14, 600, 28, "PID auto-tuner  ·  model loops", size=20, weight=700, color="#FFFFFFFF")
    q.t(760, 20, 380, 18, "the i beside a controller opens its settings", size=13, color="#FFDDE3E8", align="Right")
    n = len(LOOPS)
    cw = (1280 - 24 * (n + 1)) / float(n)
    for k, lp in enumerate(LOOPS, 1):
        loop_card(q, k, lp, 24 + (k - 1) * (cw + 24), 76, cw, 400)
    log_card(q, 24, 496, 1232, 220)
    q.t(24, 740, 1232, 18, "Tuning on a real plant needs a person present: the test moves the valve and the PV.",
        size=13, color=DIM)
    return [p] + [popup_page(lp) for lp in LOOPS]
