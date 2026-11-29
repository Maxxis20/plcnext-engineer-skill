"""AHU01 operator pages (light look): Overview, Sequences, Devices, Alarms, Test. 1600 x 900 each, the same banner
on every page with the unit state, the mode switch, Ack / Reset and the page buttons. Everything the page shows is
a variable of program instance M; the page computes nothing but comparisons."""
import math
from pxhmi import Page

D = "M."
W, H = 1600, 900
PAGE, CARD, LINE, INK, DIM, FAINT = "#FFEEF1F4", "#FFFFFFFF", "#FFD9DEE3", "#FF1E252B", "#FF66707A", "#FFB7BFC7"
SLATE, TEAL, TEAL_L, OK, OK_L, AMBER, AMBER_L, RED, RED_L = ("#FF263340", "#FF0F8B8D", "#FFD7EFEF", "#FF2E9E5B",
    "#FFE1F3E8", "#FFE09A1A", "#FFFBEFD8", "#FFD2453B", "#FFFBE3E1")
BLUE, BLUE_L, WHITE, GREY = "#FF2F6FD0", "#FFDDE8F8", "#FFFFFFFF", "#FF8592A0"
WARM, WARM_L, COLD, COLD_L = "#FFE0702A", "#FFFCE6D6", "#FF3D8BD8", "#FFE1EEFB"
STATE_COL = [(0, GREY), (1, OK), (2, RED), (3, AMBER), (4, AMBER)]
STEPS = ["Dampers open", "Extract fan", "Supply fan", "Pressure up", "Pre-heat", "Run", "Fans off", "Run-on, dampers"]
REQS = {1: ["Outdoor air damper FZ01 open", "Exhaust air damper FZ02 open"],
        2: ["Extract fan PF01 running", "Extract duct pressure PE2 at least 10 Pa"],
        3: ["Supply fan TF01 running", "Supply duct pressure PE1 at least 10 Pa"],
        4: ["Extract pressure within 20 % of its set value", "Supply pressure within 20 % of its set value"],
        5: ["Pump P1 running (when cold)", "Supply air at set value - 2 K (when cold)"],
        6: ["Extract fan PF01 running", "Supply fan TF01 running", "Both dampers open"],
        7: ["Supply fan stopped", "Extract fan stopped"],
        8: ["Run-on time over", "Outdoor air damper FZ01 closed", "Exhaust air damper FZ02 closed"]}
TMAX = {1: 60, 2: 20, 3: 20, 4: 120, 5: 300, 6: 5, 7: 40, 8: 70}
ALARMS = [("A", "Freeze protection: coil return water or supply air at 6 degC", "C_FRZ"),
          ("A", "Fire alarm from the fire panel FA01", "C_FIRE"),
          ("A", "Emergency stop SB01 pressed", "C_STOP"),
          ("A", "Heating coil pump P1 not running", "C_P1"),
          ("A", "Heat supply water pressure", "C_HNP"),
          ("A", "Heat supply water temperature", "C_HNT"),
          ("A", "Supply air at fire limit (TE2 50 degC)", "C_SFIRE"),
          ("A", "Extract air at fire limit (TE7 50 degC)", "C_EFIRE"),
          ("B", "Supply fan TF01: no running feedback", None),
          ("B", "Extract fan PF01: no running feedback", None),
          ("B", "Rotor SC3: drive fault or no speed", None),
          ("B", "Outdoor air damper FZ01: end position not reached", None),
          ("B", "Exhaust air damper FZ02: end position not reached", None),
          ("B", "Heating valve TV1: position feedback", None),
          ("B", "Cooling valve TV2: position feedback", None),
          ("B", "Start / stop sequence: requirement not met in time", None),
          ("B", "Supply air temperature deviates more than 5 K (300 s)", None),
          ("B", "Supply duct pressure deviates more than 25 % (300 s)", None),
          ("B", "Extract duct pressure deviates more than 25 % (300 s)", None),
          ("B", "Outdoor temperature sensor TE00 faulty (180 s)", None),
          ("B", "Rotor icing: speed limited (180 s)", None),
          ("C", "Supply filter stage 1 dirty, PDE3 (30 s)", None),
          ("C", "Supply filter stage 2 dirty, PDE1 (30 s)", None),
          ("C", "Extract filter dirty, PDE2 (30 s)", None),
          ("C", "A device is not in Auto (service)", None)]
CLASS_COL = {"A": (RED, RED_L), "B": (AMBER, AMBER_L), "C": (BLUE, BLUE_L)}
PAGES = ["Overview", "Sequences", "Devices", "Alarms", "Test"]


class P(Page):
    """Page with automatic object ids (o1, o2, ...): ids only need to be unique on a page."""
    def __init__(self, name):
        Page.__init__(self, name, W, H, fill=PAGE)
        self.n = 0
        self.gate = None            # while set: everything drawn through t / v / r / e / b shows only when it is TRUE

    def g(self, visible):
        if not self.gate:
            return visible
        return "%s AND (%s)" % (self.gate, visible) if visible else self.gate

    def id(self):
        self.n += 1
        return "o%d" % self.n

    def t(self, x, y, w, h, text, size=14, color=INK, weight=400, align="Left", visible=None):
        self.text(self.id(), x, y, w, h, text, size=size, color=color, weight=weight, align=align, visible=self.g(visible))

    def v(self, x, y, w, h, var, fmt="fixed1", size=14, color=INK, weight=700, align="Right", visible=None):
        self.value(self.id(), x, y, w, h, D + var, fmt=fmt, size=size, color=color, weight=weight, align=align,
                   visible=self.g(visible))

    def r(self, x, y, w, h, fill=CARD, line=LINE, lw=1, radius=0, visible=None, fill_by=None, grow=None):
        self.rect(self.id(), x, y, w, h, fill=fill, line=line, line_width=lw, radius=radius, visible=self.g(visible),
                  fill_by=fill_by, grow=grow)

    def e(self, x, y, w, h, fill=GREY, line=SLATE, lw=1, visible=None, fill_by=None):
        self.ellipse(self.id(), x, y, w, h, fill=fill, line=line, line_width=lw, visible=self.g(visible), fill_by=fill_by)

    def b(self, x, y, w, h, text, write=None, step=None, page=None, size=13, visible=None, fill="#FFECEDED", lw=1):
        self.button(self.id(), x, y, w, h, text, write=write, step=step, page=page, size=size, visible=self.g(visible),
                    fill=fill, line_width=lw)

    def card(self, x, y, w, h, title):
        self.r(x, y, w, h, fill=CARD, line=LINE, radius=12)
        self.t(x + 16, y + 10, w - 32, 20, title.upper(), size=12, weight=700, color=DIM)

    def seg(self, x, y, w, var, names, h=30, size=13):
        """Segmented switch: one button per value; the active one covered dark with white text."""
        bw = w / len(names)
        for i, name in enumerate(names):
            bx = x + i * bw
            self.b(bx, y, bw, h, name, write=(D + var, str(i)), size=size)
            on = "%s%s = %d" % (D, var, i)
            self.r(bx, y, bw, h, fill=SLATE, line=SLATE, visible=on)
            self.t(bx, y + (h - 18) / 2, bw, 18, name, size=size, weight=700, color=WHITE, align="Center", visible=on)

    def toggle(self, x, y, var, on_text="On", off_text="Off", w=120, on_col=RED):
        """Two buttons writing TRUE / FALSE to a BOOL; the active one covered."""
        bw = w / 2
        self.b(x, y, bw, 28, off_text, write=(D + var, "FALSE"), size=12)
        self.b(x + bw, y, bw, 28, on_text, write=(D + var, "TRUE"), size=12)
        self.r(x, y, bw, 28, fill=SLATE, line=SLATE, visible="NOT " + D + var)
        self.t(x, y + 6, bw, 16, off_text, size=12, weight=700, color=WHITE, align="Center", visible="NOT " + D + var)
        self.r(x + bw, y, bw, 28, fill=on_col, line=on_col, visible=D + var)
        self.t(x + bw, y + 6, bw, 16, on_text, size=12, weight=700, color=WHITE, align="Center", visible=D + var)

    def lamp(self, x, y, expr, on=OK, off=FAINT, d=14):
        self.e(x, y, d, d, fill=off, line=SLATE, lw=1, fill_by=(expr, [(0, off), (1, on)]))

    def label_value(self, x, y, label, var, unit, fmt="fixed1", lw=150, vw=70, size=14):
        self.t(x, y, lw, 20, label, size=size - 1, color=DIM)
        self.v(x + lw, y, vw, 20, var, fmt=fmt, size=size)
        self.t(x + lw + vw + 6, y + 1, 50, 20, unit, size=size - 2, color=DIM)



SP_F, SP_L, MS_F, MS_L = "#FFFFF3C4", "#FFE3C766", "#FFEEF1F4", "#FFD3D9DF"     # set value box (yellowish), measurement box (grey)
RET_W, RET_C, EXH_L = "#FFF2B48A", "#FF9CC6EE", "#FFE9EDF1"                    # return water (pale), exhaust air
PW = 8                                                                          # water pipe width


def box(p, x, y, w, var, unit, fmt="fixed1", sp=False, h=24):
    """one value in a rounded box: grey for a measurement, yellowish for a set value; the unit small at the right"""
    p.r(x, y, w, h, fill=SP_F if sp else MS_F, line=SP_L if sp else MS_L, radius=5)
    uw = 6 * len(unit) + 6
    p.v(x + 2, y + (h - 18) / 2, w - uw - 6, 18, var, fmt=fmt, size=13 if sp else 14, weight=400 if sp else 700)
    p.t(x + w - uw, y + (h - 12) / 2, uw, 14, unit, size=10, color=DIM)


def tile_h(sp):
    return 65 if sp else 41


def tile(p, x, y, name, var, unit, fmt="fixed1", sp=None, w=86, name_col=DIM):
    """measurement tile: name on top, the set value (yellowish box) under it when there is one, then the measured
    value (grey box)"""
    p.t(x - 10, y, w + 20, 16, name, size=11, weight=700, color=name_col, align="Center")
    if sp:
        box(p, x, y + 17, w, sp, unit, fmt, sp=True, h=22)
        box(p, x, y + 41, w, var, unit, fmt)
    else:
        box(p, x, y + 17, w, var, unit, fmt)


def state_tile(p, x, y, name, states, w=86, name_col=INK):
    """tile whose grey box holds a state in words: states = [(condition, text, colour), ...]"""
    p.t(x - 10, y, w + 20, 16, name, size=11, weight=700, color=name_col, align="Center")
    p.r(x, y + 17, w, 24, fill=MS_F, line=MS_L, radius=5)
    for cond, txt, col in states:
        p.t(x, y + 21, w, 16, txt, size=12, weight=700, color=col, align="Center", visible=cond)


def coil(p, x, y, w, h, col):
    """heat exchanger coil: a frame in the medium's colour with vertical fins"""
    p.r(x, y, w, h, fill=WHITE, line=col, lw=2.5, radius=3)
    n = 7
    for i in range(1, n):
        fx = x + i * w / n
        p.line(p.id(), fx, y + 7, fx, y + h - 7, color=col, width=1.5)


def pipe(p, x0, y0, x1, y1, col, fill_by=None):
    """solid water pipe between two points on one axis (centre line)"""
    p.r(min(x0, x1) - PW / 2, min(y0, y1) - PW / 2, abs(x1 - x0) + PW, abs(y1 - y0) + PW, fill=col, line=col, lw=0,
        fill_by=fill_by)


def flow(p, x, y0, y1, up, cond, skip=()):
    """flow marks in a vertical pipe: short white dashes in three phases (M.ANIM_N) that travel up or down while cond"""
    pitch = 30
    for k in range(3):
        y = y0 + 4 + (pitch / 3) * ((2 - k) if up else k)
        while y + 10 <= y1 - 2:
            if not any(a < y + 10 and y < b for a, b in skip):
                p.r(x - 2, y, 4, 10, fill=WHITE, line=WHITE, lw=0, radius=2,
                    visible="%s AND %sANIM_N = %d" % (cond, D, k))
            y += pitch


def streaks(p, x0, x1, y, cond, col, left=False, skip=()):
    """air marks in a duct: two rows of short dashes in three phases that travel with the air while cond"""
    pitch = 96
    for k in range(3):
        x = x0 + 6 + (pitch / 3) * ((2 - k) if left else k)
        while x + 20 <= x1 - 4:
            if not any(a - 6 < x + 20 and x < b + 6 for a, b in skip):
                for yy in (y + 20, y + 62):
                    p.r(x, yy, 20, 2, fill=col, line=col, lw=0, visible="%s AND %sANIM_N = %d" % (cond, D, k))
            x += pitch


def valve2(p, cx, cy, var, col, tint):
    """2-way valve on a vertical pipe: outlined bowtie in the circuit's colour, tinted while open, actuator box left"""
    fb = (D + var, [(0, WHITE), (1, tint)])
    p.r(cx - PW / 2 - 1, cy - 14, PW + 2, 28, fill=WHITE, line=WHITE, lw=0)            # gap in the pipe behind the body
    p.poly(p.id(), [(cx - 11, cy - 14), (cx + 11, cy - 14), (cx, cy)], fill=WHITE, line=col, line_width=2, fill_by=fb)
    p.poly(p.id(), [(cx - 11, cy + 14), (cx + 11, cy + 14), (cx, cy)], fill=WHITE, line=col, line_width=2, fill_by=fb)
    p.line(p.id(), cx - 18, cy, cx - 2, cy, color=SLATE, width=1.5)     # stem
    p.r(cx - 34, cy - 8, 16, 16, fill=WHITE, line=SLATE, lw=1.5, radius=3)          # actuator


def banner(p, name):
    """Top band: tag, unit state in words, mode switch, Ack / Reset, alarm counts, page buttons."""
    p.r(0, 0, W, 72, fill=SLATE, line=SLATE, lw=0,
        fill_by=(D + "UNIT_ST", [(0, SLATE), (4, "#FF8E2A22"), (5, "#FF6A4E12")]))
    p.t(20, 8, 120, 32, "AHU01", size=26, weight=700, color=WHITE)
    p.t(20, 42, 200, 20, "Air handling unit · " + name, size=12, color="#FFB9C4CE")
    sub = "#FFB9C4CE"
    states = [("UNIT_ST = 0 AND M.AOM = 0", "Off"),
              ("UNIT_ST = 0 AND M.AOM = 2 AND NOT M.DEMAND", "Stopped · outside time program"),
              ("UNIT_ST = 0 AND M.DEMAND", "Stopped"),
              ("UNIT_ST = 2", "Running"),
              ("UNIT_ST = 3", "Stopping"),
              ("UNIT_ST = 4", "TRIPPED · class A alarm"),
              ("UNIT_ST = 5", "Stopped by a fault · Reset")]
    for cond, txt in states:
        p.t(230, 12, 330, 30, txt, size=22, weight=700, color=WHITE, visible=D + cond)
    for n, s in enumerate(STEPS[:5], start=1):
        p.t(230, 12, 330, 30, "Starting · " + s.lower(), size=22, weight=700, color=WHITE,
            visible="%sUNIT_ST = 1 AND %sSQ_STEP = %d" % (D, D, n))
    p.t(230, 44, 60, 18, "step", size=12, color=sub)
    p.v(262, 43, 24, 18, "SQ_STEP", fmt=None, size=13, color=WHITE, align="Left")
    p.t(292, 44, 60, 18, "TE2", size=12, color=sub)
    p.v(316, 43, 50, 18, "TE2", size=13, color=WHITE)
    p.t(370, 44, 40, 18, "set", size=12, color=sub)
    p.v(394, 43, 50, 18, "ACTIVE_SP", size=13, color=WHITE)
    p.t(448, 44, 40, 18, "degC", size=12, color=sub)
    p.t(492, 44, 70, 18, "heating", size=12, color=sub, visible="NOT M.SEASON")
    p.t(492, 44, 70, 18, "cooling", size=12, color="#FF8FC7FF", visible="M.SEASON")
    p.t(568, 6, 200, 14, "UNIT MODE", size=10, weight=700, color=sub)
    p.seg(568, 22, 222, "AOM", ["Off", "Manual", "Auto"], h=32, size=13)
    p.b(806, 22, 66, 32, "Ack", write=(D + "ACK_CMD", "TRUE"), size=13)
    p.b(878, 22, 66, 32, "Reset", write=(D + "RESET_CMD", "TRUE"), size=13)
    for k, (cls, var) in enumerate([("A", "N_A"), ("B", "N_B"), ("C", "N_C")]):
        x = 958 + k * 46
        col = CLASS_COL[cls][0]
        p.r(x, 22, 40, 32, fill="#FF3A4856", line="#FF3A4856", radius=6,
            fill_by=("%s%s" % (D, var), [(0, "#FF3A4856"), (1, col)]))
        p.t(x, 24, 40, 12, cls, size=10, weight=700, color=WHITE, align="Center")
        p.v(x, 35, 40, 18, var, fmt=None, size=14, color=WHITE, align="Center")
    for k, pg in enumerate(PAGES):
        x = 1104 + k * 98
        p.b(x, 20, 92, 36, pg, page=pg, size=13)
        if pg == name:
            p.r(x, 52, 92, 4, fill=TEAL, line=TEAL, lw=0)


# ------------------------------------------------------------------------------------------------------------------
def fan(p, cx, cy, st, ph, r=32):
    """Fan drawn as an axial ("PC") fan: housing ring, seven swept blades round a large hub. The blades exist in
    four phases a quarter of a blade pitch apart; the controller steps the phase variable (M.<ph>, 0..3) at a rate
    that follows the fan's actual speed, so the wheel turns faster or slower with it and stands when the fan does."""
    p.e(cx - r - 6, cy - r - 6, 2 * r + 12, 2 * r + 12, fill=PAGE, line=PAGE, lw=0,
        fill_by=(D + st, [(0, PAGE), (1, OK_L), (2, RED_L), (3, AMBER_L)]))
    p.e(cx - r - 3, cy - r - 3, 2 * r + 6, 2 * r + 6, fill=WHITE, line=SLATE, lw=3)
    nb, rh = 7, 0.40 * r
    pitch = 2 * math.pi / nb
    for k in range(4):
        for b in range(nb):
            a0 = b * pitch + k * pitch / 4
            lead = [(rh + (r - 1 - rh) * t, a0 + 0.55 * t ** 1.3) for t in (0, 0.25, 0.5, 0.75, 1)]
            trail = [(rh + (r - 1 - rh) * t, a0 + 0.62 + 0.66 * t) for t in (1, 0.75, 0.5, 0.25, 0)]
            pts = [(cx + rr * math.cos(a), cy + rr * math.sin(a)) for rr, a in lead + trail]
            p.poly(p.id(), pts, fill=GREY, line=SLATE, line_width=0.8, fill_by=(D + st, STATE_COL),
                   visible="%s%s = %d" % (D, ph, k))
    p.e(cx - rh - 1, cy - rh - 1, 2 * rh + 2, 2 * rh + 2, fill=SLATE, line=SLATE)
    p.e(cx - rh + 4, cy - rh + 4, 2 * rh - 8, 2 * rh - 8, fill=SLATE, line="#FF5A6876", lw=1.5)
    p.e(cx - 2.5, cy - 2.5, 5, 5, fill=WHITE, line=WHITE, lw=0)


def rotor(p, x, y0, y1, w=56):
    """Heat recovery wheel seen from the side across both ducts. Its lines exist in four phases a quarter of the
    line pitch apart; the controller steps M.RO_PH at a rate that follows the rotor's speed, so they travel down
    faster or slower with it and stand when the rotor does."""
    p.r(x, y0, w, y1 - y0, fill=WHITE, line=SLATE, lw=2.5, radius=22,
        fill_by=(D + "RO_ST", [(0, WHITE), (1, OK_L), (2, RED_L), (3, AMBER_L), (4, AMBER_L)]))
    pitch = 28
    for k in range(4):
        yy = y0 + 14 + k * pitch / 4
        while yy + 12 <= y1 - 12:
            p.poly(p.id(), [(x + 6, yy), (x + w - 6, yy + 10), (x + w - 6, yy + 11.5), (x + 6, yy + 1.5)], fill=GREY,
                   line=GREY, line_width=0.5, visible="%sRO_PH = %d" % (D, k))
            yy += pitch


def damper(p, x, y, h, pos, st):
    """Shut-off damper across a duct: frame, blades vertical when closed, flat when open."""
    p.r(x, y - 4, 22, h + 8, fill=WHITE, line=SLATE, lw=2, fill_by=(D + st, [(0, WHITE), (2, RED_L), (3, AMBER_L)]))
    n = 4
    for k in range(n):
        yy = y + (k + 0.5) * h / n
        p.r(x + 9, yy - h / n / 2 + 3, 4, h / n - 6, fill=SLATE, line=SLATE, lw=0, visible="%s%s < 50.0" % (D, pos))
        p.r(x + 2, yy - 2, 18, 4, fill=OK, line=OK, lw=0, visible="%s%s >= 50.0" % (D, pos))


def filt(p, x, y, h, alarm):
    p.r(x, y, 18, h, fill=WHITE, line=SLATE, lw=1.5, fill_by=(D + alarm, [(0, WHITE), (1, BLUE_L)]))
    n = 6
    for k in range(n):
        y1, y2 = y + k * h / n, y + (k + 1) * h / n
        p.line(p.id(), x + 2, y1, x + 16, (y1 + y2) / 2, color=SLATE, width=1)
        p.line(p.id(), x + 16, (y1 + y2) / 2, x + 2, y2, color=SLATE, width=1)


def sensor(p, x, duct_y, name, var, unit="°C", above=True, fmt="fixed1", sp=None):
    """A sensor: dot on the duct edge, a short stem, its tile (name, set value when given, measured value)."""
    h = tile_h(sp)
    ty = duct_y - 12 - h if above else duct_y + 12
    p.line(p.id(), x, duct_y, x, (ty + h) if above else ty, color=GREY, width=1)
    p.e(x - 5, duct_y - 5, 10, 10, fill=WHITE, line=SLATE, lw=1.5)
    tile(p, x - 43, ty, name, var, unit, fmt, sp=sp)


def dstates(n):
    return [(D + "FZ%d_OPN" % n, "open", OK), (D + "FZ%d_CLS" % n, "closed", DIM),
            ("NOT M.FZ%d_OPN AND NOT M.FZ%d_CLS" % (n, n), "moving", AMBER)]


def overview():
    p = P("Overview")
    banner(p, "Overview")
    # ---- the unit: extract duct on top (flow to the left), supply duct below (flow to the right) ----
    p.card(16, 84, 1176, 800, "Air handling unit AHU01")
    EY, SY, DH = 190, 420, 84                       # duct tops and height
    X0, X1, RX = 40, 1170, 400                      # duct ends, rotor left edge (56 wide)
    p.r(X0, EY, RX - X0, DH, fill=EXH_L, line=EXH_L, lw=0)
    p.r(RX + 56, EY, X1 - RX - 56, DH, fill=WARM_L, line=WARM_L, lw=0)
    p.r(X0, SY, RX - X0, DH, fill=COLD_L, line=COLD_L, lw=0)
    p.r(RX + 56, SY, X1 - RX - 56, DH, fill="#FFF3F7FB", line="#FFF3F7FB", lw=0,
        fill_by=(D + "TE2", [(-50, COLD_L), (16, "#FFF3F7FB"), (24, WARM_L)]))
    ex, su = D + "EF_ST = 1", D + "SF_ST = 1"
    streaks(p, X0, RX, EY, ex, FAINT, left=True, skip=[(86, 116), (222, 298)])
    streaks(p, RX + 56, X1, EY, ex, "#FFF0B58E", left=True, skip=[(756, 782)])
    streaks(p, X0, RX, SY, su, "#FF8DBBEA", skip=[(86, 116), (226, 252), (316, 342)])
    streaks(p, RX + 56, X1, SY, su, FAINT, skip=[(572, 640), (740, 808), (932, 1008)])
    for y in (EY, EY + DH, SY, SY + DH):            # duct walls
        p.r(X0, y - 1, X1 - X0, 2, fill=SLATE, line=SLATE, lw=0)
    m = DH / 2
    p.poly(p.id(), [(X0 - 2, EY + 26), (X0 - 20, EY + m), (X0 - 2, EY + DH - 26)], fill=GREY, line=GREY, line_width=1)
    p.poly(p.id(), [(X1 + 16, EY + 26), (X1 - 2, EY + m), (X1 + 16, EY + DH - 26)], fill=WARM, line=WARM, line_width=1)
    p.poly(p.id(), [(X0 - 18, SY + 26), (X0, SY + m), (X0 - 18, SY + DH - 26)], fill=COLD, line=COLD, line_width=1)
    p.poly(p.id(), [(X1 + 2, SY + 26), (X1 + 20, SY + m), (X1 + 2, SY + DH - 26)], fill=WARM, line=WARM, line_width=1,
           fill_by=(D + "TE2", [(-50, COLD), (16, GREY), (24, WARM)]))
    p.t(124, EY + m - 9, 96, 18, "Exhaust air", size=12, weight=700, color=DIM)
    p.t(1050, EY + m - 9, 110, 18, "Extract air", size=12, weight=700, color=DIM, align="Right")
    p.t(124, SY + m - 9, 96, 18, "Outdoor air", size=12, weight=700, color=DIM)
    p.t(1050, SY + m - 9, 110, 18, "Supply air", size=12, weight=700, color=DIM, align="Right")
    TU, TB = 8 + tile_h(None), 8                    # a tile without stem: above a duct (top - TU), below (bottom + TB)
    # rotor across both ducts, its tiles between the ducts
    rotor(p, RX, EY - 14, SY + DH + 14)
    tile(p, 462, EY + DH + TB, "SC3 rotor", "RO_SPD", "%", "fixed0", name_col=INK)
    p.t(462, EY + DH + TB + 44, 86, 14, "frost limit", size=11, weight=700, color=RED, align="Center", visible=D + "FROST_ACT")
    p.t(462, EY + DH + TB + 44, 86, 14, "held at 100 %", size=11, weight=700, color=TEAL, align="Center",
        visible="%sHRU_HOLD AND NOT %sFROST_ACT" % (D, D))
    tile(p, 554, EY + DH + TB, "Efficiency", "HRU_EFF", "%", "fixed0")
    tile(p, 646, EY + DH + TB, "PDE4 rotor", "PDE4", "Pa", "fixed0", sp="PDE4_SP")
    # extract side (air right to left): PE2, TE7, filter, rotor, TE8, fan PF01, damper FZ02
    sensor(p, 1080, EY, "PE2", "PE2", unit="Pa", fmt="fixed0", sp="SP_PE2")
    sensor(p, 960, EY, "TE7", "TE7")
    filt(p, 760, EY + 4, DH - 8, "AL24")
    tile(p, 726, EY - TU, "FLT3 PDE2", "PDE2", "Pa", "fixed0")
    sensor(p, 520, EY, "TE8", "TE8")
    fan(p, 260, EY + m, "EF_ST", "EF_PH")
    tile(p, 217, EY - TU, "PF01", "EF_SPD", "%", "fixed0", name_col=INK)
    tile(p, 170, EY + DH + TB, "PDE20", "PDE20", "Pa", "fixed0", w=80)
    tile(p, 254, EY + DH + TB, "Flow", "Q_EXT", "m³/s", "fixed2", w=92)
    damper(p, 90, EY, DH, "FZ2_POS", "FZ2_ST")
    state_tile(p, 58, EY + DH + TB, "FZ02", dstates(2))
    # supply side (air left to right): damper FZ01, TE6, filters, rotor, TE3, heating coil, TE4, cooling coil, TE5,
    # fan TF01, TE2, PE1
    damper(p, 90, SY, DH, "FZ1_POS", "FZ1_ST")
    state_tile(p, 58, SY - TU, "FZ01", dstates(1))
    sensor(p, 160, SY + DH, "TE6", "TE6", above=False)
    filt(p, 230, SY + 4, DH - 8, "AL22")
    tile(p, 196, SY - TU, "FLT1 PDE3", "PDE3", "Pa", "fixed0")
    filt(p, 320, SY + 4, DH - 8, "AL23")
    tile(p, 286, SY - TU, "FLT2 PDE1", "PDE1", "Pa", "fixed0")
    sensor(p, 510, SY, "TE3", "TE3")
    coil(p, 572, SY + 4, 68, DH - 8, WARM)
    p.t(576, SY - 20, 60, 16, "HC1", size=12, weight=700, color=WARM, align="Center")
    sensor(p, 690, SY, "TE4", "TE4")
    coil(p, 740, SY + 4, 68, DH - 8, COLD)
    p.t(744, SY - 20, 60, 16, "CC1", size=12, weight=700, color=COLD, align="Center")
    sensor(p, 860, SY, "TE5", "TE5")
    fan(p, 970, SY + m, "SF_ST", "SF_PH")
    tile(p, 927, SY + DH + TB, "TF01", "SF_SPD", "%", "fixed0", name_col=INK)
    tile(p, 880, SY + DH + TB + 46, "PDE10", "PDE10", "Pa", "fixed0", w=80)
    tile(p, 964, SY + DH + TB + 46, "Flow", "Q_SUP", "m³/s", "fixed2", w=92)
    sensor(p, 1060, SY, "TE2", "TE2", sp="ACTIVE_SP")
    sensor(p, 1130, SY + DH, "PE1", "PE1", unit="Pa", fmt="fixed0", above=False, sp="SP_PE1")

    # ---- water side: shunt groups in counterflow. Supply (strong colour) on the side where the air leaves the
    # coil, return (pale) where it enters, both solid. Heating coil: pump P1 on the supply riser, a bypass with a
    # check valve from the return to the pump's suction, the 2-way valve TV1 on the return below the bypass: with
    # TV1 closed the pump keeps the coil water going round through the bypass.
    PY0, PY1, BY, VY = SY + DH + 1, 800, 630, 700
    HR, HS = 584, 628                               # heating return, supply
    p1, tv1 = D + "P1_FDB", D + "TV1_POS >= 1.0"
    pipe(p, HS, PY0, HS, PY1, WARM)
    pipe(p, HR, PY0, HR, PY1, RET_W)
    pipe(p, HR, BY, HS - PW / 2 - 1, BY, RET_W)
    flow(p, HS, PY0, BY, True, p1, skip=[(540, 592)])
    flow(p, HS, BY, PY1, True, tv1)
    flow(p, HR, PY0, BY, False, p1, skip=[(560, 580)])
    flow(p, HR, BY, PY1, False, tv1, skip=[(VY - 18, VY + 18)])
    # check valve in the bypass: flow from the return to the supply only; green while the bypass carries water
    byp = "%s AND %sTV1_POS < 95.0" % (p1, D)
    p.poly(p.id(), [(598, BY - 8), (611, BY), (598, BY + 8)], fill=WHITE, line=SLATE, line_width=1.5,
           fill_by=(byp, [(0, WHITE), (1, OK)]))
    p.r(611, BY - 9, 2.5, 18, fill=SLATE, line=SLATE, lw=0)
    p.t(576, BY + 12, 60, 12, "bypass", size=10, color=DIM, align="Center")
    # pump P1 on the supply riser, flow up into the coil
    PYc, r = 566, 17
    p.e(HS - r - 8, PYc - r - 8, 2 * r + 16, 2 * r + 16, fill=CARD, line=CARD, lw=0,
        fill_by=(D + "P1_ST", [(0, CARD), (1, OK_L), (2, RED_L), (3, AMBER_L)]))
    p.e(HS - r, PYc - r, 2 * r, 2 * r, fill=GREY, line=SLATE, lw=2, fill_by=(D + "P1_ST", STATE_COL))
    p.poly(p.id(), [(HS - 9, PYc + 7), (HS, PYc - 12), (HS + 9, PYc + 7)], fill=WHITE, line=SLATE, line_width=1)
    state_tile(p, 656, PYc - 21, "P1", [("M.P1_ST = 1", "running", OK), ("M.P1_ST = 2", "FAULT", RED),
                                        ("M.P1_ST = 0", "off", DIM), ("M.P1_ST >= 3", "starting", AMBER)], w=76)
    # TE1 on the return at the coil outlet, with the coil return minimum as its set value
    p.line(p.id(), 564, 570, HR, 570, color=GREY, width=1)
    p.e(HR - 5, 565, 10, 10, fill=WHITE, line=SLATE, lw=1.5)
    tile(p, 478, 516, "TE1 return", "TE1", "°C", sp="COIL_ST")
    p.t(468, 584, 106, 14, "FREEZE TRIP", size=11, weight=700, color=RED, align="Center", visible=D + "FRZ_L")
    valve2(p, HR, VY, "TV1_POS", WARM, WARM_L)
    tile(p, 462, VY - 29, "TV1", "TV1_POS", "%", "fixed0", w=80, name_col=INK)
    p.t(490, PY1 + 6, 100, 14, "return", size=11, color=DIM, align="Right")
    p.t(620, PY1 + 6, 100, 14, "heating water in", size=11, weight=700, color=WARM)
    # cooling coil CC1: supply right, return left with TV2; warm water in it with "warm" selected
    CR, CS = 752, 796
    hm = D + "HEAT_MODE"
    tv2 = D + "TV2_POS >= 1.0"
    pipe(p, CS, PY0, CS, PY1, COLD, fill_by=(hm, [(0, COLD), (1, WARM)]))
    pipe(p, CR, PY0, CR, PY1, RET_C, fill_by=(hm, [(0, RET_C), (1, RET_W)]))
    flow(p, CS, PY0, PY1, True, tv2)
    flow(p, CR, PY0, PY1, False, tv2, skip=[(VY - 18, VY + 18)])
    valve2(p, CR, VY, "TV2_POS", COLD, COLD_L)
    tile(p, 810, VY - 29, "TV2", "TV2_POS", "%", "fixed0", w=64, name_col=INK)
    p.t(658, PY1 + 6, 100, 14, "return", size=11, color=DIM, align="Right")
    p.t(788, PY1 + 6, 90, 14, "chilled water in", size=11, weight=700, color=COLD, visible="NOT M.HEAT_MODE")
    p.t(788, PY1 + 6, 90, 14, "warm water in", size=11, weight=700, color=WARM, visible=hm)
    # step and stage strip at the bottom of the unit card
    B = 12
    p.r(880, 614, 290, 262, fill=PAGE, line=LINE, radius=10)
    p.t(896, 610 + B, 260, 16, "START / STOP STEP", size=11, weight=700, color=DIM)
    for n, s in enumerate(STEPS, start=1):
        p.t(896, 628 + B, 260, 22, "%d · %s" % (n, s), size=16, weight=700, color=INK, visible="M.SQ_STEP = %d" % n)
    p.t(896, 628 + B, 260, 22, "0 · idle", size=16, weight=700, color=DIM, visible="M.SQ_STEP = 0")
    p.t(896, 662 + B, 260, 16, "TEMPERATURE STAGE IN CONTROL", size=11, weight=700, color=DIM)
    stages = [(0, "none", DIM), (1, "Rotor heats", WARM), (2, "Cooling coil heats", WARM), (3, "Heating coil", WARM),
              (4, "Rotor cools", COLD), (5, "Cooling coil", COLD), (9, "Pre-heat", WARM)]
    for code, txt, col in stages:
        p.t(896, 680 + B, 260, 22, txt, size=16, weight=700, color=col, visible="M.TSTAGE = %d" % code)
    p.t(896, 716 + B, 260, 16, "ALARMS ACTIVE  A / B / C", size=11, weight=700, color=DIM)
    p.v(896, 734 + B, 40, 22, "N_A", fmt=None, size=18, color=RED, align="Left")
    p.v(946, 734 + B, 40, 22, "N_B", fmt=None, size=18, color=AMBER, align="Left")
    p.v(996, 734 + B, 40, 22, "N_C", fmt=None, size=18, color=BLUE, align="Left")
    p.t(896, 770 + B, 260, 16, "DEVICES NOT IN AUTO", size=11, weight=700, color=DIM)
    p.v(896, 788 + B, 40, 22, "N_MAN", fmt=None, size=18, color=INK, align="Left")
    p.b(896, 822 + B, 126, 34, "All steps", write=(D + "POP", "9"), size=13)
    p.b(1030, 822 + B, 126, 34, "Sequences  >", page="Sequences", size=13)


    # ---- right column: unit, set values, zone, outdoor ----
    x0 = 1208
    p.card(x0, 84, 376, 238, "Unit")
    p.t(x0 + 16, 112, 120, 18, "Season", size=13, color=DIM)
    p.t(x0 + 140, 112, 120, 18, "heating", size=14, weight=700, color=WARM, visible="NOT M.SEASON")
    p.t(x0 + 140, 112, 120, 18, "cooling", size=14, weight=700, color=COLD, visible="M.SEASON")
    p.seg(x0 + 16, 136, 344, "SEASON_SEL", ["Season auto", "Heating", "Cooling"], h=28, size=12)
    p.t(x0 + 16, 176, 140, 18, "Clock (local)", size=13, color=DIM)
    p.v(x0 + 140, 175, 30, 20, "CLK_H", fmt=None, size=14, align="Right")
    p.t(x0 + 171, 175, 8, 20, ":", size=14, weight=700)
    p.v(x0 + 178, 175, 30, 20, "CLK_M", fmt=None, size=14, align="Left", visible="M.CLK_M >= 10")
    p.t(x0 + 178, 175, 12, 20, "0", size=14, weight=700, visible="M.CLK_M < 10")
    p.v(x0 + 178 + 7, 175, 30, 20, "CLK_M", fmt=None, size=14, align="Left", visible="M.CLK_M < 10")
    p.t(x0 + 16, 202, 140, 18, "Time program", size=13, color=DIM)
    p.v(x0 + 140, 201, 30, 20, "SCH_START", fmt=None, size=14, align="Right")
    p.t(x0 + 172, 202, 30, 18, ":00 -", size=13, color=DIM)
    p.v(x0 + 204, 201, 30, 20, "SCH_STOP", fmt=None, size=14, align="Right")
    p.t(x0 + 236, 202, 30, 18, ":00", size=13, color=DIM)
    p.t(x0 + 280, 202, 80, 18, "on", size=13, weight=700, color=OK, visible=D + "SCHED_ON")
    p.t(x0 + 280, 202, 80, 18, "off", size=13, weight=700, color=DIM, visible="NOT M.SCHED_ON")
    p.t(x0 + 16, 228, 140, 18, "Extended run HS10", size=13, color=DIM)
    p.v(x0 + 140, 227, 60, 20, "HS10_T", fmt="fixed0", size=14)
    p.t(x0 + 204, 228, 20, 18, "s", size=12, color=DIM)
    p.b(x0 + 260, 222, 100, 28, "Press HS10", write=(D + "HS10", "TRUE"), size=12)
    p.t(x0 + 16, 260, 160, 18, "Cooling coil water", size=13, color=DIM)
    p.toggle(x0 + 200, 256, "HEAT_MODE", on_text="warm", off_text="chilled", w=160, on_col=WARM)
    p.t(x0 + 16, 292, 200, 18, "Pre-heat at start below", size=13, color=DIM)
    p.v(x0 + 200, 291, 50, 20, "PH_ST", size=14)
    p.t(x0 + 254, 292, 40, 18, "degC", size=12, color=DIM)

    p.card(x0, 334, 376, 214, "Set values")
    rows = [("Supply air in use", "ACTIVE_SP", "degC", None), ("Supply duct pressure", "SP_PE1", "Pa", 5),
            ("Extract duct pressure", "SP_PE2", "Pa", 5), ("Coil return water min.", "COIL_ST", "degC", 1),
            ("Freeze limit", "FREEZE_SP", "degC", None), ("Rotor limit in frost", "FROST_LIM", "%", None)]
    for k, (lab, var, unit, st) in enumerate(rows):
        y = 362 + k * 30
        p.t(x0 + 16, y + 2, 180, 18, lab, size=13, color=DIM)
        p.r(x0 + 184, y - 3, 102, 26, fill=SP_F, line=SP_L, radius=5)
        p.v(x0 + 190, y, 56, 22, var, fmt="fixed1" if unit == "degC" else "fixed0", size=15, color=INK)
        p.t(x0 + 250, y + 3, 40, 18, unit, size=12, color=DIM)
        if st:
            p.b(x0 + 290, y - 2, 32, 26, "-", step=(D + var, -st), size=15)
            p.b(x0 + 328, y - 2, 32, 26, "+", step=(D + var, st), size=15)

    p.card(x0, 560, 376, 166, "Zone")
    for k, (lab, var) in enumerate([("TE10.1", "TE10_1"), ("TE10.2", "TE10_2"), ("TE10.3", "TE10_3")]):
        y = 590 + k * 28
        p.t(x0 + 16, y, 70, 18, lab, size=13, color=DIM)
        p.r(x0 + 76, y - 4, 100, 24, fill=MS_F, line=MS_L, radius=5)
        p.v(x0 + 80, y - 1, 56, 20, var, size=14)
        p.t(x0 + 140, y, 40, 18, "degC", size=12, color=DIM)
    p.t(x0 + 200, 590, 140, 18, "Room mean", size=13, color=DIM)
    p.r(x0 + 192, 608, 130, 38, fill=MS_F, line=MS_L, radius=5)
    p.v(x0 + 196, 612, 80, 30, "ROOM_AVG", size=24)
    p.t(x0 + 282, 620, 40, 18, "degC", size=12, color=DIM)
    p.t(x0 + 16, 686, 200, 18, "Extract air TE7", size=13, color=DIM)
    p.r(x0 + 192, 680, 130, 28, fill=MS_F, line=MS_L, radius=5)
    p.v(x0 + 196, 684, 80, 22, "TE7", size=16)
    p.t(x0 + 282, 688, 40, 18, "degC", size=12, color=DIM)

    p.card(x0, 738, 376, 146, "Outdoor and safety")
    p.t(x0 + 16, 772, 120, 18, "TE00 outdoor", size=13, color=DIM)
    p.r(x0 + 116, 765, 130, 30, fill=MS_F, line=MS_L, radius=5)
    p.v(x0 + 120, 767, 80, 26, "TE00", size=20)
    p.t(x0 + 204, 774, 40, 18, "degC", size=12, color=DIM)
    p.t(x0 + 16, 804, 180, 18, "yesterday's mean", size=12, color=DIM)
    p.v(x0 + 140, 803, 60, 20, "OT_DAY", size=13, weight=400)
    p.t(x0 + 16, 828, 60, 18, "SB01", size=13, weight=700)
    p.t(x0 + 70, 828, 100, 18, "normal", size=13, color=OK, visible=D + "SB01")
    p.t(x0 + 70, 828, 100, 18, "PRESSED", size=13, weight=700, color=RED, visible="NOT M.SB01")
    p.t(x0 + 190, 828, 60, 18, "FA01", size=13, weight=700)
    p.t(x0 + 240, 828, 120, 18, "normal", size=13, color=OK, visible=D + "FA01")
    p.t(x0 + 240, 828, 120, 18, "FIRE ALARM", size=13, weight=700, color=RED, visible="NOT M.FA01")
    p.t(x0 + 16, 854, 340, 16, "Test inputs on the Test page", size=11, color=DIM)

    # ---- click areas on the devices, and the panels they open (over the right column, so the unit stays in view) ----
    p.t(880, 94, 296, 16, "click a device to operate it", size=11, color=DIM, align="Right")
    spots = {"SF": [(930, SY + m - 40, 80, 80), (927, SY + DH + TB, 86, 41)],
             "EF": [(220, EY + m - 40, 80, 80), (217, EY - TU, 86, 41)],
             "RO": [(RX - 6, EY - 18, 68, SY + DH - EY + 36), (462, EY + DH + TB, 86, 41)],
             "P1": [(HS - 26, PYc - 26, 52, 52), (656, PYc - 21, 76, 41)],
             "TV1": [(HR - 40, VY - 19, 60, 38), (462, VY - 29, 80, 41)],
             "TV2": [(CR - 40, VY - 19, 60, 38), (810, VY - 29, 64, 41)],
             "FZ1": [(82, SY - 10, 38, DH + 20), (58, SY - TU, 86, 41)],
             "FZ2": [(82, EY - 10, 38, DH + 20), (58, EY + DH + TB, 86, 41)]}
    for k, (dev, tag, name, kind) in enumerate(DEVICES, start=1):
        for j, (hx, hy, hw, hh) in enumerate(spots[dev]):
            if j == 0:
                p.r(hx, hy, hw, hh, fill="#00FFFFFF", line=TEAL, lw=2.5, radius=8, visible="M.POP = %d" % k)
            p.b(hx, hy, hw, hh, " ", write=(D + "POP", str(k)), fill="#00FFFFFF", lw=0)
    PX, PY, PWD = 1204, 84, 384
    for k, (dev, tag, name, kind) in enumerate(DEVICES, start=1):
        panel(p, k, "Device  ·  " + tag, PX, PY, PWD, 36 + 396)
        faceplate(p, PX, PY + 36, PWD, 396, dev, tag, name, kind)
        p.gate = None
    steps_panel(p, 9, PX, PY, PWD)
    return p


def panel(p, k, title, x, y, w, h):
    """Frame of a panel shown while M.POP = k: shadow, dark title bar with Close. Sets the page's gate; the caller
    draws the content and sets p.gate = None after it."""
    p.gate = "M.POP = %d" % k
    p.r(x - 8, 78, w + 20, H - 78, fill=PAGE, line=PAGE, lw=0)             # the column behind it is put away
    p.r(x + 5, y + 7, w, h, fill="#40000000", line="#00FFFFFF", lw=0, radius=14)
    p.r(x - 2, y - 2, w + 4, h + 4, fill=SLATE, line=SLATE, radius=14)
    p.t(x + 16, y + 8, w - 110, 20, title, size=14, weight=700, color=WHITE)
    p.b(x + w - 78, y + 4, 68, 26, "Close", write=(D + "POP", "0"), size=12)


STEP_DOES = ["opens the outdoor and exhaust air dampers", "starts the extract fan PF01",
             "starts the supply fan TF01", "pressure and temperature control take over",
             "heating coil warms the unit up when it is cold outside", "normal operation, requirements watched all the time",
             "stops both fans, dampers stay open", "fans run down, then both dampers close"]


def steps_panel(p, k, x, y, w):
    """Every step of the start / stop chain: what it does, what it waits for, how far it is."""
    h = 808
    panel(p, k, "Start / stop steps", x, y, w, h)
    p.r(x, y + 36, w, h - 36, fill=CARD, line=LINE, radius=12)
    yy = y + 46
    p.t(x + 16, yy, 200, 14, "NOW", size=10, weight=700, color=DIM)
    for n, s in enumerate(STEPS, start=1):
        p.t(x + 16, yy + 14, 250, 22, "%d · %s" % (n, s), size=16, weight=700, color=INK, visible="M.SQ_STEP = %d" % n)
    p.t(x + 16, yy + 14, 250, 22, "0 · idle", size=16, weight=700, color=DIM, visible="M.SQ_STEP = 0 AND NOT M.SQ_ALARM")
    p.t(x + 16, yy + 14, 300, 22, "held after a fault · Reset", size=16, weight=700, color=RED,
        visible="M.SQ_STEP = 0 AND M.SQ_ALARM")
    p.v(x + w - 96, yy + 14, 56, 22, "SQ_T", size=15, visible="M.SQ_STEP > 0")
    p.t(x + w - 36, yy + 17, 20, 18, "s", size=12, color=DIM, visible="M.SQ_STEP > 0")
    yy += 46
    for n, name in enumerate(STEPS, start=1):
        reqs = REQS[n]
        bh = 40 + 16 * len(reqs)
        act, done = "M.SQ_STEP = %d" % n, "M.SQ_STEP > %d" % n
        if n == 7:
            p.t(x + 16, yy - 1, w - 32, 12, "STOP", size=9, weight=700, color=DIM)
            yy += 12
        p.r(x + 8, yy, w - 16, bh, fill=PAGE, line=LINE, radius=8,
            fill_by=("M.SQ_STEP - %d" % n, [(-9, PAGE), (0, TEAL_L), (1, PAGE)]))
        p.r(x + 8, yy, w - 16, bh, fill=RED_L, line=RED, radius=8, visible="M.SQ_ALARM AND M.AL_STEP = %d" % n)
        p.e(x + 16, yy + 6, 22, 22, fill=CARD, line=FAINT, fill_by=("M.SQ_STEP - %d" % n, [(-9, CARD), (0, TEAL), (1, OK)]))
        p.t(x + 16, yy + 9, 22, 16, str(n), size=11, weight=700, color=INK, align="Center", visible="M.SQ_STEP < %d" % n)
        p.t(x + 16, yy + 9, 22, 16, str(n), size=11, weight=700, color=WHITE, align="Center", visible=act)
        p.t(x + 16, yy + 8, 22, 16, "✓", size=12, weight=700, color=WHITE, align="Center", visible=done)
        p.t(x + 46, yy + 7, 190, 18, name, size=14, weight=700, color=INK)
        p.t(x + w - 130, yy + 8, 114, 16, "ACTIVE", size=11, weight=700, color=TEAL, align="Right", visible=act)
        p.t(x + w - 130, yy + 8, 60, 16, "done in", size=11, color=DIM, align="Right", visible=done)
        p.v(x + w - 68, yy + 7, 40, 16, "ST_D%d" % n, size=11, weight=700, color=DIM, visible=done)
        p.t(x + w - 26, yy + 8, 12, 16, "s", size=11, color=DIM, visible=done)
        p.t(x + w - 130, yy + 8, 114, 16, "max %d s" % TMAX[n], size=11, color=FAINT, align="Right",
            visible="M.SQ_STEP < %d" % n)
        p.t(x + 46, yy + 24, w - 62, 14, STEP_DOES[n - 1], size=11, color=DIM)
        for i, txt in enumerate(reqs, start=1):
            ry = yy + 38 + (i - 1) * 16
            p.t(x + 46, ry, 250, 15, "– " + txt, size=11, color=INK)
            p.t(x + w - 86, ry, 70, 15, "OK", size=10, weight=700, color=OK, align="Right",
                visible="%s OR (%s AND M.RQ_AT > %d)" % (done, act, i))
            p.t(x + w - 86, ry, 70, 15, "CHECKING", size=10, weight=700, color="#FFA56A00", align="Right",
                visible="%s AND M.RQ_AT = %d" % (act, i))
            p.t(x + w - 86, ry, 70, 15, "next", size=10, color=FAINT, align="Right", visible="%s AND M.RQ_AT < %d" % (act, i))
        yy += bh + 6
    p.b(x + w - 150, y + h - 38, 134, 28, "Sequences  >", page="Sequences", size=12)
    p.t(x + 16, y + h - 32, 200, 16, "settle and supervision times there", size=11, color=DIM)
    p.gate = None


# ------------------------------------------------------------------------------------------------------------------
def sequences():
    p = P("Sequences")
    banner(p, "Sequences")
    p.card(16, 84, 1568, 118, "Start / stop step chain")
    cw, gap, fx = 182, 12, 32
    for n, name in enumerate(STEPS, start=1):
        cx = fx + (n - 1) * (cw + gap)
        rel = "%sSQ_STEP - %d" % (D, n)
        if n > 1:
            p.r(cx - gap, 150, gap, 4, fill=LINE, lw=0, fill_by=("%sSQ_STEP - %d" % (D, n - 1), [(-9, LINE), (1, OK)]))
        stop = n >= 7
        p.r(cx, 124, cw, 56, fill=CARD, line=FAINT, lw=1.5, radius=28,
            fill_by=(rel, [(-9, CARD), (0, TEAL), (1, OK_L)]) if not stop else (rel, [(-9, CARD), (0, SLATE), (1, OK_L)]))
        p.r(cx, 124, cw, 56, fill=RED, line=RED, radius=28, visible="M.SQ_ALARM AND M.AL_STEP = %d" % n)
        p.e(cx + 9, 133, 38, 38, fill=PAGE, line=FAINT)
        p.t(cx + 9, 141, 38, 22, str(n), size=15, weight=700, color=INK, align="Center",
            visible="M.SQ_STEP <= %d OR M.SQ_STEP = 0" % n)
        p.t(cx + 9, 140, 38, 24, "✓", size=18, weight=700, color=OK, align="Center",
            visible="M.SQ_STEP > %d" % n)
        p.t(cx + 52, 134, cw - 58, 20, name, size=13, weight=700, color=INK, visible="NOT (M.SQ_STEP = %d)" % n)
        p.t(cx + 52, 134, cw - 58, 20, name, size=13, weight=700, color=WHITE, visible="M.SQ_STEP = %d" % n)
        p.v(cx + 52, 154, 50, 18, "SQ_T", size=12, weight=400, color=WHITE, align="Left", visible="M.SQ_STEP = %d" % n)
        p.t(cx + 100, 155, 16, 18, "s", size=11, color=WHITE, visible="M.SQ_STEP = %d" % n)
        p.v(cx + 52, 154, 50, 18, "ST_D%d" % n, size=12, weight=400, color=DIM, align="Left", visible="M.SQ_STEP > %d" % n)
        p.t(cx + 100, 155, 40, 18, "s", size=11, color=DIM, visible="M.SQ_STEP > %d" % n)
    p.t(32, 184, 700, 16, "Steps 1 - 6 start and run the unit, 7 - 8 stop it. A class A alarm stops at once; "
        "a requirement not met in time stops in order (class B).", size=11, color=DIM)

    # active step, checklist
    p.card(16, 214, 620, 670, "Active step")
    for n, name in enumerate(STEPS, start=1):
        p.t(36, 244, 560, 30, "%d · %s" % (n, name), size=22, weight=700, color=INK, visible="M.SQ_STEP = %d" % n)
    p.t(36, 244, 560, 30, "Idle", size=22, weight=700, color=INK, visible="M.SQ_STEP = 0")
    p.t(36, 280, 580, 18, "Waiting for the unit to be asked to run (mode, time program, HS10).", size=13, color=DIM,
        visible="M.SQ_STEP = 0 AND NOT M.SQ_ALARM")
    p.t(36, 280, 580, 18, "Held after a fault: press Reset to allow a new start.", size=13, weight=700, color=RED,
        visible="M.SQ_STEP = 0 AND M.SQ_ALARM")
    for i in range(1, 4):
        ry = 306 + (i - 1) * 46
        on = "M.SQ_N >= %d" % i
        p.r(32, ry, 588, 40, fill=CARD, line=LINE, radius=8, visible=on,
            fill_by=("M.RQ_AT - %d" % i, [(-9, CARD), (0, AMBER_L), (1, OK_L)]))
        for s, reqs in REQS.items():
            if i <= len(reqs):
                p.t(48, ry + 10, 440, 20, reqs[i - 1], size=14, color=INK, visible="M.SQ_STEP = %d" % s)
        p.t(500, ry + 11, 108, 18, "OK", size=12, weight=700, color=OK, align="Right", visible="%s AND M.RQ_AT > %d" % (on, i))
        p.t(500, ry + 11, 108, 18, "CHECKING", size=12, weight=700, color="#FFA56A00", align="Right",
            visible="%s AND M.RQ_AT = %d" % (on, i))
        p.t(500, ry + 11, 108, 18, "next", size=12, color=FAINT, align="Right", visible="%s AND M.RQ_AT < %d" % (on, i))
    for k, (lab, pct, now, of, col) in enumerate([("Settle", "SETTLE_PCT", "SETTLE_T", "SETTLE", TEAL),
                                                   ("Supervision", "SUP_PCT", "SUP_T", "TMAX", AMBER)]):
        by = 460 + k * 50
        p.t(36, by, 160, 18, lab.upper(), size=11, weight=700, color=DIM)
        p.v(480, by - 2, 60, 18, now, size=13)
        p.t(542, by, 14, 18, "/", size=12, color=DIM)
        p.v(552, by - 2, 50, 18, of, size=13, weight=400, color=DIM, align="Left")
        p.t(600, by, 20, 18, "s", size=12, color=DIM)
        p.r(36, by + 22, 584, 10, fill=PAGE, lw=0, radius=5)
        p.r(36, by + 22, 584, 10, fill=col, lw=0, radius=5, grow=(D + pct, 0, 100))
    # alarm of the sequence
    p.r(32, 566, 588, 74, fill=RED_L, line=RED, radius=8, visible=D + "SQ_ALARM")
    p.t(48, 574, 560, 18, "SEQUENCE ALARM (class B) - press Reset", size=12, weight=700, color=RED, visible=D + "SQ_ALARM")
    for s, reqs in REQS.items():
        for i, txt in enumerate(reqs, start=1):
            p.t(48, 596, 560, 40, "%s: %s - not met in %d s" % (STEPS[s - 1], txt.lower(), TMAX[s]), size=14,
                weight=700, color=INK, visible="M.SQ_ALARM AND M.AL_STEP = %d AND M.AL_REQ = %d" % (s, i))
    # unit mode and time program
    p.t(36, 662, 300, 18, "UNIT MODE", size=11, weight=700, color=DIM)
    p.seg(36, 684, 300, "AOM", ["Off", "Manual run", "Auto"], h=34, size=14)
    p.t(360, 662, 260, 18, "DEMAND", size=11, weight=700, color=DIM)
    p.t(360, 690, 260, 22, "run requested", size=15, weight=700, color=OK, visible=D + "DEMAND")
    p.t(360, 690, 260, 22, "no run request", size=15, weight=700, color=DIM, visible="NOT M.DEMAND")
    p.t(36, 736, 300, 18, "TIME PROGRAM (CONTROLLER CLOCK, LOCAL)", size=11, weight=700, color=DIM)
    p.t(36, 764, 60, 18, "start", size=13, color=DIM)
    p.v(80, 760, 40, 26, "SCH_START", fmt=None, size=20, color=BLUE)
    p.t(122, 766, 30, 18, ":00", size=13, color=DIM)
    p.b(160, 758, 36, 30, "-", step=(D + "SCH_START", -1), size=16)
    p.b(200, 758, 36, 30, "+", step=(D + "SCH_START", 1), size=16)
    p.t(260, 764, 60, 18, "stop", size=13, color=DIM)
    p.v(300, 760, 40, 26, "SCH_STOP", fmt=None, size=20, color=BLUE)
    p.t(342, 766, 30, 18, ":00", size=13, color=DIM)
    p.b(380, 758, 36, 30, "-", step=(D + "SCH_STOP", -1), size=16)
    p.b(420, 758, 36, 30, "+", step=(D + "SCH_STOP", 1), size=16)
    p.t(480, 764, 50, 18, "now", size=13, color=DIM)
    p.v(510, 760, 30, 26, "CLK_H", fmt=None, size=18)
    p.t(542, 762, 8, 22, ":", size=18, weight=700)
    p.v(550, 760, 30, 26, "CLK_M", fmt=None, size=18, align="Left", visible="M.CLK_M >= 10")
    p.t(550, 760, 12, 26, "0", size=18, weight=700, visible="M.CLK_M < 10")
    p.v(550 + 10, 760, 30, 26, "CLK_M", fmt=None, size=18, align="Left", visible="M.CLK_M < 10")
    p.t(36, 806, 300, 18, "Time program", size=13, color=DIM)
    p.t(140, 806, 200, 18, "on", size=13, weight=700, color=OK, visible=D + "SCHED_ON")
    p.t(140, 806, 200, 18, "off", size=13, weight=700, color=DIM, visible="NOT M.SCHED_ON")
    p.t(36, 834, 300, 18, "Extended run HS10, left", size=13, color=DIM)
    p.v(200, 832, 60, 20, "HS10_T", fmt="fixed0", size=14)
    p.t(264, 834, 20, 18, "s", size=12, color=DIM)
    p.b(320, 828, 140, 30, "Press HS10", write=(D + "HS10", "TRUE"), size=13)

    # temperature sequence
    x0 = 652
    p.card(x0, 214, 932, 670, "Supply temperature sequence")
    p.t(x0 + 300, 224, 300, 18, "set value", size=12, color=DIM, align="Right")
    p.v(x0 + 604, 220, 60, 24, "ACTIVE_SP", size=18, color=BLUE)
    p.t(x0 + 668, 224, 60, 18, "TE2", size=12, color=DIM, align="Right")
    p.v(x0 + 728, 220, 60, 24, "TE2", size=18)
    p.t(x0 + 792, 224, 40, 18, "degC", size=12, color=DIM)
    p.t(x0 + 20, 250, 420, 18, "HEATING SIDE", size=11, weight=700, color=WARM)
    p.t(x0 + 480, 250, 420, 18, "COOLING SIDE (cooling season)", size=11, weight=700, color=COLD)
    p.t(x0 + 20, 268, 440, 16, "active", size=11, weight=700, color=OK, visible=D + "HEAT_SIDE")
    p.t(x0 + 480, 268, 440, 16, "active", size=11, weight=700, color=OK, visible=D + "COOL_SIDE")
    # stage chips: name, state (in control / held 100 % / 0 % / not available), its output bar
    chips = [(x0 + 20, 292, "Rotor SC3 (heat recovery)", "SC3_SEQ", "HRU_ACT AND NOT M.COOL_SIDE",
              "ROT_HELD AND NOT M.COOL_SIDE", "M.ROT_COOLS", "used as cooler: not a heating stage"),
             (x0 + 20, 400, "Cooling coil with warm water", "TV2_HEAT_SEQ", "CCH_ACT", "ST_CCH AND M.ST_HC",
              "NOT M.CCH_AVAIL", "not available: chilled water"),
             (x0 + 20, 508, "Heating coil TV1", "TV1_SEQ", "HC_ACT", "PREHEAT", None, None),
             (x0 + 480, 292, "Rotor SC3 (cooling recovery)", "SC3_SEQ", "HRU_ACT AND M.COOL_SIDE",
              "ROT_HELD AND M.COOL_SIDE", "NOT M.ROT_COOLS", "not available: outdoor not warmer than extract"),
             (x0 + 480, 400, "Cooling coil TV2", "TV2_COOL_SEQ", "COOL_ACT", None, None, None)]
    for (cx, cy, name, out, act, held, na, natext) in chips:
        p.r(cx, cy, 432, 96, fill=CARD, line=LINE, lw=1.5, radius=12)
        p.r(cx, cy, 432, 96, fill=TEAL_L, line=TEAL, lw=2, radius=12, visible=D + act)
        if held:
            p.r(cx, cy, 432, 96, fill=OK_L, line=OK, lw=1.5, radius=12, visible="%s AND NOT (%s)" % (D + held, D + act))
        p.t(cx + 16, cy + 10, 300, 20, name, size=15, weight=700, color=INK)
        p.t(cx + 290, cy + 12, 128, 18, "IN CONTROL", size=12, weight=700, color=TEAL, align="Right", visible=D + act)
        if held:
            p.t(cx + 290, cy + 12, 128, 18, "HELD", size=12, weight=700, color=OK, align="Right",
                visible="%s AND NOT (%s)" % (D + held, D + act))
        p.r(cx + 16, cy + 44, 340, 14, fill=PAGE, lw=0, radius=7)
        p.r(cx + 16, cy + 44, 340, 14, fill=TEAL, lw=0, radius=7, grow=(D + out, 0, 100))
        p.v(cx + 360, cy + 40, 48, 20, out, fmt="fixed0", size=15)
        p.t(cx + 410, cy + 42, 16, 18, "%", size=12, color=DIM)
        if out == "SC3_SEQ":      # the rotor's stage output is a share of the full recovery, not the speed
            p.t(cx + 16, cy + 70, 250, 18, "share of the full recovery; rotor speed", size=12, color=DIM)
            p.v(cx + 262, cy + 68, 40, 20, "SC3_CTRL", fmt="fixed0", size=13)
            p.t(cx + 304, cy + 70, 16, 18, "%", size=12, color=DIM)
        if na:
            p.r(cx + 1, cy + 64, 430, 30, fill=PAGE, lw=0, radius=0, visible=na)
            p.t(cx + 16, cy + 70, 400, 18, natext, size=12, color=DIM, visible=na)
    # hand-over conditions with timers
    hx, hy = x0 + 480, 508
    p.r(hx, hy, 432, 352, fill=PAGE, line=LINE, radius=12)
    p.t(hx + 16, hy + 10, 400, 18, "HAND-OVER: next stage after 100 % for 30 s, back after 0 % for 30 s",
        size=11, weight=700, color=DIM)
    rows = [("Rotor at 100 % (or cooling)", "T_UP1", "STAGE_UP"),
            ("Warm water coil at 100 %", "T_UP2", "STAGE_UP"),
            ("Warm water coil at 0 %", "T_DN_CCH", "STAGE_DN"),
            ("Heating coil at 0 %", "T_DN_HC", "STAGE_DN"),
            ("Heating at 0 %, TE2 above set + 0.5 K", "T_CSET", "STAGE_UP"),
            ("Cooling at 0 %, TE2 below set - 0.5 K", "T_CRES", "STAGE_DN"),
            ("Rotor at 100 % (cooling)", "T_UPC", "STAGE_UP"),
            ("Cooling coil at 0 % (rotor cools)", "T_DN_COOL", "STAGE_DN")]
    for k, (lab, var, of) in enumerate(rows):
        y = hy + 36 + k * 38
        p.t(hx + 16, y, 270, 18, lab, size=13, color=INK)
        p.v(hx + 286, y - 1, 50, 18, var, size=13)
        p.t(hx + 338, y, 12, 18, "/", size=12, color=DIM)
        p.v(hx + 346, y - 1, 36, 18, of, fmt="fixed0", size=13, weight=400, color=DIM, align="Left")
        p.t(hx + 384, y, 20, 18, "s", size=12, color=DIM)
        p.r(hx + 16, y + 20, 400, 5, fill=WHITE, lw=0)
        p.r(hx + 16, y + 20, 400, 5, fill=AMBER, lw=0, grow=(D + var, 0, 30))
    # pre-heat, hold, coil protection
    p.r(x0 + 20, 616, 432, 244, fill=PAGE, line=LINE, radius=12)
    p.t(x0 + 36, 626, 400, 18, "START-UP AND PROTECTION", size=11, weight=700, color=DIM)
    p.t(x0 + 36, 652, 260, 18, "Pre-heat needed at start", size=13, color=INK)
    p.lamp(x0 + 400, 654, D + "PH_NEED", on=WARM)
    p.t(x0 + 36, 680, 260, 18, "Pre-heat running (TV1 loaded)", size=13, color=INK)
    p.lamp(x0 + 400, 682, D + "PREHEAT", on=WARM)
    p.t(x0 + 36, 708, 260, 18, "Rotor held at 100 %, left", size=13, color=INK)
    p.v(x0 + 300, 706, 70, 20, "HRU_HOLD_T", fmt="fixed0", size=13)
    p.t(x0 + 374, 708, 20, 18, "s", size=12, color=DIM)
    p.t(x0 + 36, 736, 260, 18, "Coil return water control", size=13, color=INK)
    p.v(x0 + 300, 734, 70, 20, "COIL_CTRL", fmt="fixed0", size=13)
    p.t(x0 + 374, 736, 20, 18, "%", size=12, color=DIM)
    p.lamp(x0 + 400, 738, D + "COIL_EN", on=TEAL)
    p.t(x0 + 36, 764, 260, 18, "Freeze group (valve 100 %, pump on)", size=13, color=INK)
    p.lamp(x0 + 400, 766, D + "FREEZE_GRP", on=RED)
    p.t(x0 + 36, 792, 260, 18, "Rotor frost limit active", size=13, color=INK)
    p.lamp(x0 + 400, 794, D + "FROST_ACT", on=RED)
    p.t(x0 + 36, 820, 260, 18, "Cooling recovery (extract cooler)", size=13, color=INK)
    p.lamp(x0 + 400, 822, D + "COOL_REC", on=COLD)
    return p


# ------------------------------------------------------------------------------------------------------------------
DEVICES = [("SF", "TF01", "Supply fan", "motor"), ("EF", "PF01", "Extract fan", "motor"),
           ("RO", "SC3", "Heat recovery rotor", "motor"), ("P1", "P1", "Heating coil pump", "pump"),
           ("TV1", "TV1", "Heating valve", "valve"), ("TV2", "TV2", "Cooling valve", "valve"),
           ("FZ1", "FZ01", "Outdoor air damper", "damper"), ("FZ2", "FZ02", "Exhaust air damper", "damper")]
ILK_TEXT = {"SF": "trip, or a damper not open", "EF": "trip, or a damper not open", "RO": "trip, or no supply air",
            "P1": "freeze group forces it ON", "TV1": "freeze group: 100 %", "TV2": "trip: closed",
            "FZ1": "trip: closed", "FZ2": "trip: closed"}


def faceplate(p, x, y, w, h, dev, tag, name, kind):
    p.r(x, y, w, h, fill=CARD, line=LINE, radius=12)
    p.r(x, y, w, 6, fill=GREY, lw=0, fill_by=(D + dev + "_ST", STATE_COL))
    p.t(x + 16, y + 14, 120, 24, tag, size=20, weight=700, color=INK)
    p.t(x + 16, y + 40, 220, 18, name, size=13, color=DIM)
    st = D + dev + "_ST"
    words = {"motor": [(0, "Stopped", DIM), (1, "Running", OK), (2, "FAULT", RED), (3, "Starting", AMBER), (4, "Stopping", AMBER)],
             "pump": [(0, "Stopped", DIM), (1, "Running", OK), (2, "FAULT", RED), (3, "Starting", AMBER), (4, "Stopping", AMBER)],
             "valve": [(0, "Closed", DIM), (1, "Open", OK), (2, "FAULT", RED), (3, "Moving", AMBER)],
             "damper": [(0, "Closed", DIM), (1, "Open", OK), (2, "FAULT", RED), (3, "Opening", AMBER), (4, "Closing", AMBER)]}[kind]
    for code, txt, col in words:
        p.t(x + w - 136, y + 16, 120, 22, txt, size=17, weight=700, color=col, align="Right", visible="%s = %d" % (st, code))
    p.seg(x + 16, y + 68, w - 32, dev + "_MODE", ["Off", "Manual", "Auto"], h=30, size=13)
    # manual controls
    my = y + 108
    p.r(x + 16, my, w - 32, 74, fill=PAGE, lw=0, radius=8)
    p.t(x + 26, my + 6, 200, 14, "MANUAL", size=10, weight=700, color=DIM)
    if kind in ("motor", "pump", "damper"):
        on_t, off_t = ("Open", "Close") if kind == "damper" else ("Start", "Stop")
        p.b(x + 26, my + 26, 70, 36, on_t, write=(D + dev + "_MCMD", "TRUE"), size=13)
        p.b(x + 102, my + 26, 70, 36, off_t, write=(D + dev + "_MCMD", "FALSE"), size=13)
        p.t(x + 180, my + 8, 60, 14, "cmd", size=10, color=DIM)
        p.t(x + 180, my + 22, 60, 18, "on", size=13, weight=700, color=OK, visible=D + dev + "_MCMD")
        p.t(x + 180, my + 22, 60, 18, "off", size=13, weight=700, color=DIM, visible="NOT " + D + dev + "_MCMD")
    if kind == "motor":
        p.v(x + 180, my + 42, 44, 22, dev + "_MSPD", fmt="fixed0", size=16, align="Left")
        p.t(x + 222, my + 46, 16, 16, "%", size=11, color=DIM)
        p.b(x + w - 106, my + 26, 40, 36, "-5", step=(D + dev + "_MSPD", -5), size=13)
        p.b(x + w - 62, my + 26, 40, 36, "+5", step=(D + dev + "_MSPD", 5), size=13)
    if kind == "valve":
        p.v(x + 26, my + 26, 70, 36, dev + "_MPOS", fmt="fixed0", size=26, align="Right")
        p.t(x + 98, my + 36, 20, 18, "%", size=13, color=DIM)
        for k, s in enumerate([-10, -1, 1, 10]):
            p.b(x + 130 + k * 54, my + 26, 48, 36, ("%+d" % s), step=(D + dev + "_MPOS", s), size=13)
    p.r(x + 16, my, w - 32, 74, fill="#C8EEF1F4", lw=0, radius=8, visible="%s%s_MODE <> 1" % (D, dev))
    p.t(x + 120, my + 6, w - 152, 14, "switch to Manual to use", size=11, color=DIM, align="Right",
        visible="%s%s_MODE <> 1" % (D, dev))
    # values
    ry = my + 86
    rows = []
    if kind in ("motor",):
        rows += [("Speed / auto value", dev + "_SPD", "%", dev + "_AV")]
    if kind == "valve":
        rows += [("Position / auto value", dev + "_POS", "%", dev + "_AV"), ("Feedback", dev + "_FB", "%", None)]
    for k, (lab, var, unit, auto) in enumerate(rows):
        yy = ry + k * 24
        p.t(x + 16, yy, 170, 18, lab, size=13, color=DIM)
        p.v(x + 170, yy - 1, 56, 20, var, fmt="fixed1", size=15)
        p.t(x + 228, yy, 20, 18, unit, size=12, color=DIM)
        if auto:
            p.v(x + 250, yy - 1, 56, 20, auto, fmt="fixed1", size=13, weight=400, color=DIM)
            p.t(x + 308, yy, 20, 18, "%", size=12, color=DIM)
    ry += 24 * len(rows)
    if kind in ("motor", "pump", "damper"):
        p.t(x + 16, ry, 150, 18, "Command", size=13, color=DIM)
        p.lamp(x + 170, ry + 2, D + dev + "_CMD", on=OK)
        if kind != "damper":
            p.t(x + 200, ry, 90, 18, "Feedback", size=13, color=DIM)
            p.lamp(x + 270, ry + 2, D + {"SF": "SF_FDB", "EF": "EF_FDB", "RO": "NRO > 2.0", "P1": "P1_FDB"}[dev], on=OK)
        else:
            p.t(x + 200, ry, 90, 18, "Position", size=13, color=DIM)
            p.v(x + 260, ry - 1, 50, 20, dev + "_POS", fmt="fixed0", size=14)
            p.t(x + 312, ry, 20, 18, "%", size=12, color=DIM)
        ry += 26
    p.t(x + 16, ry, 150, 18, "Interlock", size=13, color=DIM)
    p.lamp(x + 170, ry + 2, D + dev + "_ILK", on=AMBER)
    p.t(x + 192, ry, w - 208, 18, ILK_TEXT[dev], size=11, color=AMBER, visible=D + dev + "_ILK")
    ry += 26
    p.t(x + 16, ry, 150, 18, "Fault (latched)", size=13, color=DIM)
    p.lamp(x + 170, ry + 2, D + dev + "_FLT", on=RED)
    p.b(x + w - 104, ry - 6, 88, 28, "Reset", write=(D + "RESET_CMD", "TRUE"), size=12)
    ry += 26
    p.t(x + 16, ry, 150, 18, "Supervision", size=13, color=DIM)
    p.v(x + 150, ry - 1, 50, 20, dev + "_SUP", fmt="fixed1", size=13)
    p.t(x + 204, ry, 20, 18, "s", size=12, color=DIM)
    ry += 26
    hl = "Hours open" if kind in ("valve", "damper") else "Run hours"
    nl = "Openings" if kind in ("valve", "damper") else "Starts"
    p.t(x + 16, ry, 100, 18, hl, size=13, color=DIM)
    p.v(x + 100, ry - 1, 70, 20, dev + "_H", fmt="fixed3", size=13)
    p.t(x + 186, ry, 70, 18, nl, size=13, color=DIM)
    p.v(x + 250, ry - 1, 60, 20, dev + "_N", fmt=None, size=13)


def devices():
    p = P("Devices")
    banner(p, "Devices")
    w, h, gx, gy = 380, 396, 16, 12
    for k, (dev, tag, name, kind) in enumerate(DEVICES):
        x = 16 + (k % 4) * (w + gx)
        y = 84 + (k // 4) * (h + gy)
        faceplate(p, x, y, w, h, dev, tag, name, kind)
    return p


# ------------------------------------------------------------------------------------------------------------------
def alarms():
    p = P("Alarms")
    banner(p, "Alarms")
    p.card(16, 84, 1568, 800, "Alarms: A stops the unit, B fault, C service")
    p.b(1180, 92, 180, 32, "Acknowledge all", write=(D + "ACK_CMD", "TRUE"), size=13)
    p.b(1372, 92, 196, 32, "Reset (clears latches)", write=(D + "RESET_CMD", "TRUE"), size=13)
    p.t(600, 100, 300, 16, "not acknowledged", size=12, color=DIM, align="Right")
    p.v(904, 98, 40, 20, "N_UNACK", fmt=None, size=14, color=RED, align="Left")
    hy = 132
    for x, txt in [(40, "#"), (80, "CLASS"), (150, "ALARM"), (900, "STATE"), (1180, "CAUSE")]:
        p.t(x, hy, 200, 16, txt, size=11, weight=700, color=DIM)
    for i, (cls, txt, cause) in enumerate(ALARMS, start=1):
        y = 152 + (i - 1) * 28.5
        var = "M.AL%02d" % i
        strong, light = CLASS_COL[cls]
        p.r(32, y, 1536, 26, fill=CARD, line=LINE, lw=0.5, radius=4,
            fill_by=(var, [(0, CARD), (1, light), (2, light), (3, "#FFF1F1F1")]))
        p.e(44, y + 6, 14, 14, fill=FAINT, line=SLATE, fill_by=(var, [(0, "#FFE4E8EC"), (1, strong), (2, strong), (3, FAINT)]))
        p.t(64, y + 5, 30, 16, "%d" % i, size=12, color=DIM)
        p.r(92, y + 4, 26, 18, fill=strong, line=strong, radius=4)
        p.t(92, y + 5, 26, 16, cls, size=12, weight=700, color=WHITE, align="Center")
        p.t(150, y + 4, 740, 18, txt, size=14, color=INK)
        for code, s, col, wt in [(0, "normal", FAINT, 400), (1, "ACTIVE · not acknowledged", strong, 700),
                                 (2, "active · acknowledged", INK, 400), (3, "gone · not acknowledged", DIM, 700)]:
            p.t(900, y + 4, 270, 18, s, size=13, color=col, weight=wt, visible="%s = %d" % (var, code))
        if cause:
            p.t(1180, y + 4, 370, 18, "cause still present: Reset waits", size=12, color=RED, visible=D + cause)
            p.t(1180, y + 4, 370, 18, "cause gone: Reset clears it", size=12, color=OK,
                visible="NOT %s AND %s > 0 AND %s < 3" % (D + cause, var, var))
        if i == 16:
            p.t(1180, y + 4, 60, 18, "step", size=12, color=DIM, visible=D + "SQ_ALARM")
            p.v(1214, y + 3, 24, 18, "AL_STEP", fmt=None, size=13, visible=D + "SQ_ALARM")
            p.t(1250, y + 4, 80, 18, "requirement", size=12, color=DIM, visible=D + "SQ_ALARM")
            p.v(1330, y + 3, 24, 18, "AL_REQ", fmt=None, size=13, visible=D + "SQ_ALARM")
    return p


# ------------------------------------------------------------------------------------------------------------------
def test():
    p = P("Test")
    banner(p, "Test")
    p.card(16, 84, 520, 380, "Plant model: outdoor and room")
    p.t(36, 120, 200, 18, "Outdoor temperature TE00", size=14, color=DIM)
    p.v(36, 144, 110, 44, "TOUT", size=36, color=BLUE)
    p.t(150, 160, 50, 20, "degC", size=14, color=DIM)
    for k, s in enumerate([-5, -1, 1, 5]):
        p.b(220 + k * 72, 148, 64, 38, "%+d" % s, step=(D + "TOUT", s), size=15)
    for k, (lab, val) in enumerate([("-5 degC", "-5.0"), ("0 degC", "0.0"), ("+10 degC", "10.0"), ("+28 degC", "28.0")]):
        p.b(36 + k * 120, 200, 112, 34, "set " + lab, write=(D + "TOUT", val), size=13)
    p.t(36, 254, 220, 18, "Room load step", size=14, color=DIM)
    p.v(220, 250, 60, 24, "DT_LOAD", size=18)
    p.t(284, 254, 20, 18, "K", size=13, color=DIM)
    p.b(330, 246, 50, 32, "-1", step=(D + "DT_LOAD", -1), size=14)
    p.b(390, 246, 50, 32, "+1", step=(D + "DT_LOAD", 1), size=14)
    p.t(36, 296, 300, 18, "Fast-forward of the slow lags", size=14, color=DIM)
    p.v(300, 292, 50, 24, "FF", fmt="fixed0", size=18)
    p.t(354, 296, 20, 18, "x", size=13, color=DIM)
    for k, val in enumerate(["1.0", "10.0", "60.0"]):
        p.b(36 + k * 90, 324, 80, 32, "x" + val.split(".")[0], write=(D + "FF", val), size=13)
    p.t(36, 372, 480, 18, "Room temperature (model)", size=13, color=DIM)
    p.v(300, 370, 60, 22, "ROOM_AVG", size=15)
    p.t(36, 400, 480, 18, "Outdoor slope 0.057, supply coupling 0.3, 3 h lag (MODEL.md section 7)", size=11, color=DIM)
    p.t(36, 420, 480, 18, "Damper stroke 30 s, valve stroke 120 s, fan ramp 30 s", size=11, color=DIM)

    p.card(552, 84, 1032, 380, "Fault injection")
    inj = [("INJ_FREEZE", "Freeze: coil return water TE1 falls to 3 degC", "class A, latched"),
           ("INJ_FIRE", "Fire alarm contact FA01 opens", "class A, latched"),
           ("INJ_ESTOP", "Emergency stop SB01 pressed", "class A, latched"),
           ("INJ_P1", "Pump P1 gives no running feedback", "class A after 15 s"),
           ("INJ_SF", "Supply fan TF01 feedback lost", "class B after 15 s, orderly stop"),
           ("INJ_EF", "Extract fan PF01 feedback lost", "class B after 15 s, orderly stop"),
           ("INJ_ROTOR", "Rotor SC3 drive fault contact opens", "class B"),
           ("INJ_FILTER", "Supply filter stage 1 dirty (2.5 x)", "class C after 30 s"),
           ("HN_PRES", "Heat supply water pressure alarm", "class A, latched"),
           ("HN_TEMP", "Heat supply water temperature alarm", "class A, latched")]
    for k, (var, txt, eff) in enumerate(inj):
        y = 116 + k * 34
        p.lamp(572, y + 4, D + var, on=RED)
        p.t(596, y + 2, 460, 18, txt, size=14, color=INK)
        p.t(1060, y + 3, 300, 18, eff, size=12, color=DIM)
        p.toggle(1440, y - 2, var, on_text="On", off_text="Off", w=128)

    p.card(16, 476, 1568, 408, "Model values")
    cols = [[("Outdoor TE00", "TE00", "degC"), ("Intake TE6", "TE6", "degC"), ("After rotor TE3", "TE3", "degC"),
             ("After heating coil TE4", "TE4", "degC"), ("After cooling coil TE5", "TE5", "degC"),
             ("Supply TE2", "TE2", "degC"), ("Extract TE7", "TE7", "degC"), ("Exhaust TE8", "TE8", "degC"),
             ("Coil return water TE1", "TE1", "degC")],
            [("Supply pressure PE1", "PE1", "Pa"), ("Extract pressure PE2", "PE2", "Pa"), ("Supply fan dp PDE10", "PDE10", "Pa"),
             ("Extract fan dp PDE20", "PDE20", "Pa"), ("Rotor dp PDE4", "PDE4", "Pa"), ("Filter 1 PDE3", "PDE3", "Pa"),
             ("Filter 2 PDE1", "PDE1", "Pa"), ("Extract filter PDE2", "PDE2", "Pa"), ("Frost limit PDE4", "PDE4_SP", "Pa")],
            [("Supply fan actual", "NSF", "%"), ("Extract fan actual", "NEF", "%"), ("Rotor actual", "NRO", "%"),
             ("TV1 position", "TV1_FB", "%"), ("TV2 position", "TV2_FB", "%"), ("FZ01 position", "FZ1_POS", "%"),
             ("FZ02 position", "FZ2_POS", "%"), ("Supply flow", "Q_SUP", "m3/s"), ("Extract flow", "Q_EXT", "m3/s")]]
    for c, rows in enumerate(cols):
        x = 40 + c * 520
        for k, (lab, var, unit) in enumerate(rows):
            y = 512 + k * 38
            p.t(x, y, 240, 20, lab, size=14, color=DIM)
            p.v(x + 240, y - 2, 90, 24, var, fmt="fixed2" if unit == "m3/s" else "fixed1", size=17)
            p.t(x + 336, y + 1, 60, 20, unit, size=13, color=DIM)
    return p


def pages():
    return [overview(), sequences(), devices(), alarms(), test()]
