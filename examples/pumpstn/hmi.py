"""Operator pages of the wastewater pumping stations (three stations in a chain to the treatment plant).

Pages: Network (start page), Station1..3, KPI, Trends, Alarms, Styles. Every page has the same top bar: page
buttons, model clock, time-warp with x1 / x10 / x60, alarm lamp with the count of unacknowledged alarms.

- Network draws each station from what the OVERVIEW has received (M.S<s>T_R1..R8, Age, Stale), never from the
  station's own variables: that is the point of the telemetry. R1 level, R2 flow, R3 pressure, R4 state, R5 pumps
  running + 10 x pumps in fault, R6 alarm word (+ 256 x the highest active alarm priority), R7 m3 today, R8 kWh today.
- A station page is ONE function, station_page(s): the wet well in section (picture()), the station cards and the
  step chains, and the pump faceplate (faceplate()), shown while M.FSEL_S is that station. The faceplate binds to
  the copies M.QP_* of the selected pump (gen.py copies them every cycle), so it is one view for all nine pumps.
  Weakness: FSEL is one variable of the controller, every browser shows the same pump.
- Three looks: THEMES 1 / 2 / 3, all three side by side and live on the page "Styles". STYLE below picks the one
  every other page uses.

Page expressions hold only variable names, comparisons and subtractions (no conversions, no division): texts
that depend on a number are one text object per value, shown by `visible=`. Positions of the level marks come
from stations.json; their values on the page are live (an operator who changes a start level sees the new
number at the old place until gen.py is run again)."""
import importlib.util, json, math, os
from pxhmi import Page

STYLE = 1                                            # look of every page: 1, 2 or 3 (see THEMES)

HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("pumpstn_gen", os.path.join(HERE, "gen.py"))
G = importlib.util.module_from_spec(_s)
_s.loader.exec_module(G)
CFG = json.load(open(os.path.join(HERE, "stations.json")))
LV = CFG["levels"]
STN = {st["id"]: st for st in CFG["stations"]}
SIDS = sorted(STN)

W, H, TOP = 1600, 900, 60
NONE, WHITE = "#00FFFFFF", "#FFFFFFFF"
BAR, BAR_ACT, BAR_DIM = "#FF1F2A35", "#FF0F8B8D", "#FFAFBBC6"     # top bar, the same on every page and look
BTN = "#FFE3E8ED"

THEMES = {
    1: dict(title="1 · Light cards, schematic section", page="#FFEEF1F4", card="#FFFFFFFF", line="#FFD9DEE3",
            ink="#FF1E252B", dim="#FF66707A", faint="#FFB7BFC7", head="#FF263340", radius=12,
            wall="#FFC5CBD1", well="#FFF7F9FB", water="#FF9CC6EE", pipe="#FF5E6670", pipe_w=8, flow=WHITE,
            float="#FFF2C230", accent="#FF0F8B8D", chip="#FFE9EDF1",
            off="#FFB0B6BC", off2="#FF7D868F", run="#FF2E9E5B", fault="#FFD2453B", wait="#FFE09A1A",
            info="#FF2F6FD0", ok_l="#FFE1F3E8", wait_l="#FFFBEFD8", fault_l="#FFFBE3E1", info_l="#FFDCE8F8",
            val=24, big=32, lw=1.5, veil="#B3C9CED3", banner="#FF2F6FD0"),
    2: dict(title="2 · Dark, high-contrast process look", page="#FF0E1217", card="#FF19202A", line="#FF34404D",
            ink="#FFF1F4F7", dim="#FF9AA6B2", faint="#FF4A5563", head="#FFF1F4F7", radius=2,
            wall="#FF4A5562", well="#FF0B0F14", water="#FF1E6FC8", pipe="#FFCBD3DB", pipe_w=10, flow="#FF0E1217",
            float="#FFFFD54A", accent="#FF22B8C8", chip="#FF262F3A",
            off="#FF56616D", off2="#FF3A434D", run="#FF2FD27A", fault="#FFFF4B4B", wait="#FFFFB020",
            info="#FF4C9BFF", ok_l="#FF143326", wait_l="#FF3B2C10", fault_l="#FF401818", info_l="#FF14284A",
            val=24, big=32, lw=2.5, veil="#B3000000", banner="#FF2F6FD0"),
    3: dict(title="3 · Glass on deep blue, large values", page="#FF214763", card="#2EFFFFFF", line="#4DFFFFFF",
            ink="#FFFFFFFF", dim="#FFBFD5E4", faint="#66FFFFFF", head="#FFFFFFFF", radius=18,
            wall="#73B9CCDA", well="#14FFFFFF", water="#A65FB8F0", pipe="#FFE3EDF4", pipe_w=7, flow="#FF214763",
            float="#FFFFD24A", accent="#FF2FB5CC", chip="#24FFFFFF",
            off="#FF8FA6B8", off2="#FF5F7A8F", run="#FF2FCB84", fault="#FFFF5A50", wait="#FFFFAA33",
            info="#FF9AD6FF", ok_l="#402FCB84", wait_l="#40FFAA33", fault_l="#40FF5A50", info_l="#409AD6FF",
            val=30, big=44, lw=1.5, veil="#99214763", banner="#FF2F7FC0"),
}
TH = THEMES[STYLE]

# ------------------------------------------------------------------------------------------- texts per number
ST_STATE = [(0, "Idle", "off2"), (1, "Pumping", "run"), (2, "Pump-down", "info"), (3, "Holding back", "wait"),
            (4, "Storm", "wait"), (5, "Float backup", "fault"), (6, "No supply", "fault"),
            (7, "Supply restore", "wait")]
P_STATE = [(0, "Stopped", "off"), (1, "Running", "run"), (2, "Fault", "fault"), (3, "Off / manual", "off2"),
           (4, "Cleaning", "wait"), (5, "Waiting", "wait")]
FAULTS = [(1, "No run feedback after start"), (2, "Run feedback after stop"), (3, "Run feedback lost"),
          (4, "Motor protection tripped (thermal)"), (5, "Drive fault"), (6, "Speed deviation"),
          (10, "Thermal lockout: 3 trips in 24 h"), (11, "Dry run: 3rd stop in a row"),
          (12, "Blocked: 3 cleaning cycles failed"), (13, "Cleaning given up: the drive did not stop")]
# step chains (FB_STATION / FB_PUMP header comments): (step, chip text), and the transition each step waits for
PWR_STEPS = [(0, "Normal"), (1, "No supply"), (2, "Stabilising"), (3, "Release"), (4, "Generator")]
PWR_COND = [(1, "mains or pump supply lost"), (2, "mains back or generator ready, with supply"), (3, "supply stable for 60 s"),
            (4, "one more pump every 30 s, up to the allowed number"),
            (5, "mains back (the transfer stops the pumps) or generator lost")]
PD_STEPS = [(0, "Idle"), (1, "Start"), (2, "Pumping down"), (3, "Stop")]
PD_COND = [(1, "03:00 or operator, station free, a pump ready"), (2, "pump at full speed (30 s at most)"),
           (3, "snore level, current below 70 % for 5 s, or 180 s"), (4, "pump stopped (10 s at most)")]
PHASES = [(0, "None"), (1, "Full speed"), (2, "Level ctrl"), (3, "Flush"), (4, "Forced 100 %"), (5, "Held n_min")]
PHASE_TXT = [(0, "no VSD pump running"), (1, "100 % for 60 s after a start"), (2, "speed from the level controller"),
             (3, "flush: 100 % to clean the main"), (4, "storm, backup or pump-down: 100 %"),
             (5, "holding back: speed at n_min")]
RAG_STEPS = [(1, "Stop"), (2, "Rest 15 s"), (3, "Reverse"), (5, "Stop"), (4, "Flush 60 s")]
RAG_COND = [(0, "not armed: not running in Auto"),
            (1, "blockage: flow < 50 % of baseline for 30 s at speed >= 95 %"),
            (2, "drive stopped: no run feedback, speed <= 5 %"), (3, "rest of 15 s over"),
            (4, "reverse run of 10 s at 30 % over"), (5, "drive stopped after the reverse run"),
            (6, "run of 60 s at 100 % over, back to normal")]
LIC_MODE = [(1, "Manual"), (2, "Auto"), (3, "Cascade")]


def rng(var, n):
    """var (a REAL holding a whole number) equals n"""
    return "(%s > %g) AND (%s < %g)" % (var, n - 0.5, var, n + 0.5)


# ------------------------------------------------------------------------------------------------ page class
class P(Page):
    """Page with automatic object ids and a theme; while p.gate is set, everything drawn shows only when the gate
    expression is TRUE (the faceplate, and the cards it replaces)."""
    def __init__(self, name, T=TH, w=W, h=H):
        Page.__init__(self, name, w, h, fill=T["page"])
        self.T, self.n, self.gate = T, 0, None

    def g(self, visible):
        if not self.gate:
            return visible
        return "(%s) AND (%s)" % (self.gate, visible) if visible else self.gate

    def id(self):
        self.n += 1
        return "o%d" % self.n

    def t(self, x, y, w, h, text, size=13, color=None, weight=400, align="Left", visible=None):
        self.text(self.id(), x, y, w, h, text, size=size, color=color or self.T["ink"], weight=weight, align=align,
                  visible=self.g(visible))

    def v(self, x, y, w, h, expr, fmt="fixed1", size=13, color=None, weight=700, align="Right", visible=None):
        self.value(self.id(), x, y, w, h, expr, fmt=fmt, size=size, color=color or self.T["ink"], weight=weight,
                   align=align, visible=self.g(visible))

    def r(self, x, y, w, h, fill, line=None, lw=0, radius=0, visible=None, fill_by=None, grow=None, axis="x"):
        self.rect(self.id(), x, y, w, h, fill=fill, line=line or fill, line_width=lw, radius=radius,
                  visible=self.g(visible), fill_by=fill_by, grow=grow, axis=axis)

    def e(self, x, y, w, h, fill, line=None, lw=0, visible=None, fill_by=None):
        self.ellipse(self.id(), x, y, w, h, fill=fill, line=line or fill, line_width=lw, visible=self.g(visible),
                     fill_by=fill_by)

    def pg(self, pts, fill, line, lw=1.5, fill_by=None, visible=None):
        self.poly(self.id(), pts, fill=fill, line=line, line_width=lw, fill_by=fill_by, visible=self.g(visible))

    def b(self, x, y, w, h, text, write=None, step=None, page=None, size=13, visible=None, fill=BTN, lw=1):
        self.button(self.id(), x, y, w, h, text, write=write, step=step, page=page, size=size,
                    visible=self.g(visible), fill=fill, line_width=lw)

    def click(self, x, y, w, h, write=None, page=None):
        """invisible click area laid over a drawing"""
        self.b(x, y, w, h, " ", write=write, page=page, fill=NONE, lw=0)

    # ---- small building blocks
    def card(self, x, y, w, h, title=None):
        T = self.T
        self.r(x, y, w, h, fill=T["card"], line=T["line"], lw=1, radius=T["radius"])
        if title:
            self.t(x + 16, y + 10, w - 32, 18, title.upper(), size=11, weight=700, color=T["dim"])

    def cell(self, x, y, w, label, expr, unit, fmt="fixed1", size=None, color=None, visible=None):
        """label above, large value right-aligned, unit in its own text after it"""
        size = size or self.T["val"]
        uw = int(len(unit) * 7.5) + 6 if unit else 0
        self.t(x, y, w, 16, label, size=11, color=self.T["dim"], visible=visible)
        self.v(x, y + 16, w - uw - 4, size + 8, expr, fmt=fmt, size=size, color=color, visible=visible)
        if unit:
            self.t(x + w - uw, y + 16 + size - 12, uw, 18, unit, size=13, color=self.T["dim"], visible=visible)

    def lamp(self, x, y, d, expr, cols, blink=None):
        self.e(x, y, d, d, fill=cols[0][1], line=self.T["line"], lw=1, fill_by=(expr, cols))
        if blink:
            self.e(x, y, d, d, fill=self.T["card"], line=self.T["line"], lw=1, visible=blink)

    def chips(self, x, y, w, h, var, steps, size=12):
        """one chip per step, the active one lit"""
        T, gap = self.T, 6
        cw = (w - gap * (len(steps) - 1)) / float(len(steps))
        for i, (n, label) in enumerate(steps):
            cx, on = x + i * (cw + gap), "%s = %d" % (var, n)
            self.r(cx, y, cw, h, fill=T["chip"], line=T["line"], lw=1, radius=h / 2)
            self.r(cx, y, cw, h, fill=T["accent"], radius=h / 2, visible=on)
            self.t(cx, y + (h - size - 6) / 2, cw, size + 6, label, size=size, color=T["dim"], align="Center",
                   visible="%s <> %d" % (var, n))
            self.t(cx, y + (h - size - 6) / 2, cw, size + 6, label, size=size, weight=700, color=WHITE,
                   align="Center", visible=on)

    def per_value(self, x, y, w, h, var, items, size=13, color=None, weight=400, align="Left", test="="):
        """one text per value of var: [(n, text)]; test '~' for a REAL holding a whole number"""
        h = max(h, size + 6)
        for n, text in items:
            vis = rng(var, n) if test == "~" else "%s = %d" % (var, n)
            self.t(x, y, w, h, text, size=size, color=color, weight=weight, align=align, visible=vis)

    def state_pill(self, x, y, w, h, var, states, size=18, test="="):
        """rounded pill coloured by the state, its name in white"""
        T = self.T
        cols = [(n, T[c]) for n, _, c in states]
        self.r(x, y, w, h, fill=cols[0][1], radius=h / 2, fill_by=(var, cols))
        self.per_value(x, y + (h - size - 8) / 2, w, size + 8, var, [(n, t) for n, t, _ in states], size=size,
                       color=WHITE, weight=700, align="Center", test=test)

    def hhmm(self, x, y, hvar, mvar, size, color, weight=700):
        """hh:mm from two INT, with the leading zero of the minutes"""
        dw = size * 0.56                             # one digit of Arial
        bw = int(2 * dw + 3)
        self.v(x, y, bw, size + 8, hvar, fmt=None, size=size, color=color, weight=weight)
        self.t(x + bw, y, int(size * 0.35) + 2, size + 8, ":", size=size, color=color, weight=weight)
        mx = x + bw + int(size * 0.35) + 2
        self.t(mx, y, int(dw + 2), size + 8, "0", size=size, color=color, weight=weight, visible="%s < 10" % mvar)
        self.v(mx, y, bw, size + 8, mvar, fmt=None, size=size, color=color, weight=weight)
        return mx + bw

    def marks(self, x0, y0, x1, y1, cond, color, pitch=36, size=(10, 3)):
        """flow marks along a straight pipe from (x0, y0) to (x1, y1), three phases on M.ANIM"""
        horiz = y0 == y1
        length = abs(x1 - x0) if horiz else abs(y1 - y0)
        sign = 1 if (x1 > x0 or y1 > y0) else -1
        a, b = size
        for k in range(3):
            d = 4 + pitch / 3.0 * k
            vis = "%s AND (M.ANIM = %d)" % (cond, k)
            while d + a <= length - 2:
                if horiz:
                    self.r(x0 + sign * d - (a if sign < 0 else 0), y0 - b / 2.0, a, b, fill=color, radius=1, visible=vis)
                else:
                    self.r(x0 - b / 2.0, y0 + sign * d - (a if sign < 0 else 0), b, a, fill=color, radius=1, visible=vis)
                d += pitch


# ---------------------------------------------------------------------------------------------------- top bar
NAV = [("Network", "Network"), ("Station1", "Station 1"), ("Station2", "Station 2"), ("Station3", "Station 3"),
       ("KPI", "KPI"), ("Trends", "Trends"), ("Alarms", "Alarms"), ("Styles", "Styles")]


def topbar(p, current):
    p.r(0, 0, p.width, TOP, fill=BAR)
    p.t(16, 17, 176, 26, "Pumping stations", size=18, weight=700, color=WHITE)
    x = 196
    for name, label in NAV:
        if name == current:
            p.r(x, 12, 94, 36, fill=BAR_ACT, radius=6)
            p.t(x, 20, 94, 20, label, size=13, weight=700, color=WHITE, align="Center")
        else:
            p.b(x, 12, 94, 36, label, page=name, size=13)
        x += 99
    # model clock (x 994..1140)
    p.t(994, 6, 92, 16, "MODEL TIME  DAY", size=10, weight=700, color=BAR_DIM)
    p.v(1086, 6, 40, 16, "M.DAYNO", fmt=None, size=10, color=BAR_DIM, align="Left")
    p.hhmm(994, 22, "M.CLK_H", "M.CLK_M", 24, WHITE)
    # time-warp (x 1150..1400)
    p.t(1150, 6, 90, 16, "TIME-WARP", size=10, weight=700, color=BAR_DIM)
    p.t(1150, 25, 16, 26, "x", size=18, color=WHITE)
    p.v(1164, 22, 56, 32, "M.WARP", fmt=None, size=24, color=WHITE, align="Left")
    for i, k in enumerate((1, 10, 60)):
        bx = 1226 + i * 56
        p.b(bx, 14, 50, 34, "x%d" % k, write=("M.WARP", str(k)), size=13)
        on = "M.WARP = %d" % k
        p.r(bx, 14, 50, 34, fill=BAR_ACT, visible=on)
        p.t(bx, 22, 50, 20, "x%d" % k, size=13, weight=700, color=WHITE, align="Center", visible=on)
    # alarm lamp with the count of unacknowledged alarms (x 1408..1592); a click opens the alarm list
    p.e(1410, 16, 28, 28, fill="#FF56616D", line=WHITE, lw=1.5,
        fill_by=("M.N_UNACK", [(0, "#FF56616D"), (1, "#FFD2453B")]))
    p.e(1410, 16, 28, 28, fill="#FFFF8A80", line=WHITE, lw=1.5, visible="(M.N_UNACK > 0) AND M.BLINK")
    p.v(1444, 14, 40, 32, "M.N_UNACK", fmt=None, size=24, color=WHITE, align="Left")
    p.t(1486, 12, 104, 16, "unacknowledged", size=11, color=BAR_DIM)
    p.v(1486, 30, 26, 18, "M.N_ALM", fmt=None, size=12, color=WHITE, align="Right")
    p.t(1516, 31, 70, 16, "active", size=11, color=BAR_DIM)
    if current != "Alarms":
        p.click(1404, 6, 192, 48, page="Alarms")


# ----------------------------------------------------------------------------------------- station picture
def pump_cols(T):
    return [(n, T[c]) for n, _, c in P_STATE]


def picture(p, s, X, Y, Wd, Ht, faceplate=True):
    """The wet well of station s in section, in the box (X, Y, Wd, Ht), in the look p.T. Works from about 500 px
    wide (compact: shorter labels) to 1000 px. faceplate: the pumps open the faceplate when clicked."""
    T, st = p.T, STN[s]
    S = "M.S%d" % s
    compact = Wd < 700
    big = T["big"]
    p.r(X, Y, Wd, Ht, fill=T["card"], line=T["line"], lw=1, radius=T["radius"])

    # ---- title row: name, mains / generator lamps, station alarm lamp
    p.t(X + 16, Y + 12, 200, 24, st["name"].upper() + ("" if compact else "  ·  WET WELL"), size=15, weight=700,
        color=T["head"])
    xr = X + Wd - 16
    lamp_items = [("Alarm", "%s_AP" % S, [(0, T["off"]), (1, T["fault"]), (2, T["wait"]), (3, T["info"])],
                   "%s_AU AND M.BLINK" % S, 44),
                  ("Gen" if compact else "Generator", "%sW_GenReady" % S, [(0, T["off"]), (1, T["run"])], None,
                   30 if compact else 66),
                  ("Mains", "%sW_Mains" % S, [(0, T["fault"]), (1, T["run"])], None, 42)]
    for label, expr, cols, blink, tw in lamp_items:
        p.lamp(xr - 18, Y + 15, 18, expr, cols, blink)
        p.t(xr - 22 - tw, Y + 14, tw, 20, label, size=12, color=T["dim"], align="Right")
        xr -= 30 + tw

    # ---- banners (fixed slots, so several can show at once)
    banners = [("%s_Storm" % S, "wait", "Storm: all pumps 100 %", "STORM"),
               ("%s_Backup" % S, "fault", "Float backup pumping", "FLOAT BACKUP"),
               ("%s_Hold" % S, "banner", "Holding back: downstream full", "HOLD"),
               ("NOT %sW_Supply" % S, "fault", "No supply: pumps stopped", "NO SUPPLY")]
    bw = (Wd - 32 - 3 * 8) / 4.0
    for i, (cond, col, text, short) in enumerate(banners):
        bx = X + 16 + i * (bw + 8)
        p.r(bx, Y + 46, bw, 28, fill=T[col], radius=14, visible=cond)
        p.t(bx, Y + 50, bw, 20, short if compact else text, size=12, weight=700, color=WHITE, align="Center",
            visible=cond)

    # ---- geometry
    left = 118 if compact else 160                   # level readout and inlet sewer
    wall = 12
    labw = 140 if compact else 156                    # level mark labels right of the well
    iw = min(440, Wd - left - 2 * wall - labw - 12)
    ix0 = X + left + wall
    ix1 = ix0 + iw
    hdr = Y + 132                                     # header and rising main
    yT = Y + 226                                      # 4.0 m: underside of the cover slab
    yF = Y + Ht - 58                                  # well floor
    pm = (yF - yT) / 4.0                              # px per m
    lvl_y = lambda m: yF - pm * m
    pw = T["pipe_w"] if not compact else T["pipe_w"] - 2

    # ---- valve chamber, slab, walls, interior, water
    p.r(X + left, hdr - 30, iw + 2 * wall, yT - 12 - (hdr - 30), fill=T["well"], line=T["faint"], lw=1)
    p.r(X + left, yT - 12, iw + 2 * wall, 12, fill=T["wall"])
    p.r(ix0, yT, iw, yF - yT, fill=T["well"])
    p.r(ix0, yT, iw, yF - yT, fill=T["water"], grow=("%sLT_Pv" % S, 0, 4), axis="y")
    y28, y24 = lvl_y(2.8), lvl_y(LV["sewer_invert"])
    p.r(X + left, yT, wall, y28 - yT, fill=T["wall"])                          # left wall, above the inlet
    p.r(X + left, y24, wall, yF + wall - y24, fill=T["wall"])                  # left wall, below the inlet
    y27 = lvl_y(LV["weir_crest"])
    p.r(ix1, yT, wall, y27 - 24 - yT, fill=T["wall"])                          # right wall, above the weir opening
    p.r(ix1, y27, wall, yF + wall - y27, fill=T["wall"])                       # right wall, below the crest
    p.r(X + left, yF, iw + 2 * wall, wall, fill=T["wall"])                     # floor

    # ---- level marks with their live values
    marks = [("High float", None, LV["high_float"], "dim", "2.30"),
             ("High alarm", "%s_LHigh" % S, LV["high_alarm"], "fault", None),
             ("Start 3", "%s_LStart3" % S, LV["start_assist2"], "ink", None),
             ("Start 2", "%s_LStart2" % S, LV["start_assist"], "ink", None),
             ("Start 1", "%s_LStart1" % S, LV["start_duty"], "ink", None),
             ("Set (VSD)", "%sLIC_OpSp" % S, LV["vsd_set"], "accent", None),
             ("Stop", "%s_LStop" % S, LV["stop"], "ink", None),
             ("Low float", None, LV["low_float"], "dim", "0.30")]
    lx = ix1 + wall + 8
    nw = labw - 62
    for name, var, m, col, const in marks:
        y = lvl_y(m)
        p.r(ix0, y - (1 if col == "fault" else 0.5), iw, 2 if col == "fault" else 1, fill=T[col] if col != "ink" else T["dim"])
        p.r(ix1 + wall, y - 0.5, 6, 1, fill=T["dim"])
        p.t(lx, y - 9, nw, 18, name, size=12, color=T[col] if col in ("fault", "accent") else T["dim"])
        if var:
            p.v(lx + nw, y - 9, 40, 18, var, fmt="fixed2", size=12, color=T["ink"])
        else:
            p.t(lx + nw, y - 9, 40, 18, const, size=12, weight=700, align="Right")
        p.t(lx + nw + 42, y - 9, 14, 18, "m", size=12, color=T["dim"])

    # ---- weir and overflow channel to the receiving water
    cx1 = X + Wd - 14
    p.r(ix1 + wall, y27, cx1 - ix1 - wall, 6, fill=T["wall"])
    p.r(ix1, y27 - 7, cx1 - ix1, 7, fill=T["water"], visible="%sW_OvfSens" % S)
    p.marks(ix1 + 2, y27 - 3.5, cx1, y27 - 3.5, "%sW_OvfSens" % S, T["flow"])
    p.t(ix1 + wall + 6, y27 - 26, 150 if not compact else labw - 10, 16,
        "Weir 2.70 m: overflow" if not compact else "Weir 2.70 m", size=11, color=T["dim"])
    if not compact:
        p.t(cx1 - 140, y27 + 8, 136, 16, "to receiving water", size=11, color=T["dim"], align="Right")

    # ---- inlet sewer (invert 2.40 m, 0.4 m) with the inflow estimate
    p.r(X + 10, y28 - 3, left - 10 + wall, 3, fill=T["pipe"])
    p.r(X + 10, y24, left - 10 + wall, 3, fill=T["pipe"])
    p.r(X + 10, y24 - 10, left - 10 + wall, 10, fill=T["water"])
    p.marks(X + 12, y24 - 5, ix0, y24 - 5, "%s_QInEst > 0.5" % S, T["flow"], size=(8, 3))
    p.t(X + 12, y28 - 22, left - 16, 16, "Inlet sewer", size=11, color=T["dim"])
    p.t(X + 12, y24 + 10, left - 16, 16, "INFLOW (EST.)", size=11, weight=700, color=T["dim"])
    p.v(X + 8, y24 + 26, left - 44, big + 8, "%s_QInEst" % S, size=big - 8, color=T["info"])
    p.t(X + left - 34, y24 + 26 + big - 20, 32, 18, "l/s", size=13, color=T["dim"])

    # ---- level readout
    p.t(X + 12, yT + 4, left - 16, 16, "LEVEL", size=11, weight=700, color=T["dim"])
    p.v(X + 4, yT + 20, left - 32, big + 10, "%sLT_Pv" % S, fmt="fixed2", size=big, color=T["info"])
    p.t(X + left - 26, yT + 20 + big - 16, 22, 18, "m", size=14, color=T["dim"])
    p.t(X + 12, yT + 34 + big, left - 16, 16, "transmitter fault", size=11, weight=700, color=T["fault"],
        visible="%s_LtFault" % S)

    # ---- floats on their cables, tilted when lifted
    for k, (fx, m, var, tag) in enumerate([(ix0 + 22, LV["low_float"], "%sW_LoFloat" % S, "LF"),
                                           (ix0 + 52, LV["high_float"], "%sW_HiFloat" % S, "HF")]):
        yl = lvl_y(m)
        p.r(fx - 0.75, yT, 1.5, yl - 12 - yT, fill=T["ink"])
        p.r(fx - 0.75, yl - 13, 1.5, 23, fill=T["ink"], visible=var)
        lift_col = T["fault"] if tag == "HF" else T["float"]
        hang = [(fx - 4, yl - 12), (fx + 4, yl - 12), (fx + 6, yl - 4), (fx + 6, yl + 6), (fx, yl + 12),
                (fx - 6, yl + 6), (fx - 6, yl - 4)]
        p.pg(hang, fill=T["float"], line=T["ink"], lw=1.2, visible="NOT " + var)
        ax, ay, a = fx, yl + 10, math.radians(35)
        u, n = (math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))
        tilt = [(ax + u[0] * t + n[0] * w, ay + u[1] * t + n[1] * w)
                for t, w in [(0, -3), (4, -6), (16, -6), (24, 0), (16, 6), (4, 6), (0, 3)]]
        p.pg(tilt, fill=lift_col, line=T["ink"], lw=1.2, visible=var)
        p.t(fx + 3, yT + 3, 22, 14, tag, size=10, weight=700, color=T["dim"])

    # ---- pumps, risers, check valves, header and rising main
    sp = (iw - 80) / 3.0
    r = 24 if not compact else 16
    cvy = (hdr + yT - 12) / 2.0
    xs = [ix0 + 76 + sp * (i + 0.5) for i in range(3)]
    p.r(xs[0] - pw / 2.0, hdr - pw / 2.0, X + Wd - xs[0] + pw / 2.0, pw, fill=T["pipe"])      # header + main
    p.marks(xs[0] + pw, hdr, X + Wd - 4, hdr, "%sW_Flow > 0.5" % S, T["flow"])
    for i, cx in enumerate(xs):
        q = i + 1
        U = "%sP%d" % (S, q)
        cy = yF - r - 8
        delivering = "%s_Running AND NOT %s_Rev" % (U, U)
        p.r(cx - pw / 2.0, hdr, pw, cy - r - hdr + 2, fill=T["pipe"])                          # riser
        # flow marks up the riser (not across the check valve)
        p.marks(cx, cy - r - 2, cx, cvy + 16, delivering, T["flow"], pitch=30, size=(10, 3))
        p.marks(cx, cvy - 16, cx, hdr + pw, delivering, T["flow"], pitch=30, size=(10, 3))
        # check valve: bow-tie on the riser, the upper half filled while the pump delivers
        c = 13 if not compact else 9
        p.pg([(cx - c * 0.75, cvy + c), (cx + c * 0.75, cvy + c), (cx, cvy)], fill=T["card"], line=T["ink"], lw=1.5)
        p.pg([(cx - c * 0.75, cvy - c), (cx + c * 0.75, cvy - c), (cx, cvy)], fill=T["card"], line=T["ink"], lw=1.5,
             fill_by=("%s_Running" % U, [(0, T["card"]), (1, T["run"])]))
        p.r(cx - c * 0.75 - 2, cvy + c - 1, c * 1.5 + 4, 2, fill=T["ink"])                    # seat
        # pump: circle coloured by state, triangle pointing to the discharge
        p.e(cx - r, cy - r, 2 * r, 2 * r, fill=T["off"], line=T["ink"], lw=2, fill_by=("%s_State" % U, pump_cols(T)))
        p.pg([(cx - r * 0.55, cy + r * 0.45), (cx + r * 0.55, cy + r * 0.45), (cx, cy - r * 0.72)], fill=WHITE,
             line=T["ink"], lw=1.2)
        # lead pump badge
        p.e(cx + r * 0.55, cy - r - 4, 16, 16, fill=T["accent"], line=WHITE, lw=1, visible="%s_Lead = %d" % (S, q))
        p.t(cx + r * 0.55, cy - r - 4, 16, 16, "L", size=10, weight=700, color=WHITE, align="Center",
            visible="%s_Lead = %d" % (S, q))
        # name, speed, state under the floor
        iy = yF + wall + 4
        vsd = st["pumps"][i]["vsd"]
        if compact:
            p.t(cx - sp / 2 + 2, iy, sp - 4, 16, "P%d" % q, size=12, weight=700, align="Center")
            if vsd:
                p.v(cx - sp / 2 + 2, iy + 17, sp / 2 + 6, 16, "%sW_SpdFb%d" % (S, q), fmt="fixed0", size=11)
                p.t(cx + 10, iy + 17, 16, 16, "%", size=11, color=T["dim"])
            else:
                p.t(cx - sp / 2 + 2, iy + 17, sp - 4, 16, "fixed", size=11, color=T["dim"], align="Center")
        else:
            p.t(cx - 54, iy, 40, 18, "P%d" % q, size=14, weight=700)
            if vsd:
                p.v(cx - 16, iy, 46, 18, "%sW_SpdFb%d" % (S, q), fmt="fixed0", size=14)
                p.t(cx + 32, iy + 1, 16, 18, "%", size=12, color=T["dim"])
            else:
                p.t(cx - 16, iy + 1, 64, 18, "fixed", size=12, color=T["dim"])
            p.per_value(cx - 54, iy + 19, 108, 16, "%s_State" % U, [(n, t.lower()) for n, t, _ in P_STATE],
                        size=11, color=T["dim"])
        if faceplate:
            p.click(cx - sp / 2 + 2, cy - r - 8, sp - 4, yF + 56 - (cy - r - 8),
                    write=("M.FSEL", str((SIDS.index(s)) * 3 + q)))

    # ---- rising main: label, flow and pressure
    ds = st.get("downstream")
    to = STN[ds]["name"] if ds else "treatment plant"
    rx = ix1 + wall + 14
    p.t(rx, hdr - 26, X + Wd - 16 - rx, 18, ("to " if compact else "Rising main to ") + to, size=12,
        color=T["dim"], align="Right")
    cw = X + Wd - 16 - rx
    if not compact:
        p.t(rx, yT + 4, 120, 16, "STATION STATE", size=11, weight=700, color=T["dim"])
        p.state_pill(rx, yT + 22, cw - 110, 34, "%s_State" % S, ST_STATE, size=15)
        p.t(X + Wd - 106, yT + 4, 90, 16, "LEAD PUMP", size=11, weight=700, color=T["dim"])
        p.per_value(X + Wd - 106, yT + 22, 90, 32, "%s_Lead" % S, [(0, "none"), (1, "P1"), (2, "P2"), (3, "P3")],
                    size=T["val"], weight=700)
        p.t(rx, yT + 66, 90, 16, "PUMPS", size=11, weight=700, color=T["dim"])
        p.v(rx + 50, yT + 62, 24, 24, "%s_NRun" % S, fmt=None, size=16, align="Left")
        p.t(rx + 70, yT + 66, 150, 16, "running", size=12, color=T["dim"])
    if compact:
        p.cell(rx, hdr + 16, cw, "FLOW", "%sW_Flow" % S, "l/s", size=big - 10, color=T["info"])
        p.cell(rx, hdr + 30 + big, cw, "PRESSURE", "%sW_Press" % S, "kPa", fmt="fixed0", size=big - 14)
    else:
        p.cell(rx, hdr + 16, cw / 2 - 8, "FLOW", "%sW_Flow" % S, "l/s", size=big, color=T["info"])
        p.cell(rx + cw / 2 + 8, hdr + 16, cw / 2 - 8, "PRESSURE", "%sW_Press" % S, "kPa", fmt="fixed0", size=big - 6)


# ------------------------------------------------------------------------------------------ station page
def station_cards(p, s, X, Y, Wd):
    """right column of a station page: station, level controller, supply, sequences (hidden under the faceplate)"""
    T = p.T
    S = "M.S%d" % s
    # station
    p.card(X, Y, Wd, 186, "Station")
    p.state_pill(X + 16, Y + 34, 270, 40, "%s_State" % S, ST_STATE, size=18)
    p.t(X + 310, Y + 32, 90, 16, "LEAD PUMP", size=11, weight=700, color=T["dim"])
    p.per_value(X + 310, Y + 46, 80, 34, "%s_Lead" % S, [(0, "none"), (1, "P1"), (2, "P2"), (3, "P3")],
                size=T["val"], weight=700)
    p.t(X + 420, Y + 32, 140, 16, "ALARM", size=11, weight=700, color=T["dim"])
    p.lamp(X + 420, Y + 52, 22, "%s_AP" % S, [(0, T["off"]), (1, T["fault"]), (2, T["wait"]), (3, T["info"])],
           "%s_AU AND M.BLINK" % S)
    p.per_value(X + 450, Y + 52, 110, 22, "%s_AP" % S, [(0, "none"), (1, "call-out"), (2, "priority 2"),
                                                       (3, "priority 3")], size=13)
    cw = (Wd - 32) / 4.0
    p.t(X + 16, Y + 88, cw - 12, 16, "PUMPS RUNNING", size=11, color=T["dim"])
    p.v(X + 16, Y + 104, 30, T["val"] + 8, "%s_NRun" % S, fmt=None, size=T["val"], align="Left")
    p.t(X + 40, Y + 104 + T["val"] - 12, 18, 18, "of", size=12, color=T["dim"])
    p.v(X + 58, Y + 104 + T["val"] - 14, 16, 20, "%s_NWant" % S, fmt=None, size=14, align="Left", color=T["dim"])
    p.t(X + 74, Y + 104 + T["val"] - 12, 56, 18, "wanted", size=12, color=T["dim"])
    p.cell(X + 16 + cw, Y + 88, cw - 12, "INFLOW (EST.)", "%s_QInEst" % S, "l/s")
    p.cell(X + 16 + 2 * cw, Y + 88, cw - 12, "PUMPED TODAY", "%s_M3Day" % S, "m³", fmt="fixed0")
    p.cell(X + 16 + 3 * cw, Y + 88, cw - 12, "ENERGY", "%s_SpecE" % S, "kWh/m³", fmt="fixed2", size=T["val"] - 6)
    bx = X + 16
    for label, var, w in [("Pump down now", "%s_OpPdNow" % S, 150), ("Reset", "%s_OpReset" % S, 90),
                          ("Acknowledge", "%s_OpAck" % S, 120)]:
        p.b(bx, Y + 142, w, 32, label, write=(var, "TRUE"))
        bx += w + 8
    p.t(bx + 6, Y + 150, X + Wd - bx - 20, 18, "next pump-down 03:00", size=11, color=T["dim"])

    # level controller
    y = Y + 196
    p.card(X, y, Wd, 128, "Level controller (VSD speed)")
    p.per_value(X + Wd - 220, y + 10, 100, 18, "%sLIC_Mode" % S, LIC_MODE, size=12, weight=700, align="Right",
                color=T["accent"])
    p.r(X + Wd - 112, y + 8, 96, 22, fill=T["wait_l"], radius=11, visible="%sLIC_Trk" % S)
    p.t(X + Wd - 112, y + 10, 96, 18, "tracking", size=12, weight=700, color=T["wait"], align="Center",
        visible="%sLIC_Trk" % S)
    p.cell(X + 16, y + 34, cw - 12, "SET VALUE", "%sLIC_Sp" % S, "m", fmt="fixed2")
    p.cell(X + 16 + cw, y + 34, cw - 12, "OUTPUT", "%sLIC_Out" % S, "%")
    p.cell(X + 16 + 2 * cw, y + 34, cw - 12, "N_MIN", "%s_NMin" % S, "%")
    p.cell(X + 16 + 3 * cw, y + 34, cw - 12, "SPEED SET", "%s_SpdReq" % S, "%")
    p.r(X + 16, y + 98, Wd - 32, 10, fill=T["chip"], radius=5)
    p.r(X + 16, y + 98, Wd - 32, 10, fill=T["accent"], radius=5, grow=("%sLIC_Out" % S, 0, 100))
    p.t(X + 16, y + 108, 60, 14, "0 %", size=10, color=T["dim"])
    p.t(X + Wd - 76, y + 108, 60, 14, "100 %", size=10, color=T["dim"], align="Right")

    # supply
    y = Y + 334
    p.card(X, y, Wd, 76, "Supply")
    for i, (label, var, cols) in enumerate([("Mains", "%sW_Mains" % S, [(0, T["fault"]), (1, T["run"])]),
                                            ("Generator ready", "%sW_GenReady" % S, [(0, T["off"]), (1, T["run"])]),
                                            ("Pumps have power", "%sW_Supply" % S, [(0, T["fault"]), (1, T["run"])])]):
        lx = X + 16 + (0, 100, 256)[i]
        p.lamp(lx, y + 38, 20, var, cols)
        p.t(lx + 26, y + 39, 124, 18, label, size=13)
    p.t(X + 420, y + 41, 100, 16, "PUMPS ALLOWED", size=11, weight=700, color=T["dim"], align="Right")
    p.v(X + 524, y + 34, 36, T["val"] + 8, "%s_NAllow" % S, fmt=None, size=T["val"])

    # sequences
    y = Y + 420
    hs = H - 16 - y
    p.card(X, y, Wd, hs, "Sequences")
    rows = [("SUPPLY", "%s_PwrStep" % S, PWR_STEPS, "%s_PwrTime" % S, "%s_PwrCond" % S, PWR_COND),
            ("PUMP-DOWN", "%s_PdStep" % S, PD_STEPS, "%s_PdTime" % S, "%s_PdCond" % S, PD_COND),
            ("VSD SPEED PHASE", "%s_Phase" % S, PHASES, "%s_PhaseTime" % S, None, PHASE_TXT)]
    for i, (name, var, steps, tvar, cvar, conds) in enumerate(rows):
        ry = y + 36 + i * 112
        p.t(X + 16, ry, 200, 18, name, size=13, weight=700, color=T["head"])
        p.t(X + Wd - 190, ry, 90, 18, "in step", size=12, color=T["dim"], align="Right")
        p.v(X + Wd - 96, ry - 2, 56, 22, tvar, fmt="fixed0", size=16)
        p.t(X + Wd - 36, ry, 20, 18, "s", size=12, color=T["dim"])
        p.chips(X + 16, ry + 24, Wd - 32, 30, var, steps, size=12)
        p.t(X + 16, ry + 62, 80, 18, "waits for" if cvar else "means", size=12, color=T["dim"])
        p.per_value(X + 96, ry + 62, Wd - 112, 18, cvar or var, conds, size=13)


def faceplate(p, s, X, Y, Wd, Ht):
    """the pump faceplate: one drawing for all pumps, bound to M.QP_* (the selected pump's copies)"""
    T = p.T
    Q = "M.QP_"
    p.gate = "M.FSEL_S = %d" % s
    p.r(X, Y, Wd, Ht, fill=T["card"], line=T["accent"], lw=2, radius=T["radius"])
    # header
    p.r(X, Y, Wd, 52, fill=BAR, radius=T["radius"])
    p.r(X, Y + 40, Wd, 12, fill=BAR)
    for q in (1, 2, 3):
        p.t(X + 18, Y + 13, 300, 26, "%s  ·  Pump P%d" % (STN[s]["name"], q), size=18, weight=700, color=WHITE,
            visible="M.FSEL_P = %d" % q)
    p.t(X + 300, Y + 17, 110, 18, "variable speed", size=12, color=BAR_DIM, visible=Q + "Vsd")
    p.t(X + 300, Y + 17, 110, 18, "fixed speed", size=12, color=BAR_DIM, visible="NOT " + Q + "Vsd")
    p.b(X + Wd - 98, Y + 10, 84, 32, "Close", write=("M.FSEL", "0"))

    # state, fault text, warnings
    y = Y + 64
    p.e(X + 18, y + 4, 40, 40, fill=T["off"], line=T["ink"], lw=2, fill_by=(Q + "State", pump_cols(T)))
    p.pg([(X + 27, y + 33), (X + 49, y + 33), (X + 38, y + 10)], fill=WHITE, line=T["ink"], lw=1.2)
    p.per_value(X + 70, y, 200, 28, Q + "State", [(n, t) for n, t, _ in P_STATE], size=22, weight=700)
    p.per_value(X + 70, y + 30, 260, 18, Q + "FaultCode", FAULTS, size=12, weight=700, color=T["fault"])
    warn = [("Seal leak", Q + "SealWarn", "wait"), ("Dry-run stop", Q + "DryRun", "wait"),
            ("Start limit", Q + "StartLim", "wait"), ("Thermal lockout", Q + "ThLock", "fault"),
            ("Blocked", Q + "Blocked", "fault"), ("Capacity -25 %", Q + "CapAlm", "fault")]
    for i, (label, var, col) in enumerate(warn):
        wx, wy = X + 330 + (i % 2) * 118, y - 4 + (i // 2) * 19
        p.r(wx, wy, 112, 17, fill=T[col + "_l"], radius=8, visible=var)
        p.t(wx, wy + 1, 112, 15, label, size=11, weight=700, color=T[col], align="Center", visible=var)

    # mode (FCMD 10 / 11 / 12) and manual speed
    y = Y + 124
    p.t(X + 18, y + 8, 50, 18, "MODE", size=11, weight=700, color=T["dim"])
    for i, name in enumerate(["Off", "Man", "Auto"]):
        bx = X + 68 + i * 76
        p.b(bx, y, 76, 34, name, write=("M.FCMD", str(10 + i)), size=14)
        on = Q + "Mode = %d" % i
        p.r(bx, y, 76, 34, fill=BAR, visible=on)
        p.t(bx, y + 8, 76, 20, name, size=14, weight=700, color=WHITE, align="Center", visible=on)
    p.t(X + 318, y + 8, 80, 18, "MAN. SPEED", size=11, weight=700, color=T["dim"])
    p.b(X + 398, y, 40, 34, "-5", step=(Q + "OpSpd", -5))
    p.v(X + 440, y + 5, 56, 26, Q + "OpSpd", fmt="fixed0", size=18)
    p.t(X + 498, y + 9, 18, 18, "%", size=13, color=T["dim"])
    p.b(X + 518, y, 40, 34, "+5", step=(Q + "OpSpd", 5))
    # commands (FCMD 1..4)
    y = Y + 168
    for i, name in enumerate(["Start", "Stop", "Reset", "Acknowledge"]):
        p.b(X + 18 + i * 136, y, 128, 34, name, write=("M.FCMD", str(i + 1)), size=14)

    # values
    y = Y + 214
    cw = (Wd - 36) / 4.0
    for i, (label, var, unit, fmt) in enumerate([("SPEED", "SpdFb", "%", "fixed1"), ("CURRENT", "Cur", "A", "fixed1"),
                                                 ("POWER", "Pwr", "kW", "fixed1"), ("RUN HOURS", "RunHrs", "h", "fixed0")]):
        p.cell(X + 18 + i * cw, y, cw - 14, label, Q + var, unit, fmt=fmt, size=min(T["val"], 26))
    y = Y + 270
    p.t(X + 18, y, 200, 16, "STARTS  last hour / today / total", size=11, weight=700, color=T["dim"])
    p.v(X + 18, y + 16, 40, 30, Q + "StartsHr", fmt=None, size=22)
    p.t(X + 60, y + 24, 34, 18, "of", size=12, color=T["dim"])
    p.v(X + 78, y + 22, 26, 20, Q + "MaxStarts", fmt=None, size=13, color=T["dim"], align="Left")
    p.v(X + 104, y + 16, 60, 30, Q + "StartsDay", fmt=None, size=22)
    p.v(X + 168, y + 16, 80, 30, Q + "Starts", fmt=None, size=22)
    p.cell(X + 18 + 2 * cw, y, cw - 14, "CURRENT REL.", Q + "CurRel", "%", fmt="fixed0", size=min(T["val"], 26))
    p.cell(X + 18 + 3 * cw, y, cw - 14, "PUMPED TODAY", Q + "M3Day", "m³", fmt="fixed0", size=min(T["val"], 26))

    # capacity against baseline: bar 0..120 %, marks at 85 % (-15 %) and 75 % (-25 %)
    y = Y + 334
    p.t(X + 18, y, 300, 16, "CAPACITY AGAINST BASELINE (MEAN OF 10)", size=11, weight=700, color=T["dim"])
    bw = 380
    bx = X + 18
    p.r(bx, y + 26, bw, 24, fill=T["chip"], radius=4)
    p.r(bx, y + 26, bw, 24, fill=T["run"], radius=4, grow=(Q + "CapRel", 0, 120),
        fill_by=(Q + "CapRel", [(0, T["fault"]), (75, T["wait"]), (85, T["run"])]))
    for pct, label, col in [(75, "-25 %", "fault"), (85, "-15 %", "wait"), (100, "base", "ink")]:
        mx = bx + bw * pct / 120.0
        p.r(mx - 1, y + 20, 2, 36, fill=T[col])
        p.t(mx - 15, y + 56, 30, 14, label, size=10, color=T[col] if col != "ink" else T["dim"], align="Center")
    p.v(X + 410, y + 14, 90, T["big"] + 4, Q + "CapRel", fmt="fixed0", size=T["big"] - 4, visible=Q + "CapN >= 10")
    p.t(X + 502, y + 32, 20, 18, "%", size=14, color=T["dim"], visible=Q + "CapN >= 10")
    p.t(X + 410, y + 28, 150, 18, "no baseline yet", size=12, color=T["dim"], visible=Q + "CapN < 10")
    y = Y + 410
    for i, (label, var) in enumerate([("MEAN", "CapAvg"), ("BASELINE", "CapBase"), ("LAST", "CapLast")]):
        p.cell(X + 18 + i * cw, y, cw - 14, label, Q + var, "l/s", size=18)
    p.cell(X + 18 + 3 * cw, y, cw - 14, "MEASUREMENTS", Q + "CapN", "", fmt=None, size=18)

    # the last ten capacity values as small bars (scale 0..1.25 x nominal of this station)
    y = Y + 470
    qmax = round(STN[s]["q_nom"] * 1.25)
    p.t(X + 18, y, 300, 16, "LAST TEN MEASUREMENTS (L/S)", size=11, weight=700, color=T["dim"])
    gh, gy = 70, y + 22
    p.r(X + 18, gy + gh, 440, 1, fill=T["faint"])
    yn = gy + gh - gh * STN[s]["q_nom"] / qmax
    p.r(X + 18, yn, 440, 1, fill=T["dim"])
    p.t(X + 462, yn - 8, 100, 16, "nominal %.0f" % STN[s]["q_nom"], size=10, color=T["dim"])
    p.t(X + 462, gy + gh - 8, 100, 16, "0", size=10, color=T["dim"])
    for k in range(10):                              # oldest left, newest right
        bx = X + 26 + k * 43
        p.r(bx, gy, 30, gh, fill=T["accent"], grow=(Q + "C%d" % (10 - k), 0, qmax), axis="y")
    p.t(X + 18, gy + gh + 2, 100, 14, "oldest", size=10, color=T["dim"])
    p.t(X + 358, gy + gh + 2, 100, 14, "newest", size=10, color=T["dim"], align="Right")

    # anti-ragging chain
    y = Y + 584
    p.t(X + 18, y, 140, 16, "ANTI-RAGGING", size=11, weight=700, color=T["dim"])
    p.t(X + 150, y, 120, 16, "cycles in 30 min", size=11, color=T["dim"])
    p.v(X + 262, y - 3, 24, 20, Q + "RagCnt", fmt=None, size=15)
    p.t(X + 290, y, 50, 16, "of 3", size=11, color=T["dim"])
    p.t(X + 336, y, 40, 16, "total", size=11, color=T["dim"])
    p.v(X + 372, y - 3, 46, 20, Q + "RagTot", fmt=None, size=15, align="Left")
    p.t(X + Wd - 150, y, 64, 16, "in step", size=11, color=T["dim"], align="Right")
    p.v(X + Wd - 84, y - 3, 48, 20, Q + "SeqTime", fmt="fixed0", size=15)
    p.t(X + Wd - 34, y, 18, 16, "s", size=11, color=T["dim"])
    p.chips(X + 18, y + 22, Wd - 36, 28, Q + "SeqStep", RAG_STEPS, size=12)
    p.t(X + 18, y + 56, 76, 18, "waits for", size=12, color=T["dim"])
    p.per_value(X + 90, y + 56, Wd - 108, 18, Q + "SeqCond", RAG_COND, size=12)

    # waits
    y = Y + 668
    p.t(X + 18, y, 300, 16, "WAITING FOR (S)", size=11, weight=700, color=T["dim"])
    for i, (label, var) in enumerate([("Minimum rest", "RestWait"), ("Thermal reset", "ThWait"),
                                      ("Dry-run retry", "DryWait"), ("Next start", "StartWait")]):
        wx = X + 18 + i * cw
        p.r(wx, y + 20, cw - 10, 56, fill=T["chip"], radius=8, fill_by=(Q + var, [(0, T["chip"]), (1, T["wait_l"])]))
        p.t(wx + 10, y + 26, cw - 30, 16, label, size=11, color=T["dim"])
        p.v(wx + 10, y + 42, cw - 30, 28, Q + var, fmt="fixed0", size=20)
    p.t(X + 18, Y + Ht - 30, Wd - 36, 16, "Thermal trips in 24 h:", size=11, color=T["dim"])
    p.v(X + 150, Y + Ht - 32, 30, 20, Q + "ThTrips", fmt=None, size=13, align="Left")
    p.t(X + 190, Y + Ht - 30, 200, 16, "Dry-run stops in a row:", size=11, color=T["dim"])
    p.v(X + 330, Y + Ht - 32, 30, 20, Q + "DryCnt", fmt=None, size=13, align="Left")
    p.gate = None


def station_page(s, T=TH):
    p = P("Station%d" % s, T)
    topbar(p, "Station%d" % s)
    picture(p, s, 16, TOP + 12, 976, H - TOP - 28)
    p.gate = "M.FSEL_S <> %d" % s                     # the faceplate takes the right column's place
    station_cards(p, s, 1008, TOP + 12, 576)
    p.gate = None
    faceplate(p, s, 1008, TOP + 12, 576, H - TOP - 28)
    return p


# ------------------------------------------------------------------------------------------------ network
def network_page(T=TH):
    """three station tiles from the overview's received data, along the main to the treatment plant"""
    p = P("Network", T)
    topbar(p, "Network")
    tw, gap, ty, th = 350, 40, TOP + 24, 636
    xs = [40 + i * (tw + gap) for i in range(4)]
    ly = ty + th + 64                                 # the main, under the tiles
    for i, s in enumerate(SIDS):
        x0 = xs[i]
        R = "M.S%dT_" % s
        stale = R + "Stale"
        p.card(x0, ty, tw, th)
        p.t(x0 + 20, ty + 14, 200, 28, STN[s]["name"], size=20, weight=700)
        # hold symbol
        hold = "%s OR %s" % (rng(R + "R4", 3), "M.S%d_OvHold" % s)
        p.e(x0 + 176, ty + 14, 28, 28, fill=T["wait"], visible=hold)
        p.r(x0 + 185, ty + 21, 4, 14, fill=WHITE, visible=hold)
        p.r(x0 + 192, ty + 21, 4, 14, fill=WHITE, visible=hold)
        p.t(x0 + 208, ty + 19, 60, 18, "HOLD", size=13, weight=700, color=T["wait"], visible=hold)
        # alarm lamp: the highest active alarm priority the station sent with its alarm word
        OA = "M.S%d_OvAP" % s
        p.lamp(x0 + tw - 44, ty + 14, 26, OA, [(0, T["off"]), (1, T["fault"]), (2, T["wait"]), (3, T["info"])])
        # level bar 0..4 m
        bx, by, bwid, bh = x0 + 24, ty + 66, 60, 380
        p.r(bx, by, bwid, bh, fill=T["chip"], line=T["line"], lw=1, radius=4)
        p.r(bx, by, bwid, bh, fill=T["water"], grow=(R + "R1", 0, 4), axis="y")
        for m, col in [(LV["high_alarm"], "fault"), (LV["start_duty"], "ink"), (LV["stop"], "ink")]:
            p.r(bx, by + bh - bh * m / 4.0, bwid, 2 if col == "fault" else 1, fill=T[col] if col == "fault" else T["dim"])
        for m in range(5):
            p.t(bx + bwid + 4, by + bh - bh * m / 4.0 - 7, 26, 14, "%d m" % m, size=10, color=T["dim"])
        # values
        vx = x0 + 128
        vw = tw - 128 - 20
        p.cell(vx, ty + 62, vw, "LEVEL", R + "R1", "m", fmt="fixed2", size=T["big"], color=T["info"])
        cols = [(n, T[c]) for n, _, c in ST_STATE]
        p.r(vx, ty + 128, vw, 36, fill=cols[0][1], radius=18, fill_by=(R + "R4", cols))
        p.per_value(vx, ty + 134, vw, 24, R + "R4", [(n, t) for n, t, _ in ST_STATE], size=16, color=WHITE,
                    weight=700, align="Center", test="~")
        # pumps: running ones green from the left, faulted ones red from the right
        p.t(vx, ty + 180, vw, 16, "PUMPS", size=11, weight=700, color=T["dim"])
        for k in (1, 2, 3):
            cx, cy = vx + 18 + (k - 1) * 46, ty + 220
            run = " OR ".join("((%s >= %g) AND (%s < %g))" % (R + "R5", 10 * f + k - 0.5, R + "R5", 10 * f + 3.5)
                              for f in range(4))
            flt = "%s >= %g" % (R + "R5", 10 * (4 - k) - 0.5)
            p.e(cx - 16, cy - 16, 32, 32, fill=T["off"], line=T["ink"], lw=1.5)
            p.e(cx - 16, cy - 16, 32, 32, fill=T["run"], line=T["ink"], lw=1.5, visible=run)
            p.e(cx - 16, cy - 16, 32, 32, fill=T["fault"], line=T["ink"], lw=1.5, visible=flt)
            p.pg([(cx - 8, cy + 7), (cx + 8, cy + 7), (cx, cy - 11)], fill=WHITE, line=T["ink"], lw=1)
        for n in range(4):
            vis = " OR ".join(rng(R + "R5", 10 * f + n) for f in range(4 - n))
            p.t(vx + 140, ty + 211, vw - 140, 18, "%d running" % n, size=13, visible=vis)
        p.cell(vx, ty + 252, vw, "FLOW", R + "R2", "l/s", size=T["val"] + 4, color=T["info"])
        p.cell(vx, ty + 314, vw, "PRESSURE", R + "R3", "kPa", fmt="fixed0")
        p.cell(vx, ty + 370, vw / 2 - 6, "PUMPED TODAY", R + "R7", "m³", fmt="fixed0", size=T["val"] - 4)
        p.cell(vx + vw / 2 + 6, ty + 370, vw / 2 - 6, "ENERGY TODAY", R + "R8", "kWh", fmt="fixed0", size=T["val"] - 4)
        # alarms, data age / stale
        for pr, txt, col in [(1, "Call-out alarm active", "fault"), (2, "Alarm active (priority 2)", "wait"),
                             (3, "Notice active (priority 3)", "info")]:
            p.r(x0 + 20, ty + 470, tw - 40, 34, fill=T[col + "_l"], radius=8, visible="%s = %d" % (OA, pr))
            p.t(x0 + 20, ty + 477, tw - 40, 20, txt, size=14, weight=700, color=T[col], align="Center",
                visible="%s = %d" % (OA, pr))
        p.t(x0 + 20, ty + 477, tw - 40, 20, "No active alarm", size=14, color=T["dim"], align="Center",
            visible="%s = 0" % OA)
        p.r(x0, ty, tw, th, fill=T["veil"], radius=T["radius"], visible=stale)
        p.t(x0 + 20, ty + 528, 120, 18, "data age", size=12, color=T["dim"], visible="NOT " + stale)
        p.v(x0 + 120, ty + 526, 60, 22, R + "Age", fmt="fixed0", size=14, visible="NOT " + stale)
        p.t(x0 + 184, ty + 528, 20, 18, "s", size=12, color=T["dim"], visible="NOT " + stale)
        p.r(x0 + 20, ty + 518, tw - 40, 40, fill=T["wait"], radius=8, visible=stale)
        p.t(x0 + 32, ty + 528, 170, 20, "NO DATA  ·  last", size=14, weight=700, color=WHITE, visible=stale)
        p.v(x0 + 180, ty + 526, 70, 24, R + "Age", fmt="fixed0", size=16, color=WHITE, visible=stale)
        p.t(x0 + 254, ty + 528, 70, 20, "s ago", size=14, weight=700, color=WHITE, visible=stale)
        p.b(x0 + 20, ty + th - 62, tw - 40, 44, "Open %s" % STN[s]["name"], page="Station%d" % s, size=15)
        # stubs to the main: inflow from the left (upstream main), outflow to the right
        p.r(x0 + 90 - 3, ty + th, 6, ly - ty - th, fill=T["pipe"]) if i > 0 else None
        p.r(x0 + 260 - 3, ty + th, 6, ly - ty - th + 3, fill=T["pipe"])
    # treatment plant
    x0 = xs[3]
    p.card(x0, ty, tw, th)
    p.t(x0 + 20, ty + 14, 300, 28, "Treatment plant", size=20, weight=700)
    last = "M.S%dT_" % SIDS[-1]
    p.cell(x0 + 20, ty + 62, tw - 40, "INFLOW FROM %s" % STN[SIDS[-1]]["name"].upper(), last + "R2", "l/s",
           size=T["big"], color=T["info"])
    p.r(x0 + 20, ty + 140, tw - 40, 1, fill=T["line"])
    p.t(x0 + 20, ty + 156, tw - 40, 16, "NETWORK ALARMS", size=11, weight=700, color=T["dim"])
    for k, (label, var) in enumerate([("active", "M.N_ALM"), ("unacknowledged", "M.N_UNACK"),
                                      ("call-out (priority 1)", "M.N_P1")]):
        p.v(x0 + 20, ty + 178 + k * 44, 60, 34, var, fmt=None, size=T["val"])
        p.t(x0 + 90, ty + 186 + k * 44, 220, 20, label, size=14, color=T["dim"])
    p.b(x0 + 20, ty + 320, tw - 40, 40, "Alarm list", page="Alarms", size=14)
    p.t(x0 + 20, ty + 380, tw - 40, 18, "Tiles show what the overview receives", size=12, color=T["dim"])
    p.t(x0 + 20, ty + 400, tw - 40, 18, "over telemetry; a grey tile has had", size=12, color=T["dim"])
    p.t(x0 + 20, ty + 420, tw - 40, 18, "no data for 180 s (stale).", size=12, color=T["dim"])
    p.r(x0 + 90 - 3, ty + th, 6, ly - ty - th, fill=T["pipe"])
    # the main, one segment per station, marks while that station's received flow is above 0.5 l/s
    for i, s in enumerate(SIDS):
        xa, xb = xs[i] + 260 - 3, xs[i + 1] + 90 + 3
        p.r(xa, ly - 3, xb - xa, 6, fill=T["pipe"])
        cond = "(M.S%dT_R2 > 0.5) AND NOT M.S%dT_Stale" % (s, s)
        p.marks(xa + 6, ly, xb - 6, ly, cond, T["flow"] if T["flow"] != T["pipe"] else WHITE)
        p.t(xa, ly + 10, xb - xa, 16, "main %s to %s" % (STN[s]["name"], STN[SIDS[i + 1]]["name"]
                                                          if i + 1 < len(SIDS) else "treatment plant"),
            size=11, color=T["dim"], align="Center")
    return p


# ---------------------------------------------------------------------------------------------------- KPI
def kpi_page(T=TH):
    p = P("KPI", T)
    topbar(p, "KPI")
    cw = (W - 32 - 2 * 16) / 3.0
    for i, s in enumerate(SIDS):
        X, Y = 16 + i * (cw + 16), TOP + 12
        S = "M.S%d" % s
        p.card(X, Y, cw, H - TOP - 28, STN[s]["name"])
        # totals
        c1, c2 = X + cw - 200, X + cw - 96
        p.t(c1, Y + 36, 84, 16, "TODAY", size=11, weight=700, color=T["dim"], align="Right")
        p.t(c2, Y + 36, 80, 16, "YESTERDAY", size=11, weight=700, color=T["dim"], align="Right")
        rows = [("Pumped (m³)", "M3Day", "M3Prev", "fixed0"), ("Energy (kWh)", "KwhDay", "KwhPrev", "fixed1"),
                ("Specific energy (kWh/m³)", "SpecE", "SpecEPrev", "fixed3"), ("Inflow (m³)", "InDay", "InPrev", "fixed0")]
        for k, (label, a, b, fmt) in enumerate(rows):
            ry = Y + 58 + k * 34
            p.r(X + 12, ry - 4, cw - 24, 30, fill=T["chip"], radius=6) if k % 2 == 0 else None
            p.t(X + 20, ry, 200, 20, label, size=14)
            p.v(c1, ry - 2, 84, 24, "%s_%s" % (S, a), fmt=fmt, size=17)
            p.v(c2, ry - 2, 80, 24, "%s_%s" % (S, b), fmt=fmt, size=17, color=T["dim"])
        p.t(X + 20, Y + 200, 200, 20, "Inflow now (l/s)", size=14)
        p.v(c1, Y + 198, 84, 24, "%s_QInEst" % S, size=17, color=T["info"])
        # pumps
        y = Y + 244
        p.t(X + 16, y, 200, 16, "PUMPS", size=11, weight=700, color=T["dim"])
        cols = [("RUN HOURS", 100, "RunHrs", "fixed1"), ("STARTS", 80, "Starts", None),
                ("TODAY", 64, "StartsDay", None), ("LAST H", 64, "StartsHr", None), ("M³ TODAY", 84, "M3Day", "fixed0")]
        cx = X + 70
        for label, w, _, _ in cols:
            p.t(cx, y + 22, w, 16, label, size=11, weight=700, color=T["dim"], align="Right")
            cx += w + 8
        for q in (1, 2, 3):
            ry = y + 44 + (q - 1) * 32
            p.r(X + 12, ry - 4, cw - 24, 28, fill=T["chip"], radius=6) if q % 2 == 1 else None
            p.e(X + 20, ry + 1, 16, 16, fill=T["off"], line=T["ink"], lw=1,
                fill_by=("%sP%d_State" % (S, q), pump_cols(T)))
            p.t(X + 42, ry, 30, 20, "P%d" % q, size=14, weight=700)
            cx = X + 70
            for label, w, var, fmt in cols:
                p.v(cx, ry - 1, w, 22, "%sP%d_%s" % (S, q, var), fmt=fmt, size=15, weight=400)
                cx += w + 8
        # overflow log
        y = Y + 404
        p.t(X + 16, y, 200, 16, "OVERFLOWS, NEWEST FIRST", size=11, weight=700, color=T["dim"])
        p.t(X + 216, y, 80, 16, "events total", size=11, color=T["dim"])
        p.v(X + 292, y - 2, 50, 20, "%s_OvN" % S, fmt=None, size=14, align="Left")
        p.r(X + 16, y + 24, cw - 32, 50, fill=T["fault_l"], radius=8, visible="%s_Ovf" % S)
        p.t(X + 30, y + 30, 200, 18, "OVERFLOWING NOW", size=13, weight=700, color=T["fault"], visible="%s_Ovf" % S)
        p.v(X + 30, y + 50, 70, 20, "%s_OvfDur" % S, fmt="fixed0", size=14, visible="%s_Ovf" % S)
        p.t(X + 104, y + 51, 30, 18, "s", size=12, color=T["dim"], visible="%s_Ovf" % S)
        p.v(X + 130, y + 50, 70, 20, "%s_OvfVol" % S, fmt="fixed1", size=14, visible="%s_Ovf" % S)
        p.t(X + 204, y + 51, 30, 18, "m³", size=12, color=T["dim"], visible="%s_Ovf" % S)
        p.t(X + 30, y + 40, cw - 60, 18, "no overflow now", size=13, color=T["dim"], visible="NOT %s_Ovf" % S)
        heads = [("DAY", 40, None), ("START S", 76, "Start"), ("END S", 76, "End"), ("DURATION S", 86, "Dur"),
                 ("M³", 64, "Vol"), ("VALID", 96, None)]
        ty = y + 90
        cx = X + 16
        for label, w, _ in heads:
            p.t(cx, ty, w, 16, label, size=11, weight=700, color=T["dim"], align="Right")
            cx += w + 6
        for n in (1, 2, 3):
            ry = ty + 24 + (n - 1) * 32
            have = "%s_OvN >= %d" % (S, n)
            p.r(X + 12, ry - 4, cw - 24, 28, fill=T["chip"], radius=6) if n % 2 == 1 else None
            cx = X + 16
            p.v(cx, ry, 40, 20, "%s_Ov%dDay" % (S, n), fmt=None, size=14, visible=have)
            cx += 46
            for label, w, key in heads[1:5]:
                p.v(cx, ry, w, 20, "%s_Ov%d%s" % (S, n, key), fmt="fixed0" if key != "Vol" else "fixed1", size=14,
                    visible=have)
                cx += w + 6
            p.t(cx, ry, 96, 20, "ok", size=14, color=T["run"], align="Right",
                visible="%s AND NOT %s_Ov%dFlag" % (have, S, n))
            p.t(cx, ry + 1, 96, 20, "no: LT fault", size=13, weight=700, color=T["fault"], align="Right",
                visible="%s AND %s_Ov%dFlag" % (have, S, n))
            p.t(X + 16, ry, 200, 20, "-", size=14, color=T["dim"], visible="%s_OvN < %d" % (S, n))
        # capacity per pump (the 30-day trend the task asks for needs a logged port per pump: not there)
        y = Y + 640
        p.t(X + 16, y, 300, 16, "CAPACITY (L/S AT 100 %)", size=11, weight=700, color=T["dim"])
        cols = [("BASELINE", 100, "CapBase", "fixed1"), ("MEAN OF 10", 100, "CapAvg", "fixed1"),
                ("OF BASELINE %", 120, "CapRel", "fixed0"), ("MEASURED", 84, "CapN", None)]
        cx = X + 70
        for label, w, _, _ in cols:
            p.t(cx, y + 22, w, 16, label, size=11, weight=700, color=T["dim"], align="Right")
            cx += w + 8
        for q in (1, 2, 3):
            ry = y + 44 + (q - 1) * 32
            U = "%sP%d_" % (S, q)
            p.r(X + 12, ry - 4, cw - 24, 28, fill=T["chip"], radius=6) if q % 2 == 1 else None
            p.e(X + 20, ry + 1, 16, 16, fill=T["off"], line=T["ink"], lw=1,
                fill_by=(U + "CapRel", [(0, T["off"]), (1, T["fault"]), (75, T["wait"]), (85, T["run"])]))
            p.t(X + 42, ry, 30, 20, "P%d" % q, size=14, weight=700)
            cx = X + 70
            for label, w, var, fmt in cols:
                p.v(cx, ry - 1, w, 22, U + var, fmt=fmt, size=15, weight=400)
                cx += w + 8
        # energy note
        p.t(X + 16, H - 54, cw - 32, 16, "Today = since 00:00 model time; yesterday = the model day", size=11,
            color=T["dim"])
        p.t(X + 16, H - 38, cw - 32, 16, "before. Overflow day = model day, start / end = s of the day.", size=11,
            color=T["dim"])
    return p


# ------------------------------------------------------------------------------------------------- Trends
def trends_page(T=TH):
    """Level and flow per station from the DataLogger sessions Trend_S<s> (gen.py, 5 s sampling, Raw: at most 1000
    samples = 83 min). The chart's time axis is WALL time: at time-warp x60 its 80 minutes hold 80 model hours,
    at x1 only 80 model minutes. A chart cannot show model time; the model clock is in the top bar."""
    p = P("Trends", T)
    topbar(p, "Trends")
    sess = {d["name"]: d for d in json.load(open(os.path.join(HERE, "program.json"))).get("datalogger", [])} \
        if os.path.exists(os.path.join(HERE, "program.json")) else {}
    ch = 238
    for i, s in enumerate(SIDS):
        y = TOP + 12 + i * (ch + 34)
        name = "Trend_S%d" % s
        ms = sess.get(name, {}).get("sampling_ms", 5000)
        p.t(16, y, 600, 22, "%s  ·  level (m, left axis, blue) and flow (l/s, right axis, green)" % STN[s]["name"],
            size=14, weight=700)
        p.t(W - 616, y + 2, 600, 18, "time axis = wall time (compressed by the time-warp)", size=12, color=T["dim"],
            align="Right")
        p.chart(p.id(), 16, y + 26, W - 32, ch, name,
                [("M.S%dlvl" % s, "#FF2F6FD0", "Left"), ("M.S%dflow" % s, "#FF2E9E5B", "Right")],
                minutes=80, sampling_ms=ms, left=(0, 4), right=(0, 0), font=12)
    return p


# ------------------------------------------------------------------------------------------------- Alarms
def alarms_page(T=TH):
    p = P("Alarms", T)
    topbar(p, "Alarms")
    X, Y = 16, TOP + 12
    p.card(X, Y, W - 32, 64)
    for k, (label, var, col) in enumerate([("active", "M.N_ALM", "ink"), ("unacknowledged", "M.N_UNACK", "fault"),
                                           ("call-out (priority 1)", "M.N_P1", "fault")]):
        p.v(X + 20 + k * 260, Y + 14, 56, 36, var, fmt=None, size=28, color=T[col])
        p.t(X + 84 + k * 260, Y + 24, 180, 20, label, size=14, color=T["dim"])
    p.b(W - 16 - 200, Y + 12, 180, 40, "Acknowledge all", write=("M.ACK_ALL", "TRUE"), size=15)
    # columns
    cols = [("PRIORITY", 30, 110), ("TIME", 150, 80), ("STATION", 240, 110), ("PUMP", 356, 70),
            ("ALARM", 436, 420), ("OPERATOR ACTION", 866, 410), ("STATE", 1286, 150)]
    hy = Y + 80
    for label, x, w in cols:
        p.t(x, hy, w, 16, label, size=11, weight=700, color=T["dim"])
    pcol = {1: "fault", 2: "wait", 3: "info"}
    kinds = list(enumerate(G.KINDS, start=1))
    for r in range(1, G.NSLOT + 1):
        L = "M.SL%d" % r
        y = hy + 24 + (r - 1) * 76
        on = "%sN > 0" % L
        p.r(X, y, W - 32, 68, fill=T["card"], line=T["line"], lw=1, radius=10, visible=on)
        p.r(X, y, 8, 68, fill=T["fault"], visible="%s AND %sU" % (on, L))
        p.r(X, y, 8, 68, fill=T["card"], visible="%s AND %sU AND M.BLINK" % (on, L))
        for n, col in pcol.items():
            vis = "%sPR = %d" % (L, n)
            p.r(30, y + 18, 100, 32, fill=T[col], radius=16, visible="%s AND %s" % (on, vis))
            p.t(30, y + 24, 100, 20, {1: "1 call-out", 2: "2", 3: "3"}[n], size=14, weight=700, color=WHITE,
                align="Center", visible="%s AND %s" % (on, vis))
        p.gate = on
        p.hhmm(150, y + 18, L + "H", L + "M", 20, T["ink"])
        p.per_value(240, y + 22, 110, 22, L + "S", [(s, STN[s]["name"]) for s in SIDS], size=15)
        p.per_value(356, y + 22, 70, 22, L + "P", [(0, "-"), (1, "P1"), (2, "P2"), (3, "P3")], size=15)
        for n, (kind, prio, text, action) in kinds:
            vis = "%sK = %d" % (L, n)
            p.t(436, y + 12, 420, 22, text[0].upper() + text[1:], size=15, weight=700, visible=vis)
            p.t(866, y + 12, 410, 22, action[0].upper() + action[1:], size=14, visible=vis)
        p.t(1286, y + 12, 150, 20, "active", size=14, weight=700, color=T["fault"], visible=L + "A")
        p.t(1286, y + 12, 150, 20, "cleared", size=14, color=T["dim"], visible="NOT " + L + "A")
        p.t(1286, y + 36, 150, 20, "unacknowledged", size=13, color=T["fault"], visible=L + "U")
        p.t(1286, y + 36, 150, 20, "acknowledged", size=13, color=T["dim"], visible="NOT " + L + "U")
        p.b(1450, y + 14, 116, 40, "Ack", write=("M.ACK_ROW", str(r)), size=14, visible=L + "U")
        p.gate = None
    p.t(X, hy + 24 + 20, W - 32, 24, "No alarms", size=18, color=T["dim"], align="Center",
        visible="(M.N_ALM = 0) AND (M.N_UNACK = 0)")
    p.t(X, H - 28, W - 32, 16, "Sorted by priority, then by alarm number; 8 rows (more alarms wait for a free row). "
        "Time = model time of the alarm's start. An acknowledgement also acknowledges the pump's own alarm.",
        size=11, color=T["dim"])
    return p


# ------------------------------------------------------------------------------------------------- Styles
def styles_page():
    """Station 1's picture in the three looks, side by side and live; STYLE at the top picks one for all pages"""
    p = P("Styles", THEMES[1])
    p.fill = "#FFE2E6EA"
    topbar(p, "Styles")
    cw = (W - 32 - 2 * 16) / 3.0
    for i, k in enumerate((1, 2, 3)):
        X = 16 + i * (cw + 16)
        T = THEMES[k]
        p.r(X, TOP + 10, cw, H - TOP - 20, fill=T["page"], line=T["page"], radius=6)
        p.T = T
        p.t(X + 14, TOP + 18, cw - 28, 24, T["title"], size=16, weight=700)
        picture(p, 1, X + 8, TOP + 48, cw - 16, H - TOP - 66, faceplate=False)
    p.T = THEMES[1]
    return p


def pages():
    return [network_page()] + [station_page(s) for s in SIDS] + [kpi_page(), trends_page(), alarms_page(), styles_page()]
