"""Operator pages of the energy management / EV charging example (instance M, every variable flagged EHMI).

Pages (1280 x 800, the same top bar on each: page buttons, model clock, time-warp, alarm count):
    Flow   power flow: grid, PV, building, EV as drawn blocks around the main board, flow marks on the lines,
           peak forecast gauge, today's energy, cost and self-consumption, site alarms (start page)
    Park   the car park: 12 bays with a tile each (state, current bar against 16 A, phases in use, session kWh,
           departure countdown, class, alarm lamp), header card (available A per phase, EV kW, counts, strategy);
           a click on a bay opens the charger pop-up on the same page (ONE view for every charger, on M.P_*)
    Price  48 h of spot prices, coloured cheap / normal / expensive, negatives below the axis, planned EV kWh,
           shed hours, a now line
    Peak   forecast gauge with the limit line, the shedding ladder as a row of stage tiles, the month's peak

Page expressions hold only names, comparisons, + and -. Everything else is computed in the program: the variables
the pages need beyond what gen.py / gen_b.py write are listed in NEEDS below, with the ST that computes them.
STYLE picks the look of the price page's planned-EV overlay (1 thin bar in the price bar, 2 own strip below)."""
import json, os
from pxhmi import Page

STYLE = 1

HERE = os.path.dirname(os.path.abspath(__file__))
CH = json.load(open(os.path.join(HERE, "chargers.json")))["chargers"]
SITE = json.load(open(os.path.join(HERE, "site.json")))
LAD = SITE["ladder"]

W, H, TOP = 1280, 800, 56
NONE, WHITE = "#00FFFFFF", "#FFFFFFFF"
PAGE, CARD, LINE, INK, DIM, FAINT = "#FFEEF1F4", "#FFFFFFFF", "#FFD9DEE3", "#FF1E252B", "#FF66707A", "#FFB7BFC7"
SLATE, TEAL, TEAL_L, OK, OK_L, AMBER, AMBER_L, RED, RED_L = ("#FF263340", "#FF0F8B8D", "#FFD7EFEF", "#FF2E9E5B",
    "#FFE1F3E8", "#FFE09A1A", "#FFFBEFD8", "#FFD2453B", "#FFFBE3E1")
BLUE, BLUE_L, GREY, GREY_L, ORANGE = "#FF2F6FD0", "#FFDCE8F8", "#FF9AA4AE", "#FFE9EDF1", "#FFE0701A"
BAR, BAR_ACT, BAR_DIM, BTN = "#FF1F2A35", "#FF0F8B8D", "#FFAFBBC6", "#FFE3E8ED"
ASPHALT, BAYLINE, WALL = "#FFCDD3D9", "#FFFFFFFF", "#FF5B6672"
PIPE, DOT = "#FFC9D1D9", "#FF0F8B8D"
VEIL = "#B3263340"

# charger state 0..6 (FB_CHARGER): word and colour
CH_ST = [(0, "Available", GREY), (1, "Waiting", BLUE), (2, "Charging", OK), (3, "Paused", AMBER),
         (4, "Full", TEAL), (5, "Fault", RED), (6, "Comms lost", RED)]
SMODE = [(0, "no plan"), (1, "charging at once"), (2, "planned in cheap hours"), (3, "at risk: charging at once"),
         (4, "cheap hours only"), (5, "plan done")]
CLASSES = [(1, "Fleet"), (2, "Normal"), (3, "Surplus")]
PK_ST = [(0, "On", OK, CARD), (1, "Shed · min off", AMBER, AMBER_L), (2, "Shed", AMBER, AMBER_L),
         (3, "Back on (max off)", TEAL, TEAL_L), (4, "Min on time", BLUE, BLUE_L), (5, "Nothing to shed", GREY, GREY_L)]
PK_CNT = {1: "min left", 2: "min to forced on", 3: "min to hour end", 4: "min left"}
PRICE_COLS = [(0, "#FF8FA3B8"), (1, OK), (2, ORANGE)]           # PC<h>: 0 normal, 1 cheap, 2 expensive

NAV = [("Flow", "Power flow"), ("Park", "Car park"), ("Price", "Prices"), ("Peak", "Peak")]

# ------------------------------------------------------------------------------------------------------------
# Program variables the pages need that gen.py / gen_b.py do not write yet (all { EHMI }), and their ST.
NEEDS = r"""
FSEL : INT;            (* selected charger 1..N of the pop-up, 0 = closed; written by the bay buttons *)
P_ST, P_NPH, P_NPAUSE, P_SMODE, P_DEPHR, P_DEPMI : INT;
P_OFFER, P_ALLOC, P_CAP, P_G1, P_G2, P_G3, P_KWH, P_SOC, P_DEPH, P_SCOSTE, P_PLANCE : REAL;
P_SINGLE, P_RISK, P_ALC, P_ALF, P_PAUSE, P_PVACT, P_DEPTOM : BOOL;
P_CLS, P_PVMODE : INT;  P_REQKWH : REAL;      (* edited on the pop-up, written back to the charger *)
P_DEPCMD : INT;        (* pop-up command: 1 departure +1 h, 2 -1 h, 3 none; the program clears it *)
P_PL0 .. P_PL47 : REAL; (* the selected charger's planned kWh per hour, same index as PL<h> *)
(* gen.py, one CASE branch per charger i / CHxx, after the copies; xSel, xCls, xPv, xReq internal *)
IF FSEL <> xSel THEN xSel := FSEL; xNew := TRUE; ELSE xNew := FALSE; END_IF;
CASE FSEL OF
i:  IF NOT xNew THEN
        IF P_CLS <> xCls THEN CHxx_CLS := LIMIT(1, P_CLS, 3); END_IF;
        IF P_PVMODE <> xPv THEN CHxx_PVMODE := LIMIT(0, P_PVMODE, 2); END_IF;
        IF P_REQKWH <> xReq THEN CHxx_REQKWH := LIMIT(0.0, P_REQKWH, 100.0); END_IF;
        IF P_DEPCMD = 1 THEN
            IF CHxx_DEP < 0 THEN CHxx_DEP := CLKS - CLKS MOD 3600 + 3600; ELSE CHxx_DEP := CHxx_DEP + 3600; END_IF;
        ELSIF P_DEPCMD = 2 AND CHxx_DEP - 3600 > CLKS THEN CHxx_DEP := CHxx_DEP - 3600;
        ELSIF P_DEPCMD = 3 THEN CHxx_DEP := -1;
        END_IF;
    END_IF;
    P_ST := CHxx_ST; P_OFFER := CHxx_OFFER; P_ALLOC := CHxx_ALLOC; P_CAP := CHxx_CAP;
    P_G1 := CHxx_G1; P_G2 := CHxx_G2; P_G3 := CHxx_G3; P_NPH := CHxx_NPH; P_SINGLE := CHxx_SINGLE;
    P_KWH := CHxx_KWH; P_SOC := CHxx_SOC; P_NPAUSE := CHxx_NPAUSE; P_PAUSE := CHxx_PAUSE; P_SMODE := CHxx_SMODE;
    P_RISK := CHxx_RISK; P_ALC := CHxx_ALC; P_ALF := CHxx_ALF; P_PVACT := CHxx_PVACT; P_DEPH := CHxx_DEPH;
    P_SCOSTE := CHxx_SCOST / 100.0; P_PLANCE := CHxx_PLANC / 100.0;
    P_CLS := CHxx_CLS; P_PVMODE := CHxx_PVMODE; P_REQKWH := CHxx_REQKWH;
    P_DEPHR := TO_INT((CHxx_DEP MOD 86400) / 3600); P_DEPMI := TO_INT((CHxx_DEP MOD 3600) / 60);
    P_DEPTOM := CHxx_DEP >= 0 AND CHxx_DEP / 86400 > CLKS / 86400;
    P_PL<h> := aSPlan[(i - 1) * 48 + h + 1];      (* h = 0..47 *)
END_CASE;
P_DEPCMD := 0; xCls := P_CLS; xPv := P_PVMODE; xReq := P_REQKWH;

FL_GRID, FL_PV, FL_BLD, FL_EV : INT;   (* flow marks: phase 0..3, -1 = no flow (marks hidden) *)
FLG(KW := S_IMPKW); FL_GRID := FLG.Ph;  FLP(KW := S_PVKW); FL_PV := FLP.Ph;
FLB(KW := S_BLDKW); FL_BLD := FLB.Ph;   FLE(KW := S_EVKW); FL_EV := FLE.Ph;     (* every 100 ms task cycle *)
FUNCTION_BLOCK FB_FLOW  VAR_INPUT KW : REAL; END_VAR  VAR_OUTPUT Ph : INT; END_VAR  VAR acc : REAL; END_VAR
IF ABS(KW) < 0.5 THEN Ph := -1; acc := 0.0;
ELSE
    IF Ph < 0 THEN Ph := 0; END_IF;
    acc := acc + 0.1 * MIN(2.5, 0.4 + ABS(KW) / 40.0);   (* steps per wall second: 0.4 .. 2.5 by |kW| *)
    IF acc >= 1.0 THEN
        acc := acc - 1.0;
        IF KW > 0.0 THEN Ph := (Ph + 1) MOD 4; ELSE Ph := (Ph + 3) MOD 4; END_IF;   (* sign = direction *)
    END_IF;
END_IF;

PC0 .. PC47 : INT;     (* price class of hour h: 0 normal, 1 cheap, 2 expensive, by rank within its own day *)
IF SP.Version <> xPcVer THEN xPcVer := SP.Version;
    FOR hB := 0 TO 47 DO
        nB := 0; dB := (hB / 24) * 24;
        FOR jB := dB TO dB + 23 DO IF aKn[jB] AND aPr[jB] < aPr[hB] THEN nB := nB + 1; END_IF; END_FOR;
        IF NOT aKn[hB] THEN aPc[hB] := 0; ELSIF nB < 6 THEN aPc[hB] := 1;      (* cheap_rank 6 *)
        ELSIF nB >= 18 THEN aPc[hB] := 2; ELSE aPc[hB] := 0; END_IF;          (* exp_rank 19 *)
    END_FOR;
END_IF;
PC<h> := aPc[h];

SH0 .. SH23 : BOOL;    (* a ladder stage was shed during hour h of today *)
IF DAYP THEN FOR hB := 0 TO 23 DO aSh[hB] := FALSE; END_FOR; END_IF;
IF PK.Step > 0 THEN aSh[HOUR] := TRUE; END_IF;
SH<h> := aSh[h];

KP_COSTDE := KP_COSTD / 100.0;  KP_COSTME := KP_COSTM / 100.0;     (* REAL, EUR *)
PK_TREMM := PK_TREM / 60.0;     PK_TM<k> := PK_T<k> / 60.0;        (* REAL, minutes; k = 1..7 *)
KP_PEAKD := TO_INT(KP_PEAKS / 86400);  KP_PEAKH := TO_INT((KP_PEAKS MOD 86400) / 3600);
KP_PEAKMI := TO_INT((KP_PEAKS MOD 3600) / 60);                     (* INT: model day, hour, minute *)
AL_N : INT;            (* active alarms: site + chargers *)
AL_N := BOOL_TO_INT(MC_ALM) + BOOL_TO_INT(SP_ALMINV) + BOOL_TO_INT(SP_ALMTOM) + BOOL_TO_INT(PK_ALMNR)
        + BOOL_TO_INT(LM_IMBALM) + AL_CH;
AL_CH := (one term per charger) BOOL_TO_INT(CHxx_ALC OR CHxx_ALF) + ...;     (* INT *)
"""


# ------------------------------------------------------------------------------------------------------------
class P(Page):
    """Page with automatic ids; while gate is set every object shows only when the gate expression is TRUE."""

    def __init__(self, name):
        Page.__init__(self, name, W, H, fill=PAGE)
        self.n, self.gate = 0, None

    def id(self):
        self.n += 1
        return "o%d" % self.n

    def g(self, vis):
        if not self.gate:
            return vis
        return "(%s) AND (%s)" % (self.gate, vis) if vis else self.gate

    def t(self, x, y, w, h, text, size=13, color=INK, weight=400, align="Left", visible=None):
        self.text(self.id(), x, y, w, h, text, size=size, color=color, weight=weight, align=align, visible=self.g(visible))

    def v(self, x, y, w, h, expr, fmt="fixed1", size=13, color=INK, weight=700, align="Right", visible=None):
        self.value(self.id(), x, y, w, h, expr, fmt=fmt, size=size, color=color, weight=weight, align=align,
                   visible=self.g(visible))

    def r(self, x, y, w, h, fill, line=None, lw=0, radius=0, visible=None, fill_by=None, grow=None, axis="x"):
        self.rect(self.id(), x, y, w, h, fill=fill, line=line or fill, line_width=lw, radius=radius,
                  visible=self.g(visible), fill_by=fill_by, grow=grow, axis=axis)

    def e(self, x, y, w, h, fill, line=None, lw=0, visible=None, fill_by=None):
        self.ellipse(self.id(), x, y, w, h, fill=fill, line=line or fill, line_width=lw, visible=self.g(visible),
                     fill_by=fill_by)

    def pg(self, pts, fill, line=None, lw=1.5, fill_by=None, visible=None):
        self.poly(self.id(), pts, fill=fill, line=line or fill, line_width=lw, fill_by=fill_by, visible=self.g(visible))

    def b(self, x, y, w, h, text, write=None, step=None, page=None, size=13, visible=None, fill=BTN, lw=1):
        self.button(self.id(), x, y, w, h, text, write=write, step=step, page=page, size=size,
                    visible=self.g(visible), fill=fill, line_width=lw)

    def click(self, x, y, w, h, write=None, page=None, visible=None):
        self.b(x, y, w, h, " ", write=write, page=page, fill=NONE, lw=0, visible=visible)

    # ---- building blocks
    def card(self, x, y, w, h, title=None):
        self.r(x, y, w, h, fill=CARD, line=LINE, lw=1, radius=12)
        if title:
            self.t(x + 18, y + 12, w - 36, 18, title.upper(), size=11, weight=700, color=DIM)

    def cell(self, x, y, w, label, expr, unit, fmt="fixed1", size=24, color=INK, visible=None):
        """label above, large value right-aligned, the unit in its own text after it"""
        uw = int(len(unit) * 7.5) + 6 if unit else 0
        self.t(x, y, w, 16, label, size=11, color=DIM, visible=visible)
        self.v(x, y + 16, w - uw - 4, size + 8, expr, fmt=fmt, size=size, color=color, visible=visible)
        if unit:
            self.t(x + w - uw, y + 16 + size - 12, uw, 18, unit, size=13, color=DIM, visible=visible)

    def per_value(self, x, y, w, h, var, items, size=13, color=INK, weight=400, align="Left"):
        for n, text in items:
            self.t(x, y, w, max(h, size + 6), text, size=size, color=color, weight=weight, align=align,
                   visible="%s = %d" % (var, n))

    def lamp(self, x, y, d, expr, on=RED, off=FAINT):
        self.e(x, y, d, d, fill=off, line=LINE, lw=1, fill_by=(expr, [(0, off), (1, on)]))

    def seg(self, x, y, bw, h, var, options, size=13):
        """segmented switch: one button per value, the active one dark with white text"""
        for i, (val, label) in enumerate(options):
            bx = x + i * bw
            self.b(bx, y, bw, h, label, write=(var, str(val)), size=size)
            on = "%s = %d" % (var, val)
            self.r(bx, y, bw, h, fill=SLATE, visible=on)
            self.t(bx, y + (h - size - 6) / 2.0, bw, size + 6, label, size=size, weight=700, color=WHITE,
                   align="Center", visible=on)

    def hhmm(self, x, y, hvar, mvar, size, color, weight=700, visible=None):
        dw = size * 0.56
        bw = int(2 * dw + 3)
        self.v(x, y, bw, size + 8, hvar, fmt=None, size=size, color=color, weight=weight, visible=visible)
        cw = int(size * 0.35) + 2
        self.t(x + bw, y, cw, size + 8, ":", size=size, color=color, weight=weight, visible=visible)
        mx = x + bw + cw
        v10 = "%s < 10" % mvar
        v99 = "%s >= 10" % mvar
        both = lambda a: "(%s) AND (%s)" % (visible, a) if visible else a
        self.t(mx, y, int(dw + 2), size + 8, "0", size=size, color=color, weight=weight, visible=both(v10))
        self.v(mx + int(dw), y, bw, size + 8, mvar, fmt=None, size=size, color=color, weight=weight, align="Left",
               visible=both(v10))
        self.v(mx, y, bw, size + 8, mvar, fmt=None, size=size, color=color, weight=weight, align="Left",
               visible=both(v99))
        return mx + bw


def topbar(p, current):
    p.r(0, 0, W, TOP, fill=BAR)
    p.t(16, 16, 200, 26, "Energy & EV charging", size=18, weight=700, color=WHITE)
    x = 236
    for name, label in NAV:
        if name == current:
            p.r(x, 10, 112, 36, fill=BAR_ACT, radius=6)
            p.t(x, 18, 112, 20, label, size=13, weight=700, color=WHITE, align="Center")
        else:
            p.b(x, 10, 112, 36, label, page=name, size=13)
        x += 118
    # model clock (x 726..860)
    p.t(726, 6, 96, 16, "MODEL TIME  DAY", size=10, weight=700, color=BAR_DIM)
    p.v(822, 6, 40, 16, "M.DAYN", fmt=None, size=10, color=BAR_DIM, align="Left")
    p.hhmm(726, 22, "M.HOUR", "M.MINU", 24, WHITE)
    # time-warp (x 876..1080)
    p.t(876, 6, 90, 16, "TIME-WARP", size=10, weight=700, color=BAR_DIM)
    p.t(876, 25, 16, 26, "x", size=18, color=WHITE)
    p.v(890, 22, 50, 32, "M.WARP", fmt=None, size=24, color=WHITE, align="Left")
    for i, k in enumerate((1, 10, 60)):
        bx = 944 + i * 50
        p.b(bx, 12, 46, 34, "x%d" % k, write=("M.WARP", str(k)), size=13)
        on = "M.WARP = %d" % k
        p.r(bx, 12, 46, 34, fill=BAR_ACT, visible=on)
        p.t(bx, 20, 46, 20, "x%d" % k, size=13, weight=700, color=WHITE, align="Center", visible=on)
    # alarm count (x 1104..1270)
    p.e(1104, 15, 28, 28, fill="#FF56616D", line=WHITE, lw=1.5, fill_by=("M.AL_N", [(0, "#FF56616D"), (1, RED)]))
    p.v(1138, 13, 36, 32, "M.AL_N", fmt=None, size=24, color=WHITE, align="Left")
    p.t(1176, 14, 96, 16, "active alarms", size=11, color=BAR_DIM)
    p.t(1176, 31, 96, 16, "site + chargers", size=11, color=BAR_DIM)


# ------------------------------------------------------------------------------------------------ drawn icons
def icon_grid(p, x, y, c=SLATE):
    """a pylon: two legs, two cross arms, 40 x 44"""
    p.pg([(x + 20, y), (x + 34, y + 44), (x + 29, y + 44), (x + 20, y + 10), (x + 11, y + 44), (x + 6, y + 44)], fill=c)
    p.r(x + 4, y + 12, 32, 3, fill=c)
    p.r(x + 8, y + 22, 24, 3, fill=c)


def icon_pv(p, x, y):
    """a sun and a tilted panel with cells, 44 x 44"""
    p.e(x + 26, y, 16, 16, fill=AMBER)
    p.pg([(x + 8, y + 18), (x + 40, y + 18), (x + 34, y + 42), (x, y + 42)], fill=BLUE)
    p.r(x + 4, y + 29, 34, 2, fill=WHITE)
    p.pg([(x + 19, y + 18), (x + 21, y + 18), (x + 15, y + 42), (x + 13, y + 42)], fill=WHITE)
    p.pg([(x + 29, y + 18), (x + 31, y + 18), (x + 25, y + 42), (x + 23, y + 42)], fill=WHITE)


def icon_bld(p, x, y):
    """a house: roof, body, door, 44 x 44"""
    p.pg([(x + 22, y), (x + 44, y + 18), (x, y + 18)], fill=SLATE)
    p.r(x + 5, y + 18, 34, 26, fill=SLATE)
    p.r(x + 18, y + 28, 8, 16, fill=WHITE)
    p.r(x + 9, y + 23, 6, 6, fill=WHITE)
    p.r(x + 29, y + 23, 6, 6, fill=WHITE)


def icon_ev(p, x, y):
    """a charging post with a plug lightning, 44 x 44"""
    p.r(x + 4, y, 24, 44, fill=SLATE, radius=4)
    p.r(x + 8, y + 5, 16, 10, fill=TEAL_L, radius=2)
    p.pg([(x + 17, y + 19), (x + 11, y + 30), (x + 16, y + 30), (x + 14, y + 39), (x + 21, y + 27), (x + 16, y + 27)],
         fill=AMBER)
    p.r(x + 28, y + 10, 8, 3, fill=SLATE)
    p.r(x + 34, y + 10, 3, 24, fill=SLATE)
    p.r(x + 30, y + 32, 10, 8, fill=SLATE, radius=2)


def icon_load(p, x, y):
    """a heater: three fins on a bar, 44 x 30"""
    for i in range(4):
        p.r(x + 4 + i * 10, y, 6, 26, fill=ORANGE, radius=3)
    p.r(x, y + 24, 44, 4, fill=SLATE)


def car(p, cx, y, visible, down=False):
    """top view of a car, 56 x 84, nose up (down=True: nose down)"""
    x = cx - 28
    for wy in (y + 14, y + 56):
        p.r(x - 3, wy, 8, 16, fill=SLATE, radius=2, visible=visible)
        p.r(x + 51, wy, 8, 16, fill=SLATE, radius=2, visible=visible)
    p.r(x, y, 56, 84, fill="#FF8C9AA8", line="#FF6B7885", lw=1.5, radius=16, visible=visible)
    ws, rw = (y + 14, y + 62) if not down else (y + 56, y + 12)
    p.r(x + 7, ws, 42, 14, fill="#FF3D4955", radius=5, visible=visible)
    p.r(x + 9, rw, 38, 10, fill="#FF4D5965", radius=4, visible=visible)
    p.r(x + 9, y + 32, 38, 20, fill="#FF9CA9B6", radius=3, visible=visible)


# ------------------------------------------------------------------------------------------------ flow lines
def flow_line(p, x0, y0, x1, y1, var, pitch=28):
    """pipe from (x0, y0) to (x1, y1) with marks in 4 phases of var (0..3, -1 none); a step of var + 1 moves the
    marks a quarter pitch from (x0, y0) towards (x1, y1)"""
    horiz = y0 == y1
    length = abs(x1 - x0) if horiz else abs(y1 - y0)
    sgn = 1 if (x1 > x0 or y1 > y0) else -1
    if horiz:
        p.r(min(x0, x1), y0 - 4, length, 8, fill=PIPE, radius=4)
    else:
        p.r(x0 - 4, min(y0, y1), 8, length, fill=PIPE, radius=4)
    d0 = 6
    for k in range(4):
        d = d0 + pitch / 4.0 * k
        vis = "%s = %d" % (var, k)
        while d + 10 <= length - 4:
            c = d + 5
            if horiz:
                p.e(x0 + sgn * c - 5, y0 - 5, 10, 10, fill=DOT, visible=vis)
            else:
                p.e(x0 - 5, y0 + sgn * c - 5, 10, 10, fill=DOT, visible=vis)
            d += pitch


def gauge(p, x, y, w, size_big=True):
    """forecast of the running period in % of the limit: 0..125 %, the limit line at 100 %, shed at 98 %,
    restore below 95 %"""
    k = w / 125.0
    p.r(x, y, w, 18, fill=GREY_L, radius=9)
    p.r(x, y, w, 18, fill=OK, radius=9, grow=("M.PK_FCPCT", 0, 125),
        fill_by=("M.PK_FCPCT", [(0, OK), (95, AMBER), (100, RED)]))
    p.r(x + 95 * k, y - 4, 1.5, 26, fill=DIM)
    p.r(x + 100 * k - 1.5, y - 8, 3, 34, fill=INK)
    p.t(x - 2, y + 24, 30, 16, "0", size=11, color=DIM)
    p.t(x + 50 * k - 20, y + 24, 40, 16, "50 %", size=11, color=DIM, align="Center")
    p.t(x + 95 * k - 52, y + 24, 46, 16, "restore", size=11, color=DIM, align="Right")
    p.t(x + 100 * k + 4, y + 24, 40, 16, "limit", size=11, weight=700, color=INK)
    p.t(x + w - 40, y + 24, 40, 16, "125 %", size=11, color=DIM, align="Right")


# ======================================================================================== page 1: power flow
def page_flow():
    p = P("Flow")
    topbar(p, "Flow")
    # lines first (behind the blocks): hub (380..520, 380..480)
    flow_line(p, 260, 430, 380, 430, "M.FL_GRID")
    flow_line(p, 450, 236, 450, 380, "M.FL_PV")
    flow_line(p, 520, 430, 640, 430, "M.FL_BLD")
    flow_line(p, 450, 480, 450, 610, "M.FL_EV")

    # main board (hub)
    p.r(380, 380, 140, 100, fill=SLATE, radius=10)
    p.t(392, 388, 116, 16, "MAIN BOARD", size=11, weight=700, color=BAR_DIM)
    for i in (1, 2, 3):
        yy = 388 + i * 22
        p.t(392, yy, 22, 18, "L%d" % i, size=12, color=BAR_DIM)
        p.r(416, yy + 5, 50, 7, fill="#FF3C4A58", radius=3)
        p.r(416, yy + 5, 50, 7, fill=TEAL, radius=3, grow=("M.MAIN%d" % i, 0, 250),
            fill_by=("M.MAIN%d - M.ISET" % i, [(-999, TEAL), (0, RED)]))
        p.v(466, yy, 38, 18, "M.MAIN%d" % i, fmt="fixed0", size=12, color=WHITE)
        p.t(505, yy, 12, 18, "A", size=11, color=BAR_DIM)

    # grid
    p.card(40, 355, 220, 150)
    icon_grid(p, 58, 372)
    p.t(110, 370, 140, 18, "GRID", size=12, weight=700, color=DIM)
    p.t(110, 390, 140, 18, "import", size=13, color=DIM, visible="M.S_IMPKW >= 0")
    p.t(110, 390, 140, 18, "export", size=13, weight=700, color=OK, visible="M.S_IMPKW < 0")
    p.v(52, 424, 150, 44, "M.S_IMPKW", size=36, color=INK)
    p.t(206, 440, 40, 22, "kW", size=16, color=DIM)
    p.t(58, 476, 90, 16, "spot now", size=12, color=DIM)
    p.v(130, 474, 66, 20, "M.SP_PNOW", size=14)
    p.t(200, 476, 52, 16, "c/kWh", size=12, color=DIM)

    # PV
    p.card(340, 86, 220, 150)
    icon_pv(p, 356, 100)
    p.t(410, 102, 140, 18, "PV", size=12, weight=700, color=DIM)
    p.t(410, 122, 140, 18, "60 kWp", size=13, color=DIM)
    p.v(352, 154, 150, 44, "M.S_PVKW", size=36, color=INK)
    p.t(506, 170, 40, 22, "kW", size=16, color=DIM)
    p.t(358, 206, 90, 16, "surplus", size=12, color=DIM)
    p.v(430, 204, 66, 20, "M.PV_SURPLUS", size=14)
    p.t(500, 206, 40, 16, "kW", size=12, color=DIM)

    # building
    p.card(640, 300, 220, 260)
    icon_bld(p, 656, 316)
    p.t(710, 318, 140, 18, "BUILDING", size=12, weight=700, color=DIM)
    p.t(710, 338, 140, 18, "all meters", size=13, color=DIM)
    p.v(652, 370, 150, 44, "M.S_BLDKW", size=36, color=INK)
    p.t(806, 386, 40, 22, "kW", size=16, color=DIM)
    for i, (lab, var) in enumerate([("HVAC", "S_HVACKW"), ("Lighting", "S_LIGHTKW"), ("Kitchen", "S_KITKW"),
                                    ("Lifts", "S_LIFTKW"), ("Unmetered", "S_UNMKW")]):
        yy = 426 + i * 24
        p.r(656, yy + 21, 188, 1, fill=GREY_L)
        p.t(658, yy + 2, 100, 18, lab, size=13, color=DIM)
        p.v(760, yy, 60, 20, "M." + var, size=14)
        p.t(824, yy + 2, 30, 18, "kW", size=12, color=DIM)

    # sheddable loads (part of the building)
    p.card(640, 578, 220, 182, "Sheddable loads")
    rows = [("Hot water", "S_HWKW", "M.S_HWON"), ("Heating", "S_EHKW", None), ("Ventilation", "S_VENTKW", None)]
    icon_load(p, 800, 586)
    for i, (lab, var, lampv) in enumerate(rows):
        yy = 624 + i * 42
        p.t(658, yy, 100, 18, lab, size=13, color=INK)
        p.v(760, yy - 2, 60, 22, "M." + var, size=16)
        p.t(824, yy + 1, 30, 18, "kW", size=12, color=DIM)
    p.lamp(658, 646, 12, "M.S_HWON", on=OK)
    p.t(674, 643, 60, 16, "on", size=11, color=DIM, visible="M.S_HWON")
    p.t(674, 643, 60, 16, "off", size=11, color=DIM, visible="NOT M.S_HWON")
    p.v(724, 643, 30, 16, "M.S_TANKT", fmt="fixed0", size=11, color=DIM, weight=400)
    p.t(756, 643, 30, 16, "°C", size=11, color=DIM)
    for j in (1, 2, 3):
        p.lamp(658 + (j - 1) * 18, 688, 12, "M.S_EHON%d" % j, on=OK)
    p.t(716, 685, 90, 16, "3 circuits", size=11, color=DIM)
    p.t(658, 727, 120, 16, "running", size=11, color=DIM, visible="NOT M.S_VENTSB")
    p.t(658, 727, 150, 16, "set back to 70 %", size=11, weight=700, color=AMBER, visible="M.S_VENTSB")

    # EV
    p.card(340, 610, 220, 150)
    icon_ev(p, 356, 624)
    p.t(410, 626, 140, 18, "EV CHARGING", size=12, weight=700, color=DIM)
    p.t(410, 646, 140, 18, "12 chargers", size=13, color=DIM)
    p.v(352, 678, 150, 44, "M.S_EVKW", size=36, color=INK)
    p.t(506, 694, 40, 22, "kW", size=16, color=DIM)
    p.v(352, 730, 26, 18, "M.LM_NCHG", fmt=None, size=13)
    p.t(382, 731, 64, 16, "charging", size=12, color=DIM)
    p.v(446, 730, 26, 18, "M.LM_NPAUSED", fmt=None, size=13)
    p.t(476, 731, 70, 16, "paused", size=12, color=DIM)
    p.click(340, 610, 220, 150, page="Park")

    # connection (top left) and price (bottom left)
    p.card(40, 86, 220, 150, "Connection")
    p.t(58, 116, 120, 18, "Main fuse", size=13, color=DIM)
    p.v(150, 114, 56, 20, "M.FUSE", fmt="fixed0", size=15)
    p.t(210, 116, 40, 18, "A", size=13, color=DIM)
    p.t(58, 142, 120, 18, "Set value", size=13, color=DIM)
    p.v(150, 140, 56, 20, "M.ISET", fmt="fixed0", size=15)
    p.t(210, 142, 40, 18, "A", size=13, color=DIM)
    p.r(56, 176, 188, 44, fill=OK_L, radius=8, visible="M.MC_OK")
    p.t(56, 188, 188, 20, "EV budget: dynamic", size=13, weight=700, color=OK, align="Center", visible="M.MC_OK")
    p.r(56, 176, 188, 44, fill=AMBER_L, radius=8, visible="NOT M.MC_OK")
    p.t(56, 180, 188, 18, "EV budget: static", size=13, weight=700, color=AMBER, align="Center",
        visible="NOT M.MC_OK")
    p.t(56, 198, 188, 16, "main meter lost", size=11, color=INK, align="Center", visible="NOT M.MC_OK")

    p.card(40, 578, 220, 182, "Price now")
    p.v(52, 606, 120, 40, "M.SP_PNOW", size=32)
    p.t(176, 620, 60, 18, "c/kWh", size=13, color=DIM)
    p.t(58, 654, 90, 18, "your cost", size=13, color=DIM)
    p.v(140, 652, 56, 20, "M.SP_COSTNOW", size=15)
    p.t(200, 654, 52, 18, "c/kWh", size=12, color=DIM)
    sig = [(0, "Normal", "#FF8FA3B8"), (1, "Cheap", OK), (2, "Expensive", ORANGE)]
    p.r(58, 690, 184, 30, fill=sig[0][2], radius=15, fill_by=("M.SP_SIGNAL", [(n, c) for n, _, c in sig]))
    p.per_value(58, 695, 184, 20, "M.SP_SIGNAL", [(n, t) for n, t, _ in sig], size=14, color=WHITE, weight=700,
                align="Center")
    p.t(58, 730, 120, 16, "rank of 24", size=11, color=DIM)
    p.v(170, 728, 40, 18, "M.SP_RANK", fmt=None, size=13)
    p.click(40, 578, 220, 182, page="Price")

    # right column: peak, today, alarms
    p.card(890, 70, 374, 236, "This hour · peak limit")
    p.cell(910, 106, 190, "forecast of the hour", "M.PK_FC", "kW", size=34)
    p.cell(1140, 106, 106, "limit", "M.PK_LIM", "kW", fmt="fixed0", size=24)
    gauge(p, 912, 170, 330)
    p.cell(910, 226, 100, "so far", "M.PK_EKWH", "kWh", size=18)
    p.cell(1022, 226, 100, "1-min mean", "M.PK_P1M", "kW", size=18)
    p.cell(1134, 226, 110, "time left", "M.PK_TREMM", "min", size=18)
    p.click(890, 70, 374, 236, page="Peak")

    p.card(890, 318, 374, 250, "Today")
    cells = [("Consumption", "M.KP_CONSD", "kWh", "fixed0"), ("Cost", "M.KP_COSTDE", "EUR", "fixed2"),
             ("Import", "M.KP_IMPD", "kWh", "fixed0"), ("Export", "M.KP_EXPD", "kWh", "fixed0"),
             ("Self-consumption", "M.KP_SCD", "%", "fixed0"), ("Self-sufficiency", "M.KP_SSD", "%", "fixed0")]
    for i, (lab, var, unit, f) in enumerate(cells):
        cx, cy = 910 + (i % 2) * 176, 346 + (i // 2) * 72
        p.cell(cx, cy, 160, lab, var, unit, fmt=f, size=24)

    p.card(890, 580, 374, 180, "Site alarms")
    al = [("Main meter lost: static EV budget", "M.MC_ALM"), ("Prices not valid", "M.SP_ALMINV"),
          ("Tomorrow's prices missing", "M.SP_ALMTOM"), ("Peak limit cannot be kept", "M.PK_ALMNR"),
          ("Phase imbalance over 20 A", "M.LM_IMBALM")]
    for i, (lab, var) in enumerate(al):
        yy = 610 + i * 26
        p.lamp(910, yy + 2, 14, var)
        p.t(934, yy, 300, 18, lab, size=13, color=INK)
    return p


# ========================================================================================= page 2: car park
BAY_W, PARK_X = 200, 40
UP_Y, LANE_Y, LO_Y, WALL_Y = 186, 448, 508, 768


def tile(p, i, c, x0, top):
    """the info card of a bay at (x0 + 10, top): 180 x 140"""
    X = c["id"]
    v = lambda s: "M.%s_%s" % (X, s)
    cx, cy = x0 + 10, top
    p.r(cx, cy, 180, 140, fill=CARD, line=LINE, lw=1, radius=10)
    p.r(cx + 10, cy, 160, 4, fill=GREY, fill_by=(v("ST"), [(n, col) for n, _, col in CH_ST]))
    p.t(cx + 12, cy + 10, 100, 20, c["name"], size=15, weight=700)
    p.r(cx + 112, cy + 10, 58, 20, fill=GREY_L, radius=10)
    p.per_value(cx + 112, cy + 13, 58, 16, v("CLS"), CLASSES, size=11, color=DIM, weight=700, align="Center")
    p.e(cx + 12, cy + 38, 10, 10, fill=GREY, fill_by=(v("ST"), [(n, col) for n, _, col in CH_ST]))
    for n, word, col in CH_ST:
        p.t(cx + 28, cy + 34, 110, 18, word, size=13, weight=700, color=col if n else DIM,
            visible="%s = %d" % (v("ST"), n))
    # alarm lamp: red on an alarm, amber when the departure is at risk
    p.e(cx + 152, cy + 35, 16, 16, fill=GREY_L, line=LINE, lw=1)
    p.e(cx + 152, cy + 35, 16, 16, fill=AMBER, line=LINE, lw=1,
        visible="%s AND NOT (%s OR %s)" % (v("RISK"), v("ALC"), v("ALF")))
    p.e(cx + 152, cy + 35, 16, 16, fill=RED, line=LINE, lw=1, visible="%s OR %s" % (v("ALC"), v("ALF")))
    # current and phases
    p.v(cx + 8, cy + 54, 66, 34, v("I"), size=26)
    p.t(cx + 78, cy + 66, 20, 18, "A", size=14, color=DIM)
    for k in (1, 2, 3):
        px = cx + 112 + (k - 1) * 20
        p.e(px, cy + 58, 14, 14, fill=GREY_L, line=LINE, lw=1, fill_by=(v("G%d" % k), [(0, GREY_L), (1, TEAL)]))
        p.t(px - 2, cy + 74, 18, 14, "L%d" % k, size=9, color=DIM, align="Center")
    # bar: actual current against 16 A, the offer as a thin dark bar under it
    p.r(cx + 12, cy + 94, 156, 8, fill=GREY_L, radius=4)
    p.r(cx + 12, cy + 94, 156, 8, fill=TEAL, radius=4, grow=(v("I"), 0, 16))
    p.r(cx + 12, cy + 104, 156, 3, fill=SLATE, grow=(v("OFFER"), 0, 16))
    # session kWh and departure
    p.v(cx + 6, cy + 114, 50, 20, v("KWH"), size=15)
    p.t(cx + 60, cy + 116, 34, 18, "kWh", size=12, color=DIM)
    p.t(cx + 98, cy + 116, 30, 18, "dep", size=12, color=DIM, visible="%s >= 0" % v("DEPH"))
    p.v(cx + 120, cy + 114, 40, 20, v("DEPH"), size=15, visible="%s >= 0" % v("DEPH"))
    p.t(cx + 162, cy + 116, 14, 18, "h", size=12, color=DIM, visible="%s >= 0" % v("DEPH"))
    p.t(cx + 98, cy + 116, 78, 18, "no departure", size=11, color=FAINT, visible="%s < 0" % v("DEPH"))


def page_park():
    p = P("Park")
    topbar(p, "Park")
    # header card
    p.card(16, 66, 1248, 110)
    p.t(34, 78, 300, 16, "AVAILABLE FOR EV, PER PHASE", size=11, weight=700, color=DIM)
    for k in (1, 2, 3):
        x = 34 + (k - 1) * 120
        p.t(x, 102, 30, 20, "L%d" % k, size=14, color=DIM)
        p.v(x + 22, 96, 66, 34, "M.LM_A%d" % k, fmt="fixed0", size=26)
        p.t(x + 92, 108, 20, 18, "A", size=14, color=DIM)
    p.t(34, 140, 340, 16, "main meter lost: static budget 35 A", size=12, weight=700, color=AMBER,
        visible="M.MC_ALM")
    p.r(400, 80, 1, 84, fill=LINE)
    p.cell(420, 76, 140, "EV TOTAL", "M.S_EVKW", "kW", size=28)
    p.r(580, 80, 1, 84, fill=LINE)
    for i, (lab, var, col) in enumerate([("CHARGING", "M.LM_NCHG", OK), ("PAUSED", "M.LM_NPAUSED", AMBER),
                                          ("AT RISK", "M.SC_NRISK", RED)]):
        x = 600 + i * 104
        p.t(x, 78, 96, 16, lab, size=11, weight=700, color=DIM)
        p.v(x, 98, 50, 40, var, fmt=None, size=32, color=col, align="Left")
    p.r(912, 80, 1, 84, fill=LINE)
    p.t(932, 78, 300, 16, "STRATEGY WHEN CURRENT IS SHORT", size=11, weight=700, color=DIM)
    p.seg(932, 104, 156, 40, "M.STRAT", [(0, "First come"), (1, "Earliest departure")], size=13)

    # the car park
    p.r(16, UP_Y, 1248, WALL_Y + 8 - UP_Y + 6, fill=ASPHALT, radius=10)
    p.r(16, UP_Y, 1248, 8, fill=WALL, radius=4)
    p.r(16, WALL_Y, 1248, 8, fill=WALL, radius=4)
    for j in range(7):
        x = PARK_X + j * BAY_W - 1.5
        p.r(x, UP_Y + 8, 3, LANE_Y - UP_Y - 8, fill=BAYLINE)
        p.r(x, LO_Y, 3, WALL_Y - LO_Y, fill=BAYLINE)
    for k in range(20):                                  # lane: dashed centre line
        p.r(36 + k * 62, LANE_Y + 28, 34, 3, fill=BAYLINE)
    p.pg([(1228, LANE_Y + 22), (1244, LANE_Y + 29.5), (1228, LANE_Y + 37)], fill=BAYLINE)
    for i, c in enumerate(CH, 1):
        row, j = (0, i - 1) if i <= 6 else (1, i - 7)
        x0 = PARK_X + j * BAY_W
        X = c["id"]
        vis_car = "M.%s_ST > 0" % X
        if row == 0:
            post_y, car_y, card_y = UP_Y + 8, UP_Y + 22, UP_Y + 118
            cable = (UP_Y + 22, UP_Y + 62)
        else:
            card_y, car_y, post_y = LO_Y + 6, LO_Y + 156, WALL_Y - 14
            cable = (LO_Y + 194, WALL_Y - 14)
        # post at the wall, on the right of the bay; the cable to the car's side
        p.r(x0 + 150, post_y, 36, 14, fill=GREY, radius=3, fill_by=("M.%s_ST" % X, [(n, col) for n, _, col in CH_ST]))
        p.r(x0 + 166, min(cable), 3, abs(cable[1] - cable[0]), fill=SLATE, visible=vis_car)
        cyc = UP_Y + 60 if row == 0 else LO_Y + 194
        p.r(x0 + 128, cyc, 41, 3, fill=SLATE, visible=vis_car)
        car(p, x0 + 96, car_y, vis_car, down=row == 1)
        tile(p, i, c, x0, card_y)
        p.click(x0 + 4, UP_Y + 8 if row == 0 else LO_Y, BAY_W - 8, LANE_Y - UP_Y - 8 if row == 0 else WALL_Y - LO_Y,
                write=("M.FSEL", str(i)), visible="M.FSEL = 0")
    popup(p)
    return p


# ===================================================================================== page 3: charger pop-up
def popup(p):
    """ONE view for every charger, drawn over the car park while M.FSEL > 0; binds to the copies M.P_*"""
    p.gate = "M.FSEL > 0"
    p.r(0, 0, W, H, fill=VEIL)
    X0, Y0, PW, PH = 230, 76, 820, 700
    p.r(X0, Y0, PW, PH, fill=PAGE, line=LINE, lw=1, radius=14)
    # header band
    p.r(X0, Y0, PW, 66, fill=SLATE, radius=14)
    p.r(X0, Y0 + 50, PW, 16, fill=SLATE)
    for i, c in enumerate(CH, 1):
        on = "M.FSEL = %d" % i
        p.t(X0 + 22, Y0 + 10, 140, 28, c["name"], size=22, weight=700, color=WHITE, visible=on)
        p.t(X0 + 22, Y0 + 40, 230, 16, "%s · %s · max %d A" % (c["id"], c["rotation"], c["max_a"]), size=11,
            color=BAR_DIM, visible=on)
    p.r(X0 + 262, Y0 + 15, 160, 36, fill=GREY, radius=18, fill_by=("M.P_ST", [(n, col) for n, _, col in CH_ST]))
    p.per_value(X0 + 262, Y0 + 22, 160, 22, "M.P_ST", [(n, w) for n, w, _ in CH_ST], size=16, color=WHITE,
                weight=700, align="Center")
    for k, (lab, var, col) in enumerate([("Comms", "M.P_ALC", RED), ("Fault", "M.P_ALF", RED),
                                         ("Risk", "M.P_RISK", AMBER)]):
        lx = X0 + 444 + k * 82
        p.e(lx, Y0 + 25, 16, 16, fill="#FF56616D", line=WHITE, lw=1,
            fill_by=(var, [(0, "#FF56616D"), (1, col)]))
        p.t(lx + 22, Y0 + 24, 56, 18, lab, size=13, color=WHITE)
    p.b(X0 + PW - 106, Y0 + 15, 90, 36, "Close", write=("M.FSEL", "0"), size=14)

    # current
    L, R, CW = X0 + 18, X0 + 416, 386
    y = Y0 + 82
    p.card(L, y, CW, 214, "Current")
    p.cell(L + 18, y + 34, 110, "offered", "M.P_OFFER", "A", size=28)
    p.cell(L + 140, y + 34, 100, "allocated", "M.P_ALLOC", "A", size=20)
    p.cell(L + 256, y + 34, 110, "own cap", "M.P_CAP", "A", size=20)
    for k in (1, 2, 3):
        yy = y + 96 + (k - 1) * 28
        p.t(L + 18, yy, 30, 18, "L%d" % k, size=13, color=DIM)
        p.r(L + 50, yy + 5, 220, 10, fill=GREY_L, radius=5)
        p.r(L + 50, yy + 5, 220, 10, fill=TEAL, radius=5, grow=("M.P_G%d" % k, 0, 16))
        p.v(L + 276, yy - 1, 60, 20, "M.P_G%d" % k, size=15)
        p.t(L + 340, yy, 20, 18, "A", size=12, color=DIM)
    p.t(L + 50, y + 180, 30, 14, "0", size=10, color=DIM)
    p.t(L + 230, y + 180, 40, 14, "16 A", size=10, color=DIM, align="Right")
    p.v(L + 286, y + 182, 20, 18, "M.P_NPH", fmt=None, size=13, align="Right")
    p.t(L + 310, y + 183, 70, 16, "phases", size=12, color=DIM)
    p.t(L + 96, y + 182, 120, 16, "single-phase car", size=11, weight=700, color=BLUE, visible="M.P_SINGLE")

    # session
    y = Y0 + 308
    p.card(L, y, CW, 196, "Session")
    p.cell(L + 18, y + 34, 160, "energy", "M.P_KWH", "kWh", size=28)
    p.cell(L + 200, y + 34, 166, "cost", "M.P_SCOSTE", "EUR", fmt="fixed2", size=28)
    p.t(L + 18, y + 104, 60, 16, "battery", size=11, color=DIM)
    p.r(L + 80, y + 106, 220, 12, fill=GREY_L, radius=6)
    p.r(L + 80, y + 106, 220, 12, fill=OK, radius=6, grow=("M.P_SOC", 0, 100))
    p.v(L + 304, y + 102, 44, 20, "M.P_SOC", fmt="fixed0", size=15)
    p.t(L + 350, y + 104, 20, 18, "%", size=12, color=DIM)
    p.t(L + 18, y + 136, 70, 18, "schedule", size=12, color=DIM)
    p.per_value(L + 90, y + 135, 280, 18, "M.P_SMODE", SMODE, size=13, weight=700)
    p.t(L + 18, y + 162, 100, 18, "planned cost", size=12, color=DIM)
    p.v(L + 110, y + 160, 60, 20, "M.P_PLANCE", fmt="fixed2", size=15)
    p.t(L + 174, y + 162, 34, 18, "EUR", size=12, color=DIM)
    p.t(L + 230, y + 162, 60, 18, "pauses", size=12, color=DIM)
    p.v(L + 290, y + 160, 30, 20, "M.P_NPAUSE", fmt=None, size=15)
    p.t(L + 326, y + 162, 50, 18, "paused", size=11, weight=700, color=AMBER, visible="M.P_PAUSE")

    # departure (editable)
    y = Y0 + 82
    p.card(R, y, CW, 132, "Departure")
    p.t(R + 18, y + 40, 30, 20, "in", size=14, color=DIM, visible="M.P_DEPH >= 0")
    p.v(R + 40, y + 30, 90, 36, "M.P_DEPH", size=28, visible="M.P_DEPH >= 0")
    p.t(R + 134, y + 42, 20, 18, "h", size=14, color=DIM, visible="M.P_DEPH >= 0")
    p.t(R + 176, y + 42, 26, 18, "at", size=14, color=DIM, visible="M.P_DEPH >= 0")
    p.hhmm(R + 198, y + 34, "M.P_DEPHR", "M.P_DEPMI", 24, INK, visible="M.P_DEPH >= 0")
    p.t(R + 290, y + 42, 90, 18, "tomorrow", size=12, color=DIM, visible="(M.P_DEPH >= 0) AND M.P_DEPTOM")
    p.t(R + 18, y + 40, 340, 22, "not known: charging at once", size=16, color=DIM, visible="M.P_DEPH < 0")
    for k, (lab, cmd) in enumerate([("- 1 h", 2), ("+ 1 h", 1), ("Not known", 3)]):
        p.b(R + 18 + k * 118, y + 80, 110, 36, lab, write=("M.P_DEPCMD", str(cmd)), size=14)

    # energy wanted (editable)
    y = Y0 + 226
    p.card(R, y, CW, 96, "Energy wanted by the departure")
    p.v(R + 10, y + 38, 90, 36, "M.P_REQKWH", fmt="fixed0", size=28, visible="M.P_REQKWH > 0")
    p.t(R + 104, y + 50, 40, 18, "kWh", size=14, color=DIM, visible="M.P_REQKWH > 0")
    p.t(R + 18, y + 48, 130, 20, "not known", size=16, color=DIM, visible="M.P_REQKWH <= 0")
    for k, s in enumerate((-10, -5, 5, 10)):
        p.b(R + 160 + k * 52, y + 40, 46, 36, ("%+d" % s), step=("M.P_REQKWH", s), size=14)

    # class and PV mode (editable)
    y = Y0 + 334
    p.card(R, y, CW, 82, "Class")
    p.seg(R + 18, y + 34, 116, 36, "M.P_CLS", [(1, "1 Fleet"), (2, "2 Normal"), (3, "3 Surplus")], size=13)
    y = Y0 + 428
    p.card(R, y, CW, 76, "PV surplus mode")
    p.lamp(R + 296, y + 13, 14, "M.P_PVACT", on=AMBER)
    p.t(R + 316, y + 11, 60, 18, "active", size=12, color=DIM)
    p.seg(R + 18, y + 32, 116, 34, "M.P_PVMODE", [(0, "Off"), (1, "PV only"), (2, "Blend")], size=13)

    # plan: kWh per hour, today and tomorrow
    y = Y0 + 518
    p.card(L, y, PW - 36, 166, "Plan · kWh per hour, today and tomorrow")
    px0, slot, base, hh = L + 40, 15.5, y + 130, 84
    p.r(px0 - 4, base, 48 * slot + 8, 1, fill=FAINT)
    p.r(px0 + 24 * slot - 1, y + 36, 1.5, hh + 16, fill=FAINT)
    p.t(px0 + 6, y + 30, 80, 14, "today", size=10, weight=700, color=DIM)
    p.t(px0 + 24 * slot + 6, y + 30, 80, 14, "tomorrow", size=10, weight=700, color=DIM)
    p.t(L + 8, base - hh - 6, 30, 14, "11", size=10, color=DIM, align="Right")
    p.t(L + 8, base - 8, 30, 14, "0", size=10, color=DIM, align="Right")
    for h in range(48):
        bx = px0 + h * slot
        if h < 24:
            p.r(bx, base - hh - 4, slot, hh + 4, fill=TEAL_L, visible="M.HOUR = %d" % h)
        p.r(bx + 2, base - hh, slot - 4, hh, fill=TEAL, grow=("M.P_PL%d" % h, 0, 11), axis="y")
        if h % 6 == 0:
            p.t(bx - 6, base + 6, 28, 14, "%02d" % (h % 24), size=10, color=DIM, align="Center")
    p.t(L + PW - 300, y + 12, 254, 16, "shaded: the running hour", size=11, color=DIM, align="Right")
    p.gate = None


# ========================================================================================== page 4: prices
PX0, SLOT, PMAX, PNEG = 80, 24, 25, 5               # plot: x of hour 0, px per hour, c/kWh up and down
PBASE, PSC = (660, 15.6) if STYLE == 1 else (556, 11.6)     # axis y, px per c/kWh


def page_price():
    p = P("Price")
    topbar(p, "Price")
    p.card(16, 66, 1248, 110)
    p.cell(34, 76, 170, "SPOT NOW", "M.SP_PNOW", "c/kWh", size=30)
    p.cell(230, 76, 150, "YOUR COST", "M.SP_COSTNOW", "c/kWh", size=22)
    p.cell(400, 76, 150, "EXPORT CREDIT", "M.SP_EXPNOW", "c/kWh", size=22)
    sig = [(0, "Normal", PRICE_COLS[0][1]), (1, "Cheap", OK), (2, "Expensive", ORANGE)]
    p.t(574, 76, 120, 16, "SIGNAL", size=11, color=DIM)
    p.r(574, 98, 150, 34, fill=sig[0][2], radius=17, fill_by=("M.SP_SIGNAL", [(n, c) for n, _, c in sig]))
    p.per_value(574, 104, 150, 22, "M.SP_SIGNAL", [(n, t) for n, t, _ in sig], size=15, color=WHITE, weight=700,
                align="Center")
    p.t(574, 142, 70, 16, "rank", size=12, color=DIM)
    p.v(606, 140, 28, 18, "M.SP_RANK", fmt=None, size=13)
    p.t(638, 142, 80, 16, "of 24", size=12, color=DIM)
    p.cell(750, 76, 110, "DAY MIN", "M.SP_PMIN", "c", size=22)
    p.cell(870, 76, 110, "DAY MAX", "M.SP_PMAX", "c", size=22)
    p.cell(990, 76, 90, "HOURS KNOWN", "M.SP_NKNOWN", "", fmt=None, size=22)
    for k, (lab, var) in enumerate([("prices not valid", "M.SP_ALMINV"), ("tomorrow missing", "M.SP_ALMTOM")]):
        p.lamp(1100, 92 + k * 28, 14, var)
        p.t(1120, 90 + k * 28, 136, 18, lab, size=12)
    p.t(1100, 148, 150, 16, "source: built-in profile", size=11, color=DIM, visible="M.PRICE_SRC = 1")
    p.t(1100, 148, 150, 16, "source: price bridge", size=11, color=DIM, visible="M.PRICE_SRC = 0")

    p.card(16, 188, 1248, 600, "Spot price, c/kWh · today and tomorrow")
    top = PBASE - PMAX * PSC
    # legend
    lx = 420
    for lab, col in [("cheap", OK), ("normal", PRICE_COLS[0][1]), ("expensive", ORANGE), ("planned EV kWh", SLATE),
                     ("shed", RED)]:
        p.r(lx, 203, 14, 12, fill=col, radius=2)
        p.t(lx + 20, 200, 120, 16, lab, size=12, color=DIM)
        lx += 34 + len(lab) * 7
    p.r(lx + 4, 199, 2, 20, fill=INK)
    p.t(lx + 12, 200, 60, 16, "now", size=12, color=DIM)
    # grid and axis labels
    for c in range(-PNEG, PMAX + 1, 5):
        yy = PBASE - c * PSC
        p.r(PX0 - 6, yy, 48 * SLOT + 8, 1 if c else 1.5, fill=LINE if c else DIM)
        p.t(PX0 - 52, yy - 8, 40, 16, "%d" % c, size=11, color=DIM, align="Right")
    if STYLE == 1:
        for kwh in (20, 40, 60, 80):
            p.t(PX0 + 48 * SLOT + 6, PBASE - kwh * (PMAX * PSC / 80.0) - 8, 30, 16, "%d" % kwh, size=10, color=SLATE)
        p.t(PX0 + 48 * SLOT - 50, top - 22, 80, 14, "EV kWh", size=10, weight=700, color=SLATE, align="Right")
    p.r(PX0 + 24 * SLOT - 1, top - 20, 2, PBASE + PNEG * PSC - top + 26, fill=FAINT)
    p.t(PX0 + 4, top - 22, 100, 16, "TODAY", size=11, weight=700, color=DIM)
    p.t(PX0 + 24 * SLOT + 8, top - 22, 100, 16, "TOMORROW", size=11, weight=700, color=DIM)
    p.t(PX0 + 24 * SLOT + 60, top + 120, 460, 22, "Tomorrow's prices are not published yet (about 14:00)", size=15,
        color=DIM, align="Center", visible="NOT M.KN24")
    for h in range(48):
        bx = PX0 + h * SLOT
        if h < 24:
            p.r(bx, top - 2, SLOT, PBASE + PNEG * PSC - top + 4, fill=TEAL_L, visible="M.HOUR = %d" % h)
        kn = "M.KN%d" % h
        pos = "%s AND (M.PR%d >= 0)" % (kn, h)
        neg = "%s AND (M.PR%d < 0)" % (kn, h)
        p.r(bx + 3, top, SLOT - 6, PMAX * PSC, fill=PRICE_COLS[0][1], grow=("M.PR%d" % h, 0, PMAX), axis="y",
            fill_by=("M.PC%d" % h, PRICE_COLS), visible=pos)
        # below the axis: a bar of the full depth, covered from below by a mask that shrinks as the price falls
        p.r(bx + 3, PBASE, SLOT - 6, PNEG * PSC, fill=OK, fill_by=("M.PC%d" % h, PRICE_COLS), visible=neg)
        p.r(bx + 3, PBASE + 1, SLOT - 6, PNEG * PSC - 2, fill=CARD, grow=("M.PR%d + %d" % (h, PNEG), 0, PNEG), axis="y",
            visible=neg)
        if STYLE == 1:                                   # planned EV kWh: a thin dark bar inside the price bar
            p.r(bx + 9, top, SLOT - 18, PMAX * PSC, fill=SLATE, grow=("M.PL%d" % h, 0, 80), axis="y",
                visible="M.PL%d > 0" % h)
        if h < 24:
            p.r(bx + 3, top - 14, SLOT - 6, 6, fill=RED, radius=2, visible="M.SH%d" % h)
            p.r(bx + SLOT / 2.0 - 1, top - 4, 2, PBASE + PNEG * PSC - top + 8, fill=INK, visible="M.HOUR = %d" % h)
        if h % 3 == 0:
            p.t(bx - 6, PBASE + PNEG * PSC + 8, 36, 14, "%02d" % (h % 24), size=11, color=DIM, align="Center")
    p.t(PX0 - 62, PBASE + PNEG * PSC + 8, 50, 14, "hour", size=11, color=DIM, align="Right")
    if STYLE == 2:                                       # planned EV kWh: its own strip under the prices
        sb, sh = 770, 90
        p.t(30, sb - sh - 22, 120, 14, "PLANNED EV kWh", size=10, weight=700, color=SLATE)
        p.r(PX0 - 6, sb, 48 * SLOT + 8, 1.5, fill=DIM)
        p.t(PX0 - 52, sb - sh - 2, 40, 14, "80", size=10, color=DIM, align="Right")
        p.t(PX0 - 52, sb - 8, 40, 14, "0", size=10, color=DIM, align="Right")
        for h in range(48):
            bx = PX0 + h * SLOT
            p.r(bx + 3, sb - sh, SLOT - 6, sh, fill=SLATE, grow=("M.PL%d" % h, 0, 80), axis="y")
    return p


# ============================================================================================ page 5: peak
def page_peak():
    p = P("Peak")
    topbar(p, "Peak")
    p.card(16, 66, 624, 268, "This hour · forecast against the limit")
    p.v(30, 96, 150, 54, "M.PK_FC", size=44)
    p.t(186, 118, 40, 22, "kW", size=18, color=DIM)
    p.t(250, 100, 110, 16, "limit", size=11, color=DIM)
    p.v(250, 116, 70, 34, "M.PK_LIM", fmt="fixed0", size=28, align="Left")
    p.t(302, 124, 30, 20, "kW", size=14, color=DIM)
    p.v(390, 116, 80, 34, "M.PK_FCPCT", fmt="fixed0", size=28)
    p.t(474, 124, 70, 20, "% of limit", size=14, color=DIM)
    gauge(p, 36, 170, 584)
    p.cell(34, 226, 130, "energy so far", "M.PK_EKWH", "kWh", size=20)
    p.cell(184, 226, 130, "1-min mean", "M.PK_P1M", "kW", size=20)
    p.cell(334, 226, 120, "time left", "M.PK_TREMM", "min", size=20)
    p.cell(474, 226, 140, "stages shed", "M.PK_STEP", "of %d" % len(LAD), fmt=None, size=20)
    p.t(34, 290, 120, 16, "shed after", size=11, color=DIM)
    p.r(120, 294, 160, 8, fill=GREY_L, radius=4)
    p.r(120, 294, 160, 8, fill=AMBER, radius=4, grow=("M.PK_SHEDT", 0, 60))
    p.t(286, 290, 40, 16, "60 s", size=11, color=DIM)
    p.t(334, 290, 120, 16, "restore after", size=11, color=DIM)
    p.r(420, 294, 160, 8, fill=GREY_L, radius=4)
    p.r(420, 294, 160, 8, fill=TEAL, radius=4, grow=("M.PK_RESTT", 0, 120))
    p.t(586, 290, 44, 16, "120 s", size=11, color=DIM)
    p.t(34, 310, 560, 16, "last 2 minutes of the hour: no decisions", size=12, weight=700, color=BLUE,
        visible="M.PK_FROZEN")

    p.card(652, 66, 612, 268, "This month")
    p.t(670, 96, 200, 16, "highest hour", size=11, color=DIM)
    p.v(666, 112, 130, 54, "M.KP_PEAK", size=44)
    p.t(802, 134, 40, 22, "kW", size=18, color=DIM)
    p.t(670, 170, 40, 18, "day", size=13, color=DIM)
    p.v(700, 168, 34, 20, "M.KP_PEAKD", fmt=None, size=15)
    p.t(740, 170, 20, 18, "at", size=13, color=DIM)
    p.hhmm(760, 166, "M.KP_PEAKH", "M.KP_PEAKMI", 15, INK)
    p.lamp(870, 100, 14, "M.PK_ALMNR")
    p.t(890, 98, 360, 18, "limit cannot be kept with every stage shed", size=13, visible="M.PK_ALMNR")
    p.t(890, 98, 360, 18, "limit kept", size=13, color=DIM, visible="NOT M.PK_ALMNR")
    for k, var in enumerate(("M.KP_TOP1", "M.KP_TOP2", "M.KP_TOP3")):
        p.cell(890 + k * 120, 130, 110, "top %d" % (k + 1), var, "kW", size=20)
    p.cell(670, 226, 130, "sheds", "M.PK_SHEDS", "", fmt=None, size=20)
    p.cell(820, 226, 130, "restores", "M.PK_RESTS", "", fmt=None, size=20)
    p.cell(970, 226, 130, "last hour", "M.PK_LASTKWH", "kWh", size=20)
    p.cell(1110, 226, 140, "highest hour", "M.PK_MAXKWH", "kWh", size=20)

    # ladder
    p.card(16, 346, 1248, 252, "Shedding ladder · shed left to right, restored right to left")
    n = len(LAD)
    gap, tw = 22, (1248 - 36 - 22 * (n - 1)) / float(n)
    for k, st in enumerate(LAD, 1):
        x, y = 34 + (k - 1) * (tw + gap), 378
        sv = "M.PK_ST%d" % k
        p.r(x, y, tw, 206, fill=CARD, line=LINE, lw=1.5, radius=10,
            fill_by=(sv, [(n_, light) for n_, _, _, light in PK_ST]))
        p.e(x + 10, y + 10, 26, 26, fill=SLATE)
        p.t(x + 10, y + 14, 26, 18, str(k), size=14, weight=700, color=WHITE, align="Center")
        words = st["name"].replace(" to ", " to|").replace(", ", ",|").split("|") if len(st["name"]) > 16 else [st["name"]]
        if st["name"].startswith("Hot water"):
            words = ["Hot water heaters", "2 x 9 kW"]
        for j, wd in enumerate(words[:2]):
            p.t(x + 10, y + 44 + j * 18, tw - 16, 18, wd.strip(), size=13, weight=700 if j == 0 else 400,
                color=INK if j == 0 else DIM)
        p.t(x + 42, y + 16, tw - 50, 16, "EV" if st["kind"].startswith("ev") else "load", size=11, color=DIM,
            align="Right")
        p.v(x + 6, y + 86, 74, 34, "M.PK_KW%d" % k, size=26)
        p.t(x + 84, y + 98, 30, 18, "kW", size=13, color=DIM)
        p.t(x + 10, y + 122, tw - 20, 14, "frees now" if st["kind"].startswith("ev") else "rated", size=10, color=DIM)
        p.r(x + 10, y + 140, tw - 20, 28, fill=GREY, radius=14, fill_by=(sv, [(n_, c) for n_, _, c, _ in PK_ST]))
        p.per_value(x + 10, y + 145, tw - 20, 18, sv, [(n_, w) for n_, w, _, _ in PK_ST], size=12, color=WHITE,
                    weight=700, align="Center")
        for s, lab in PK_CNT.items():
            on = "%s = %d" % (sv, s) + (" AND (M.PK_TM%d > 0)" % k if s == 2 else "")
            p.v(x + 4, y + 174, 52, 22, "M.PK_TM%d" % k, size=16, visible=on)
            p.t(x + 60, y + 178, tw - 64, 16, lab, size=11, color=DIM, visible=on)
        if k < n:
            ax = x + tw + 5
            p.pg([(ax, y + 92), (ax + 12, y + 103), (ax, y + 114)], fill=FAINT)

    # energy cards
    cards = [("Import today", "M.KP_IMPD", "kWh", "fixed0"), ("Export today", "M.KP_EXPD", "kWh", "fixed0"),
             ("PV today", "M.KP_PVD", "kWh", "fixed0"), ("Use today", "M.KP_CONSD", "kWh", "fixed0"),
             ("Cost today", "M.KP_COSTDE", "EUR", "fixed2"), ("Import month", "M.KP_IMPM", "kWh", "fixed0"),
             ("Cost month", "M.KP_COSTME", "EUR", "fixed0"), ("CO2 today", "M.KP_CO2D", "kg", "fixed0")]
    cw = (1248 - 7 * 12) / 8.0
    for i, (lab, var, unit, f) in enumerate(cards):
        x = 16 + i * (cw + 12)
        p.r(x, 610, cw, 92, fill=CARD, line=LINE, lw=1, radius=12)
        p.cell(x + 12, 626, cw - 24, lab.upper(), var, unit, fmt=f, size=24)
    p.card(16, 714, 1248, 74, "Restore rule")
    p.t(34, 742, 1210, 18, "A stage returns when forecast + its kW x time left / 60 min stays below the limit - 5 % "
        "for 120 s, after its minimum off time; it is forced back after its maximum off time.", size=13, color=INK)
    return p


def pages():
    return [page_flow(), page_park(), page_price(), page_peak()]
