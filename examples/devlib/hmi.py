"""Operator pages of the device library demo (tank T01): Overview in style 1 (high performance), Overview2 in style 2
(traditional), Styles (both process pictures and both motor faceplates side by side).

One faceplate per type, drawn once per page by fp_*() and bound to the copies Q<letter>_<Pin> of the selected device
(M.FSEL, M.FSELT): the program copies the selected device's pins there and writes changed values back (gen.py). The
eHMI binds only to program variables, never to a function block instance or relative to one, so this is the nearest
to a shared faceplate. Weakness: FSEL is one variable of the controller, every browser shows the same device.
Everything per device comes from devices.json (through gen.py's load())."""
import importlib.util, os
from pxhmi import Page

HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("devlib_gen", os.path.join(HERE, "gen.py"))
G = importlib.util.module_from_spec(_s)
_s.loader.exec_module(G)

D = "M."
W, H = 1600, 920
NONE = "#00FFFFFF"
PAGE, CARD, LINE, INK, DIM, FAINT, WHITE = "#FFEEF1F4", "#FFFFFFFF", "#FFD9DEE3", "#FF1E252B", "#FF66707A", "#FFB7BFC7", "#FFFFFFFF"
SLATE = "#FF263340"
RED, AMBER, YEL, BLUE = "#FFD2232A", "#FFE8890C", "#FFE8C800", "#FF2F6FD0"
PRIO_COL = {3: RED, 2: AMBER, 1: YEL}
NE107_MNT = "#FF1F6FB2"                              # NAMUR NE 107 "maintenance required" is blue

# the two styles: 1 high performance (ISA-101 style), 2 traditional
STYLE = {
    1: dict(name="1 · High performance", bg="#FFDDE0E4", equip="#FF3F454C", mid="#FF8F969E", pipe="#FF9AA1A9",
            liquid="#FFB3C2D0", mark="#FF5E6670", head="#FF3F454C", good=("#FF3F454C", RED), on=("#FF3F454C", "#FFDDE0E4"),
            bad=(RED, "#FFDDE0E4"), state=("#FF3F454C", "#FFDDE0E4"), card="#FFE9EBEE"),
    2: dict(name="2 · Traditional", bg="#FFFFFFFF", equip="#FF2B2F33", mid="#FF8F969E", pipe="#FF3D8BD8",
            liquid="#FF7FB2E5", mark="#FF1F5FA8", head=SLATE, good=("#FF2EA043", RED), on=("#FF2EA043", "#FFB0B6BC"),
            bad=(RED, "#FFB0B6BC"), state=("#FFF07B1A", "#FFB0B6BC"), card="#FFFFFFFF"),
}
V2_COL = [(0, "#FFB0B6BC"), (1, "#FF2EA043"), (2, RED), (3, "#FFF07B1A"), (4, BLUE), (5, "#FF9ED8AE")]
MARKERS = {"LibMotor": [("M", "{t}_Mode = 1"), ("L", "{t}_Mode = 3"), ("I", "{t}_IlkAct"), ("S", "{t}_Sim"),
                        ("MNT", "{t}_MaintDue")],
           "LibValve": [("M", "{t}_Mode = 1"), ("I", "{t}_IlkAct"), ("S", "{t}_Sim")],
           "LibAnalog": [("S", "{t}_Sim")],
           "LibPid": [("M", "{t}_Mode = 1"), ("C", "{t}_Mode = 3"), ("T", "{t}_Trk"), ("S", "{t}_Sim")],
           "LibMotorVsd": [("M", "{t}_Mode = 1"), ("L", "{t}_Mode = 3"), ("I", "{t}_IlkAct"), ("S", "{t}_Sim"),
                           ("MNT", "{t}_MaintDue")],
           "LibValvePos": [("M", "{t}_Mode = 1"), ("I", "{t}_IlkAct"), ("S", "{t}_Sim")],
           "LibTotal": [("S", "{t}_Sim")]}           # no mode, no interlock: Sim only
TABS = {"LibMotor": ["Operation", "Interlocks", "Alarms", "Maint."],
        "LibValve": ["Operation", "Interlocks", "Alarms"],
        "LibAnalog": ["Operation", "Limits", "Trend"],
        "LibPid": ["Operation", "Tuning", "Trend"],
        "LibMotorVsd": ["Operation", "Interlocks", "Alarms", "Maint."],
        "LibValvePos": ["Operation", "Interlocks", "Alarms"],
        "LibTotal": ["Operation", "Settings"]}


class P(Page):
    """Page with automatic object ids; while p.gate is set, everything drawn through t / v / r / e / b / poly2
    shows only when the gate is TRUE (as in examples/ahu01/hmi.py)."""
    def __init__(self, name, h=H):
        Page.__init__(self, name, W, h, fill=PAGE)
        self.n = 0
        self.gate = None

    def g(self, visible):
        if not self.gate:
            return visible
        return "%s AND (%s)" % (self.gate, visible) if visible else self.gate

    def id(self):
        self.n += 1
        return "o%d" % self.n

    def t(self, x, y, w, h, text, size=13, color=INK, weight=400, align="Left", visible=None):
        self.text(self.id(), x, y, w, h, text, size=size, color=color, weight=weight, align=align, visible=self.g(visible))

    def v(self, x, y, w, h, var, fmt="fixed1", size=13, color=INK, weight=700, align="Right", visible=None):
        self.value(self.id(), x, y, w, h, D + var, fmt=fmt, size=size, color=color, weight=weight, align=align,
                   visible=self.g(visible))

    def r(self, x, y, w, h, fill=CARD, line=LINE, lw=1, radius=0, visible=None, fill_by=None, grow=None, axis="x"):
        self.rect(self.id(), x, y, w, h, fill=fill, line=line, line_width=lw, radius=radius, visible=self.g(visible),
                  fill_by=fill_by, grow=grow, axis=axis)

    def e(self, x, y, w, h, fill=CARD, line=INK, lw=1, visible=None, fill_by=None):
        self.ellipse(self.id(), x, y, w, h, fill=fill, line=line, line_width=lw, visible=self.g(visible), fill_by=fill_by)

    def pg(self, pts, fill, line, lw=1.5, fill_by=None, visible=None):
        self.poly(self.id(), pts, fill=fill, line=line, line_width=lw, fill_by=fill_by, visible=self.g(visible))

    def b(self, x, y, w, h, text, write=None, step=None, page=None, size=12, visible=None, fill="#FFECEDED", lw=1):
        self.button(self.id(), x, y, w, h, text, write=write, step=step, page=page, size=size, visible=self.g(visible),
                    fill=fill, line_width=lw)

    def click(self, x, y, w, h, k):
        """invisible click area: show device k in the faceplate"""
        self.b(x, y, w, h, " ", write=(D + "FSEL", str(k)), fill=NONE, lw=0)

    def card(self, x, y, w, h, title, fill=CARD):
        self.r(x, y, w, h, fill=fill, line=LINE, radius=12)
        self.t(x + 16, y + 10, w - 32, 18, title.upper(), size=11, weight=700, color=DIM)


# ------------------------------------------------------------------------------------------------ symbols
def rings(p, cx, cy, rad, t, st, mode=True):
    """alarm state around a symbol: style 1 a ring in the priority colour (flashing while unacknowledged), blue
    while simulated; style 2 yellow while manual, a flashing red ring while unacknowledged"""
    box = (cx - rad, cy - rad, 2 * rad, 2 * rad)
    if st == 1:
        for prio, col in PRIO_COL.items():
            p.e(*box, fill=NONE, line=col, lw=3.5, visible="%s%s_AP = %d AND (NOT %s%s_AU OR %sBLINK)" % (D, t, prio, D, t, D))
        p.e(*box, fill=NONE, line=BLUE, lw=2.5, visible="%s%s_Sim AND %s%s_AP = 0" % (D, t, D, t))
    else:
        if mode:
            p.e(*box, fill=NONE, line=YEL, lw=3.5, visible="%s%s_Mode = 1" % (D, t))
        p.e(cx - rad - 4, cy - rad - 4, 2 * rad + 8, 2 * rad + 8, fill=NONE, line=RED, lw=2.5,
            visible="%s%s_AU AND %sBLINK" % (D, t, D))


def markers(p, x, y, t, typ):
    """letter boxes from the device's state, one fixed place per letter so nothing shifts"""
    cx = x
    for letter, cond in MARKERS[typ]:
        w = 30 if letter == "MNT" else 16
        col = NE107_MNT if letter == "MNT" else (BLUE if letter == "S" else SLATE)
        vis = D + cond.format(t=t)
        p.r(cx, y, w, 16, fill=col, line=WHITE, lw=1, radius=3, visible=vis)    # the outline: seen on a dark header too
        p.t(cx, y + 1, w, 14, letter, size=10, weight=700, color=WHITE, align="Center", visible=vis)
        cx += w + 3
    return cx


def pump(p, cx, cy, t, st, k, label, sub=""):
    S = STYLE[st]
    r = 22
    rings(p, cx, cy, r + 7, t, st)
    if st == 1:                                      # running filled, stopped outline, starting half (mid grey)
        p.e(cx - r, cy - r, 2 * r, 2 * r, fill=S["bg"], line=S["equip"], lw=2.5,
            fill_by=(D + t + "_V1", [(0, S["bg"]), (1, S["equip"]), (2, S["mid"])]))
        tri = [(0, S["equip"]), (1, S["bg"]), (2, S["equip"])]
    else:
        p.e(cx - r, cy - r, 2 * r, 2 * r, fill=V2_COL[0][1], line=S["equip"], lw=2, fill_by=(D + t + "_V2", V2_COL))
        tri = [(0, WHITE)]
    p.pg([(cx - 9, cy - 13), (cx + 15, cy), (cx - 9, cy + 13)], fill=tri[0][1], line=S["equip"], lw=1.5,
         fill_by=(D + t + "_V1", tri) if st == 1 else None)
    p.t(cx - 50, cy + r + 14, 100, 16, label, size=13, weight=700, align="Center")   # clear of the alarm ring
    if sub:
        p.t(cx - 60, cy + r + 30, 120, 14, sub, size=10, color=DIM, align="Center")
    p.click(cx - r - 6, cy - r - 6, 2 * r + 12, 2 * r + 12, k)


def bowtie(p, cx, cy, t, st, k, label, control=False, pos=None):
    """valve as a bow-tie on the pipe with its actuator: a solenoid box (on / off) or a diaphragm dome (control)"""
    S = STYLE[st]
    s = 16
    rings(p, cx, cy - 6, s + 12, t, st)
    p.line(p.id(), cx, cy, cx, cy - 22, color=S["equip"], width=2)
    if control:
        p.pg([(cx - 14, cy - 22), (cx - 12, cy - 29), (cx - 6, cy - 34), (cx, cy - 35), (cx + 6, cy - 34),
              (cx + 12, cy - 29), (cx + 14, cy - 22)], fill=WHITE, line=S["equip"], lw=2)
    else:
        p.r(cx - 9, cy - 34, 18, 12, fill=WHITE, line=S["equip"], lw=2)
        p.t(cx - 9, cy - 34, 18, 12, "S", size=9, weight=700, color=S["equip"], align="Center")
    L = [(cx - s, cy - s * 0.7), (cx, cy), (cx - s, cy + s * 0.7)]
    R = [(cx + s, cy - s * 0.7), (cx, cy), (cx + s, cy + s * 0.7)]
    if pos:                                          # control valve: filled by its position (>= 1 %)
        if st == 1:
            cols = [(0, S["bg"]), (1, S["equip"])]
        else:
            cols = [(0, "#FFB0B6BC"), (1, "#FF2EA043")]
        p.pg(L, fill=cols[0][1], line=S["equip"], lw=2, fill_by=(D + pos, cols))
        p.pg(R, fill=cols[0][1], line=S["equip"], lw=2, fill_by=(D + pos, cols))
    elif st == 1:                                    # open filled, closed outline, travelling half
        p.pg(L, fill=S["bg"], line=S["equip"], lw=2, fill_by=(D + t + "_V1", [(0, S["bg"]), (1, S["equip"])]))
        p.pg(R, fill=S["bg"], line=S["equip"], lw=2, fill_by=(D + t + "_V1", [(0, S["bg"]), (1, S["equip"]), (2, S["bg"])]))
    else:
        p.pg(L, fill=V2_COL[0][1], line=S["equip"], lw=2, fill_by=(D + t + "_V2", V2_COL))
        p.pg(R, fill=V2_COL[0][1], line=S["equip"], lw=2, fill_by=(D + t + "_V2", V2_COL))
    p.t(cx - 40, cy + 24, 80, 16, label, size=13, weight=700, align="Center")   # clear of the alarm ring
    p.click(cx - s - 6, cy - 40, 2 * s + 12, 58, k)


def bubble(p, cx, cy, top, num, st, t=None, k=None, r=22, square=False, alarm=None, mode=True):
    """ISA-5.1 instrument bubble: letters over the line, the number under it; a square around = shared display"""
    S = STYLE[st]
    if t:
        rings(p, cx, cy, r + 7, t, st, mode)
    if square:
        p.r(cx - r - 2, cy - r - 2, 2 * r + 4, 2 * r + 4, fill=WHITE, line=S["equip"], lw=1.5)
    p.e(cx - r, cy - r, 2 * r, 2 * r, fill=WHITE, line=S["equip"], lw=2,
        fill_by=(alarm, [(0, WHITE), (1, "#FFF6C9CB")]) if alarm else None)
    p.r(cx - r + 3, cy - 0.5, 2 * r - 6, 1, fill=S["equip"], line=S["equip"], lw=0)
    p.t(cx - r, cy - 17, 2 * r, 15, top, size=11, weight=700, color=S["equip"], align="Center")
    p.t(cx - r, cy + 2, 2 * r, 15, num, size=11, weight=700, color=S["equip"], align="Center")
    if k:
        p.click(cx - r - 4, cy - r - 4, 2 * r + 8, 2 * r + 8, k)


def pipe(p, pts, st, w=6):
    col = STYLE[st]["pipe"]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        p.r(min(x0, x1) - w / 2, min(y0, y1) - w / 2, abs(x1 - x0) + w, abs(y1 - y0) + w, fill=col, line=col, lw=0)


def marks(p, pts, cond, st, pitch=30):
    """flow marks travelling along a pipe (three phases of M.ANIM), shown only while cond"""
    col = STYLE[st]["mark"]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        horiz = y0 == y1
        length = abs(x1 - x0) if horiz else abs(y1 - y0)
        sign = 1 if (x1 > x0 or y1 > y0) else -1
        for ph in range(3):
            d = 6 + pitch / 3 * ph
            while d + 10 <= length - 4:
                vis = "%s AND %sANIM = %d" % (cond, D, ph)
                if horiz:
                    x = x0 + sign * d - (10 if sign < 0 else 0)
                    p.r(x, y0 - 1.5, 10, 3, fill=col, line=col, lw=0, radius=1, visible=vis)
                else:
                    y = y0 + sign * d - (10 if sign < 0 else 0)
                    p.r(x0 - 1.5, y, 3, 10, fill=col, line=col, lw=0, radius=1, visible=vis)
                d += pitch


def dashed(p, x0, y0, x1, y1, st, dash=6, gap=4):
    col = STYLE[st]["equip"]
    if y0 == y1:
        x = x0
        while x < x1:
            p.r(x, y0 - 0.75, min(dash, x1 - x), 1.5, fill=col, line=col, lw=0)
            x += dash + gap
    else:
        y = y0
        while y < y1:
            p.r(x0 - 0.75, y, 1.5, min(dash, y1 - y), fill=col, line=col, lw=0)
            y += dash + gap


# ------------------------------------------------------------------------------------------------ process picture
def mimic(p, cfg, ox, oy, st):
    """tank T01 with P01, P02, P03, XV01, FCV01, LT01, LIC01, LSHH01, FQ01 in 780 x 520"""
    S = STYLE[st]
    K = {d["tag"]: d["k"] for d in cfg["devices"]}
    p.r(ox, oy, 780, 520, fill=S["bg"], line=LINE, radius=12)
    p.t(ox + 16, oy + 10, 400, 18, "TANK T01  ·  STYLE " + S["name"].upper(), size=11, weight=700, color=DIM)
    y1, y2, y3 = oy + 170, oy + 280, oy + 400
    TX0, TX1, TY0, TY1 = ox + 330, ox + 490, oy + 90, oy + 430
    # pipes first
    sup = [(ox + 24, y1), (ox + 100, y1)]
    b1 = [(ox + 100, y1), (ox + 250, y1)]
    b2 = [(ox + 100, y1), (ox + 100, y2), (ox + 250, y2), (ox + 250, y1)]
    rise = [(ox + 250, y1), (ox + 250, oy + 60), (ox + 410, oy + 60), (ox + 410, TY0)]
    b3 = [(ox + 100, y2), (ox + 100, y3), (ox + 250, y3), (ox + 250, y2)]   # P03, the spare on a drive
    out = [(TX1, y3), (ox + 766, y3)]
    for pts in (sup, b1, b2, rise, out) + ((b3,) if "P03" in K else ()):
        pipe(p, pts, st)
    p.pg([(ox + 760, y3 - 9), (ox + 772, y3), (ox + 760, y3 + 9)], fill=S["pipe"], line=S["pipe"], lw=0)
    fi = "%sFLOW_IN" % D
    marks(p, sup, fi, st)
    marks(p, b1, fi, st)
    marks(p, rise, fi, st)
    marks(p, out, "%sFLOW_OUT" % D, st)
    # supply
    p.e(ox + 22, oy + 102, 14, 14, fill=S["bad"][0], line=S["equip"], lw=1,
        fill_by=(D + "SupplyOk", [(0, RED), (1, S["on"][0])]))
    p.t(ox + 42, oy + 100, 90, 18, "Supply", size=12, weight=700)
    p.t(ox + 42, oy + 116, 90, 14, "SupplyOk", size=10, color=DIM)
    # tank with level fill and limit ticks
    p.r(TX0, TY0, TX1 - TX0, TY1 - TY0, fill=WHITE if st == 2 else S["card"], line=S["equip"], lw=2.5, radius=4)
    p.r(TX0 + 3, TY0 + 3, TX1 - TX0 - 6, TY1 - TY0 - 6, fill=S["liquid"], line=S["liquid"], lw=0,
        grow=(D + "LVL_SHOW", 0, 100), axis="y")
    for lim, name in ((95, "LSHH"), (90, "HH"), (80, "H"), (20, "L"), (10, "LL")):
        y = TY1 - 3 - (TY1 - TY0 - 6) * lim / 100.0
        p.r(TX1 - 14, y - 0.75, 14, 1.5, fill=S["equip"], line=S["equip"], lw=0)
        p.t(TX1 - 52, y - 8, 36, 14, name, size=9, color=DIM, align="Right")
    p.t(TX0, TY0 + 12, TX1 - TX0, 16, "T01", size=13, weight=700, align="Center")
    p.v(TX0 + 10, TY0 + 140, 100, 34, "LT01_Pv", size=26, align="Right", visible="NOT %sLT01_Bad" % D)
    p.t(TX0 + 112, TY0 + 150, 30, 20, "%", size=14, color=DIM, visible="NOT %sLT01_Bad" % D)
    p.t(TX0 + 10, TY0 + 142, 140, 30, "LT01 BAD", size=20, weight=700, color=RED, align="Center", visible=D + "LT01_Bad")
    p.click(TX0, TY0, TX1 - TX0, TY1 - TY0, K["LT01"])
    # pumps
    pump(p, ox + 170, y1, "P01", st, K["P01"], "P01", "Feed pump")
    markers(p, ox + 140, y1 - 52, "P01", "LibMotor")
    pump(p, ox + 170, y2, "P02", st, K["P02"], "P02", "Spare (simulated)")
    markers(p, ox + 140, y2 + 70, "P02", "LibMotor")
    if "P03" in K:                                   # stage 5: under P02 on a third branch, speed beside it
        pump(p, ox + 170, y3, "P03", st, K["P03"], "P03", "Spare, VSD")
        markers(p, ox + 204, y3 + 38, "P03", "LibMotorVsd")
        p.v(ox + 202, y3 + 8, 30, 16, "P03_SpdRef", fmt="fixed0", size=12)
        p.t(ox + 233, y3 + 9, 14, 14, "%", size=10, color=DIM)
    # LSHH01
    yl = TY1 - 3 - (TY1 - TY0 - 6) * 0.95
    p.r(TX1, yl - 1, 24, 2, fill=S["equip"], line=S["equip"], lw=0)
    bubble(p, TX1 + 44, yl, "LSHH", "01", st, r=20, alarm="NOT %sT01_LshhOk" % D)
    # LT01 and LIC01
    bubble(p, ox + 545, oy + 250, "LT", "01", st, t="LT01", k=K["LT01"], mode=False)
    p.r(TX1, oy + 249, 33, 2, fill=S["equip"], line=S["equip"], lw=0)
    markers(p, ox + 580, oy + 218, "LT01", "LibAnalog")
    p.r(ox + 505, oy + 282, 96, 26, fill=WHITE, line=LINE, radius=5)
    p.v(ox + 509, oy + 286, 58, 18, "LT01_Pv", size=14, visible="NOT %sLT01_Bad" % D)
    p.t(ox + 570, oy + 288, 26, 16, "%", size=11, color=DIM, visible="NOT %sLT01_Bad" % D)
    p.t(ox + 509, oy + 286, 88, 18, "BAD", size=14, weight=700, color=RED, align="Center", visible=D + "LT01_Bad")
    dashed(p, ox + 569, oy + 250, ox + 674, oy + 250, st)
    bubble(p, ox + 700, oy + 250, "LIC", "01", st, t="LIC01", k=K["LIC01"], r=24, square=True)
    markers(p, ox + 612, oy + 284, "LIC01", "LibPid")
    p.r(ox + 640, oy + 148, 128, 74, fill=WHITE, line=LINE, radius=6)
    for i, (lab, var, col) in enumerate((("PV", "LIC01_Pv", INK), ("SP", "LIC01_Sp", INK), ("OUT", "LIC01_Out", INK))):
        yy = oy + 153 + i * 22
        p.t(ox + 648, yy + 2, 34, 16, lab, size=11, weight=700, color=DIM)
        p.v(ox + 682, yy, 56, 18, var, size=14, color=col)
        p.t(ox + 742, yy + 2, 20, 16, "%", size=11, color=DIM)
    dashed(p, ox + 700, oy + 276, ox + 700, y3 - 37, st)
    # outlet valves
    bowtie(p, ox + 580, y3, "XV01", st, K["XV01"], "XV01")
    markers(p, ox + 552, y3 - 62, "XV01", "LibValve")
    bowtie(p, ox + 700, y3, "FCV01", st, K["FCV01"], "FCV01", control=True, pos="FCV01_Pos")
    markers(p, ox + 716, y3 - 62, "FCV01", "LibValvePos")
    p.v(ox + 676, y3 + 42, 34, 16, "FCV01_Pos", fmt="fixed0", size=12)
    p.t(ox + 712, y3 + 43, 16, 14, "%", size=10, color=DIM)
    # flows
    p.t(ox + 16, oy + 486, 60, 18, "Qin", size=12, color=DIM)
    p.v(ox + 50, oy + 484, 44, 20, "T01_Qin", size=14)
    p.t(ox + 98, oy + 486, 30, 18, "l/s", size=11, color=DIM)
    p.t(ox + 150, oy + 486, 60, 18, "Qout", size=12, color=DIM)
    p.v(ox + 190, oy + 484, 44, 20, "T01_Qout", size=14)
    p.t(ox + 238, oy + 486, 30, 18, "l/s", size=11, color=DIM)
    if "FQ01" in K:                                  # stage 5: the outflow total beside Qout, a click opens it
        p.t(ox + 290, oy + 486, 40, 18, "FQ01", size=12, weight=700)
        p.v(ox + 330, oy + 484, 90, 20, "FQ01_TotalDay", fmt="fixed0", size=14)   # the day total; grand total in the faceplate
        p.t(ox + 424, oy + 486, 20, 18, "l", size=11, color=DIM)
        p.click(ox + 286, oy + 480, 170, 26, K["FQ01"])
        p.t(ox + 470, oy + 486, 300, 18, "click a symbol for its faceplate", size=11, color=DIM, align="Right")
    else:
        p.t(ox + 300, oy + 486, 470, 18, "click a symbol for its faceplate", size=11, color=DIM, align="Right")


# ------------------------------------------------------------------------------------------------ faceplate
FW, FH = 408, 800


def lamp(p, x, y, expr, kind, st, d=14):
    """kind 'good' (TRUE = healthy), 'on' (TRUE = on / given), 'bad' (TRUE = abnormal), 'state' (TRUE = a state
    that holds the device but is no alarm: interlocked, tracking, start inhibited, output at a limit); style 1
    colours only the abnormal"""
    S = STYLE[st]
    t, f = S[kind]
    p.e(x, y, d, d, fill=f, line=S["equip"], lw=1, fill_by=(D + expr, [(0, f), (1, t)]))


def lamp_if(p, x, y, expr, col, st, d=14):
    """lamp lit in col while the expression is TRUE (expressions with AND / comparisons)"""
    S = STYLE[st]
    p.e(x, y, d, d, fill=S["on"][1], line=S["equip"], lw=1)
    p.e(x, y, d, d, fill=col, line=S["equip"], lw=1, visible=D + expr if not expr.startswith("(") else expr)


def setter(p, x, y, label, var, step, unit="", fmt="fixed1", big=None, lw=150, vw=60):
    p.t(x, y + 4, lw, 18, label, size=12, color=DIM)
    xx = x + lw
    if big:
        p.b(xx, y, 34, 24, "-%d" % big, step=(D + var, -big), size=11)
        xx += 36
    p.b(xx, y, 28, 24, "-%g" % step if step != 1 else "-", step=(D + var, -step), size=12)
    p.v(xx + 30, y + 3, vw, 18, var, fmt=fmt, size=14)
    p.t(xx + 34 + vw, y + 5, 36, 16, unit, size=11, color=DIM)
    p.b(xx + 70 + vw, y, 28, 24, "+%g" % step if step != 1 else "+", step=(D + var, step), size=12)
    if big:
        p.b(xx + 100 + vw, y, 34, 24, "+%d" % big, step=(D + var, big), size=11)


def toggle(p, x, y, var, st, off="Off", on="On", w=110, on_col=BLUE):
    bw = w / 2
    p.b(x, y, bw, 26, off, write=(D + var, "FALSE"), size=11)
    p.b(x + bw, y, bw, 26, on, write=(D + var, "TRUE"), size=11)
    p.r(x, y, bw, 26, fill=SLATE, line=SLATE, visible="NOT " + D + var)
    p.t(x, y + 6, bw, 14, off, size=11, weight=700, color=WHITE, align="Center", visible="NOT " + D + var)
    p.r(x + bw, y, bw, 26, fill=on_col, line=on_col, visible=D + var)
    p.t(x + bw, y + 6, bw, 14, on, size=11, weight=700, color=WHITE, align="Center", visible=D + var)


def modes(p, x, y, w, L, names, st):
    """mode buttons: FCMD = 10 + mode; the active one covered dark"""
    bw = w / len(names)
    for i, (m, name) in enumerate(names):
        bx = x + i * bw
        p.b(bx, y, bw, 32, name, write=(D + "FCMD", str(10 + m)), size=13)
        on = "%sQ%s_Mode = %d" % (D, L, m)
        p.r(bx, y, bw, 32, fill=STYLE[st]["head"], line=STYLE[st]["head"], visible=on)
        p.t(bx, y + 8, bw, 16, name, size=13, weight=700, color=WHITE, align="Center", visible=on)


def fp_frame(p, cfg, x, y, st):
    """faceplate frame common to all types: header with tag, text, markers, Close; tab bar per type"""
    S = STYLE[st]
    p.gate = "%sFSEL > 0" % D
    p.r(x + 5, y + 7, FW, FH, fill="#30000000", line=NONE, lw=0, radius=14)
    p.r(x, y, FW, FH, fill=S["card"], line=S["equip"], lw=1.5, radius=12)
    p.r(x, y, FW, 96, fill=S["head"], line=S["head"], lw=0, radius=12)
    p.r(x, y + 70, FW, 26, fill=S["head"], line=S["head"], lw=0)
    for d in cfg["devices"]:
        on = "%sFSEL = %d" % (D, d["k"])
        p.t(x + 16, y + 8, 150, 28, d["tag"], size=22, weight=700, color=WHITE, visible=on)
        p.t(x + 16, y + 38, FW - 32, 16, d.get("desc", ""), size=12, color="#FFC9D1D9", visible=on)
        p.gate = on                                   # the markers of the selected device only
        markers(p, x + 16, y + 66, d["tag"], d["type"])
        p.gate = "%sFSEL > 0" % D
    p.b(x + FW - 74, y + 8, 62, 26, "Close", write=(D + "FSEL", "0"), size=12)
    p.t(x + 170, y + 66, 120, 16, "loading ...", size=11, color="#FFFFE2A8", visible="%sPOP_LOCK > 0.0" % D)
    for typ, tabs in TABS.items():
        L, tn, _ = G.TYPES[typ]
        tw = (FW - 32) / len(tabs)
        for j, name in enumerate(tabs):
            vis = "%sFSELT = %d" % (D, tn)
            p.b(x + 16 + j * tw, y + 104, tw, 30, name, write=(D + "FTAB", str(j)), size=12, visible=vis)
            on = "%s AND %sFTAB = %d" % (vis, D, j)
            p.r(x + 16 + j * tw, y + 104, tw, 30, fill=S["head"], line=S["head"], visible=on)
            p.t(x + 16 + j * tw, y + 111, tw, 16, name, size=12, weight=700, color=WHITE, align="Center", visible=on)
    p.gate = None


def state_words(p, x, y, st):
    """state in words at the header's right end, per type"""
    p.gate = "%sFSELT = 1" % D
    for txt, cond, col in (("TRIPPED", "QM_Tripped", "#FFFF9C94"), ("FAULT", "QM_Fault AND NOT %sQM_Tripped" % D, "#FFFF9C94"),
                           ("Running", "QM_Running AND NOT %sQM_Fault AND NOT %sQM_Tripped" % (D, D), WHITE),
                           ("Starting", "QM_RunCmd AND NOT %sQM_Running" % D, WHITE),
                           ("Stopped", "QM_V1 = 0 AND NOT %sQM_Fault AND NOT %sQM_Tripped" % (D, D), "#FFC9D1D9")):
        p.t(x + FW - 196, y + 40, 180, 22, txt, size=17, weight=700, color=col, align="Right", visible=D + cond)
    p.gate = "%sFSELT = 2" % D
    for txt, cond, col in (("FAULT", "QV_Fault", "#FFFF9C94"), ("Open", "QV_Opened AND NOT %sQV_Fault" % D, WHITE),
                           ("Closed", "QV_Closed AND NOT %sQV_Fault" % D, "#FFC9D1D9"),
                           ("Travelling", "QV_Travel AND NOT %sQV_Fault" % D, WHITE)):
        p.t(x + FW - 196, y + 40, 180, 22, txt, size=17, weight=700, color=col, align="Right", visible=D + cond)
    p.gate = "%sFSELT = 3" % D
    p.v(x + FW - 196, y + 38, 150, 26, "QA_Pv", size=22, color=WHITE, visible="NOT %sQA_Bad" % D)
    p.t(x + FW - 196, y + 40, 180, 22, "BAD", size=17, weight=700, color="#FFFF9C94", align="Right", visible=D + "QA_Bad")
    p.gate = "%sFSELT = 4" % D
    for txt, cond, col in (("Manual", "QP_Mode = 1", "#FFFFE2A8"), ("Auto", "QP_Mode = 2", WHITE), ("Cascade", "QP_Mode = 3", WHITE)):
        p.t(x + FW - 196, y + 40, 180, 22, txt, size=17, weight=700, color=col, align="Right",
            visible="%s%s AND NOT %sQP_Forced AND NOT %sQP_Trk" % (D, cond, D, D))
    p.t(x + FW - 196, y + 40, 180, 22, "Tracking", size=17, weight=700, color="#FFFFE2A8", align="Right", visible=D + "QP_Trk")
    p.t(x + FW - 196, y + 40, 180, 22, "FORCED", size=17, weight=700, color="#FFFF9C94", align="Right",
        visible="%sQP_Forced AND NOT %sQP_Trk" % (D, D))
    p.gate = None
    state_words5(p, x, y, st)


def ilk_rows(p, cfg, x, y, typ, groups, L, st, fo_of):
    """interlock rows: lamp, the device's own text from devices.json ('not used' without one), first-out marked"""
    yy = y
    for title, pinlist in groups:
        p.t(x, yy, 300, 14, title.upper(), size=10, weight=700, color=DIM)
        yy += 18
        for pin in pinlist:
            n = fo_of.get(pin)
            if n:
                fo = "%sQ%s_FirstOut = %d" % (D, L, n)
                p.r(x - 6, yy - 3, FW - 20, 26, fill="#FFFBE3E1", line=RED, lw=1, radius=4, visible=fo)
                p.t(x + FW - 110, yy + 2, 78, 14, "FIRST OUT", size=10, weight=700, color=RED, align="Right", visible=fo)
            lamp(p, x, yy + 2, "Q%s_%s" % (L, pin), "good", st)
            p.t(x + 22, yy, 70, 18, pin, size=11, weight=700, color=DIM)
            for d in cfg["devices"]:
                if d["type"] != typ:
                    continue
                txt = d.get("ilk_text", {}).get(pin)
                bound = pin in d.get("bind", {})
                p.t(x + 92, yy, FW - 210, 18, txt or ("bound" if bound else "not used"), size=12,
                    color=INK if txt else FAINT, visible="%sFSEL = %d" % (D, d["k"]))
            yy += 26
        yy += 6
    return yy


def alarm_rows(p, x, y, typ, L, st):
    yy = y
    for kind, cond, prio, text in G.ALARMS[typ]:
        expr = cond.format(t="Q" + L).replace("Q%s_" % L, D + "Q%s_" % L)
        lamp_if(p, x, yy + 2, "(%s)" % expr, PRIO_COL[prio], st)
        p.t(x + 22, yy, 230, 18, text, size=13)
        p.t(x + 250, yy + 2, 110, 14, {3: "high", 2: "medium", 1: "low"}[prio], size=11, color=DIM, align="Right")
        yy += 24
    return yy


def fp_motor(p, cfg, x, y, st):
    L, j0 = "M", y + 146
    tab = lambda j: "%sFSELT = 1 AND %sFTAB = %d" % (D, D, j)
    # ---- operation ----
    p.gate = tab(0)
    p.t(x + 16, j0, 200, 14, "MODE", size=10, weight=700, color=DIM)
    modes(p, x + 16, j0 + 18, FW - 32, L, [(0, "Off"), (1, "Man"), (2, "Auto")], st)
    p.r(x + 16, j0 + 18, FW - 32, 32, fill=AMBER, line=AMBER, visible=D + "QM_Mode = 3")
    p.t(x + 16, j0 + 26, FW - 32, 16, "LOCAL · operated at the motor", size=13, weight=700, color=WHITE, align="Center",
        visible=D + "QM_Mode = 3")
    p.b(x + 16, j0 + 64, 120, 40, "Start", write=(D + "FCMD", "1"), size=15)
    p.b(x + 144, j0 + 64, 120, 40, "Stop", write=(D + "FCMD", "2"), size=15)
    p.r(x + 16, j0 + 64, 248, 40, fill="#C8EEF1F4", line=NONE, lw=0, visible=D + "QM_Mode <> 1")
    p.t(x + 16, j0 + 76, 248, 16, "Man only", size=11, color=DIM, align="Center", visible=D + "QM_Mode <> 1")
    p.t(x + 280, j0 + 64, 110, 14, "start limit", size=10, color=DIM)
    p.t(x + 280, j0 + 80, 110, 18, "start inhibited", size=13, weight=700, color=AMBER, visible=D + "QM_StartInh")
    p.v(x + 280, j0 + 98, 50, 16, "QM_StartWait", fmt="fixed0", size=12, align="Left", visible=D + "QM_StartInh")
    p.t(x + 334, j0 + 98, 50, 16, "s left", size=11, color=DIM, visible=D + "QM_StartInh")
    rows = [("Auto request", "QM_AutoCmd", "on"), ("Run command", "QM_RunCmd", "on"), ("Contactor", "QM_Out", "on"),
            ("Running feedback", "QM_Running", "on"), ("Overload relay OK", "QM_OvlOk", "good"),
            ("Remote (not local)", "QM_LocRem", "on"), ("Interlocked", "QM_IlkAct", "state")]
    yy = j0 + 122
    for lab, var, kind in rows:
        lamp(p, x + 16, yy + 2, var, kind, st)
        p.t(x + 38, yy, 220, 18, lab, size=13)
        yy += 24
    yy += 6
    lamp(p, x + 16, yy + 2, "QM_Tripped", "bad", st)
    p.t(x + 38, yy, 200, 18, "Safety trip (latched)", size=13)
    yy += 24
    lamp(p, x + 16, yy + 2, "QM_Fault", "bad", st)
    p.t(x + 38, yy, 100, 18, "Fault", size=13)
    for code, txt in ((1, "no feedback after start"), (2, "feedback after stop"), (3, "feedback lost"), (4, "overload")):
        p.t(x + 100, yy, 260, 18, "%d · %s" % (code, txt), size=13, weight=700, color=RED,
            visible="%sQM_Fault AND %sQM_FaultCode = %d" % (D, D, code))
    yy += 34
    p.b(x + 16, yy, 120, 34, "Reset", write=(D + "FCMD", "3"), size=13)
    p.b(x + 144, yy, 120, 34, "Ack", write=(D + "FCMD", "4"), size=13)
    p.t(x + 274, yy + 8, 120, 18, "unacknowledged", size=11, weight=700, color=INK, visible=D + "QM_Unack")
    yy += 50
    p.t(x + 16, yy + 6, 150, 16, "Simulation (Sim)", size=12, color=DIM)
    toggle(p, x + 170, yy, "QM_Sim", st)
    # ---- interlocks ----
    p.gate = tab(1)
    fo = {"SafIlk%d" % i: i for i in range(1, 5)}
    fo.update({"PrcIlk%d" % i: i + 4 for i in range(1, 5)})
    ilk_rows(p, cfg, x + 16, j0, "LibMotor",
             [("Safety interlocks (latch a trip)", ["SafIlk1", "SafIlk2", "SafIlk3", "SafIlk4"]),
              ("Process interlocks (stop in Man / Auto)", ["PrcIlk1", "PrcIlk2", "PrcIlk3", "PrcIlk4"]),
              ("Start permissives (block a start)", ["Perm1", "Perm2", "Perm3", "Perm4"])], L, st, fo)
    # ---- alarms ----
    p.gate = tab(2)
    yy = alarm_rows(p, x + 16, j0, "LibMotor", L, st)
    p.b(x + 16, yy + 6, 120, 32, "Ack", write=(D + "FCMD", "4"), size=13)
    p.t(x + 150, yy + 14, 200, 18, "unacknowledged", size=11, weight=700, color=INK, visible=D + "QM_Unack")
    yy += 56
    p.t(x + 16, yy, 300, 14, "FEEDBACK SUPERVISION", size=10, weight=700, color=DIM)
    setter(p, x + 16, yy + 20, "at start and stop", "QM_FbTime", 1, "s")
    setter(p, x + 16, yy + 50, "lost while running", "QM_FbLoss", 1, "s")
    # ---- maintenance ----
    p.gate = tab(3)
    yy = j0
    p.t(x + 16, yy, 120, 14, "", size=10)
    p.t(x + 170, yy, 90, 14, "TOTAL", size=10, weight=700, color=DIM, align="Right")
    p.t(x + 270, yy, 110, 14, "SINCE SERVICE", size=10, weight=700, color=DIM, align="Right")
    p.t(x + 16, yy + 20, 150, 18, "Run hours", size=13)
    p.v(x + 170, yy + 18, 90, 20, "QM_RunHrs", fmt="fixed2", size=15)
    p.v(x + 270, yy + 18, 110, 20, "QM_RunHrsSvc", fmt="fixed2", size=15)
    p.t(x + 16, yy + 46, 150, 18, "Starts", size=13)
    p.v(x + 170, yy + 44, 90, 20, "QM_Starts", fmt=None, size=15)
    p.v(x + 270, yy + 44, 110, 20, "QM_StartsSvc", fmt=None, size=15)
    yy += 80
    setter(p, x + 16, yy, "Interval, hours", "QM_MaintHrs", 100, "h", fmt="fixed0", lw=130)
    setter(p, x + 16, yy + 30, "Interval, starts", "QM_MaintStarts", 100, "", fmt=None, lw=130)
    yy += 66
    lamp(p, x + 16, yy + 2, "QM_MaintDue", "state", st)           # a low priority message, not an alarm colour
    p.t(x + 38, yy, 200, 18, "Maintenance due", size=13)
    p.r(x + 260, yy - 2, 40, 20, fill=NE107_MNT, line=NE107_MNT, radius=3, visible=D + "QM_MaintDue")
    p.t(x + 260, yy + 1, 40, 14, "MNT", size=11, weight=700, color=WHITE, align="Center", visible=D + "QM_MaintDue")
    yy += 30
    p.b(x + 16, yy, 180, 34, "Service done", write=(D + "FCMD", "5"), size=13)
    p.t(x + 206, yy + 2, 190, 30, "resets the since-service counters only", size=11, color=DIM)
    yy += 56
    p.t(x + 16, yy, 300, 14, "START LIMIT (MOTOR HEATING)", size=10, weight=700, color=DIM)
    setter(p, x + 16, yy + 20, "Starts per window", "QM_MaxStarts", 1, "", fmt=None, lw=130)
    setter(p, x + 16, yy + 50, "Window", "QM_StartWin", 60, "s", fmt="fixed0", lw=130)
    lamp(p, x + 16, yy + 84, "QM_StartInh", "state", st)
    p.t(x + 38, yy + 82, 150, 18, "Start inhibited", size=13)
    p.t(x + 200, yy + 82, 60, 18, "wait", size=12, color=DIM)
    p.t(x + 16, yy + 108, FW - 32, 16, "a parameter is out of range and was limited (ParLim)", size=11,
        color=AMBER, visible=D + "QM_ParLim")
    p.v(x + 236, yy + 80, 60, 20, "QM_StartWait", fmt="fixed0", size=14)
    p.t(x + 300, yy + 82, 20, 18, "s", size=12, color=DIM)
    p.gate = None


def fp_valve(p, cfg, x, y, st):
    L, j0 = "V", y + 146
    tab = lambda j: "%sFSELT = 2 AND %sFTAB = %d" % (D, D, j)
    p.gate = tab(0)
    p.t(x + 16, j0, 200, 14, "MODE", size=10, weight=700, color=DIM)
    modes(p, x + 16, j0 + 18, FW - 32, L, [(1, "Man"), (2, "Auto")], st)
    p.b(x + 16, j0 + 64, 120, 40, "Open", write=(D + "FCMD", "6"), size=15)
    p.b(x + 144, j0 + 64, 120, 40, "Close", write=(D + "FCMD", "7"), size=15)
    p.r(x + 16, j0 + 64, 248, 40, fill="#C8EEF1F4", line=NONE, lw=0, visible=D + "QV_Mode <> 1")
    p.t(x + 16, j0 + 76, 248, 16, "Man only", size=11, color=DIM, align="Center", visible=D + "QV_Mode <> 1")
    p.t(x + 280, j0 + 70, 110, 16, "fail closed", size=12, weight=700, color=DIM, visible="NOT %sQV_FailPos" % D)
    p.t(x + 280, j0 + 70, 110, 16, "fail open", size=12, weight=700, color=DIM, visible=D + "QV_FailPos")
    yy = j0 + 122
    for lab, var, kind in (("Auto request (open)", "QV_AutoCmd", "on"), ("Commanded open", "QV_OpenCmd", "on"),
                           ("Solenoid energised", "QV_Out", "on"), ("Open limit ZSO", "QV_ZSO", "on"),
                           ("Closed limit ZSC", "QV_ZSC", "on"), ("Interlocked", "QV_IlkAct", "state"),
                           ("Fault (latched)", "QV_Fault", "bad")):
        lamp(p, x + 16, yy + 2, var, kind, st)
        p.t(x + 38, yy, 200, 18, lab, size=13)
        yy += 24
    for code, txt in ((1, "did not open"), (2, "did not close"), (3, "both limits"), (4, "left end position")):
        p.t(x + 190, yy - 24, 200, 18, "%d · %s" % (code, txt), size=13, weight=700, color=RED,
            visible="%sQV_Fault AND %sQV_FaultCode = %d" % (D, D, code))
    yy += 16
    p.b(x + 16, yy, 120, 34, "Reset", write=(D + "FCMD", "3"), size=13)
    p.b(x + 144, yy, 120, 34, "Ack", write=(D + "FCMD", "4"), size=13)
    p.t(x + 274, yy + 8, 120, 18, "unacknowledged", size=11, weight=700, color=INK, visible=D + "QV_Unack")
    yy += 50
    p.t(x + 16, yy + 6, 150, 16, "Simulation (Sim)", size=12, color=DIM)
    toggle(p, x + 170, yy, "QV_Sim", st)
    p.gate = tab(1)
    ilk_rows(p, cfg, x + 16, j0, "LibValve", [("Interlocks to the fail position", ["Ilk1", "Ilk2", "Ilk3", "Ilk4"])],
             L, st, {"Ilk%d" % i: i for i in range(1, 5)})
    p.gate = tab(2)
    yy = alarm_rows(p, x + 16, j0, "LibValve", L, st)
    p.b(x + 16, yy + 6, 120, 32, "Ack", write=(D + "FCMD", "4"), size=13)
    yy += 56
    p.t(x + 16, yy, 300, 14, "TRAVEL SUPERVISION", size=10, weight=700, color=DIM)
    setter(p, x + 16, yy + 20, "Travel time", "QV_TravTime", 1, "s")
    p.gate = None


def trend(p, cfg, x, y, w, h, typ):
    """one chart per device of the type, the selected one shown; pens = every variable of the session in its order"""
    col = {"PV": "1F5FD0", "SP": "2B2F33", "OUT": "E0702A"}
    for d in cfg["devices"]:
        if d["type"] != typ:
            continue
        pens = [("M.%s%s" % (d["tag"], port.lower()), "#" + col[port], "Left") for port, _ in G.TREND[typ]]
        p.chart(p.id(), x, y, w, h, "Trend_" + d["tag"], pens, minutes=10, sampling_ms=1000, left=(0, 100),
                visible=p.g("%sFSEL = %d" % (D, d["k"])))


def fp_analog(p, cfg, x, y, st):
    L, j0 = "A", y + 146
    tab = lambda j: "%sFSELT = 3 AND %sFTAB = %d" % (D, D, j)
    p.gate = tab(0)
    p.v(x + 16, j0, 150, 44, "QA_Pv", size=36, visible="NOT %sQA_Bad" % D)
    for d in cfg["devices"]:
        if d["type"] == "LibAnalog":
            p.t(x + 172, j0 + 16, 60, 22, d.get("unit", ""), size=16, color=DIM, visible="%sFSEL = %d" % (D, d["k"]))
    p.t(x + 16, j0 + 4, 300, 40, "BAD SIGNAL", size=30, weight=700, color=RED, visible=D + "QA_Bad")
    p.r(x + 16, j0 + 54, FW - 32, 12, fill="#FFE6EAEE", line=LINE, radius=3)
    p.r(x + 16, j0 + 54, FW - 32, 12, fill=STYLE[st]["equip"], line=NONE, lw=0, radius=3, grow=(D + "QA_Pv", 0, 100))
    p.t(x + 16, j0 + 68, 300, 14, "bar 0..100 of the span", size=10, color=DIM)
    yy = j0 + 92
    for lab, var, fmt, unit in (("Raw signal", "QA_Raw", "fixed2", "mA"), ("Scaled, unfiltered", "QA_PvMeas", "fixed1", "")):
        p.t(x + 16, yy, 170, 18, lab, size=13, color=DIM)
        p.v(x + 190, yy - 1, 80, 20, var, fmt=fmt, size=14)
        p.t(x + 276, yy, 40, 18, unit, size=12, color=DIM)
        yy += 24
    yy += 6
    for lab, var in (("High-high", "QA_HH"), ("High", "QA_H"), ("Low", "QA_L"), ("Low-low", "QA_LL"), ("Bad", "QA_Bad")):
        lamp(p, x + 16, yy + 2, var, "bad", st)
        p.t(x + 38, yy, 120, 18, lab, size=13)
        yy += 24
    p.t(x + 150, j0 + 214, 240, 14, "limit states for interlocks: never suppressed", align="Right", size=10, color=DIM)
    yy += 10
    p.t(x + 16, yy + 6, 150, 16, "Alarm suppression", size=12, color=DIM)
    toggle(p, x + 170, yy, "QA_Supp", st, on_col=AMBER)
    yy += 36
    p.t(x + 16, yy + 6, 150, 16, "Simulation (Sim)", size=12, color=DIM)
    toggle(p, x + 170, yy, "QA_Sim", st)
    yy += 36
    setter(p, x + 16, yy, "Simulated value", "QA_SimVal", 1, "", big=10, lw=120, vw=50)
    yy += 40
    p.b(x + 16, yy, 120, 34, "Ack", write=(D + "FCMD", "4"), size=13)
    p.b(x + 144, yy, 120, 34, "Filter restart", write=(D + "FCMD", "3"), size=12)
    p.t(x + 274, yy + 8, 120, 18, "unacknowledged", size=11, weight=700, color=INK, visible=D + "QA_Unack")
    p.gate = tab(1)
    yy = j0
    p.t(x + 16, yy, 300, 14, "LIMITS AND HYSTERESIS", size=10, weight=700, color=DIM)
    yy += 20
    for lab, var in (("High-high", "QA_LimHH"), ("High", "QA_LimH"), ("Low", "QA_LimL"), ("Low-low", "QA_LimLL"),
                     ("Hysteresis", "QA_Hyst")):
        setter(p, x + 16, yy, lab, var, 1, "", lw=120)
        yy += 30
    yy += 8
    p.t(x + 16, yy, 300, 14, "ON-DELAYS AND FILTER", size=10, weight=700, color=DIM)
    yy += 20
    for lab, var in (("H and L", "QA_DlyHL"), ("HH and LL", "QA_DlyHHLL"), ("Filter", "QA_FiltT")):
        setter(p, x + 16, yy, lab, var, 1, "s", lw=120)
        yy += 30
    yy += 8
    p.t(x + 16, yy, 300, 14, "ANNUNCIATED ALARMS", size=10, weight=700, color=DIM)
    yy = alarm_rows(p, x + 16, yy + 20, "LibAnalog", L, st)
    p.t(x + 16, yy + 6, 150, 16, "Alarm suppression", size=12, color=DIM)
    toggle(p, x + 170, yy, "QA_Supp", st, on_col=AMBER)
    p.b(x + 290, yy, 100, 28, "Ack", write=(D + "FCMD", "4"), size=12)
    p.gate = tab(2)
    p.t(x + 16, j0, 300, 14, "LAST 10 MINUTES · PV", size=10, weight=700, color=DIM)
    trend(p, cfg, x + 16, j0 + 20, FW - 32, 420, "LibAnalog")
    p.gate = None


def fp_pid(p, cfg, x, y, st):
    L, j0 = "P", y + 146
    tab = lambda j: "%sFSELT = 4 AND %sFTAB = %d" % (D, D, j)
    S = STYLE[st]
    p.gate = tab(0)
    p.t(x + 16, j0, 200, 14, "MODE", size=10, weight=700, color=DIM)
    modes(p, x + 16, j0 + 18, FW - 32, L, [(1, "Man"), (2, "Auto"), (3, "Cas")], st)
    yy = j0 + 66
    for i, (lab, var, col) in enumerate((("PV", "QP_PvUsed", "#FF1F5FD0"), ("SP", "QP_Sp", S["equip"]),
                                         ("OUT", "QP_Out", "#FFE0702A"))):
        bx = x + 16 + i * 126
        p.t(bx, yy, 60, 14, lab, size=10, weight=700, color=DIM)
        p.v(bx, yy + 14, 90, 34, var, size=26, align="Left")
        p.t(bx + 92, yy + 26, 20, 18, "%", size=12, color=DIM)
    yy += 56
    for i, (var, col) in enumerate((("QP_PvUsed", "#FF1F5FD0"), ("QP_Sp", S["equip"]), ("QP_Out", "#FFE0702A"))):
        p.r(x + 16, yy + i * 12, FW - 32, 8, fill="#FFE6EAEE", line=NONE, lw=0, radius=2)
        p.r(x + 16, yy + i * 12, FW - 32, 8, fill=col, line=NONE, lw=0, radius=2, grow=(D + var, 0, 100))
    yy += 48
    setter(p, x + 16, yy, "Set value (Auto)", "QP_OpSp", 1, "%", big=10, lw=118, vw=50)
    p.r(x + 12, yy - 4, FW - 24, 32, fill=STYLE[st]["card"], line=NONE, lw=0, visible=D + "QP_Mode = 3")   # the row gone, not dimmed
    p.t(x + 16, yy + 4, FW - 32, 16, "Set value: from the master (Cas)", size=11, color=DIM, align="Center", visible=D + "QP_Mode = 3")
    yy += 34
    setter(p, x + 16, yy, "Output (Man)", "QP_OpOut", 1, "%", big=10, lw=118, vw=50)
    p.r(x + 12, yy - 4, FW - 24, 32, fill=STYLE[st]["card"], line=NONE, lw=0, visible=D + "QP_Mode <> 1")
    p.t(x + 16, yy + 4, FW - 32, 16, "Output by hand: in Man only", size=11, color=DIM, align="Center", visible=D + "QP_Mode <> 1")
    yy += 40
    for lab, var, kind in (("Tracking (TrkOn)", "QP_Trk", "state"), ("Forced by a bad PV", "QP_Forced", "bad"),
                           ("PV bad", "QP_PvBad", "bad"), ("Output at a limit", "QP_AtLim", "state"),
                           ("Deviation alarm", "QP_AlmDev", "bad")):
        lamp(p, x + 16, yy + 2, var, kind, st)
        p.t(x + 38, yy, 185, 18, lab, size=13)
        yy += 24
    p.t(x + 230, yy - 120, 80, 18, "value", size=11, color=DIM)
    p.v(x + 290, yy - 122, 60, 20, "QP_TrkVal", size=13)
    p.t(x + 230, yy - 96, 80, 18, "safe out", size=11, color=DIM)
    p.v(x + 290, yy - 98, 60, 20, "QP_SafeOut", size=13)
    p.t(x + 230, yy - 24, 80, 18, "error", size=11, color=DIM)
    p.v(x + 290, yy - 26, 60, 20, "QP_Err", size=13)
    p.t(x + 16, yy + 6, 160, 18, "Master set value (Cas)", size=12, color=DIM)
    p.v(x + 190, yy + 4, 60, 20, "QP_SpExt", size=13)
    yy += 36
    p.b(x + 16, yy, 120, 34, "Ack", write=(D + "FCMD", "4"), size=13)
    p.t(x + 150, yy + 8, 120, 18, "unacknowledged", size=11, weight=700, color=INK, visible=D + "QP_Unack")
    yy += 46
    p.t(x + 16, yy + 6, 150, 16, "Simulation (Sim)", size=12, color=DIM)
    toggle(p, x + 170, yy, "QP_Sim", st)
    p.gate = tab(1)
    yy = j0
    p.t(x + 16, yy, 300, 14, "TUNING", size=10, weight=700, color=DIM)
    p.t(x + 16, yy + 24, 120, 18, "Gain Kp", size=12, color=DIM)
    p.b(x + 136, yy + 20, 40, 24, "-0.1", step=(D + "QP_Kp10", -1), size=11)
    p.v(x + 178, yy + 23, 50, 18, "QP_Kp", fmt="fixed1", size=14)
    p.b(x + 232, yy + 20, 40, 24, "+0.1", step=(D + "QP_Kp10", 1), size=11)
    setter(p, x + 16, yy + 50, "Integral time Ti", "QP_Ti", 10, "s", fmt="fixed0", lw=120)
    setter(p, x + 16, yy + 80, "Derivative Td", "QP_Td", 1, "s", fmt="fixed0", lw=120)
    setter(p, x + 16, yy + 110, "Set value ramp", "QP_SpRate", 1, "/min", lw=120)
    setter(p, x + 16, yy + 140, "Deviation limit", "QP_DevLim", 1, "%", lw=120)
    yy += 184
    for lab, a, b_ in (("Set value limits", "QP_SpLo", "QP_SpHi"), ("Output limits", "QP_OutLo", "QP_OutHi")):
        p.t(x + 16, yy, 150, 18, lab, size=12, color=DIM)
        p.v(x + 170, yy - 1, 50, 20, a, size=13)
        p.t(x + 224, yy, 20, 18, "..", size=12, color=DIM)
        p.v(x + 240, yy - 1, 50, 20, b_, size=13)
        yy += 24
    p.t(x + 16, yy, 150, 18, "Action", size=12, color=DIM)
    p.t(x + 170, yy, 200, 18, "direct (e = PV - SP)", size=13, visible=D + "QP_Dir")
    p.t(x + 170, yy, 200, 18, "reverse (e = SP - PV)", size=13, visible="NOT %sQP_Dir" % D)
    yy += 24
    p.t(x + 16, yy, 150, 18, "Bad PV action", size=12, color=DIM)
    p.t(x + 170, yy, 200, 18, "safe output", size=13, visible=D + "QP_BadAct = 1")
    p.t(x + 170, yy, 200, 18, "hold the output", size=13, visible=D + "QP_BadAct = 0")
    yy += 36
    p.t(x + 16, yy, 300, 14, "ALARM", size=10, weight=700, color=DIM)
    alarm_rows(p, x + 16, yy + 20, "LibPid", L, st)
    p.gate = tab(2)
    p.t(x + 16, j0, 360, 14, "LAST 10 MINUTES · PV (BLUE) · SP (DARK) · OUT (ORANGE)", size=10, weight=700, color=DIM)
    trend(p, cfg, x + 16, j0 + 20, FW - 32, 420, "LibPid")
    p.gate = None


def state_words5(p, x, y, st):
    """state in words at the header's right end, stage 5 types (called at the end of state_words)"""
    p.gate = "%sFSELT = 5" % D
    for txt, cond, col in (("TRIPPED", "QS_Tripped", "#FFFF9C94"), ("FAULT", "QS_Fault AND NOT %sQS_Tripped" % D, "#FFFF9C94"),
                           ("Stopping", "QS_Stopping AND NOT %sQS_Fault AND NOT %sQS_Tripped" % (D, D), WHITE),
                           ("Running", "QS_Running AND NOT %sQS_Stopping AND NOT %sQS_Fault AND NOT %sQS_Tripped" % (D, D, D), WHITE),
                           ("Starting", "QS_RunCmd AND NOT %sQS_Running" % D, WHITE),
                           ("Stopped", "QS_V1 = 0 AND NOT %sQS_Fault AND NOT %sQS_Tripped" % (D, D), "#FFC9D1D9")):
        p.t(x + FW - 196, y + 40, 180, 22, txt, size=17, weight=700, color=col, align="Right", visible=D + cond)
    p.gate = "%sFSELT = 6" % D
    p.t(x + FW - 196, y + 40, 180, 22, "FAULT", size=17, weight=700, color="#FFFF9C94", align="Right", visible=D + "QZ_Fault")
    vis = "NOT %sQZ_Fault" % D                       # otherwise the position (feedback) in numbers
    p.v(x + FW - 196, y + 38, 150, 26, "QZ_Pos", size=22, color=WHITE, visible=vis)
    p.t(x + FW - 42, y + 44, 30, 18, "%", size=14, color="#FFC9D1D9", visible=vis)
    p.gate = "%sFSELT = 7" % D
    bad = "%sQQ_FlowBad AND NOT %sQQ_Sim" % (D, D)  # as the alarm: Sim ignores the input's quality
    p.v(x + FW - 196, y + 38, 150, 26, "QQ_TotalDay", size=22, color=WHITE, visible="NOT (%s)" % bad)
    p.t(x + FW - 196, y + 40, 180, 22, "BAD INPUT", size=17, weight=700, color="#FFFF9C94", align="Right", visible=bad)
    p.gate = None


def bars(p, x, y, items, st):
    """big values side by side over thin bars 0..100 (the PID faceplate's form)"""
    for i, (lab, var) in enumerate(items):
        bx = x + i * 126
        p.t(bx, y, 100, 14, lab, size=10, weight=700, color=DIM)
        p.v(bx, y + 14, 90, 34, var, size=26, align="Left")
        p.t(bx + 92, y + 26, 20, 18, "%", size=12, color=DIM)
    cols = ("#FFE0702A", "#FF1F5FD0", STYLE[st]["equip"])
    for i, (lab, var) in enumerate(items):
        p.r(x, y + 56 + i * 12, FW - 32, 8, fill="#FFE6EAEE", line=NONE, lw=0, radius=2)
        p.r(x, y + 56 + i * 12, FW - 32, 8, fill=cols[i], line=NONE, lw=0, radius=2, grow=(D + var, 0, 100))
    return y + 56 + len(items) * 12 + 8


def fp_vsd(p, cfg, x, y, st):
    """LibMotorVsd: fp_motor with a speed block on the operation tab and the speed parameters on the alarm tab"""
    L, j0 = "S", y + 146
    tab = lambda j: "%sFSELT = 5 AND %sFTAB = %d" % (D, D, j)
    # ---- operation ----
    p.gate = tab(0)
    p.t(x + 16, j0, 200, 14, "MODE", size=10, weight=700, color=DIM)
    modes(p, x + 16, j0 + 18, FW - 32, L, [(0, "Off"), (1, "Man"), (2, "Auto")], st)
    p.r(x + 16, j0 + 18, FW - 32, 32, fill=AMBER, line=AMBER, visible=D + "QS_Mode = 3")
    p.t(x + 16, j0 + 26, FW - 32, 16, "LOCAL · operated at the motor", size=13, weight=700, color=WHITE, align="Center",
        visible=D + "QS_Mode = 3")
    p.b(x + 16, j0 + 60, 120, 36, "Start", write=(D + "FCMD", "1"), size=15)
    p.b(x + 144, j0 + 60, 120, 36, "Stop", write=(D + "FCMD", "2"), size=15)
    p.r(x + 16, j0 + 60, 248, 36, fill="#C8EEF1F4", line=NONE, lw=0, visible=D + "QS_Mode <> 1")
    p.t(x + 16, j0 + 70, 248, 16, "Man only", size=11, color=DIM, align="Center", visible=D + "QS_Mode <> 1")
    p.t(x + 280, j0 + 60, 110, 14, "start limit", size=10, color=DIM)
    p.t(x + 280, j0 + 74, 110, 18, "start inhibited", size=13, weight=700, color=AMBER, visible=D + "QS_StartInh")
    p.v(x + 280, j0 + 92, 50, 16, "QS_StartWait", fmt="fixed0", size=12, align="Left", visible=D + "QS_StartInh")
    p.t(x + 334, j0 + 92, 50, 16, "s left", size=11, color=DIM, visible=D + "QS_StartInh")
    yy = bars(p, x + 16, j0 + 106, [("SPEED REF", "QS_SpdRef"), ("FEEDBACK", "QS_Spd"), ("SET", "QS_SpdSp")], st)
    setter(p, x + 16, yy, "Speed (Man, Local)", "QS_OpSpd", 1, "%", big=10, lw=118, vw=50)
    p.r(x + 12, yy - 4, FW - 24, 32, fill=STYLE[st]["card"], line=NONE, lw=0, visible=D + "QS_Mode = 2")
    p.t(x + 16, yy + 4, FW - 32, 16, "Speed: from the program (Auto)", size=11, color=DIM, align="Center", visible=D + "QS_Mode = 2")
    yy += 34
    rows = [("Auto request", "QS_AutoCmd", "on"), ("Run command", "QS_RunCmd", "on"), ("Drive run (Out)", "QS_Out", "on"),
            ("Running feedback", "QS_Running", "on"), ("At speed", "QS_AtSpeed", "on"), ("Ramp stop", "QS_Stopping", "state"),
            ("Drive ready", "QS_DrvReady", "good"), ("Drive healthy", "QS_DrvOk", "good"),
            ("Motor protection OK", "QS_OvlOk", "good"), ("Remote (not local)", "QS_LocRem", "on"),
            ("Interlocked", "QS_IlkAct", "state")]
    for i, (lab, var, kind) in enumerate(rows):            # two columns
        cx, cy = x + 16 + (i % 2) * 190, yy + (i // 2) * 22
        lamp(p, cx, cy + 2, var, kind, st)
        p.t(cx + 22, cy, 165, 18, lab, size=12)
    yy += (len(rows) + 1) // 2 * 22 + 6
    lamp(p, x + 16, yy + 2, "QS_Tripped", "bad", st)
    p.t(x + 38, yy, 200, 18, "Safety trip (latched)", size=13)
    yy += 24
    lamp(p, x + 16, yy + 2, "QS_Fault", "bad", st)
    p.t(x + 38, yy, 100, 18, "Fault", size=13)
    for code, txt in ((1, "no feedback after start"), (2, "feedback after stop"), (3, "feedback lost"),
                      (4, "motor protection"), (5, "drive fault"), (6, "speed deviation")):
        p.t(x + 100, yy, 260, 18, "%d · %s" % (code, txt), size=13, weight=700, color=RED,
            visible="%sQS_Fault AND %sQS_FaultCode = %d" % (D, D, code))
    yy += 32
    p.b(x + 16, yy, 120, 34, "Reset", write=(D + "FCMD", "3"), size=13)
    p.b(x + 144, yy, 120, 34, "Ack", write=(D + "FCMD", "4"), size=13)
    p.t(x + 274, yy + 8, 120, 18, "unacknowledged", size=11, weight=700, color=INK, visible=D + "QS_Unack")
    yy += 46
    p.t(x + 16, yy + 6, 150, 16, "Simulation (Sim)", size=12, color=DIM)
    toggle(p, x + 170, yy, "QS_Sim", st)
    # ---- interlocks ----
    p.gate = tab(1)
    fo = {"SafIlk%d" % i: i for i in range(1, 5)}
    fo.update({"PrcIlk%d" % i: i + 4 for i in range(1, 5)})
    ilk_rows(p, cfg, x + 16, j0, "LibMotorVsd",
             [("Safety interlocks (latch a trip)", ["SafIlk1", "SafIlk2", "SafIlk3", "SafIlk4"]),
              ("Process interlocks (stop in Man / Auto)", ["PrcIlk1", "PrcIlk2", "PrcIlk3", "PrcIlk4"]),
              ("Start permissives (block a start)", ["Perm1", "Perm2", "Perm3", "Perm4"])], L, st, fo)
    # ---- alarms and speed parameters ----
    p.gate = tab(2)
    yy = alarm_rows(p, x + 16, j0, "LibMotorVsd", L, st)
    p.b(x + 16, yy + 4, 120, 30, "Ack", write=(D + "FCMD", "4"), size=13)
    p.t(x + 150, yy + 10, 200, 18, "unacknowledged", size=11, weight=700, color=INK, visible=D + "QS_Unack")
    yy += 44
    p.t(x + 16, yy, 300, 14, "FEEDBACK SUPERVISION", size=10, weight=700, color=DIM)
    setter(p, x + 16, yy + 18, "at start and stop", "QS_FbTime", 1, "s")
    setter(p, x + 16, yy + 46, "lost while running", "QS_FbLoss", 1, "s")
    yy += 80
    p.t(x + 16, yy, 300, 14, "SPEED", size=10, weight=700, color=DIM)
    for i, (lab, var, step, unit) in enumerate((("Minimum", "QS_SpdMin", 1, "%"), ("Maximum", "QS_SpdMax", 1, "%"),
                                                ("Ramp up", "QS_RampUp", 1, "%/s"), ("Ramp down", "QS_RampDn", 1, "%/s"),
                                                ("Deviation limit", "QS_SpdDevLim", 1, "%"),
                                                ("Deviation time", "QS_SpdDevTime", 1, "s"),
                                                ("At-speed band", "QS_AtSpdBand", 1, "%"))):
        setter(p, x + 16, yy + 18 + i * 28, lab, var, step, unit)
    yy += 18 + 7 * 28 + 4
    p.t(x + 16, yy + 6, 150, 16, "Stop", size=12, color=DIM)
    toggle(p, x + 170, yy, "QS_RampStop", st, off="Coast", on="Ramp", w=130, on_col=STYLE[st]["head"])
    p.t(x + 16, yy + 34, FW - 32, 16, "a parameter is out of range and was limited (ParLim)", size=11,
        color=AMBER, visible=D + "QS_ParLim")
    # ---- maintenance: fp_motor's tab 3 with QS_ ----
    p.gate = tab(3)
    yy = j0
    p.t(x + 170, yy, 90, 14, "TOTAL", size=10, weight=700, color=DIM, align="Right")
    p.t(x + 270, yy, 110, 14, "SINCE SERVICE", size=10, weight=700, color=DIM, align="Right")
    p.t(x + 16, yy + 20, 150, 18, "Run hours", size=13)
    p.v(x + 170, yy + 18, 90, 20, "QS_RunHrs", fmt="fixed2", size=15)
    p.v(x + 270, yy + 18, 110, 20, "QS_RunHrsSvc", fmt="fixed2", size=15)
    p.t(x + 16, yy + 46, 150, 18, "Starts", size=13)
    p.v(x + 170, yy + 44, 90, 20, "QS_Starts", fmt=None, size=15)
    p.v(x + 270, yy + 44, 110, 20, "QS_StartsSvc", fmt=None, size=15)
    yy += 80
    setter(p, x + 16, yy, "Interval, hours", "QS_MaintHrs", 100, "h", fmt="fixed0", lw=130)
    setter(p, x + 16, yy + 30, "Interval, starts", "QS_MaintStarts", 100, "", fmt=None, lw=130)
    yy += 66
    lamp(p, x + 16, yy + 2, "QS_MaintDue", "state", st)
    p.t(x + 38, yy, 200, 18, "Maintenance due", size=13)
    p.r(x + 260, yy - 2, 40, 20, fill=NE107_MNT, line=NE107_MNT, radius=3, visible=D + "QS_MaintDue")
    p.t(x + 260, yy + 1, 40, 14, "MNT", size=11, weight=700, color=WHITE, align="Center", visible=D + "QS_MaintDue")
    yy += 30
    p.b(x + 16, yy, 180, 34, "Service done", write=(D + "FCMD", "5"), size=13)
    p.t(x + 206, yy + 2, 190, 30, "resets the since-service counters only", size=11, color=DIM)
    yy += 56
    p.t(x + 16, yy, 300, 14, "START LIMIT (MOTOR HEATING)", size=10, weight=700, color=DIM)
    setter(p, x + 16, yy + 20, "Starts per window", "QS_MaxStarts", 1, "", fmt=None, lw=130)
    setter(p, x + 16, yy + 50, "Window", "QS_StartWin", 60, "s", fmt="fixed0", lw=130)
    lamp(p, x + 16, yy + 84, "QS_StartInh", "state", st)
    p.t(x + 38, yy + 82, 150, 18, "Start inhibited", size=13)
    p.t(x + 200, yy + 82, 60, 18, "wait", size=12, color=DIM)
    p.v(x + 236, yy + 80, 60, 20, "QS_StartWait", fmt="fixed0", size=14)
    p.t(x + 300, yy + 82, 20, 18, "s", size=12, color=DIM)
    p.gate = None


def fp_valvepos(p, cfg, x, y, st):
    """LibValvePos: fp_valve with the position block instead of Open / Close"""
    L, j0 = "Z", y + 146
    tab = lambda j: "%sFSELT = 6 AND %sFTAB = %d" % (D, D, j)
    p.gate = tab(0)
    p.t(x + 16, j0, 200, 14, "MODE", size=10, weight=700, color=DIM)
    modes(p, x + 16, j0 + 18, FW - 32, L, [(1, "Man"), (2, "Auto")], st)
    yy = bars(p, x + 16, j0 + 64, [("POSITION REF", "QZ_PosRef"), ("FEEDBACK", "QZ_Pos"), ("AUTO SET", "QZ_AutoPos")], st)
    setter(p, x + 16, yy, "Position (Man)", "QZ_OpPos", 1, "%", big=10, lw=118, vw=50)
    p.r(x + 12, yy - 4, FW - 24, 32, fill=STYLE[st]["card"], line=NONE, lw=0, visible=D + "QZ_Mode <> 1")
    p.t(x + 16, yy + 4, FW - 32, 16, "Position by hand: in Man only", size=11, color=DIM, align="Center", visible=D + "QZ_Mode <> 1")
    yy += 38
    p.t(x + 16, yy, 120, 18, "Fail position", size=12, color=DIM)
    p.v(x + 140, yy - 1, 50, 20, "QZ_FailPos", fmt="fixed0", size=13)
    p.t(x + 194, yy, 20, 18, "%", size=12, color=DIM)
    p.t(x + 230, yy, 90, 18, "deviation", size=12, color=DIM)
    p.v(x + 310, yy - 1, 50, 20, "QZ_PosDev", size=13)
    p.t(x + 364, yy, 20, 18, "%", size=12, color=DIM)
    yy += 26
    p.t(x + 16, yy, 120, 18, "To positioner", size=12, color=DIM)
    p.v(x + 140, yy - 1, 50, 20, "QZ_Out", fmt="fixed1", size=13)
    p.t(x + 194, yy, 20, 18, "%", size=12, color=DIM)
    p.t(x + 230, yy, 160, 18, "Sim: held at fail pos.", size=11, color=DIM, visible=D + "QZ_Sim")
    yy += 30
    for lab, var, kind in (("Open (feedback)", "QZ_Opened", "on"), ("Closed (feedback)", "QZ_Closed", "on"),
                           ("Between the end positions", "QZ_Travel", "state"), ("Interlocked", "QZ_IlkAct", "state"),
                           ("Not following Auto (Track)", "QZ_Track", "state"), ("Fault (latched)", "QZ_Fault", "bad")):
        lamp(p, x + 16, yy + 2, var, kind, st)
        p.t(x + 38, yy, 200, 18, lab, size=13)
        yy += 24
    for code, txt in ((1, "position deviation"), (2, "feedback out of range")):
        p.t(x + 160, yy - 24, 230, 18, "%d · %s" % (code, txt), size=13, weight=700, color=RED,
            visible="%sQZ_Fault AND %sQZ_FaultCode = %d" % (D, D, code))
    yy += 16
    p.b(x + 16, yy, 120, 34, "Reset", write=(D + "FCMD", "3"), size=13)
    p.b(x + 144, yy, 120, 34, "Ack", write=(D + "FCMD", "4"), size=13)
    p.t(x + 274, yy + 8, 120, 18, "unacknowledged", size=11, weight=700, color=INK, visible=D + "QZ_Unack")
    yy += 50
    p.t(x + 16, yy + 6, 150, 16, "Simulation (Sim)", size=12, color=DIM)
    toggle(p, x + 170, yy, "QZ_Sim", st)
    p.gate = tab(1)
    ilk_rows(p, cfg, x + 16, j0, "LibValvePos", [("Interlocks to the fail position", ["Ilk1", "Ilk2", "Ilk3", "Ilk4"])],
             L, st, {"Ilk%d" % i: i for i in range(1, 5)})
    p.gate = tab(2)
    yy = alarm_rows(p, x + 16, j0, "LibValvePos", L, st)
    p.b(x + 16, yy + 6, 120, 32, "Ack", write=(D + "FCMD", "4"), size=13)
    yy += 56
    p.t(x + 16, yy, 300, 14, "POSITION SUPERVISION", size=10, weight=700, color=DIM)
    setter(p, x + 16, yy + 20, "Deviation limit", "QZ_DevLim", 1, "%")
    setter(p, x + 16, yy + 50, "Deviation time", "QZ_DevTime", 1, "s")
    yy += 90
    p.t(x + 16, yy, 300, 14, "MOVEMENT AND SIMULATION", size=10, weight=700, color=DIM)
    setter(p, x + 16, yy + 20, "Rate limit (0 = none)", "QZ_PosRate", 1, "%/s")
    setter(p, x + 16, yy + 50, "Simulated lag", "QZ_SimLag", 1, "s")
    yy += 90
    p.t(x + 16, yy, 300, 14, "END POSITIONS FROM THE FEEDBACK", size=10, weight=700, color=DIM)
    setter(p, x + 16, yy + 20, "Open at or above", "QZ_OpenLim", 1, "%")
    setter(p, x + 16, yy + 50, "Closed at or below", "QZ_CloseLim", 1, "%")
    p.t(x + 16, yy + 84, FW - 32, 16, "a parameter is out of range and was limited (ParLim)", size=11,
        color=AMBER, visible=D + "QZ_ParLim")
    p.gate = None


def fp_total(p, cfg, x, y, st):
    """LibTotal: day / batch total (resettable), grand total, flow; Run / Hold; reset of the day total; settings tab"""
    L, j0 = "Q", y + 146
    tab = lambda j: "%sFSELT = 7 AND %sFTAB = %d" % (D, D, j)
    units = lambda xx, yy, w, h, size: [p.t(xx, yy, w, h, d.get("unit", ""), size=size, color=DIM,
                                            visible="%sFSEL = %d" % (D, d["k"]))
                                        for d in cfg["devices"] if d["type"] == "LibTotal"]
    p.gate = tab(0)
    p.t(x + 16, j0, 300, 14, "TOTAL OF THE DAY / BATCH", size=10, weight=700, color=DIM)
    p.v(x + 16, j0 + 16, 220, 44, "QQ_TotalDay", fmt="fixed1", size=36, align="Left")
    units(x + 244, j0 + 32, 80, 22, 16)
    yy = j0 + 76
    for lab, var, fmt in (("Grand total (never reset)", "QQ_Total", "fixed1"),
                          ("Previous day / batch (last reset)", "QQ_TotalPrev", "fixed1"),
                          ("Roll-overs of the grand total", "QQ_Rolls", None),
                          ("Flow counted now", "QQ_FlowAct", "fixed2"),
                          ("Preset (0 = none)", "QQ_Preset", "fixed1")):
        p.t(x + 16, yy, 230, 18, lab, size=13, color=DIM)
        p.v(x + 250, yy - 1, 110, 20, var, fmt=fmt, size=14)
        yy += 26
    yy += 6
    for lab, var, kind in (("Adding", "QQ_Adding", "on"), ("Preset reached (Done)", "QQ_Done", "state"),
                           ("Flow input bad", "QQ_FlowBad", "bad"), ("Substitute flow in use", "QQ_Subst", "state")):
        lamp(p, x + 16, yy + 2, var, kind, st)
        p.t(x + 38, yy, 220, 18, lab, size=13)
        yy += 24
    lamp_if(p, x + 16, yy + 2, "QQ_Sim", BLUE, st)
    p.t(x + 38, yy, 220, 18, "Simulated (SimFlow counted)", size=13)
    yy += 24
    lamp_if(p, x + 16, yy + 2, "(NOT %sQQ_Run)" % D, AMBER, st)
    p.t(x + 38, yy, 220, 18, "Held (Run off)", size=13)
    yy += 34
    p.t(x + 16, yy + 6, 150, 16, "Totalising", size=12, color=DIM)
    toggle(p, x + 170, yy, "QQ_Run", st, off="Hold", on="Run", w=130, on_col=STYLE[st]["head"])
    yy += 44
    p.b(x + 16, yy, 180, 34, "Reset day total", write=(D + "FCMD", "3"), size=13)
    p.b(x + 204, yy, 120, 34, "Ack", write=(D + "FCMD", "4"), size=13)
    p.t(x + 16, yy + 40, FW - 32, 16, "reset: the day / batch total becomes the previous one and starts from 0;",
        size=11, color=DIM)
    p.t(x + 16, yy + 56, FW - 32, 16, "the grand total is never reset", size=11, color=DIM)
    p.t(x + 16, yy + 76, 200, 18, "unacknowledged", size=11, weight=700, color=INK, visible=D + "QQ_Unack")
    # ---- settings ----
    p.gate = tab(1)
    yy = j0
    p.t(x + 16, yy, 300, 14, "TOTALISING", size=10, weight=700, color=DIM)
    setter(p, x + 16, yy + 20, "Time base", "QQ_TimeBase", 1, "s", big=60, lw=118, vw=50)
    p.t(x + 16, yy + 48, FW - 32, 14, "s per time unit of the flow: 1 per second, 60 per minute, 3600 per hour",
        size=10, color=DIM)
    # cut-off: a page button steps whole numbers only (a step of 0.1 on a REAL is refused), so fixed values
    p.t(x + 16, yy + 74, 84, 18, "Cut-off", size=12, color=DIM)
    p.v(x + 104, yy + 73, 50, 18, "QQ_Cutoff", fmt="fixed2", size=14)
    for i, val in enumerate(("0", "0.05", "0.1", "0.5", "1")):
        p.b(x + 166 + i * 44, yy + 70, 42, 24, val, write=(D + "QQ_Cutoff", val if "." in val else val + ".0"), size=11)
    setter(p, x + 16, yy + 100, "Preset", "QQ_Preset", 10, "", big=100, lw=118, vw=50)
    setter(p, x + 16, yy + 130, "Units per pulse", "QQ_PulseQty", 1, "", big=10, lw=118, vw=50)
    yy += 170
    p.t(x + 16, yy, 300, 14, "BAD INPUT", size=10, weight=700, color=DIM)
    p.b(x + 16, yy + 18, 150, 28, "add nothing", write=(D + "QQ_BadMode", "0"), size=11)
    p.b(x + 166, yy + 18, 150, 28, "add the substitute", write=(D + "QQ_BadMode", "1"), size=11)
    for i, txt in enumerate(("add nothing", "add the substitute")):
        on = "%sQQ_BadMode = %d" % (D, i)
        p.r(x + 16 + i * 150, yy + 18, 150, 28, fill=SLATE, line=SLATE, visible=on)
        p.t(x + 16 + i * 150, yy + 24, 150, 16, txt, size=11, weight=700, color=WHITE, align="Center", visible=on)
    setter(p, x + 16, yy + 56, "Substitute flow", "QQ_SubstVal", 1, "", big=10, lw=118, vw=50)
    yy += 96
    p.t(x + 16, yy, 300, 14, "SIMULATION", size=10, weight=700, color=DIM)
    p.t(x + 16, yy + 24, 150, 16, "Simulation (Sim)", size=12, color=DIM)
    toggle(p, x + 170, yy + 18, "QQ_Sim", st)
    setter(p, x + 16, yy + 52, "Simulated flow", "QQ_SimFlow", 1, "", big=10, lw=118, vw=50)
    yy += 92
    p.t(x + 16, yy, 120, 18, "Roll-over at", size=12, color=DIM)
    p.v(x + 140, yy - 1, 120, 20, "QQ_RollOver", fmt=None, size=13)
    units(x + 264, yy, 40, 18, 12)
    yy += 24
    p.t(x + 16, yy, 120, 18, "Pulses given", size=12, color=DIM)
    p.v(x + 140, yy - 1, 120, 20, "QQ_Pulses", fmt=None, size=13)
    yy += 34
    p.t(x + 16, yy, 300, 14, "ALARM", size=10, weight=700, color=DIM)
    yy = alarm_rows(p, x + 16, yy + 20, "LibTotal", L, st)
    p.t(x + 16, yy + 6, FW - 32, 16, "a parameter is out of range and was limited (ParLim)", size=11,
        color=AMBER, visible=D + "QQ_ParLim")
    p.gate = None


def faceplate(p, cfg, x, y, st):
    p.r(x, y, FW, FH, fill=CARD, line=LINE, radius=12, visible="%sFSEL = 0" % D)
    p.t(x, y + 380, FW, 22, "Click a symbol or a device", size=15, color=DIM, align="Center", visible="%sFSEL = 0" % D)
    fp_frame(p, cfg, x, y, st)
    state_words(p, x, y, st)
    fp_motor(p, cfg, x, y, st)
    fp_valve(p, cfg, x, y, st)
    fp_analog(p, cfg, x, y, st)
    fp_pid(p, cfg, x, y, st)
    fp_vsd(p, cfg, x, y, st)
    fp_valvepos(p, cfg, x, y, st)
    fp_total(p, cfg, x, y, st)


# ------------------------------------------------------------------------------------------------ page parts
def banner(p, cfg, title, st=1):
    on = "#FF2EA043" if st == 2 else "#FF8F969E"       # style 1: no green for a normal state, the active half is grey
    p.r(0, 0, W, 72, fill=SLATE, line=SLATE, lw=0)
    p.t(20, 8, 520, 30, cfg["title"], size=22, weight=700, color=WHITE)
    sub = "#FFB9C4CE"
    p.t(20, 42, 520, 18, "%s · library %s %s · %d devices from devices.json" % (title, cfg["library"], cfg["version"],
                                                                                len(cfg["devices"])), size=12, color=sub)
    p.t(560, 8, 120, 14, "PLANT RUN", size=10, weight=700, color=sub)
    toggle(p, 560, 26, "RUN", 2, off="Stop", on="Run", w=130, on_col=on)
    p.t(710, 8, 120, 14, "FEED SUPPLY", size=10, weight=700, color=sub)
    toggle(p, 710, 26, "SupplyOk", 2, off="Lost", on="OK", w=110, on_col=on)
    p.t(850, 8, 120, 14, "ALARMS", size=10, weight=700, color=sub)
    p.r(850, 26, 46, 30, fill="#FF3A4856", line="#FF3A4856", radius=6, fill_by=(D + "N_ALM", [(0, "#FF3A4856"), (1, RED)]))
    p.v(850, 31, 46, 20, "N_ALM", fmt=None, size=16, color=WHITE, align="Center")
    p.r(902, 26, 46, 30, fill="#FF3A4856", line="#FF3A4856", radius=6, visible="NOT %sBLINK OR %sN_UNACK = 0" % (D, D))
    p.r(902, 26, 46, 30, fill=AMBER, line=AMBER, radius=6, visible="%sBLINK AND %sN_UNACK > 0" % (D, D))
    p.v(902, 31, 46, 20, "N_UNACK", fmt=None, size=16, color=WHITE, align="Center")
    p.t(850, 58, 110, 12, "active · unack", size=9, color=sub)
    p.b(958, 26, 70, 30, "Ack all", write=(D + "ACK_ALL", "TRUE"), size=12)
    for i, name in enumerate(("Overview", "Overview2", "Styles")):
        p.b(1180 + i * 136, 22, 128, 36, {"Overview": "1  High perf.", "Overview2": "2  Traditional",
                                          "Styles": "Side by side"}[name], page=name, size=12)


def device_list(p, cfg, x, y, w, h, st):
    p.card(x, y, w, h, "Devices")
    yy = y + 36
    pitch = min(48, (h - 44) // len(cfg["devices"]))   # 48 up to 9 devices; 31 for the 15 of stage 5 (no text line)
    for d in cfg["devices"]:
        t, k = d["tag"], d["k"]
        p.r(x + 8, yy - 3, w - 16, pitch - 4, fill="#FFE3F1F1", line="#FF0F8B8D", lw=1.5, radius=6, visible="%sFSEL = %d" % (D, k))
        if st == 1:                                  # style 1: no colour in the normal state, as the symbols
            S = STYLE[1]
            p.e(x + 18, yy + 4, 14, 14, fill=S["bg"], line=S["equip"], lw=1.5,
                fill_by=(D + t + "_V1", [(0, S["bg"]), (1, S["equip"]), (2, S["mid"])]))
        else:
            p.e(x + 18, yy + 4, 14, 14, fill=V2_COL[0][1], line=INK, lw=1, fill_by=(D + t + "_V2", V2_COL))
        p.t(x + 40, yy, 80, 18, t, size=14, weight=700)
        if pitch >= 44:
            p.t(x + 40, yy + 19, w - 60, 16, d.get("desc", ""), size=11, color=DIM)
        markers(p, x + 120, yy + 1, t, d["type"])
        for prio, col in PRIO_COL.items():
            p.r(x + w - 40, yy + 2, 22, 16, fill=col, line=col, radius=3,
                visible="%s%s_AP = %d AND (NOT %s%s_AU OR %sBLINK)" % (D, t, prio, D, t, D))
        p.click(x + 8, yy - 3, w - 16, pitch - 4, k)
        yy += pitch
    assert yy <= y + h, yy


def alarm_strip(p, cfg, x, y, w, h):
    p.card(x, y, w, h, "Alarms · high first, then medium, low · flashing = not acknowledged")
    p.b(x + w - 100, y + 6, 88, 26, "Ack all", write=(D + "ACK_ALL", "TRUE"), size=12)
    K = G.kinds()
    for s in range(1, G.NSLOT + 1):
        yy = y + 36 + (s - 1) * 22
        on = "%sSL%dD > 0" % (D, s)
        p.r(x + 16, yy + 2, 60, 16, fill=NONE, line=NONE, lw=0, radius=3,
            fill_by=(D + "SL%dP" % s, [(0, NONE), (1, YEL), (2, AMBER), (3, RED)]),
            visible="%s AND (NOT %sSL%dU OR %sBLINK)" % (on, D, s, D))
        for prio, word in ((3, "HIGH"), (2, "MED"), (1, "LOW")):
            p.t(x + 16, yy + 3, 60, 14, word, size=10, weight=700, color=INK, align="Center",
                visible="%sSL%dP = %d" % (D, s, prio))
        for d in cfg["devices"]:
            p.t(x + 90, yy + 1, 80, 18, d["tag"], size=13, weight=700, visible="%sSL%dD = %d" % (D, s, d["k"]))
            p.t(x + 160, yy + 2, 280, 16, d.get("desc", ""), size=11, color=DIM, visible="%sSL%dD = %d" % (D, s, d["k"]))
        for j, (kind, prio, text) in enumerate(K, start=1):
            p.t(x + 450, yy + 1, 260, 18, text, size=13, visible="%sSL%dK = %d" % (D, s, j))
        p.t(x + 720, yy + 2, 90, 16, "active", size=11, weight=700, color=INK, visible="%s AND %sSL%dA" % (on, D, s))
        p.t(x + 720, yy + 2, 90, 16, "cleared", size=11, color=DIM, visible="%s AND NOT %sSL%dA" % (on, D, s))
        p.t(x + 810, yy + 2, 120, 16, "not acknowledged", size=11, weight=700, color=INK, visible="%s AND %sSL%dU" % (on, D, s))
    p.t(x + 16, y + h - 18, 600, 14, "only the first %d shown; the alarm table of every device is in its faceplate" % G.NSLOT,
        size=10, color=DIM)


def hooks(p, cfg, x, y, w, h):
    p.card(x, y, w, h, "Plant model T01 · test hooks (bench without I/O)")
    items = [("HkFbBlk", "P01 feedback blocked"), ("HkFbStk", "P01 feedback stuck"), ("HkOvl", "P01 overload"),
             ("HkXvStk", "XV01 stem stuck"), ("HkLshh", "LSHH01 trips"), ("HkWire", "LT01 wire break")]
    for i, (var, lab) in enumerate(items):
        bx = x + 16 + (i % 3) * 300
        by = y + 34 + (i // 3) * 32
        p.t(bx, by + 6, 160, 16, lab, size=12)
        toggle(p, bx + 160, by, "T01_" + var, 2, off="no", on="yes", w=100, on_col=RED)
    p.t(x + 920, y + 40, 120, 16, "Tank level", size=12, color=DIM)
    p.b(x + 920, y + 60, 60, 28, "Empty", write=(D + "T01_Lvl", "0.0"), size=12)
    p.b(x + 984, y + 60, 60, 28, "50 %", write=(D + "T01_Lvl", "1.0"), size=12)
    p.b(x + 1048, y + 60, 60, 28, "85 %", write=(D + "T01_Lvl", "1.7"), size=12)


def overview(cfg, name, st):
    p = P(name)
    banner(p, cfg, "Overview, style " + STYLE[st]["name"], st)
    mimic(p, cfg, 16, 84, st)
    device_list(p, cfg, 812, 84, 348, 520, st)
    alarm_strip(p, cfg, 16, 616, 1144, 190)
    hooks(p, cfg, 16, 812, 1144, 100)
    faceplate(p, cfg, 1176, 84, st)
    return p


def styles(cfg):
    p = P("Styles", h=1500)
    banner(p, cfg, "Both styles side by side")
    mimic(p, cfg, 16, 84, 1)
    mimic(p, cfg, 804, 84, 2)
    p.t(16, 606, 760, 16, "STYLE 1 · HIGH PERFORMANCE: grey, running / open filled, stopped / closed outline, travelling half;",
        size=11, color=DIM)
    p.t(16, 622, 760, 16, "colour only when abnormal (red / amber / yellow by priority, blue = simulated)", size=11, color=DIM)
    p.t(804, 606, 780, 16, "STYLE 2 · TRADITIONAL: running / open green, stopped / closed grey, fault red,", size=11, color=DIM)
    p.t(804, 622, 780, 16, "interlocked orange, manual yellow ring, simulated blue", size=11, color=DIM)
    p.b(16, 640, 220, 32, "Show P01 in both faceplates", write=(D + "FSEL", str({d["tag"]: d["k"] for d in cfg["devices"]}["P01"])), size=12)
    p.b(244, 640, 220, 32, "Show P02 in both faceplates", write=(D + "FSEL", str({d["tag"]: d["k"] for d in cfg["devices"]}["P02"])), size=12)
    faceplate(p, cfg, 196, 684, 1)
    faceplate(p, cfg, 984, 684, 2)
    return p


def pages():
    cfg = G.load()
    return [overview(cfg, "Overview", 1), overview(cfg, "Overview2", 2), styles(cfg)]
