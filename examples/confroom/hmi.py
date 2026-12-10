"""Operator pages of the conference room floor: the floor plan (rooms coloured by state, animated supply duct with
a VAV damper per branch, floor card) with ONE room pop-up that shows the selected room (F.SELR; the program copies
that room's values to F.P_* and writes changed set values back), followed by AHU01's own five pages.
Everything per room comes from rooms.json."""
import importlib.util, json, os, sys
from pxhmi import Page

HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("ahu_hmi", os.path.join(HERE, "..", "ahu01", "hmi.py"))
A = importlib.util.module_from_spec(_s)
_s.loader.exec_module(A)

sys.path.insert(0, HERE)
import gen as G                                      # noqa: E402  (trend size)

F = "F."
W, H = A.W, A.H
PAGE, CARD, LINE, INK, DIM, FAINT = A.PAGE, A.CARD, A.LINE, A.INK, A.DIM, A.FAINT
SLATE, TEAL, OK, AMBER, RED, BLUE, WHITE, GREY = A.SLATE, A.TEAL, A.OK, A.AMBER, A.RED, A.BLUE, A.WHITE, A.GREY
WARM, COLD = A.WARM, A.COLD
C_COLD, C_OK, C_WARM = "#FFD6E6FA", "#FFDDF1E2", "#FFFBE0CC"      # room fill by comfort
CORR, WALL, DUCT, MARK = "#FFF7F8FA", "#FF4A5560", "#FFC9D6E2", "#FF3D8BD8"
NONE = "#00FFFFFF"
MODES = [(1, "Occupied", OK), (2, "Standby", BLUE), (3, "Unoccupied", GREY)]
ALARMS = [("A_CO2", "CO2 high"), ("A_T", "Temperature"), ("A_SEN", "Sensor"), ("A_VAV", "Airflow"),
          ("A_HV", "Heating valve"), ("A_CV", "Cooling valve"), ("A_CND", "Condensation")]


PH = 1080                                            # page height (AHU01's pages keep their 900)
SMALL = "#FF3A4650"                                  # small text on a tinted room: dark enough to read


class FP(A.P):
    def __init__(self, name):
        Page.__init__(self, name, W, PH, fill=PAGE)
        self.n = 0
        self.gate = None

    def v(self, x, y, w, h, var, fmt="fixed1", size=14, color=INK, weight=700, align="Right", visible=None):
        self.value(self.id(), x, y, w, h, F + var, fmt=fmt, size=size, color=color, weight=weight, align=align,
                   visible=self.g(visible))

    def seg(self, x, y, w, var, names, h=28, size=12):
        bw = w / len(names)
        for i, name in enumerate(names):
            bx = x + i * bw
            self.b(bx, y, bw, h, name, write=(F + var, str(i)), size=size)
            on = "%s%s = %d" % (F, var, i)
            self.r(bx, y, bw, h, fill=SLATE, line=SLATE, visible=on)
            self.t(bx, y + (h - 16) / 2, bw, 16, name, size=size, weight=700, color=WHITE, align="Center", visible=on)

    def setter(self, x, y, label, var, step, unit="", fmt="fixed0", lw=118, vw=52):
        """label, [-] value unit [+]"""
        self.t(x, y + 4, lw, 18, label, size=12, color=DIM)
        self.b(x + lw, y, 26, 24, "-", step=(F + var, -step), size=14)
        self.v(x + lw + 28, y + 3, vw, 20, var, fmt=fmt, size=14)
        self.t(x + lw + 30 + vw, y + 5, 34, 16, unit, size=11, color=DIM)
        self.b(x + lw + 64 + vw, y, 26, 24, "+", step=(F + var, step), size=14)

    def bar(self, x, y, w, var, col, h=6):
        self.r(x, y, w, h, fill="#FFE6EAEE", line="#FFE6EAEE", lw=0, radius=2)
        self.r(x, y, w, h, fill=col, line=col, lw=0, radius=2, grow=(F + var, 0, 100))


def marks(p, x0, y0, x1, y1, cond, pitch=36):
    """air marks along a straight duct piece, travelling from (x0, y0) to (x1, y1) in three phases (F.ANIM)"""
    horiz = y0 == y1
    length = abs(x1 - x0) if horiz else abs(y1 - y0)
    sign = 1 if (x1 > x0 or y1 > y0) else -1
    for k in range(3):
        d = 4 + pitch / 3 * k
        while d + 10 <= length:
            if horiz:
                x = x0 + sign * d - (10 if sign < 0 else 0)
                p.r(x, y0 - 1.5, 10, 3, fill=MARK, line=MARK, lw=0, radius=1, visible="%s AND %sANIM = %d" % (cond, F, k))
            else:
                y = y0 + sign * d - (10 if sign < 0 else 0)
                p.r(x0 - 1.5, y, 3, 10, fill=MARK, line=MARK, lw=0, radius=1, visible="%s AND %sANIM = %d" % (cond, F, k))
            d += pitch


def damper(p, cx, cy, var, vertical):
    """VAV damper in a branch: a small frame with the blade across the duct (shut), slanted or along it (open)"""
    v = F + var
    p.r(cx - 8, cy - 8, 16, 16, fill=WHITE, line=WALL, lw=1, radius=2)
    shut, part, opn = "%s < 5.0" % v, "%s >= 5.0 AND %s < 60.0" % (v, v), "%s >= 60.0" % v
    if vertical:                                     # air moves up / down: shut = blade lying across
        p.r(cx - 7, cy - 1.5, 14, 3, fill=GREY, line=GREY, lw=0, visible=shut)
        p.r(cx - 1.5, cy - 7, 3, 14, fill=TEAL, line=TEAL, lw=0, visible=opn)
    else:
        p.r(cx - 1.5, cy - 7, 3, 14, fill=GREY, line=GREY, lw=0, visible=shut)
        p.r(cx - 7, cy - 1.5, 14, 3, fill=TEAL, line=TEAL, lw=0, visible=opn)
    p.poly(p.id(), [(cx - 6, cy + 4), (cx - 4, cy + 6), (cx + 6, cy - 4), (cx + 4, cy - 6)], fill=TEAL, line=TEAL,
           line_width=0, visible=p.g(part))


def room_box(p, k, r):
    n = r["name"]
    x, y, w, h = r["plan"]
    d = lambda s: "%s%s_%s" % (F, n, s)
    p.r(x, y, w, h, fill=C_OK, line=WALL, lw=2, fill_by=(d("COMF"), [(0, C_COLD), (1, C_OK), (2, C_WARM)]))
    p.r(x, y, w, h, fill="#FFE4E7EA", line=WALL, lw=2, visible=d("TBAD"))                     # no temperature: no comfort colour
    p.r(x + 4, y + 4, w - 8, h - 8, fill=NONE, line=OK, lw=3, visible=d("OCC"))             # occupied: green frame
    p.r(x + 4, y + 4, w - 8, h - 8, fill=NONE, line=RED, lw=3, visible=d("ALM"))             # alarm: red frame
    p.t(x + 12, y + 10, 70, 22, n, size=16, weight=700)
    p.t(x + 12, y + 32, w - 50, 16, "%s · %d seats · %d m2" % (r["label"], r["people"], r["area"]) if w >= 200
        else "%s · %d seats" % (r["label"], r["people"]), size=11, color=SMALL)
    p.value(p.id(), x + 10, y + 54, 64, 34, d("RT"), fmt="fixed1", size=26, weight=700, color=INK, align="Right",
            visible="NOT " + d("TBAD"))
    p.t(x + 76, y + 64, 26, 18, "°C", size=13, color=SMALL, visible="NOT " + d("TBAD"))
    p.t(x + 12, y + 56, 90, 30, "fault", size=24, weight=700, color=RED, visible=d("TBAD"))  # never a wrong number
    # person: head and shoulders, green while occupied
    px, py = x + w - (52 if w >= 200 else 32), y + 56   # a small room: clear of the unit
    occ = [(0, "#FFC3CAD1"), (1, OK)]
    p.e(px + 5, py, 10, 10, fill="#FFC3CAD1", line=NONE, lw=0, fill_by=(d("OCC"), occ))
    p.r(px, py + 12, 20, 14, fill="#FFC3CAD1", line=NONE, lw=0, radius=6, fill_by=(d("OCC"), occ))
    p.value(p.id(), x + 10, y + 92, 50, 20, d("CO2"), fmt="fixed0", size=15, weight=700, color=INK, align="Right",
            visible="NOT " + d("CBAD"))
    p.t(x + 63, y + 95, 26, 16, "ppm", size=11, color=SMALL, visible="NOT " + d("CBAD"))
    p.t(x + 12, y + 93, 76, 18, "CO2 fault", size=13, weight=700, color=RED, visible=d("CBAD"))
    p.t(x + 90, y + 95, 32, 16, "rogue", size=11, weight=700, color=A.AMBER, visible=d("ROG"))
    for m, word, col in MODES:
        p.t(x + 12, y + 116, 76, 18, word, size=13, weight=700, color=col, visible="%s = %d" % (d("MODE"), m))
    p.t(x + w - 52, y + 118, 44, 16, "forced", size=11, weight=700, color=A.AMBER, align="Right", visible="%s > 0" % d("FRC"))
    p.value(p.id(), x + 8, y + 138, 30, 16, d("RH"), fmt="fixed0", size=12, weight=400, color=SMALL, align="Right",
            visible="NOT " + d("HBAD"))
    p.t(x + 40, y + 138, 24, 16, "%", size=12, color=SMALL, visible="NOT " + d("HBAD"))
    p.t(x + 10, y + 138, 50, 16, "RH fault", size=11, weight=700, color=RED, visible=d("HBAD"))
    p.value(p.id(), x + 58, y + 138, 34, 16, d("FLOW"), fmt="fixed0", size=12, weight=400, color=SMALL, align="Right")
    p.t(x + 94, y + 138, 24, 16, "l/s", size=12, color=SMALL)
    bw = (w - 60) / 2
    p.bar(x + 12, y + 160, bw, "%s_HV" % n, WARM)
    p.bar(x + 18 + bw, y + 160, bw, "%s_CV" % n, COLD)
    p.t(x + 12, y + 172, 46, 16, "ALARM", size=12, weight=700, color=RED, visible=d("ALM"))
    p.t(x + 60, y + 173, 50, 16, "interlock", size=11, weight=700, color=A.AMBER,       # 2 = sensor fault position: the tile
        visible="%s = 1 OR %s = 3" % (d("ILK"), d("ILK")))                               # says "fault", not interlock
    p.t(x + w - 46, y + 173, 38, 16, "hand", size=11, weight=700, color=A.AMBER, align="Right",
        visible="%s%s_HVM_EN OR %s%s_CVM_EN" % (F, n, F, n))                              # a valve by hand
    p.r(x, y, w, h, fill=NONE, line=TEAL, lw=4, visible="%sSELR = %d" % (F, k))               # the room in the pop-up
    p.b(x, y, w, h, " ", write=(F + "SELR", str(k)), fill=NONE, lw=0)                         # click: open the pop-up


def branch(p, r, N_Y, S_Y, W_X):
    n = r["name"]
    x, y, w, h = r["plan"]
    run = "%s%s_FLOW > 1.0" % (F, n)
    if y + h <= N_Y:                                 # room on the north side: branch goes up from the corridor duct
        bx = x + w - 20
        p.r(bx - 3, y + h - 14, 6, N_Y - (y + h) + 14, fill=DUCT, line=DUCT, lw=0)
        marks(p, bx, N_Y - 6, bx, y + h - 14, run, pitch=18)
        p.r(bx - 9, y + h - 17, 18, 4, fill=WALL, line=WALL, lw=0, radius=1)
        damper(p, bx, (N_Y + y + h) / 2 + 1, n + "_DMP", True)
    elif y >= S_Y:                                   # south side: branch goes down
        bx = x + w - 20
        p.r(bx - 3, S_Y, 6, y - S_Y + 14, fill=DUCT, line=DUCT, lw=0)
        marks(p, bx, S_Y + 6, bx, y + 14, run, pitch=18)
        p.r(bx - 9, y + 13, 18, 4, fill=WALL, line=WALL, lw=0, radius=1)
        damper(p, bx, (S_Y + y) / 2 - 1, n + "_DMP", True)
    elif x + w > W_X:                                # east side or the middle: no duct there (the lounge fills the east)
        raise ValueError("%s: plan %s is not on the north (bottom <= %d), south (top >= %d) or west (right <= %d) "
                         "side; the plan has no east supply duct: draw one in floor_page() and branch() first"
                         % (n, r["plan"], N_Y, S_Y, W_X))
    else:                                            # west side: branch goes left
        by = y + h / 2
        p.r(x + w - 14, by - 3, W_X - (x + w) + 14, 6, fill=DUCT, line=DUCT, lw=0)
        marks(p, W_X - 6, by, x + w - 14, by, run, pitch=18)
        p.r(x + w - 17, by - 9, 4, 18, fill=WALL, line=WALL, lw=0, radius=1)
        damper(p, (W_X + x + w) / 2 + 1, by, n + "_DMP", False)


def floor_page(cfg):
    rooms = cfg["rooms"]
    p = FP("Floor")
    # ---- banner ----
    p.r(0, 0, W, 72, fill=SLATE, line=SLATE, lw=0)
    p.t(20, 8, 420, 32, cfg["title"], size=24, weight=700, color=WHITE)
    sub = "#FFB9C4CE"
    p.t(20, 44, 300, 18, "%d rooms · one room type · supplied by AHU01" % len(rooms), size=12, color=sub)
    p.t(470, 8, 120, 14, "BUILDING", size=11, weight=700, color=sub)
    p.t(470, 24, 150, 28, "In use", size=20, weight=700, color="#FF8FE0A8", visible=F + "SCHED")
    p.t(470, 24, 150, 28, "Closed", size=20, weight=700, color="#FFD3DAE0", visible="NOT " + F + "SCHED")
    p.t(470, 52, 150, 14, "holiday", size=11, color="#FFFFC98A", visible=F + "HOLIDAY")
    p.t(600, 8, 120, 14, "SCHEDULE", size=11, weight=700, color=sub)
    p.seg(600, 24, 216, "SCH_OVR", ["Auto", "In use", "Closed"], h=30)
    p.t(836, 8, 120, 14, "LOCAL TIME", size=11, weight=700, color=sub)
    p.v(832, 24, 30, 26, "CLK_H", fmt=None, size=20, color=WHITE)
    p.t(863, 24, 8, 26, ":", size=20, weight=700, color=WHITE)
    p.v(868, 24, 30, 26, "CLK_M", fmt=None, size=20, color=WHITE, align="Left", visible="%sCLK_M >= 10" % F)
    p.t(868, 24, 14, 26, "0", size=20, weight=700, color=WHITE, visible="%sCLK_M < 10" % F)
    p.v(880, 24, 18, 26, "CLK_M", fmt=None, size=20, color=WHITE, align="Left", visible="%sCLK_M < 10" % F)
    for i, dn in enumerate(["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]):
        p.t(836, 52, 40, 14, dn, size=11, color=sub, visible="%sDOW = %d" % (F, i))
    p.v(866, 52, 22, 14, "CAL_D", fmt=None, size=11, color=sub, weight=400)
    p.t(889, 52, 6, 14, ".", size=11, color=sub)
    p.v(892, 52, 20, 14, "CAL_MO", fmt=None, size=11, color=sub, weight=400, align="Left")
    p.t(950, 8, 160, 14, "OUTDOOR (MODEL)", size=11, weight=700, color=sub)
    p.b(950, 24, 34, 30, "-5", step=(F + "OT", -5))
    p.v(988, 26, 54, 26, "OT", size=20, color=WHITE)
    p.t(1044, 32, 30, 18, "°C", size=13, color=sub)
    p.b(1076, 24, 34, 30, "+5", step=(F + "OT", 5))
    p.t(1140, 8, 120, 14, "ALARMS", size=11, weight=700, color=sub)
    p.r(1140, 24, 44, 30, fill="#FF3A4856", line="#FF3A4856", radius=6, fill_by=(F + "N_ALM", [(0, "#FF3A4856"), (1, RED)]))
    p.v(1140, 28, 44, 22, "N_ALM", fmt=None, size=16, color=WHITE, align="Center")
    p.b(1192, 24, 60, 30, "Ack", write=(F + "ACK_CMD", "TRUE"))
    p.t(1280, 8, 150, 14, "TIME LAPSE (ROOMS)", size=11, weight=700, color=sub)
    for i, ff in enumerate((1, 5, 10)):
        bx = 1280 + i * 46
        p.b(bx, 24, 44, 30, "x%d" % ff, write=(F + "FF", "%d.0" % ff), size=12)
        on = "%sFF > %g AND %sFF < %g" % (F, ff - 0.5, F, ff + 0.5)
        p.r(bx, 24, 44, 30, fill=AMBER if ff > 1 else TEAL, line=NONE, lw=0, visible=on)
        p.t(bx, 31, 44, 16, "x%d" % ff, size=12, weight=700, color=WHITE, align="Center", visible=on)
    p.b(1456, 20, 124, 36, "AHU01  >", page="Overview")

    # ---- the plan ----
    xs = [r["plan"][0] for r in rooms] + [r["plan"][0] + r["plan"][2] for r in rooms]
    X0, X1 = 24, 728
    Y0, Y1 = 120, 792
    N_Y, S_Y, W_X = 336, 576, 184                    # centre lines of the corridor ducts
    p.t(X0, 88, 400, 22, "Floor plan", size=15, weight=700)
    p.t(X0 + 100, 92, 520, 16, "click a room for its panel · green frame = occupied · red frame = alarm", size=11, color=DIM)
    p.r(X0 - 4, Y0 - 4, X1 - X0 + 8, Y1 - Y0 + 8, fill=CORR, line=WALL, lw=3)
    # core and lounge inside the corridor ring
    p.r(214, 366, 226, 180, fill="#FFE3E7EB", line="#FFB7BFC7", lw=1)
    p.t(224, 372, 200, 16, "CORE", size=11, weight=700, color=DIM)
    p.t(224, 388, 200, 14, "stairs · lifts", size=11, color=DIM)
    p.r(264, 470, 76, 60, fill=WHITE, line="#FFB7BFC7", lw=1, radius=4)
    p.t(264, 478, 76, 16, "AHU01", size=12, weight=700, align="Center")
    p.t(264, 494, 76, 14, "shaft", size=11, color=DIM, align="Center")
    p.e(292, 510, 12, 12, fill=GREY, line=NONE, lw=0, fill_by=(F + "AHU_RUN", [(0, GREY), (1, OK)]))
    p.r(450, 366, 268, 180, fill="#FFF1EEE6", line="#FFB7BFC7", lw=1)
    p.t(460, 372, 200, 16, "LOUNGE", size=11, weight=700, color=DIM)
    p.t(460, 388, 200, 14, "no room control", size=11, color=DIM)
    p.t(X0 + 150, N_Y - 19, 80, 16, "corridor", size=11, color=FAINT)
    # supply duct: riser from the shaft, the two corridor runs, the link on the west side
    run = F + "AHU_RUN"
    RX = 302
    for (ax, ay, bx, by) in ((RX, 470, RX, N_Y), (40, N_Y, 712, N_Y), (W_X, N_Y, W_X, S_Y), (40, S_Y, 712, S_Y)):
        p.r(min(ax, bx) - 4, min(ay, by) - 4, abs(bx - ax) + 8, abs(by - ay) + 8, fill=DUCT, line=DUCT, lw=0, radius=3)
    marks(p, RX, 470, RX, N_Y, run)
    marks(p, RX, N_Y, 712, N_Y, run)
    marks(p, RX, N_Y, 40, N_Y, run)
    marks(p, W_X, N_Y, W_X, S_Y, run)
    marks(p, W_X, S_Y, 712, S_Y, run)
    marks(p, W_X, S_Y, 40, S_Y, run)
    for r in rooms:
        branch(p, r, N_Y, S_Y, W_X)
    for k, r in enumerate(rooms, start=1):
        room_box(p, k, r)
    # legend
    lx, ly = X0, Y1 + 14
    for i, (col, txt) in enumerate(((C_COLD, "below heating set value"), (C_OK, "comfortable"), (C_WARM, "above cooling set value"))):
        p.r(lx + i * 190, ly, 16, 16, fill=col, line=WALL, lw=1)
        p.t(lx + 22 + i * 190, ly, 160, 16, txt, size=11, color=DIM)
    p.r(lx + 570, ly + 4, 22, 6, fill=WARM, line=WARM, lw=0, radius=2)
    p.t(lx + 596, ly, 50, 16, "heating", size=11, color=DIM)
    p.r(lx + 646, ly + 4, 22, 6, fill=COLD, line=COLD, lw=0, radius=2)
    p.t(lx + 672, ly, 50, 16, "cooling", size=11, color=DIM)

    # ---- floor card ----
    cx, cy, cw = 748, 84, 292
    p.card(cx, cy, cw, PH - 96, "Floor")
    y = cy + 34
    for i, hd in enumerate(("avg", "low", "high")):
        p.t(cx + 110 + i * 58, y, 54, 14, hd, size=11, color=DIM, align="Right")
    y += 16
    for label, q, fmt, unit in (("Temperature", "T", "fixed1", "°C"), ("CO2", "CO2", "fixed0", "ppm"), ("Humidity", "RH", "fixed0", "%RH")):
        p.t(cx + 16, y + 2, 90, 18, label, size=13)
        p.t(cx + 16, y + 19, 30, 14, unit, size=11, color=DIM)
        p.v(cx + 50, y + 19, 14, 14, q + "_N", fmt=None, size=11, color=DIM, weight=700)   # rooms that count
        p.t(cx + 67, y + 19, 40, 14, "of %d" % len(rooms), size=11, color=DIM)
        some = "%s%s_N > 0" % (F, q)
        for i, s in enumerate(("AVG", "MIN", "MAX")):
            p.v(cx + 110 + i * 58, y + 2, 54, 20, "%s_%s" % (q, s), fmt=fmt, size=15, color=INK if i == 0 else DIM, visible=some)
        p.t(cx + 120, y + 2, 160, 20, "no value", size=14, weight=700, color=RED, align="Right", visible="%s%s_N = 0" % (F, q))
        y += 38
    p.t(cx + 16, y - 2, cw - 32, 14, "a room with a faulted sensor is left out", size=11, color=DIM)
    y += 16

    def rule(title):
        nonlocal y
        p.r(cx + 16, y + 2, cw - 32, 1, fill=LINE, line=LINE, lw=0)
        p.t(cx + 16, y + 9, 260, 14, title.upper(), size=11, weight=700, color=DIM)
        y += 28

    def row(label, var, unit, fmt="fixed0", lamp=None, col=OK):
        nonlocal y
        p.t(cx + 16, y + 2, 150, 18, label, size=13)
        if lamp:
            p.e(cx + cw - 34, y + 3, 14, 14, fill=GREY, line=NONE, lw=0, fill_by=(F + lamp, [(0, "#FFC3CAD1"), (1, col)]))
        else:
            p.v(cx + 168, y, 64, 20, var, fmt=fmt, size=15)
            p.t(cx + 236, y + 4, 44, 16, unit, size=11, color=DIM)
        y += 24

    rule("Rooms")
    row("Occupied rooms", "N_OCC", "of %d" % len(rooms), fmt=None)
    row("Rooms in alarm", "N_ALM", "", fmt=None)
    row("Airflow, measured", "Q_TOT", "l/s")
    row("Airflow, set", "QSP_TOT", "l/s")
    rule("Start / stop order")
    steps = [(0, "Closed", "waits for: schedule or an occupied room"),
             (1, "AHU01 requested", "waits for: supply fan running"),
             (2, "Hold-off after start", "waits for: hold-off time"),
             (3, "In operation", "waits for: no schedule, no occupied room"),
             (4, "Run-on", "waits for: run-on time, or a new request")]
    for k, name, waits in steps:
        on = "%sFSQ = %d" % (F, k)
        p.t(cx + 16, y, 190, 20, "%d  %s" % (k, name), size=15, weight=700, color=TEAL if k == 3 else INK, visible=on)
        p.t(cx + 16, y + 22, cw - 32, 14, waits, size=11, color=DIM, visible=on)
    p.t(cx + 16, y + 40, 80, 14, "step time", size=11, color=DIM)
    p.v(cx + 70, y + 38, 50, 16, "FSQ_T", fmt="fixed0", size=12)
    p.t(cx + 123, y + 40, 12, 14, "s", size=11, color=DIM)
    p.t(cx + 150, y + 40, 60, 14, "still waits", size=11, color=DIM, visible="%sFSQ_LEFT > 0.0" % F)
    p.v(cx + 208, y + 38, 44, 16, "FSQ_LEFT", fmt="fixed0", size=12, visible="%sFSQ_LEFT > 0.0" % F)
    p.t(cx + 255, y + 40, 12, 14, "s", size=11, color=DIM, visible="%sFSQ_LEFT > 0.0" % F)
    p.t(cx + 150, y + 2, 130, 16, "fan did not start", size=12, weight=700, color=RED, align="Right", visible=F + "FSQ_ALM")
    y += 60
    row("After hours request", None, None, lamp="AFTER_H", col=AMBER)
    rule("Air handling unit AHU01")
    row("Supply fan running", None, None, lamp="AHU_RUN")
    p.t(cx + 150, y - 44, 130, 14, "link lost", size=11, weight=700, color=RED, align="Right", visible=F + "AHU_BAD")   # on the heading's line
    for label, var, unit, fmt, bad in (("Supply air", "T_SUP", "°C", "fixed1", "TSUP_BAD"), ("Duct pressure", "P_DUCT", "Pa", "fixed0", "P_BAD")):
        p.t(cx + 16, y + 2, 150, 18, label, size=13)              # a value from a dead link or out of its range is not shown
        p.v(cx + 168, y, 64, 20, var, fmt=fmt, size=15, visible="NOT %s%s" % (F, bad))
        p.t(cx + 236, y + 4, 44, 16, unit, size=11, color=DIM, visible="NOT %s%s" % (F, bad))
        p.t(cx + 168, y + 2, 100, 18, "no value", size=13, weight=700, color=RED, align="Right", visible=F + bad)
        y += 24
    rule("Duct pressure reset")
    row("Active (else frozen)", None, None, lamp="RST_ACT")
    row("Pressure set value", "P_RST", "Pa")
    row("Most open damper", "DMP_REQ", "%")
    row("Last step", "RST_STEP", "Pa")
    p.t(cx + 16, y, cw - 32, 14, "every 2 min: above 90 % +4 Pa, below 70 % -2 Pa", size=11, color=DIM)
    y += 18
    p.t(cx + 16, y + 2, 120, 16, "Rogue zones left out", size=12)
    p.v(cx + 140, y, 20, 18, "N_ROGUE", fmt=None, size=13)
    y += 20
    for k, r in enumerate(rooms):
        p.t(cx + 16 + (k % 6) * 44, y + (k // 6) * 15, 42, 14, r["name"], size=11, weight=700, color=AMBER,
            visible="%s%s_ROG" % (F, r["name"]))
    y += 34
    p.t(cx + 16, y + 6, 60, 16, "Reset", size=12, color=DIM)
    p.b(cx + 150, y, 60, 26, "Off", write=(F + "RST_EN", "FALSE"), size=12)
    p.b(cx + 212, y, 60, 26, "On", write=(F + "RST_EN", "TRUE"), size=12)
    p.r(cx + 150, y, 60, 26, fill=SLATE, line=SLATE, visible="NOT " + F + "RST_EN")
    p.t(cx + 150, y + 5, 60, 16, "Off", size=12, weight=700, color=WHITE, align="Center", visible="NOT " + F + "RST_EN")
    p.r(cx + 212, y, 60, 26, fill=TEAL, line=TEAL, visible=F + "RST_EN")
    p.t(cx + 212, y + 5, 60, 16, "On", size=12, weight=700, color=WHITE, align="Center", visible=F + "RST_EN")
    assert y + 30 < PH - 12, y

    # ---- the room pop-up: one panel for every room ----
    x0, y0, w, ph = 1056, 84, 528, PH - 96
    p.r(x0, y0, w, ph, fill=CARD, line=LINE, radius=12, visible="%sSELR = 0" % F)
    p.t(x0, y0 + 380, w, 22, "Click a room on the plan", size=15, color=DIM, align="Center", visible="%sSELR = 0" % F)
    p.gate = "%sSELR > 0" % F
    p.r(x0 + 4, y0 + 6, w, ph, fill="#30000000", line=NONE, lw=0, radius=12)
    p.r(x0, y0, w, ph, fill=CARD, line=SLATE, lw=2, radius=12)
    p.r(x0, y0, w, 40, fill=SLATE, line=SLATE, lw=0, radius=12)
    p.r(x0, y0 + 20, w, 20, fill=SLATE, line=SLATE, lw=0)
    for k, r in enumerate(rooms, start=1):
        p.t(x0 + 16, y0 + 8, 330, 24, "%s  %s · %d seats · %d m2" % (r["name"], r["label"], r["people"], r["area"]),
            size=16, weight=700, color=WHITE, visible="%sSELR = %d" % (F, k))
    p.t(x0 + w - 190, y0 + 12, 100, 18, "ALARM", size=13, weight=700, color="#FFFF9C94", align="Right", visible=F + "P_ALM")
    p.b(x0 + w - 78, y0 + 6, 66, 28, "Close", write=(F + "SELR", "0"), size=12)
    p.t(x0 + w - 300, y0 + 12, 110, 18, "loading ...", size=12, color="#FFFFE2A8", visible="%sPOP_LOCK > 0.0" % F)
    ix, iw = x0 + 16, w - 32

    def head(y, title):
        p.r(ix, y, iw, 1, fill=LINE, line=LINE, lw=0)
        p.t(ix, y + 8, 300, 14, title.upper(), size=11, weight=700, color=DIM)

    # occupancy
    y = y0 + 48
    p.t(ix, y, 300, 14, "OCCUPANCY", size=11, weight=700, color=DIM)
    p.e(ix, y + 26, 16, 16, fill=GREY, line=NONE, lw=0, fill_by=(F + "P_PIR", [(0, "#FFC3CAD1"), (1, OK)]))
    p.t(ix + 22, y + 25, 30, 18, "PIR", size=12, color=DIM)
    for m, word, col in MODES:
        p.t(ix + 60, y + 20, 150, 28, word, size=20, weight=700, color=col, visible="%sP_MODE = %d" % (F, m))
    p.t(ix + 214, y + 27, 60, 16, "held for", size=11, color=DIM, visible=F + "P_OCC")
    p.v(ix + 262, y + 25, 44, 18, "P_HOLD", fmt="fixed0", size=13, visible=F + "P_OCC")
    p.t(ix + 310, y + 27, 20, 16, "s", size=11, color=DIM, visible=F + "P_OCC")
    p.t(ix + 356, y + 27, 50, 16, "people", size=11, color=DIM)
    p.b(ix + 402, y + 20, 26, 26, "-", step=(F + "P_PPL", -1), size=14)
    p.v(ix + 430, y + 24, 34, 20, "P_PPL", fmt=None, size=15, align="Center")
    p.b(ix + 466, y + 20, 26, 26, "+", step=(F + "P_PPL", 1), size=14)
    p.t(ix, y + 58, 60, 16, "Mode", size=12, color=DIM)
    p.seg(ix + 60, y + 52, 432, "P_OVR", ["Auto", "Occupied", "Standby", "Unoccupied"], h=28)
    frc = "%sP_FRC > 0" % F
    p.t(ix + 60, y + 84, 200, 14, "forced by the operator, back to Auto in", size=11, color=AMBER, weight=700, visible=frc)
    p.v(ix + 268, y + 83, 50, 16, "P_OVRL", fmt="fixed0", size=12, visible=frc)
    p.t(ix + 322, y + 84, 20, 14, "s", size=11, color=DIM, visible=frc)

    # temperature
    y = y0 + 152
    head(y, "Temperature")
    bad = F + "P_TBAD"
    p.v(ix, y + 28, 104, 46, "P_RT", size=38, visible="NOT " + bad)
    p.t(ix + 108, y + 46, 30, 22, "°C", size=16, color=DIM, visible="NOT " + bad)
    p.t(ix, y + 30, 140, 44, "fault", size=34, weight=700, color=RED, visible=bad)
    for cmf, word, col in ((0, "cool", COLD), (1, "comfortable", OK), (2, "warm", WARM)):
        p.t(ix, y + 78, 140, 18, word, size=13, weight=700, color=col, visible="%sP_COMF = %d AND NOT %s" % (F, cmf, bad))
    p.t(ix, y + 78, 160, 18, "sensor: safe positions", size=13, weight=700, color=RED, visible=F + "P_TFLT")
    cx2 = ix + 170
    p.t(cx2, y + 30, 110, 16, "Heating set value", size=12, color=DIM)
    p.v(cx2 + 108, y + 28, 46, 20, "P_SPH", size=15, color=WARM)
    p.t(cx2, y + 54, 110, 16, "Cooling set value", size=12, color=DIM)
    p.v(cx2 + 108, y + 52, 46, 20, "P_SPC", size=15, color=COLD)
    p.t(cx2, y + 80, 60, 16, "Offset", size=12, color=DIM)
    p.b(cx2 + 52, y + 75, 40, 26, "-0.5", step=(F + "P_OFS10", -5), size=12)
    p.v(cx2 + 94, y + 78, 40, 20, "P_OFS", size=14, align="Center")
    p.b(cx2 + 136, y + 75, 40, 26, "+0.5", step=(F + "P_OFS10", 5), size=12)
    for j, (word, val, en, man, col) in enumerate((("Heating valve", "P_HV", "P_HVM_EN", "P_HVM", WARM),
                                                    ("Cooling valve", "P_CV", "P_CVM_EN", "P_CVM", COLD))):
        vx, vy = ix + 4 + j * 250, y + 110
        p.t(vx, vy + 4, 84, 16, word, size=12, color=DIM)
        p.v(vx + 84, vy + 2, 36, 20, val, fmt="fixed0", size=15)
        p.t(vx + 122, vy + 6, 14, 16, "%", size=11, color=DIM)
        p.bar(vx, vy + 26, 136, val, col, h=7)
        on = F + en
        p.b(vx + 144, vy, 44, 24, "Auto", write=(F + en, "FALSE"), size=11)
        p.b(vx + 190, vy, 44, 24, "Hand", write=(F + en, "TRUE"), size=11)
        p.r(vx + 144, vy, 44, 24, fill=SLATE, line=SLATE, visible="NOT " + on)
        p.t(vx + 144, vy + 5, 44, 14, "Auto", size=11, weight=700, color=WHITE, align="Center", visible="NOT " + on)
        p.r(vx + 190, vy, 44, 24, fill=AMBER, line=AMBER, visible=on)
        p.t(vx + 190, vy + 5, 44, 14, "Hand", size=11, weight=700, color=WHITE, align="Center", visible=on)
        p.b(vx + 144, vy + 28, 30, 22, "-10", step=(F + man, -10), size=11, visible=on)
        p.v(vx + 176, vy + 30, 26, 18, man, fmt="fixed0", size=12, align="Center", visible=on)
        p.b(vx + 204, vy + 28, 30, 22, "+10", step=(F + man, 10), size=11, visible=on)
    for code, word in ((1, "INTERLOCK: never both valves open, the other one is held shut"),
                       (2, "SENSOR FAULT: no temperature, valves at their safe positions"),
                       (3, "INTERLOCK: condensation risk, cooling valve held shut")):
        p.r(ix, y + 164, iw, 22, fill="#FFFCEBCB", line=AMBER, lw=1, radius=4, visible="%sP_ILK = %d" % (F, code))
        p.t(ix + 8, y + 167, iw - 16, 16, word, size=12, weight=700, color="#FF7A4B00", visible="%sP_ILK = %d" % (F, code))

    # comfort set values per mode
    y = y0 + 346
    head(y, "Comfort set values")
    for i, (word, hs, cs) in enumerate((("Occupied", "P_H_OCC", "P_C_OCC"), ("Standby", "P_H_STBY", "P_C_STBY"),
                                        ("Unoccupied", "P_H_UNOCC", "P_C_UNOCC"))):
        bx = ix + 62 + i * 146
        p.t(bx, y + 26, 130, 16, word, size=12, weight=700, align="Center")
        for j, (var, col) in enumerate(((hs, WARM), (cs, COLD))):
            yy = y + 44 + j * 28
            p.b(bx + 8, yy, 26, 24, "-", step=(F + var, -1), size=14)
            p.v(bx + 38, yy + 3, 54, 20, var, size=14, color=col, align="Center")
            p.b(bx + 96, yy, 26, 24, "+", step=(F + var, 1), size=14)
    p.t(ix, y + 48, 60, 16, "Heating", size=12, color=DIM)
    p.t(ix, y + 76, 60, 16, "Cooling", size=12, color=DIM)

    # air quality
    y = y0 + 452
    head(y, "Air quality")
    p.v(ix, y + 26, 90, 40, "P_CO2", fmt="fixed0", size=32, visible="NOT %sP_CBAD" % F)
    p.t(ix + 94, y + 42, 40, 20, "ppm", size=13, color=DIM, visible="NOT %sP_CBAD" % F)
    p.t(ix, y + 30, 130, 34, "fault", size=28, weight=700, color=RED, visible=F + "P_CBAD")
    p.v(ix, y + 70, 40, 22, "P_RH", fmt="fixed0", size=18, visible="NOT %sP_HBAD" % F)
    p.t(ix + 44, y + 74, 40, 18, "%RH", size=12, color=DIM, visible="NOT %sP_HBAD" % F)
    p.t(ix, y + 72, 84, 20, "RH fault", size=14, weight=700, color=RED, visible=F + "P_HBAD")
    p.t(ix + 88, y + 74, 60, 18, "dew point", size=11, color=DIM)
    p.v(ix + 138, y + 72, 36, 20, "P_TDEW", size=13)
    p.t(ix + 176, y + 75, 18, 16, "°C", size=11, color=DIM)
    p.t(ix, y + 96, 180, 16, "chilled water", size=11, color=DIM)
    p.v(ix + 70, y + 94, 36, 18, "T_CHW", size=12)
    p.t(ix + 108, y + 96, 80, 16, "°C, guard 2 K", size=11, color=DIM)
    p.t(ix, y + 112, 60, 14, "guard on", size=11, weight=700, color=AMBER, visible=F + "P_GRD")   # indication; the alarm only when cooling is wanted
    sx = ix + 196
    p.setter(sx, y + 26, "CO2 set value", "P_CO2_SP", 50, "ppm")
    p.setter(sx, y + 54, "CO2 limit", "P_CO2_LIM", 50, "ppm")
    p.setter(sx, y + 82, "Humidity limit", "P_RH_LIM", 5, "%RH")

    # ventilation
    y = y0 + 572
    head(y, "Ventilation (VAV)")
    p.t(ix, y + 30, 50, 16, "Airflow", size=12, color=DIM)
    p.v(ix + 50, y + 26, 54, 22, "P_FLOW", fmt="fixed0", size=18)
    p.t(ix + 108, y + 30, 30, 16, "of", size=12, color=DIM)
    p.v(ix + 122, y + 26, 46, 22, "P_VSP", fmt="fixed0", size=18, color=TEAL)
    p.t(ix + 172, y + 30, 30, 16, "l/s", size=12, color=DIM)
    p.bar(ix + 214, y + 30, 282, "P_VPCT", "#FFB9DCDD", h=12)      # set value, then the measured flow over it: 0..this room's maximum
    p.r(ix + 214, y + 33, 282, 6, fill=TEAL, line=TEAL, lw=0, radius=2, grow=(F + "P_QPCT", 0, 100))
    p.t(ix + 214, y + 44, 30, 14, "0", size=11, color=DIM)
    p.v(ix + 440, y + 44, 36, 14, "P_QMAX", fmt="fixed0", size=11, color=DIM, weight=400)
    p.t(ix + 478, y + 44, 20, 14, "l/s", size=11, color=DIM)
    p.t(ix, y + 62, 70, 16, "Supply air", size=12, color=DIM)
    p.v(ix + 62, y + 60, 40, 20, "T_SUP", size=14, visible="NOT %sTSUP_BAD" % F)
    p.t(ix + 62, y + 62, 40, 16, "--", size=13, weight=700, color=RED, align="Right", visible=F + "TSUP_BAD")
    p.t(ix + 104, y + 63, 70, 16, "°C (AHU01)", size=11, color=DIM)
    p.t(ix + 180, y + 62, 60, 16, "Minimum", size=12, color=DIM)
    p.v(ix + 232, y + 60, 36, 20, "P_QMIN", fmt="fixed0", size=14)
    p.t(ix + 290, y + 62, 50, 16, "Damper", size=12, color=DIM)
    p.v(ix + 336, y + 60, 36, 20, "P_DMP", fmt="fixed0", size=14)
    p.t(ix + 374, y + 63, 14, 16, "%", size=11, color=DIM)
    p.bar(ix + 396, y + 66, 100, "P_DMP", TEAL, h=7)

    # alarms
    y = y0 + 660
    head(y, "Alarms")
    for i, (var, word) in enumerate(ALARMS):
        ax, ay = ix + (i % 4) * 112, y + 28 + (i // 4) * 22
        p.e(ax, ay + 2, 13, 13, fill="#FFD3DAE0", line=NONE, lw=0, fill_by=(F + "P_" + var, [(0, "#FFD3DAE0"), (1, RED)]))
        p.t(ax + 18, ay, 92, 16, word, size=12)
    p.b(ix + 448, y + 28, 48, 38, "Ack", write=(F + "ACK_CMD", "TRUE"), size=12)
    p.t(ix + 90, y + 8, 200, 14, "sensor value flat (warning)", size=11, weight=700, color=A.AMBER,
        visible=F + "P_FLW")                         # maintenance warning only: nothing acts on it
    p.t(ix + 300, y + 8, 196, 14, "not acknowledged", size=11, color=RED, align="Right",
        visible="%sP_AST = 1 OR %sP_AST = 3" % (F, F))

    # trend of the room temperature: the program keeps the samples and the page draws them as columns (the chart
    # object has a 12 hour time axis, a legend with the port's name and a layout of its own)
    y = y0 + 738
    head(y, "Room temperature, last %d min" % (G.HN * G.HPER // 60))
    gx, gy, gw, gh = ix + 50, y + 30, iw - 54, 180
    p.r(gx, gy, gw, gh, fill="#FFF6F8FA", line=LINE)
    for i in (1, 2, 3):
        p.r(gx + 1, gy + gh * i / 4.0, gw - 2, 1, fill="#FFE3E8ED", line="#FFE3E8ED", lw=0)
        p.r(gx + gw * i / 3.0, gy + 1, 1, gh - 2, fill="#FFE3E8ED", line="#FFE3E8ED", lw=0)
    cwid = gw / float(G.HN)
    for i in range(1, G.HN + 1):
        p.rect(p.id(), gx + (i - 1) * cwid, gy, cwid + 0.3, gh, fill="#FFE58A4E", line="#FFE58A4E", line_width=0,
               grow=("%sP_TR%d" % (F, i), 0, 100), axis="y", visible=p.g(None))
    # scale beside the axis: below the heating set value, comfortable, above the cooling set value (the plan's colours)
    p.r(gx - 9, gy, 6, gh, fill=WARM, line=WARM, lw=0)
    p.rect(p.id(), gx - 9, gy, 6, gh, fill=OK, line=OK, line_width=0, grow=(F + "P_YSPC", 0, 100), axis="y", visible=p.g(None))
    p.rect(p.id(), gx - 9, gy, 6, gh, fill=COLD, line=COLD, line_width=0, grow=(F + "P_YSPH", 0, 100), axis="y", visible=p.g(None))
    for var, yy in (("P_YHI", gy - 2), ("P_YMID", gy + gh / 2.0 - 8), ("P_YLO", gy + gh - 14)):
        p.v(ix, yy, 38, 16, var, size=11, color=DIM, weight=400)
    p.t(ix + 300, y + 8, 196, 14, "°C · scale: heating / cooling set value", size=11, color=DIM, align="Right")

    def clock(cx, hv, mv):                           # HH:MM centred on cx, 24 h
        p.v(cx - 24, gy + gh + 4, 22, 14, hv, fmt=None, size=11, color=DIM, weight=400)
        p.t(cx - 1, gy + gh + 4, 4, 14, ":", size=11, color=DIM)
        p.t(cx + 3, gy + gh + 4, 8, 14, "0", size=11, color=DIM, visible="%s%s < 10" % (F, mv))
        p.v(cx + 3, gy + gh + 4, 22, 14, mv, fmt=None, size=11, color=DIM, weight=400, align="Left", visible="%s%s >= 10" % (F, mv))
        p.v(cx + 9, gy + gh + 4, 16, 14, mv, fmt=None, size=11, color=DIM, weight=400, align="Left", visible="%s%s < 10" % (F, mv))
    clock(gx + 22, "TL3_H", "TL3_M")
    clock(gx + gw / 3.0, "TL2_H", "TL2_M")
    clock(gx + gw * 2 / 3.0, "TL1_H", "TL1_M")
    clock(gx + gw - 22, "CLK_H", "CLK_M")
    p.gate = None
    return p


def pages():
    gen = json.load(open(os.path.join(HERE, ".gen.json")))
    cfg = json.load(open(os.path.join(HERE, "rooms.json")))
    if gen.get("only"):
        cfg["rooms"] = [r for r in cfg["rooms"] if r["name"] == gen["only"]]
    ahu = A.pages()
    for q in ahu:                                    # a way back from AHU01's pages
        q.button("to_floor", 124, 8, 92, 28, "<  Floor 1", page="Floor", size=12)
    return [floor_page(cfg)] + ahu
