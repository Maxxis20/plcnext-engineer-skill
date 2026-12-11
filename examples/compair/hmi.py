"""Operator pages of the compressed air station (master control of the compressors, dryers, leak and energy
monitoring).

Pages: Overview (start page), Band, Quality, Leak, Energy, Alarms. Every page has the same top bar: page buttons,
model weekday and clock, time-warp with x1 / x10 / x60, and the alarm banner (lamp, unacknowledged / active
count, the top row of the alarm list in words; a click opens the list).

DATA DRIVEN: the compressors come from compressors.json (or the file named in the environment variable
COMPAIR_DATA, e.g. compressors-4.json), the halls from halls.json, the numbers of the band and the selection table
from station.json and gen.table(). Adding a machine = one entry in the data file, `python3 gen.py`, and the pages
follow: a tile on the overview, a chip in the combination, a row in the tables, a colour in the demand / supply
chart. The faceplate is ONE drawing for all machines, bound to the copies M.QC_* of the selected machine (gen.py
copies them every cycle); FSEL is one variable of the controller, so every browser shows the same machine.

Page expressions hold only variable names, comparisons, AND / OR / NOT and subtraction (no conversions, no
division, no addition): a text that depends on a number is one text object per value, shown by `visible=`.
Moving marks (set value, band, predicted pressure, switching points, medians) are made of two `grow` bars on the
same value: a coloured one and, drawn over it, one in the background colour whose range is shifted by the mark's
thickness; what stays visible is a thin band at the value. Sp + 20 is a grow over Sp with its range shifted by 20.
"""
import importlib.util, json, math, os
from pxhmi import Page

HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location("compair_gen", os.path.join(HERE, "gen.py"))
G = importlib.util.module_from_spec(_s)
_s.loader.exec_module(G)

DATA = os.environ.get("COMPAIR_DATA", "compressors.json")
COMPS = sorted(json.load(open(os.path.join(HERE, DATA)))["compressors"], key=lambda c: c["id"])
HALLS = json.load(open(os.path.join(HERE, "halls.json")))["halls"]
ST = json.load(open(os.path.join(HERE, "station.json")))
MS = ST["master"]
TRIM = next(c for c in COMPS if c["vsd"])
KPOS = {c["id"]: k for k, c in enumerate(COMPS, start=1)}           # position k of M_ReqLoad<k>
DS_ORDER = [c for c in COMPS if not c["vsd"]] + [TRIM]               # DS<k>: fixed machines by id, then the trim
QMAX_ALL = sum(c["fad"] for c in COMPS if not c["vsd"]) + TRIM["q_per_pct"] * 100.0
QSCALE = max(400, int(math.ceil(QMAX_ALL / 100.0)) * 100)            # l/s scale of the flow charts
ROWS, GAPWARN = G.table(COMPS, ST)

W, H, TOP = 1600, 900, 64
NONE, WHITE = "#00FFFFFF", "#FFFFFFFF"
BAR, BAR_ACT, BAR_DIM, BAR_2 = "#FF1F2A35", "#FF0F8B8D", "#FFAFBBC6", "#FF2C3946"
BTN = "#FFE3E8ED"
T = dict(page="#FFEEF1F4", card="#FFFFFFFF", line="#FFD9DEE3", ink="#FF1E252B", dim="#FF66707A",
         faint="#FFB7BFC7", head="#FF263340", radius=12, pipe="#FF5E6670", pipe_w=8, flow=WHITE,
         accent="#FF0F8B8D", acc_l="#FFD7EFEF", chip="#FFE9EDF1", off="#FFB0B6BC", off2="#FF7D868F",
         run="#FF2E9E5B", fault="#FFD2453B", wait="#FFE09A1A", orange="#FFEB7A1E", yellow="#FFF2C230",
         info="#FF2F6FD0", ok_l="#FFE1F3E8", wait_l="#FFFBEFD8", fault_l="#FFFBE3E1", info_l="#FFDCE8F8",
         tank="#FFF7F9FB", air="#FF9CC6EE", val=24, big=34, veil="#F0EEF1F4", veil_c="#D9FFFFFF")
PRIO = [(0, T["off"]), (1, T["fault"]), (2, T["orange"]), (3, T["yellow"])]       # UAP / priority lamp colours
MCOL = ["#FF2F6FD0", "#FF7A5AC8", "#FFE0A21A", "#FF2E9E5B", "#FFC2185B"]           # one colour per machine (DS order)

# ------------------------------------------------------------------------------------- texts per number
C_STATE = [(0, "stopped", "off2"), (1, "starting", "wait"), (2, "unloaded", "wait"), (3, "loaded", "run"),
           (4, "fault", "fault"), (5, "out of service", "off2")]
C_FAULT = [(1, "package fault"), (2, "outlet temperature"), (3, "no running feedback")]
C_STEPS = [(0, "Stopped"), (1, "Star-delta"), (2, "Unloaded"), (3, "Loaded"), (4, "Fault")]
C_COND = [(1, "a run request"), (2, "the minimum stop (2 min) to be over"),
          (3, "a free start: start budget of the hour spent"), (4, "star-delta time and running feedback"),
          (5, "a load request (and the minimum unloaded time)"), (6, "run-on, then stop (after the minimum run)"),
          (7, "the load request to go (and the minimum loaded time)"), (8, "operator reset with the cause gone"),
          (9, "a permit: auto / local, ready, remote, mains")]
C_MODE = [(0, "Out of service"), (1, "Local"), (2, "Auto")]
CTL = [(0, "Normal: trim machine on the band"), (1, "Low demand: trim machine stopped"),
       (2, "No trim machine: band switching"), (3, "Power return: staggered starts"), (4, "No mains")]
PWR_STEPS = [(0, "Normal"), (1, "No mains"), (2, "Wait"), (3, "Staggered")]
PWR_COND = [(0, "nothing: mains present"), (1, "the mains to come back"),
            (2, "the wait of %g s after the mains" % MS["pwr_wait"]),
            (3, "the next start, %g s apart (trim machine first)" % MS["pwr_stagger"])]
D_MODE = [(0, "Off"), (1, "Manual"), (2, "Auto"), (3, "Local")]
CH_STEPS = [(0, "Steady"), (1, "Start standby"), (2, "Cool-down"), (3, "Open new"), (4, "Stop old")]
CH_COND = [(0, "a cause, with the standby available"), (1, "the standby running (30 s at most)"),
           (2, "the cool-down of %g s, both dryers running" % ST["dryers"]["cool_down"]),
           (3, "the new duty's valves open (60 s at most)"), (4, "the old dryer stopped, valves closed (10 s)")]
CH_CAUSE = [(0, "none yet"), (1, "dew point above +7 °C for 10 min"), (2, "duty dryer not available"),
            (3, "operator: swap duty")]
T_STEPS = [(0, "Idle"), (1, "Pressure"), (2, "Close"), (3, "Settle"), (4, "Log"), (5, "Reopen"), (6, "Next"),
           (9, "Abort")]
T_COND = [(1, "test hour (Saturday 10:00) or the start button"), (2, "PT02 at %g kPa or more (1 h at most)"
          % ST["leak"]["test_p_min"]), (3, "the zone valve closed (30 s at most)"),
          (4, "the settle time of %g s" % ST["leak"]["test_settle"]),
          (5, "%g s logged or %g kPa lost" % (ST["leak"]["test_log"], ST["leak"]["test_decay"])),
          (6, "the zone valve open again, then 30 s"), (7, "the next hall"), (8, "the zone valve open after the abort")]
T_ILK = [(0, "free: the test may start"), (1, "blocked: production"), (2, "blocked: a test is running"),
         (3, "blocked: a zone valve is not open")]
T_END = [(0, "no test yet"), (1, "completed"), (2, "aborted: production input"), (3, "aborted: PT02 low"),
         (4, "aborted: hall pressure low"), (5, "aborted by the operator"), (6, "aborted: no pressure (time-out)"),
         (7, "aborted: valve time-out")]
WDAYS = [(i, d) for i, d in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])]


def unit_names():
    """alarm unit number -> name (gen.alarms: 0 station, compressor id, 11 / 12 dryer, 20 + hall, 31 / 32 filter,
    41.. drain)"""
    u = [(0, "Station")] + [(c["id"], "Compressor %s" % c["tag"]) for c in COMPS] + [(11, "Dryer D1"), (12, "Dryer D2")]
    u += [(20 + h["id"], h["name"]) for h in HALLS] + [(31, "Filter F1"), (32, "Filter F2")]
    u += [(40 + n, "Drain " + d) for n, d in enumerate(G.DRAINS, start=1)]
    return u


def cap(s):
    return s[0].upper() + s[1:]


def short(kind_text):
    """the banner's short form of an alarm text: up to the colon"""
    return cap(kind_text.split(":")[0].replace("degC", "°C"))


def rng(var, n, d=0.5):
    """var (a REAL holding a whole number) equals n"""
    return "(%s > %g) AND (%s < %g)" % (var, n - d, var, n + d)


# ------------------------------------------------------------------------------------------------ page class
class P(Page):
    """Page with automatic object ids; while p.gate is set, everything drawn shows only when the gate expression
    is TRUE (the faceplate, and the cards it replaces)."""
    def __init__(self, name):
        Page.__init__(self, name, W, H, fill=T["page"])
        self.n, self.gate = 0, None

    def g(self, visible):
        if not self.gate:
            return visible
        return "(%s) AND (%s)" % (self.gate, visible) if visible else self.gate

    def id(self):
        self.n += 1
        return "o%d" % self.n

    def t(self, x, y, w, h, text, size=13, color=None, weight=400, align="Left", visible=None):
        self.text(self.id(), x, y, w, h, text, size=size, color=color or T["ink"], weight=weight, align=align,
                  visible=self.g(visible))

    def v(self, x, y, w, h, expr, fmt="fixed1", size=13, color=None, weight=700, align="Right", visible=None):
        self.value(self.id(), x, y, w, h, expr, fmt=fmt, size=size, color=color or T["ink"], weight=weight,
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

    def click(self, x, y, w, h, write=None, page=None, visible=None):
        """invisible click area laid over a drawing"""
        self.b(x, y, w, h, " ", write=write, page=page, fill=NONE, lw=0, visible=visible)

    # ---- small building blocks
    def card(self, x, y, w, h, title=None, visible=None):
        self.r(x, y, w, h, fill=T["card"], line=T["line"], lw=1, radius=T["radius"], visible=visible)
        if title:
            self.t(x + 16, y + 10, w - 32, 18, title.upper(), size=11, weight=700, color=T["dim"], visible=visible)

    def label(self, x, y, w, text, visible=None, color=None):
        self.t(x, y, w, 16, text.upper(), size=11, weight=700, color=color or T["dim"], visible=visible)

    def cell(self, x, y, w, label, expr, unit, fmt="fixed1", size=None, color=None, visible=None, uw=None):
        """label above, large value right-aligned, unit in its own text after it"""
        size = size or T["val"]
        uw = uw if uw is not None else (int(len(unit) * 7.5) + 6 if unit else 0)
        self.t(x, y, w, 16, label, size=11, color=T["dim"], visible=visible)
        self.v(x, y + 16, w - uw - 4, size + 8, expr, fmt=fmt, size=size, color=color, visible=visible)
        if unit:
            self.t(x + w - uw, y + 16 + size - 12, uw, 18, unit, size=13, color=T["dim"], visible=visible)

    def lamp(self, x, y, d, expr, cols=PRIO, blink=None, visible=None):
        self.e(x, y, d, d, fill=cols[0][1], line=T["line"], lw=1, fill_by=(expr, cols), visible=visible)
        if blink:
            self.e(x, y, d, d, fill=T["card"], line=T["line"], lw=1,
                   visible=blink if not visible else "(%s) AND (%s)" % (visible, blink))

    def flag(self, x, y, d, cond, color, label, w, size=12, visible=None):
        """lamp lit in colour while cond, with its label"""
        both = (lambda c: c if not visible else "(%s) AND (%s)" % (visible, c))
        self.e(x, y, d, d, fill=T["chip"], line=T["line"], lw=1, visible=visible)
        self.e(x, y, d, d, fill=color, line=T["line"], lw=1, visible=both(cond))
        self.t(x + d + 6, y + (d - size - 6) / 2.0, w, size + 6, label, size=size, visible=visible)

    def chips(self, x, y, w, h, var, steps, size=12):
        """one chip per step, the active one lit"""
        gap = 6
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

    def state_pill(self, x, y, w, h, var, states, size=15):
        cols = [(n, T[c]) for n, _, c in states]
        self.r(x, y, w, h, fill=cols[0][1], radius=h / 2, fill_by=(var, cols))
        self.per_value(x, y + (h - size - 8) / 2, w, size + 8, var, [(n, t) for n, t, _ in states], size=size,
                       color=WHITE, weight=700, align="Center")

    def hhmm(self, x, y, hvar, mvar, size, color, weight=700):
        """hh:mm from two INT, with the leading zero of the minutes"""
        dw = size * 0.56
        bw = int(2 * dw + 3)
        self.v(x, y, bw, size + 8, hvar, fmt=None, size=size, color=color, weight=weight)
        self.t(x + bw, y, int(size * 0.35) + 2, size + 8, ":", size=size, color=color, weight=weight)
        mx = x + bw + int(size * 0.35) + 2
        # minutes left-aligned right after the colon; below 10 a "0" text and the digit one digit width further
        self.t(mx, y, int(dw + 2), size + 8, "0", size=size, color=color, weight=weight, visible="%s < 10" % mvar)
        self.v(mx, y, bw, size + 8, mvar, fmt=None, size=size, color=color, weight=weight, align="Left",
               visible="%s >= 10" % mvar)
        self.v(mx + dw + 1, y, bw - dw, size + 8, mvar, fmt=None, size=size, color=color, weight=weight, align="Left",
               visible="%s < 10" % mvar)
        return mx + bw

    def segmented(self, x, y, bw, h, var, items, cmd=None, size=13):
        """buttons side by side; the one whose value var has is dark. items [(value, text, write)]"""
        for i, (n, name, wr) in enumerate(items):
            bx = x + i * bw
            self.b(bx, y, bw, h, name, write=wr, size=size)
            on = "%s = %s" % (var, n)
            self.r(bx, y, bw, h, fill=T["head"], visible=on)
            self.t(bx, y + (h - size - 6) / 2.0, bw, size + 6, name, size=size, weight=700, color=WHITE,
                   align="Center", visible=on)

    def marks(self, x0, y0, x1, y1, cond, color=WHITE, pitch=30, size=(10, 3)):
        """flow marks along a straight pipe from (x0, y0) to (x1, y1), three phases on M.ANIM"""
        horiz = y0 == y1
        length = abs(x1 - x0) if horiz else abs(y1 - y0)
        sign = 1 if (x1 > x0 or y1 > y0) else -1
        a, b = size
        for k in range(3):
            d = 4 + pitch / 3.0 * k
            vis = "(%s) AND (M.ANIM = %d)" % (cond, k)
            while d + a <= length - 2:
                if horiz:
                    self.r(x0 + sign * d - (a if sign < 0 else 0), y0 - b / 2.0, a, b, fill=color, radius=1, visible=vis)
                else:
                    self.r(x0 - b / 2.0, y0 + sign * d - (a if sign < 0 else 0), b, a, fill=color, radius=1, visible=vis)
                d += pitch

    def vmark(self, x, y, w, h, expr, lo, hi, thick, color, bg, visible=None):
        """a horizontal mark at the value of expr on a vertical scale lo..hi (bottom..top) in the box: a grow bar in
        colour and, over it, one in the background colour on the range shifted by thick"""
        self.r(x, y, w, h, fill=color, grow=(expr, lo, hi), axis="y", visible=visible)
        self.r(x, y, w, h, fill=bg, grow=(expr, lo + thick, hi + thick), axis="y", visible=visible)

    def hmark(self, x, y, w, h, expr, lo, hi, thick, color, bg, visible=None):
        """a vertical mark at the value of expr on a horizontal scale lo..hi (left..right)"""
        self.r(x, y, w, h, fill=color, grow=(expr, lo, hi), visible=visible)
        self.r(x, y, w, h, fill=bg, grow=(expr, lo + thick, hi + thick), visible=visible)

    def rod(self, x0, y0, x1, y1, w, fill, visible=None):
        """a straight bar of width w from (x0, y0) to (x1, y1) as a polygon (it can be hidden; a line cannot)"""
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L * w / 2.0, dx / L * w / 2.0
        self.pg([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], fill=fill,
                line=fill, lw=0.5, visible=visible)

    # ---- symbols
    def bowtie(self, cx, cy, s, opened, vertical=False, cols=None, visible=None):
        """valve as a bow-tie on the pipe, filled green while open"""
        cols = cols or [(0, T["card"]), (1, T["run"])]
        if vertical:
            a = [(cx - s * 0.62, cy - s), (cx, cy), (cx + s * 0.62, cy - s)]
            b = [(cx - s * 0.62, cy + s), (cx, cy), (cx + s * 0.62, cy + s)]
        else:
            a = [(cx - s, cy - s * 0.62), (cx, cy), (cx - s, cy + s * 0.62)]
            b = [(cx + s, cy - s * 0.62), (cx, cy), (cx + s, cy + s * 0.62)]
        for pts in (a, b):
            self.pg(pts, fill=cols[0][1], line=T["ink"], lw=1.5, fill_by=(opened, cols), visible=visible)

    def filt(self, cx, cy, s):
        """filter: a diamond with a dashed element"""
        self.pg([(cx - s, cy), (cx, cy - s), (cx + s, cy), (cx, cy + s)], fill=T["card"], line=T["ink"], lw=1.5)
        for k in range(4):
            y0 = cy - s + 3 + k * (2 * s - 6) / 4.0
            self.r(cx - 1, y0, 2, (2 * s - 6) / 8.0, fill=T["ink"])

    def tank(self, x, y, w, h, expr, lo, hi):
        """vertical receiver, filled to the pressure"""
        self.r(x, y, w, h, fill=T["tank"], line=T["ink"], lw=1.5, radius=w / 2.0)
        self.r(x + 3, y + 10, w - 6, h - 20, fill=T["air"], grow=(expr, lo, hi), axis="y")
        self.r(x, y, w, h, fill=NONE, line=T["ink"], lw=1.5, radius=w / 2.0)

    def compressor(self, cx, cy, r, c):
        """circle with a two-lobe (twin screw) rotor mark: loaded = filled green and the mark turns (three phases
        on M.ANIM), unloaded / starting = amber ring, stopped grey, fault light red"""
        C = "M.C%d_" % c["id"]
        self.e(cx - r - 4, cy - r - 4, 2 * r + 8, 2 * r + 8, fill=T["wait"],
               visible="(%sState = 1) OR (%sState = 2)" % (C, C))
        cols = [(0, T["off"]), (1, T["card"]), (2, T["card"]), (3, T["run"]), (4, T["fault_l"]), (5, T["off"])]
        self.e(cx - r, cy - r, 2 * r, 2 * r, fill=T["off"], line=T["ink"], lw=2, fill_by=(C + "State", cols))
        rr = r * 0.42
        for sx in (-1, 1):
            rx = cx + sx * rr * 0.92
            self.e(rx - rr, cy - rr, 2 * rr, 2 * rr, fill=WHITE, line=T["ink"], lw=1.5)
            for k in range(3):
                a = math.radians(90 + 60 * k * sx)
                dx, dy = math.cos(a) * rr * 0.85, math.sin(a) * rr * 0.85
                vis = ("NOT %sLoaded OR (M.ANIM = 0)" % C) if k == 0 else "%sLoaded AND (M.ANIM = %d)" % (C, k)
                self.rod(rx - dx, cy - dy, rx + dx, cy + dy, 3, T["ink"], visible=vis)


# ---------------------------------------------------------------------------------------------------- top bar
NAV = [("Overview", "Overview"), ("Band", "Pressure band"), ("Quality", "Air quality"), ("Leak", "Leak"),
       ("Energy", "Energy"), ("Alarms", "Alarms")]


def topbar(p, current):
    p.r(0, 0, W, TOP, fill=BAR)
    p.t(16, 20, 148, 26, "Compressed air", size=17, weight=700, color=WHITE)
    x = 168
    for name, label in NAV:
        if name == current:
            p.r(x, 14, 104, 36, fill=BAR_ACT, radius=6)
            p.t(x, 22, 104, 20, label, size=13, weight=700, color=WHITE, align="Center")
        else:
            p.b(x, 14, 104, 36, label, page=name, size=13)
        x += 108
    # model weekday and clock (x 830..944)
    p.t(830, 8, 110, 16, "MODEL TIME", size=10, weight=700, color=BAR_DIM)
    p.per_value(830, 28, 44, 26, "M.WDAY", WDAYS, size=17, weight=700, color=WHITE)
    p.hhmm(874, 26, "M.CLK_H", "M.CLK_M", 22, WHITE)
    # time-warp (x 954..1158)
    p.t(954, 8, 90, 16, "TIME-WARP", size=10, weight=700, color=BAR_DIM)
    p.t(954, 29, 12, 24, "x", size=16, color=WHITE)
    p.v(966, 26, 44, 30, "M.WARP", fmt=None, size=22, color=WHITE, align="Left")
    for i, k in enumerate((1, 10, 60)):
        bx = 1012 + i * 49
        p.b(bx, 15, 45, 34, "x%d" % k, write=("M.WARP", str(k)), size=13)
        on = "M.WARP = %d" % k
        p.r(bx, 15, 45, 34, fill=BAR_ACT, visible=on)
        p.t(bx, 23, 45, 20, "x%d" % k, size=13, weight=700, color=WHITE, align="Center", visible=on)
    # alarm banner (x 1168..1592): lamp, counts, the top row of the list
    p.r(1168, 8, 424, 48, fill=BAR_2, radius=8)
    p.r(1168, 8, 424, 48, fill="#FF5A2A27", radius=8, visible="M.NA_P1 > 0")
    p.e(1178, 20, 24, 24, fill="#FF56616D", line=WHITE, lw=1.5,
        fill_by=("M.AP_ALL", [(0, "#FF56616D"), (1, T["fault"]), (2, T["orange"]), (3, T["yellow"])]))
    p.e(1178, 20, 24, 24, fill="#FFFF8A80", line=WHITE, lw=1.5, visible="(M.NA_UNACK > 0) AND M.BLINK")
    p.v(1208, 10, 36, 28, "M.NA_UNACK", fmt=None, size=20, color=WHITE, align="Center")
    p.t(1206, 38, 40, 14, "unack.", size=10, color=BAR_DIM, align="Center")
    p.v(1248, 10, 36, 28, "M.NA_ALL", fmt=None, size=20, color=BAR_DIM, align="Center")
    p.t(1246, 38, 40, 14, "active", size=10, color=BAR_DIM, align="Center")
    p.r(1292, 14, 1, 36, fill="#FF46525E")
    on = "M.SL1N > 0"
    p.gate = on
    p.per_value(1302, 11, 284, 16, "M.SL1S", unit_names(), size=11, color=BAR_DIM)
    for n, (kind, prio, text, action) in enumerate(G.KINDS, start=1):
        p.t(1302, 28, 284, 20, short(text), size=14, weight=700, color=WHITE, visible="M.SL1K = %d" % n)
    p.gate = None
    p.t(1302, 20, 284, 20, "No alarm", size=14, color=BAR_DIM, visible="NOT (%s)" % on)
    if current != "Alarms":
        p.click(1168, 8, 424, 48, page="Alarms")


# ------------------------------------------------------------------------------------------------ overview
def overview_page():
    p = P("Overview")
    topbar(p, "Overview")
    # ---- schematic card
    X0, Y0, WD, HT = 16, TOP + 10, 1080, 480
    p.card(X0, Y0, WD, HT, "Station  ·  compressors, treatment, main, halls")
    YM = Y0 + 240                                    # the process line
    pw = T["pipe_w"]
    pipe = lambda x0, x1, y: p.r(x0, y - pw / 2.0, x1 - x0, pw, fill=T["pipe"])
    vpipe = lambda x, y0, y1: p.r(x - pw / 2.0, y0, pw, y1 - y0, fill=T["pipe"])
    anyq = "M.SUM_Q > 1.0"

    # compressors: one tile each, stacked; the circle on the right of the tile, the discharge into a collector
    n = len(COMPS)
    pitch = min(124, (HT - 70) / float(n))
    cys = [YM + (i - (n - 1) / 2.0) * pitch for i in range(n)]
    XCOL, R = 226, 26
    vpipe(XCOL, cys[0] - pw / 2.0, cys[-1] + pw / 2.0)
    for c, cy in zip(COMPS, cys):
        C = "M.C%d_" % c["id"]
        cx = 166
        pipe(cx + R, XCOL, cy)
        p.marks(cx + R + 2, cy, XCOL - 4, cy, C + "Loaded", pitch=24, size=(8, 3))
        p.compressor(cx, cy, R, c)
        p.lamp(cx + R - 6, cy - R - 8, 16, "M.UAP%d" % c["id"])
        p.t(30, cy - 40, 60, 20, c["tag"], size=16, weight=700)
        p.t(64, cy - 38, 70, 18, "VSD" if c["vsd"] else "%g l/s" % c["fad"], size=11, color=T["dim"])
        p.per_value(30, cy - 20, 104, 18, C + "State", [(k, t) for k, t, _ in C_STATE], size=12, color=T["dim"])
        p.v(30, cy - 2, 56, 20, "M.C%dW_Pwr" % c["id"], fmt="fixed1", size=14)
        p.t(88, cy - 1, 30, 18, "kW", size=12, color=T["dim"])
        if c["vsd"]:
            p.r(30, cy + 22, 104, 8, fill=T["chip"], radius=4)
            p.r(30, cy + 22, 104, 8, fill=T["accent"], radius=4, grow=("M.C%dW_Spd" % c["id"], 0, 100))
            p.v(30, cy + 31, 40, 14, "M.C%dW_Spd" % c["id"], fmt="fixed0", size=10, weight=400, align="Left",
                color=T["dim"])
            p.t(54, cy + 31, 70, 14, "% speed", size=10, color=T["dim"])
        p.click(26, cy - 42, 180, 84, write=("M.FSEL", str(c["id"])))

    # header to the wet receiver
    XWR = 250
    pipe(XCOL, XWR, YM)
    p.tank(XWR, YM - 70, 50, 140, "M.PT01_Pv", 0, 800)
    p.t(XWR - 22, YM - 104, 94, 16, "Wet receiver", size=11, color=T["dim"], align="Center")
    p.t(XWR - 22, YM - 88, 94, 16, "%g m³" % ST["volumes"]["wet_receiver"], size=11, color=T["dim"], align="Center")
    # filter F1
    XF1 = 336
    pipe(XWR + 50, XF1 - 16, YM)
    p.marks(XWR + 52, YM, XF1 - 18, YM, anyq, pitch=24, size=(8, 3))

    def filter_at(xf, f):
        p.filt(xf, YM, 16)
        p.t(xf - 30, YM - 44, 28, 18, "F%d" % f, size=13, weight=700, align="Right")
        p.lamp(xf + 2, YM - 42, 14, "M.UAP3%d" % f)
        p.r(xf - 26, YM + 24, 52, 8, fill=T["chip"], radius=4)
        p.r(xf - 26, YM + 24, 52, 8, fill=T["run"], radius=4, grow=("M.DPF%d_Pv" % f, 0, 80),
            fill_by=("M.DPF%d_Pv" % f, [(-100, T["run"]), (35, T["wait"]), (60, T["fault"])]))
        for lim, col in ((35, T["wait"]), (60, T["fault"])):
            p.r(xf - 26 + 52 * lim / 80.0, YM + 21, 1.5, 14, fill=col)
        p.v(xf - 30, YM + 36, 34, 16, "M.DPF%d_Pv" % f, fmt="fixed0", size=11)
        p.t(xf + 6, YM + 37, 30, 14, "kPa", size=10, color=T["dim"])

    filter_at(XF1, 1)
    # dryers D1 (upper), D2 (lower), bypass (bottom)
    XS, XM = 380, 576                              # split, merge
    YD = {1: YM - 76, 2: YM + 76}
    YBP = YM + 162
    pipe(XF1 + 16, XS, YM)
    vpipe(XS, YD[1] - pw / 2.0, YBP + pw / 2.0)
    vpipe(XM, YD[1] - pw / 2.0, YBP + pw / 2.0)
    for d in (1, 2):
        y = YD[d]
        pipe(XS, XM, y)
        flowing = "%s AND M.DV%d_Opened" % (anyq, d)
        p.marks(XS + 4, y, XS + 22, y, flowing, pitch=24, size=(8, 3))
        p.marks(XM - 22, y, XM - 4, y, flowing, pitch=24, size=(8, 3))
        p.bowtie(XS + 34, y, 11, "M.DV%d_Opened" % d)
        p.bowtie(XM - 34, y, 11, "M.DV%d_Opened" % d)
        bx, bw, bh = XS + 52, XM - XS - 104, 46
        p.r(bx, y - bh / 2.0, bw, bh, fill=T["chip"], line=T["ink"], lw=1.5, radius=8,
            fill_by=("M.D%d_Running" % d, [(0, T["chip"]), (1, T["run"])]))
        p.r(bx, y - bh / 2.0, bw, bh, fill=T["fault"], line=T["ink"], lw=1.5, radius=8, visible="M.D%d_Fault" % d)
        run = "M.D%d_Running OR M.D%d_Fault" % (d, d)
        p.t(bx + 8, y - 10, 60, 20, "D%d" % d, size=15, weight=700, visible="NOT (%s)" % run)
        p.t(bx + 8, y - 10, 60, 20, "D%d" % d, size=15, weight=700, color=WHITE, visible=run)
        p.lamp(bx + bw - 22, y - 7, 14, "M.UAP1%d" % d)
        ly = y - bh / 2.0 - 22 if d == 1 else y + bh / 2.0 + 4
        p.r(bx, ly, 44, 18, fill=T["accent"], radius=9, visible="M.TR_Duty = %d" % d)
        p.t(bx, ly + 1, 44, 16, "DUTY", size=10, weight=700, color=WHITE, align="Center", visible="M.TR_Duty = %d" % d)
        p.per_value(bx + 48, ly, 60, 18, "M.D%d_Mode" % d, [(0, "off"), (1, "manual"), (2, "auto"), (3, "local")],
                    size=11, color=T["dim"])
    pipe(XS, XM, YBP)
    p.bowtie((XS + XM) / 2.0, YBP, 11, "M.BV_Opened", cols=[(0, T["card"]), (1, T["wait"])])
    p.marks(XS + 4, YBP, (XS + XM) / 2.0 - 14, YBP, "%s AND M.BV_Opened" % anyq, pitch=24, size=(8, 3))
    p.t(XS + 14, YBP + 10, 170, 16, "Bypass (manual)", size=11, color=T["dim"], align="Center")
    p.t(XS + 14, YBP - 26, 170, 16, "OPEN: UNDRIED AIR", size=11, weight=700, color=T["wait"], align="Center",
        visible="M.BV_Opened")
    # filter F2, dry receiver
    XF2 = 620
    pipe(XM, XF2 - 16, YM)
    filter_at(XF2, 2)
    XDR = 664
    pipe(XF2 + 16, XDR, YM)
    p.tank(XDR, YM - 80, 54, 160, "M.PT01_Pv", 0, 800)
    p.t(XDR - 22, YM - 114, 98, 16, "Dry receiver", size=11, color=T["dim"], align="Center")
    p.t(XDR - 22, YM - 98, 98, 16, "%g m³" % ST["volumes"]["dry_receiver"], size=11, color=T["dim"], align="Center")
    # meter, PT01, main, PT02
    XD = 924                                          # distribution to the halls
    pipe(XDR + 54, XD + pw / 2.0, YM)
    main = "M.FT01_Pv > 1.0"
    XFT, XP1, XP2 = 752, 810, 884
    p.marks(XDR + 56, YM, XFT - 16, YM, main, pitch=26, size=(8, 3))
    p.marks(XFT + 16, YM, XD - 6, YM, main, pitch=26, size=(8, 3))
    p.e(XFT - 14, YM - 14, 28, 28, fill=T["card"], line=T["ink"], lw=1.5)
    p.t(XFT - 14, YM - 8, 28, 16, "FT", size=10, weight=700, align="Center")
    p.v(XFT - 40, YM + 20, 52, 18, "M.FT01_Pv", fmt="fixed0", size=13)
    p.t(XFT + 14, YM + 21, 30, 16, "l/s", size=11, color=T["dim"])
    p.t(XFT - 40, YM + 38, 80, 14, "FT01", size=10, color=T["dim"], align="Center")
    for xp, tag, var in ((XP1, "PT01", "M.PT01_Pv"), (XP2, "PT02", "M.PT02_Pv")):
        p.r(xp - 1, YM - 30, 2, 30, fill=T["ink"])
        p.e(xp - 14, YM - 58, 28, 28, fill=T["card"], line=T["ink"], lw=1.5)
        p.t(xp - 14, YM - 52, 28, 16, "PT", size=10, weight=700, align="Center")
        p.v(xp - 38, YM - 96, 46, 20, var, fmt="fixed0", size=15)
        p.t(xp + 10, YM - 94, 30, 16, "kPa", size=11, color=T["dim"])
        p.t(xp - 38, YM - 76, 76, 14, tag, size=10, color=T["dim"], align="Center")
    p.t(XP1 + 12, YM + 10, XD - XP1 - 20, 14, "main %g m³" % ST["volumes"]["v_main"], size=10, color=T["dim"],
        align="Right")
    # halls
    nh = len(HALLS)
    hp = min(140, (HT - 60) / float(nh))
    bh = hp - 16
    XH = 970
    hys = [YM + (i - (nh - 1) / 2.0) * hp for i in range(nh)]
    vpipe(XD, hys[0] - pw / 2.0, hys[-1] + pw / 2.0)
    for h, hy in zip(HALLS, hys):
        i = h["id"]
        pipe(XD, XH, hy)
        p.bowtie(XD + 22, hy, 10, "M.ZV%d_Opened" % i, cols=[(0, T["card"]), (1, T["run"])])
        p.marks(XD + 34, hy, XH - 2, hy, "M.ZV%d_Opened AND (M.N_Dem%d > 1.0)" % (i, i), pitch=18, size=(6, 3))
        top = hy - bh / 2.0
        p.r(XH, top, 112, bh, fill=T["tank"], line=T["ink"], lw=1.5, radius=8)
        p.r(XH, top, 112, bh, fill=T["fault_l"], line=T["fault"], lw=1.5, radius=8, visible="NOT M.TR_HallOk%d" % i)
        p.t(XH + 8, top + 6, 80, 18, h["name"], size=13, weight=700)
        p.lamp(XH + 92, top + 8, 14, "M.UAP2%d" % i)
        p.t(XH + 8, top + 24, 96, 14, h["use"], size=10, color=T["dim"])
        p.v(XH + 4, top + 40, 64, 24, "M.PH%d_Pv" % i, fmt="fixed0", size=19)
        p.t(XH + 72, top + 47, 34, 16, "kPa", size=11, color=T["dim"])
        p.v(XH + 4, top + 66, 50, 16, "M.N_Dem%d" % i, fmt="fixed0", size=12, visible="M.TR_HallOk%d" % i)
        p.t(XH + 58, top + 67, 50, 14, "l/s used", size=10, color=T["dim"], visible="M.TR_HallOk%d" % i)
        p.t(XH + 8, top + 66, 100, 16, "ISOLATED", size=12, weight=700, color=T["fault"],
            visible="NOT M.TR_HallOk%d" % i)

    # ---- station card: the large values
    Y1 = Y0 + HT + 12
    p.card(X0, Y1, WD, H - 16 - Y1)
    tw = (WD - 32 - 5 * 14) / 6.0
    xs = [X0 + 16 + k * (tw + 14) for k in range(6)]
    yv = Y1 + 12
    big = T["big"]
    # PT01 with set value
    p.cell(xs[0], yv, tw, "STATION PRESSURE PT01", "M.PT01_Pv", "kPa", fmt="fixed0", size=big, uw=32)
    p.t(xs[0], yv + 60, 70, 16, "set value", size=11, color=T["dim"])
    p.v(xs[0] + 60, yv + 57, 50, 20, "M.M_Sp", fmt="fixed0", size=15, color=T["accent"])
    p.t(xs[0] + 114, yv + 60, 30, 16, "kPa", size=11, color=T["dim"])
    # flow and demand
    p.cell(xs[1], yv, tw, "FLOW FT01", "M.FT01_Pv", "l/s", fmt="fixed0", size=big, color=T["info"], uw=28)
    p.t(xs[1], yv + 60, 70, 16, "demand", size=11, color=T["dim"])
    p.v(xs[1] + 60, yv + 57, 50, 20, "M.M_Dem", fmt="fixed0", size=15)
    p.t(xs[1] + 114, yv + 60, 30, 16, "l/s", size=11, color=T["dim"])
    # dew point with lamp
    p.t(xs[2], yv, tw - 24, 16, "DEW POINT", size=11, color=T["dim"])
    p.lamp(xs[2] + tw - 18, yv, 16, "M.DEW_Pv", cols=[(-100, T["run"]), (7, T["wait"]), (10, T["fault"])])
    p.e(xs[2] + tw - 18, yv, 16, 16, fill=T["fault"], line=T["line"], lw=1, visible="M.TR_AlmDew")
    p.v(xs[2], yv + 16, tw - 36, big + 8, "M.DEW_Pv", fmt="fixed1", size=big)
    p.t(xs[2] + tw - 30, yv + 16 + big - 12, 30, 18, "°C", size=13, color=T["dim"])
    p.t(xs[2], yv + 60, tw, 16, "target +3, alarm +10", size=11, color=T["dim"])
    # power and specific power
    p.cell(xs[3], yv, tw, "STATION POWER", "M.EN_Pwr", "kW", fmt="fixed1", size=big, uw=26)
    p.t(xs[3], yv + 60, 70, 16, "unloaded", size=11, color=T["dim"])
    p.v(xs[3] + 60, yv + 57, 50, 20, "M.SUM_UNL", fmt="fixed1", size=15, color=T["wait"])
    p.t(xs[3] + 114, yv + 60, 30, 16, "kW", size=11, color=T["dim"])
    p.t(xs[4], yv, tw, 16, "SPECIFIC POWER", size=11, color=T["dim"])
    for cond, col in (("M.EN_SpecNow <= %g" % ST["energy"]["target"], T["run"]),
                      ("M.EN_SpecNow > %g" % ST["energy"]["target"], T["orange"])):
        p.v(xs[4], yv + 16, tw - 4, big + 8, "M.EN_SpecNow", fmt="fixed2", size=big, color=col, visible=cond)
    p.t(xs[4], yv + 60, tw, 16, "kW per m³/min, target %.1f" % ST["energy"]["target"], size=11, color=T["dim"])
    # control state, production and interlock
    p.t(xs[5], yv, tw, 16, "CONTROL", size=11, color=T["dim"])
    p.flag(xs[5], yv + 22, 16, "M.M_Prod", T["run"], "Production", tw - 24)
    p.flag(xs[5], yv + 44, 16, "M.M_Ilk", T["fault"], "Interlock out", tw - 24)
    p.r(xs[5] + tw - 46, yv + 44, 46, 18, fill=T["fault"], radius=9, visible="M.M_Ilk")
    p.t(xs[5] + tw - 46, yv + 45, 46, 16, "LOW", size=10, weight=700, color=WHITE, align="Center", visible="M.M_Ilk")
    p.t(xs[5], yv + 66, 60, 14, "set-back", size=11, color=T["dim"], visible="NOT M.M_Prod")
    p.t(xs[5] + 56, yv + 66, 80, 14, "%g kPa" % MS["sp_night"], size=11, color=T["dim"], visible="NOT M.M_Prod")
    # row 2: combination and control text
    y2 = yv + 96
    p.r(X0 + 16, y2 - 10, WD - 32, 1, fill=T["line"])
    p.label(X0 + 16, y2, 300, "Combination: machines wanted loaded")
    cwid = 74
    for c in COMPS:
        k = KPOS[c["id"]]
        cx = X0 + 16 + (k - 1) * (cwid + 8)
        on = "M.M_ReqLoad%d" % k
        p.r(cx, y2 + 22, cwid, 32, fill=T["chip"], line=T["line"], lw=1, radius=16)
        p.r(cx, y2 + 22, cwid, 32, fill=T["run"], radius=16, visible=on)
        p.t(cx, y2 + 29, cwid, 18, c["tag"], size=14, weight=700, color=T["dim"], align="Center", visible="NOT " + on)
        p.t(cx, y2 + 29, cwid, 18, c["tag"], size=14, weight=700, color=WHITE, align="Center", visible=on)
    bx = X0 + 16 + len(COMPS) * (cwid + 8) + 12
    p.t(bx, y2 + 22, 80, 16, "fixed base", size=11, color=T["dim"])
    p.v(bx, y2 + 36, 46, 20, "M.M_Base", fmt="fixed0", size=15, align="Left")
    p.t(bx + 40, y2 + 38, 30, 16, "l/s", size=11, color=T["dim"])
    sx = X0 + 560
    p.label(sx, y2, 300, "Control state")
    p.per_value(sx, y2 + 26, WD - (sx - X0) - 16, 22, "M.M_Ctl", CTL, size=16, weight=700, color=T["head"])
    # row 3: the band at PT01, 540..720 kPa
    y3 = y2 + 74
    bx0, bw, lo, hi = X0 + 72, WD - 132, 540.0, 720.0
    px = lambda kpa: bx0 + bw * (kpa - lo) / (hi - lo)
    p.t(X0 + 16, y3 + 3, 54, 16, "BAND", size=11, weight=700, color=T["dim"])
    p.r(bx0, y3, bw, 20, fill=T["chip"], radius=4)
    p.r(bx0, y3, bw, 20, fill=T["ok_l"], grow=("M.M_Sp", lo - MS["band"], hi - MS["band"]))
    p.r(bx0, y3, bw, 20, fill=T["chip"], grow=("M.M_Sp", lo + MS["band"], hi + MS["band"]))
    for kpa, col in ((MS["ilk_p"], T["fault"]), (MS["sp_night"], T["info"]), (MS["alm_high"] - 0.5, T["fault"])):
        p.r(px(kpa) - 1, y3 - 3, 2, 26, fill=col)
    p.hmark(bx0, y3 - 12, bw, 11, "M.PT01_Pv", lo, hi, 1.4, T["ink"], T["card"])      # PT01 tick above
    p.hmark(bx0, y3 + 21, bw, 9, "M.M_Sp", lo, hi, 1.4, T["accent"], T["card"])       # set value tick below
    for kpa in range(540, 721, 20):
        p.t(px(kpa) - 20, y3 + 31, 40, 14, "%d" % kpa, size=10, color=T["dim"], align="Center")
    p.t(X0 + WD - 58, y3 + 3, 50, 14, "kPa", size=10, color=T["dim"])
    # row 4: demand against the active row's switching points, 0..QSCALE l/s
    y4 = y3 + 62
    qx = lambda q: bx0 + bw * q / float(QSCALE)
    p.t(X0 + 16, y4 + 3, 54, 16, "DEMAND", size=11, weight=700, color=T["dim"])
    p.r(bx0, y4, bw, 20, fill=T["chip"], radius=4)
    p.r(bx0, y4, bw, 20, fill=T["info"], radius=4, grow=("M.M_Dem", 0, QSCALE))
    p.hmark(bx0, y4 - 12, bw, 11, "M.M_UpAt", 0, QSCALE, QSCALE / 300.0, T["fault"], T["card"])     # next machine in
    p.hmark(bx0, y4 + 21, bw, 9, "M.M_DnAt", 0, QSCALE, QSCALE / 300.0, T["run"], T["card"])        # a machine out
    for q in range(0, QSCALE + 1, 50):
        p.t(qx(q) - 20, y4 + 31, 40, 14, "%d" % q, size=10, color=T["dim"], align="Center")
    p.t(X0 + WD - 58, y4 + 3, 50, 14, "l/s", size=10, color=T["dim"])
    # legend of both bars
    ly = y4 + 50
    items = [(T["ink"], "pressure PT01"), (T["accent"], "set value"), (T["ok_l"], "band ±%g" % MS["band"]),
             (T["fault"], "interlock %g / high %g" % (MS["ilk_p"], MS["alm_high"])),
             (T["info"], "set-back %g" % MS["sp_night"]), (T["fault"], "next machine in above"),
             (T["run"], "a machine out below")]
    lx = X0 + 72
    for col, text in items:
        tw_ = int(len(text) * 5.2) + 6
        p.r(lx, ly + 3, 10, 10, fill=col, line=T["dim"] if col == T["ok_l"] else col, lw=1, radius=2)
        p.t(lx + 14, ly, tw_, 14, text, size=10, color=T["dim"])
        lx += 14 + tw_ + 14

    # ---- right column: faceplate, or the machines, power return and energy
    RX, RW = 1112, 472
    p.gate = "M.FSEL = 0"
    overview_side(p, RX, Y0, RW)
    p.gate = None
    faceplate(p, RX, Y0, RW, H - 16 - Y0)
    return p


def overview_side(p, X, Y, Wd):
    """right column while no faceplate is open: machines, power return chain, energy today"""
    n = len(COMPS)
    hc = 64 + n * 40
    p.card(X, Y, Wd, hc, "Compressors  ·  click to open")
    heads = [("STATE", 150), ("KW", 60), ("LOADED H", 84), ("STARTS/H", 70)]
    cx = X + 66
    for lab, w in heads:
        p.t(cx, Y + 34, w, 14, lab, size=10, weight=700, color=T["dim"], align="Right" if lab != "STATE" else "Left")
        cx += w + 8
    for i, c in enumerate(COMPS):
        C = "M.C%d_" % c["id"]
        ry = Y + 54 + i * 40
        p.r(X + 10, ry, Wd - 20, 34, fill=T["chip"], radius=8) if i % 2 == 0 else None
        p.lamp(X + 18, ry + 9, 16, "M.UAP%d" % c["id"])
        p.t(X + 40, ry + 7, 30, 20, c["tag"], size=15, weight=700)
        cx = X + 66
        cols = [(k, T[col]) for k, _, col in C_STATE]
        p.e(cx, ry + 11, 12, 12, fill=T["off"], fill_by=(C + "State", cols))
        p.per_value(cx + 16, ry + 8, 134, 18, C + "State", [(k, t) for k, t, _ in C_STATE], size=13)
        cx += 158
        p.v(cx, ry + 7, 60, 20, "M.C%dW_Pwr" % c["id"], fmt="fixed1", size=14, weight=400)
        cx += 68
        p.v(cx, ry + 7, 84, 20, C + "HrsLoad", fmt="fixed0", size=14, weight=400)
        cx += 92
        p.v(cx, ry + 7, 34, 20, C + "StartsHr", fmt=None, size=14, weight=400)
        p.t(cx + 36, ry + 9, 34, 16, "/ %d" % c["max_starts"], size=12, color=T["dim"])
        p.click(X + 10, ry, Wd - 20, 34, write=("M.FSEL", str(c["id"])))
    # power return chain
    y = Y + hc + 12
    p.card(X, y, Wd, 150, "Power return")
    p.t(X + Wd - 180, y + 10, 80, 18, "in step", size=12, color=T["dim"], align="Right")
    p.v(X + Wd - 96, y + 7, 70, 22, "M.M_PwrTime", fmt="fixed0", size=15)
    p.t(X + Wd - 24, y + 10, 12, 18, "s", size=12, color=T["dim"])
    p.chips(X + 16, y + 38, Wd - 32, 30, "M.M_PwrStep", PWR_STEPS, size=12)
    p.t(X + 16, y + 78, 70, 18, "waits for", size=12, color=T["dim"])
    p.per_value(X + 84, y + 78, Wd - 100, 18, "M.M_PwrCond", PWR_COND, size=12)
    p.t(X + 16, y + 104, 170, 18, "machines released", size=12, color=T["dim"])
    p.v(X + 150, y + 102, 30, 20, "M.M_PwrRel", fmt=None, size=14, align="Left")
    p.t(X + 186, y + 104, Wd - 202, 18, "one start every %g s, trim machine first" % MS["pwr_stagger"], size=11,
        color=T["dim"])
    # energy today
    y += 162
    hh = H - 16 - y
    p.card(X, y, Wd, hh, "Energy today")
    cw = (Wd - 32 - 16) / 2.0
    p.cell(X + 16, y + 34, cw, "ENERGY", "M.EN_KwhDay", "kWh", fmt="fixed0")
    p.cell(X + 32 + cw, y + 34, cw, "AIR", "M.EN_M3Day", "m³", fmt="fixed0")
    p.cell(X + 16, y + 96, cw, "UNLOADED (WASTE)", "M.EN_KwhUnlDay", "kWh", fmt="fixed0", color=T["wait"])
    p.cell(X + 32 + cw, y + 96, cw, "COST", "M.EN_CostDay", "EUR", fmt="fixed0")
    p.t(X + 16, y + 158, cw, 16, "Specific power today", size=11, color=T["dim"])
    tgt = ST["energy"]["target"]
    for cond, col in (("M.EN_SpecDay <= %g" % tgt, T["run"]), ("M.EN_SpecDay > %g" % tgt, T["orange"])):
        p.v(X + 16, y + 174, cw - 100, 32, "M.EN_SpecDay", fmt="fixed2", size=T["val"], color=col, visible=cond)
    p.t(X + 16 + cw - 96, y + 184, 96, 16, "kW/(m³/min)", size=11, color=T["dim"])
    p.t(X + 32 + cw, y + 158, cw, 16, "target", size=11, color=T["dim"])
    p.t(X + 32 + cw, y + 174, cw, 32, "%.2f" % tgt, size=T["val"], weight=700, color=T["dim"])
    p.cell(X + 16, y + 220, cw, "UNLOADED HOURS", "M.EN_HrsUnlDay", "h", fmt="fixed2", color=T["wait"])
    p.cell(X + 32 + cw, y + 220, cw, "COST THIS MONTH", "M.EN_CostMon", "EUR", fmt="fixed0")
    if hh >= 360:
        p.cell(X + 16, y + 282, cw, "HEAT RECOVERED (ESTIMATE)", "M.EN_HeatKwhDay", "kWh", fmt="fixed0")
        p.cell(X + 32 + cw, y + 282, cw, "ITS VALUE", "M.EN_HeatEur", "EUR", fmt="fixed2", color=T["run"])


def faceplate(p, X, Y, Wd, Ht):
    """the compressor faceplate: one drawing for all machines, bound to M.QC_* (the selected machine's copies)"""
    Q = "M.QC_"
    p.gate = "M.FSEL > 0"
    p.r(X, Y, Wd, Ht, fill=T["card"], line=T["accent"], lw=2, radius=T["radius"])
    p.r(X, Y, Wd, 52, fill=BAR, radius=T["radius"])
    p.r(X, Y + 40, Wd, 12, fill=BAR)
    for c in COMPS:
        on = "M.FSEL = %d" % c["id"]
        p.t(X + 18, Y + 13, 146, 26, "Compressor %s" % c["tag"], size=18, weight=700, color=WHITE, visible=on)
        desc = ("variable speed, %g..%g l/s, %g kW motor" % (c["q_per_pct"] * c["n_min"], c["q_per_pct"] * 100,
                                                          c["motor_kw"]) if c["vsd"]
                else "load / unload, %g l/s, %g kW motor" % (c["fad"], c["motor_kw"]))
        p.t(X + 166, Y + 18, 220, 18, desc, size=11, color=BAR_DIM, visible=on)
    p.b(X + Wd - 80, Y + 10, 66, 32, "Close", write=("M.FSEL", "0"))
    # state, fault, availability
    y = Y + 62
    p.state_pill(X + 18, y, 170, 34, Q + "State", C_STATE, size=15)
    p.per_value(X + 198, y, 180, 18, Q + "FaultCode", C_FAULT, size=12, weight=700, color=T["fault"])
    p.flag(X + 198, y + 18, 14, Q + "Avail", T["run"], "available to the master", 200, size=11)
    # mode
    y = Y + 108
    p.t(X + 18, y + 9, 50, 16, "MODE", size=11, weight=700, color=T["dim"])
    p.segmented(X + 70, y, 120, 32, Q + "Mode", [(n, name, ("M.FCMD", str(10 + n))) for n, name in C_MODE], size=13)
    # chain
    y = Y + 152
    p.t(X + 18, y, 120, 16, "SEQUENCE", size=11, weight=700, color=T["dim"])
    p.t(X + Wd - 180, y, 80, 16, "in step", size=11, color=T["dim"], align="Right")
    p.v(X + Wd - 96, y - 3, 74, 20, Q + "StepTime", fmt="fixed0", size=14)
    p.t(X + Wd - 20, y, 12, 16, "s", size=11, color=T["dim"])
    p.chips(X + 18, y + 20, Wd - 36, 28, Q + "Step", C_STEPS, size=11)
    p.t(X + 18, y + 54, 64, 16, "waits for", size=11, color=T["dim"])
    p.per_value(X + 76, y + 54, Wd - 94, 16, Q + "StepCond", C_COND, size=11)
    # local commands and speed; veiled outside local mode
    y = Y + 228
    bw = (Wd - 36 - 3 * 6) / 4.0
    for i, name in enumerate(["Start", "Stop", "Load", "Unload"]):
        p.b(X + 18 + i * (bw + 6), y, bw, 32, name, write=("M.FCMD", str(i + 1)), size=13)
    p.b(X + 18, y + 38, 96, 32, "Reset", write=("M.FCMD", "5"), size=13)
    p.b(X + 120, y + 38, 118, 32, "Service reset", write=("M.FCMD", "6"), size=13)
    vs = Q + "Vsd"
    p.t(X + 250, y + 46, 56, 16, "SPEED", size=11, weight=700, color=T["dim"], visible=vs)
    p.b(X + 300, y + 38, 38, 32, "-5", step=(Q + "OpSpd", -5), visible=vs)
    p.v(X + 340, y + 42, 50, 24, Q + "OpSpd", fmt="fixed0", size=16, visible=vs)
    p.t(X + 392, y + 46, 14, 16, "%", size=12, color=T["dim"], visible=vs)
    p.b(X + 408, y + 38, 46, 32, "+5", step=(Q + "OpSpd", 5), visible=vs)
    notloc = "%sMode <> 1" % Q
    p.r(X + 14, y - 3, Wd - 28, 38, fill=T["veil"], visible=notloc)
    p.t(X + 14, y + 7, Wd - 28, 18, "start / stop / load / unload: switch to Local", size=12, weight=700,
        color=T["head"], align="Center", visible=notloc)
    p.r(X + 296, y + 35, 162, 38, fill=T["veil"], visible="(%s) AND %s" % (notloc, vs))
    # values
    y = Y + 312
    p.r(X + 18, y - 6, Wd - 36, 1, fill=T["line"])
    cw = (Wd - 36) / 3.0
    p.cell(X + 18, y, cw - 14, "POWER", Q + "Pwr", "kW", size=22)
    p.t(X + 18 + cw, y, cw - 14, 16, "OUTLET TEMPERATURE", size=11, color=T["dim"])
    for cond, col in (("%sTOut < 100.0" % Q, T["ink"]), ("(%sTOut >= 100.0) AND (%sTOut < 105.0)" % (Q, Q), T["orange"]),
                      ("%sTOut >= 105.0" % Q, T["fault"])):
        p.v(X + 18 + cw, y + 16, cw - 50, 30, Q + "TOut", fmt="fixed1", size=22, color=col, visible=cond)
    p.t(X + 18 + 2 * cw - 46, y + 26, 30, 18, "°C", size=13, color=T["dim"])
    p.cell(X + 18 + 2 * cw, y, cw - 14, "SPEED", Q + "SpdFb", "%", fmt="fixed0", size=22, visible=vs)
    p.t(X + 18 + 2 * cw, y, cw - 14, 16, "SPEED", size=11, color=T["dim"], visible="NOT " + vs)
    p.t(X + 18 + 2 * cw, y + 22, cw - 14, 20, "fixed speed", size=14, color=T["dim"], visible="NOT " + vs)
    y += 56
    p.cell(X + 18, y, cw - 14, "HOURS LOADED", Q + "HrsLoad", "h", fmt="fixed0", size=20)
    p.cell(X + 18 + cw, y, cw - 14, "HOURS UNLOADED", Q + "HrsUnl", "h", fmt="fixed0", size=20)
    p.cell(X + 18 + 2 * cw, y, cw - 14, "HOURS RUNNING", Q + "HrsRun", "h", fmt="fixed0", size=20)
    y += 54
    p.t(X + 18, y, cw - 14, 16, "STARTS THIS HOUR", size=11, color=T["dim"])
    p.v(X + 18, y + 16, 40, 28, Q + "StartsHr", fmt=None, size=20, color=T["ink"])
    p.t(X + 62, y + 22, 14, 18, "/", size=14, color=T["dim"])
    p.v(X + 74, y + 21, 30, 20, Q + "MaxStarts", fmt=None, size=14, color=T["dim"], align="Left")
    p.cell(X + 18 + cw, y, cw - 14, "START ALLOWED IN", Q + "StartWait", "s", fmt="fixed0", size=20)
    p.cell(X + 18 + 2 * cw, y, cw - 14, "RUN-ON LEFT", Q + "RunOnLeft", "s", fmt="fixed0", size=20)
    y += 54
    p.cell(X + 18, y, cw - 14, "SERVICE IN", Q + "SvcLeft", "h", fmt="fixed0", size=20)
    p.cell(X + 18 + cw, y, cw - 14, "LOAD CYCLES / H", Q + "CycHr", "", fmt=None, size=20)
    p.cell(X + 18 + 2 * cw, y, cw - 14, "ENERGY TODAY", Q + "KwhDay", "kWh", fmt="fixed0", size=20)
    # alarm lamps
    y += 58
    p.r(X + 18, y - 6, Wd - 36, 1, fill=T["line"])
    alm = [("Fault", "AlmFault", T["fault"]), ("Warning", "AlmWarn", T["yellow"]), ("Temp 100 °C", "AlmTempW", T["yellow"]),
           ("Temp 105 °C", "AlmTempA", T["fault"]), ("Start refused", "AlmRefused", T["yellow"]),
           ("Cycling > 40/h", "AlmCycling", T["yellow"]), ("Service overdue", "AlmSvc", T["yellow"])]
    aw = (Wd - 36) / 4.0
    for i, (lab, var, col) in enumerate(alm):
        ax, ay = X + 18 + (i % 4) * aw, y + (i // 4) * 24
        p.flag(ax, ay, 14, Q + var, col, lab, aw - 24, size=11)
    # small trend: the selected machine's power (session Trend_S; a chart shows every pen of its session)
    y += 56
    p.t(X + 18, y, Wd - 36, 16, "POWER OF THIS MACHINE, kW (teal), last 60 min wall time", size=11, weight=700,
        color=T["dim"])
    p.chart(p.id(), X + 18, y + 20, Wd - 36, Y + Ht - 14 - (y + 20), "Trend_S",
            [("M.tFlow", "#FFD9DEE3", "Right"), ("M.tPwr", "#FFB7BFC7", "Left"), ("M.tDew", "#FFE9EDF1", "Right"),
             ("M.tSel", "#FF0F8B8D", "Left")],
            minutes=60, sampling_ms=5000, left=(0, 0), right=(0, 0), font=11, visible=p.gate)
    p.gate = None


# ---------------------------------------------------------------------------------------------------- band
def band_page():
    p = P("Band")
    topbar(p, "Band")
    lo, hi = 540.0, 720.0
    # ---- band graphic
    X, Y, Wd, Ht = 16, TOP + 10, 610, 470
    p.card(X, Y, Wd, Ht, "Pressure band at PT01, kPa")
    gx, gy, gh = X + 60, Y + 50, 360                 # scale box
    gw = 330                                          # trail area width
    py = lambda kpa: gy + gh - gh * (kpa - lo) / (hi - lo)
    p.r(gx, gy, gw, gh, fill=T["card"], line=T["line"], lw=1)
    # moving band Sp +- band, then the low alarm line Sp - 50 (both across the trail area)
    p.r(gx + 1, gy + 1, gw - 2, gh - 2, fill=T["ok_l"], grow=("M.M_Sp", lo - MS["band"], hi - MS["band"]), axis="y")
    p.r(gx + 1, gy + 1, gw - 2, gh - 2, fill=T["card"], grow=("M.M_Sp", lo + MS["band"], hi + MS["band"]), axis="y")
    p.vmark(gx + 1, gy + 1, gw - 2, gh - 2, "M.M_Sp", lo + MS["alm_low_ofs"], hi + MS["alm_low_ofs"], 1.0,
            T["orange"], T["card"])
    # fixed lines
    for kpa in range(540, 721, 20):
        p.r(gx, py(kpa), gw, 1, fill=T["chip"])
        p.t(gx - 44, py(kpa) - 8, 38, 16, "%d" % kpa, size=11, color=T["dim"], align="Right")
    for kpa, col, th in ((MS["alm_high"] - 0.5, T["fault"], 2), (MS["sp_night"], T["info"], 2),
                         (MS["ilk_p"], T["fault"], 2)):
        p.r(gx, py(kpa) - th / 2.0, gw + 160, th, fill=col)
    for kpa in (MS["sp_prod"] - MS["band"], MS["sp_prod"] + MS["band"]):
        for k in range(0, int(gw), 12):
            p.r(gx + k, py(kpa) - 0.5, 6, 1, fill=T["run"])
    # the trail: 20 bars, oldest left, newest right (one sample per 30 s): blue inside the band around the set value, orange below it
    nt = G.NTR
    tw = (gw - 8) / float(nt)
    for k in range(nt):
        var = "M.TRL%d" % (nt - k)
        p.r(gx + 4 + k * tw + 1, gy + 1, tw - 3, gh - 2, fill="#802F6FD0", grow=(var, lo, hi), axis="y",
            fill_by=("%s - M.M_Sp" % var, [(-1000, "#80EB7A1E"), (-int(MS["band"]), "#802F6FD0")]))
    p.t(gx, gy + gh + 4, 120, 14, "-10 min", size=10, color=T["dim"])
    p.t(gx + gw - 120, gy + gh + 4, 120, 14, "now (30 s steps)", size=10, color=T["dim"], align="Right")
    # live pressure, set value and prediction: columns right of the trail
    cx = gx + gw + 14
    p.r(cx, gy, 34, gh, fill=T["chip"], radius=4)
    p.vmark(cx, gy, 34, gh, "M.PT01_Pv", lo, hi, 7.0, T["info"], T["chip"])           # the live dot (34 x 14 px)
    p.t(cx - 4, gy + gh + 4, 44, 14, "PT01", size=10, weight=700, color=T["dim"], align="Center")
    cx2 = cx + 42
    p.r(cx2, gy, 18, gh, fill=T["chip"], radius=4)
    p.vmark(cx2, gy, 18, gh, "M.M_PPred", lo, hi, 2.5, T["wait"], T["chip"])
    p.t(cx2 - 10, gy + gh + 4, 38, 14, "pred.", size=10, weight=700, color=T["dim"], align="Center")
    cx3 = cx2 + 26
    p.r(cx3, gy, 18, gh, fill=T["chip"], radius=4)
    p.vmark(cx3, gy, 18, gh, "M.M_Sp", lo, hi, 2.0, T["accent"], T["chip"])
    p.t(cx3 - 8, gy + gh + 4, 34, 14, "set", size=10, weight=700, color=T["dim"], align="Center")
    # legend and live values on the right
    lx = cx3 + 30
    lw_ = X + Wd - 12 - lx
    for kpa, text, col in ((MS["alm_high"], "high alarm", T["fault"]), (MS["sp_night"], "set-back", T["info"]),
                           (MS["ilk_p"], "interlock", T["fault"])):
        p.t(lx, py(kpa) - 17, lw_, 14, "%s %d" % (text, kpa), size=10, weight=700, color=col)
    ly = gy + 34
    p.t(lx, ly, lw_, 14, "PT01", size=10, color=T["dim"])
    p.v(lx, ly + 14, lw_ - 4, 22, "M.PT01_Pv", fmt="fixed1", size=17, color=T["info"], align="Left")
    p.t(lx, ly + 40, lw_, 14, "predicted", size=10, color=T["dim"])
    p.v(lx, ly + 54, lw_ - 4, 22, "M.M_PPred", fmt="fixed1", size=17, color=T["wait"], align="Left")
    # the p_pred arrow: up or down while the prediction is more than 2 kPa away from PT01
    ax, ay = lx + 58, ly + 65
    p.pg([(ax, ay + 6), (ax + 7, ay - 6), (ax + 14, ay + 6)], fill=T["wait"], line=T["wait"], lw=1,
         visible="M.M_PPred - M.PT01_Pv > 2.0")
    p.pg([(ax, ay - 6), (ax + 7, ay + 6), (ax + 14, ay - 6)], fill=T["wait"], line=T["wait"], lw=1,
         visible="M.M_PPred - M.PT01_Pv < -2.0")
    p.t(lx, ly + 80, lw_, 14, "set value", size=10, color=T["dim"])
    p.v(lx, ly + 94, lw_ - 4, 22, "M.M_Sp", fmt="fixed1", size=17, color=T["accent"], align="Left")
    p.t(lx, ly + 120, lw_, 14, "slope kPa/s", size=10, color=T["dim"])
    p.v(lx, ly + 134, lw_ - 4, 22, "M.M_DpDt", fmt="fixed2", size=17, align="Left")
    p.t(X + 16, Y + Ht - 22, Wd - 32, 14, "Green band: set value ±%g (moves with it); dashed: production band %g..%g; "
        "orange: low alarm (set value - %g)" % (MS["band"], MS["sp_prod"] - MS["band"], MS["sp_prod"] + MS["band"],
                                                MS["alm_low_ofs"]), size=10, color=T["dim"])

    # ---- trend chart
    X2, W2 = X + Wd + 16, W - 16 - (X + Wd + 16)
    p.card(X2, Y, W2, 232, "Pressure trend, last 15 min wall time")
    p.t(X2 + 280, Y + 10, W2 - 296, 18, "PT01 blue, set value teal, predicted amber", size=11, color=T["dim"],
        align="Right")
    p.chart(p.id(), X2 + 16, Y + 34, W2 - 32, 184, "Trend_P",
            [("M.tP1", "#FF2F6FD0", "Left"), ("M.tSp", "#FF0F8B8D", "Left"), ("M.tPred", "#FFE09A1A", "Left")],
            minutes=15, sampling_ms=1000, left=(lo, hi), font=11)

    # ---- selection table and switching points
    Y3 = Y + 244
    p.card(X2, Y3, W2, Ht - 244, "Selection: rows of the table, the active one lit")
    cols = [("ROW", 150, "Left"), ("FIXED BASE", 90, "Right"), ("COVERS D", 100, "Right"), ("UP WHEN D >", 100, "Right"),
            ("DOWN WHEN D <", 110, "Right")]
    tx = X2 + 24
    xcol = []
    for lab, w, al in cols:
        p.t(tx, Y3 + 34, w, 14, lab, size=10, weight=700, color=T["dim"], align=al)
        xcol.append((tx, w, al))
        tx += w + 10
    rh = min(26, (Ht - 244 - 60) / float(len(ROWS)))
    for i, (name, base, cvlo, cvhi, up, dn) in enumerate(ROWS):
        ry = Y3 + 52 + i * rh
        on = rng("M.M_Base", base, 2.0)
        p.r(X2 + 12, ry, xcol[-1][0] + xcol[-1][1] - X2, rh - 2, fill=T["accent"], radius=6, visible=on)
        vals = [name, "%.0f" % base, "%.0f..%.0f" % (cvlo, cvhi), "-" if up is None else "%.0f" % up,
                "-" if dn is None else "%.0f" % dn]
        for (cx, w, al), txt in zip(xcol, vals):
            p.t(cx, ry + (rh - 20) / 2.0, w, 18, txt, size=13, weight=700 if al == "Left" else 400, align=al,
                visible="NOT (%s)" % on)
            p.t(cx, ry + (rh - 20) / 2.0, w, 18, txt, size=13, weight=700, color=WHITE, align=al, visible=on)
    # switching points of the active row on a 0..QSCALE l/s bar
    sx = xcol[-1][0] + xcol[-1][1] + 30
    sw = X2 + W2 - 20 - sx
    sy = Y3 + 40
    p.t(sx, sy - 6, sw, 14, "DEMAND AND SWITCHING POINTS, L/S", size=10, weight=700, color=T["dim"])
    bar_y = sy + 30
    p.r(sx, bar_y, sw, 26, fill=T["chip"], radius=4)
    p.r(sx, bar_y, sw, 26, fill=T["info"], radius=4, grow=("M.M_Dem", 0, QSCALE))
    p.hmark(sx, bar_y - 12, sw, 11, "M.M_UpAt", 0, QSCALE, QSCALE / 120.0, T["fault"], T["card"])   # above
    p.hmark(sx, bar_y + 27, sw, 11, "M.M_DnAt", 0, QSCALE, QSCALE / 120.0, T["run"], T["card"])     # below
    for k in range(0, QSCALE + 1, 100):
        p.t(sx + sw * k / float(QSCALE) - 18, bar_y + 40, 36, 14, "%d" % k, size=10, color=T["dim"], align="Center")
    yy = bar_y + 62
    cw = sw / 3.0
    p.cell(sx, yy, cw - 8, "DEMAND", "M.M_Dem", "", fmt="fixed0", size=18, color=T["info"])
    p.cell(sx + cw, yy, cw - 8, "UP AT", "M.M_UpAt", "", fmt="fixed0", size=18, color=T["fault"])
    p.cell(sx + 2 * cw, yy, cw - 8, "DOWN AT", "M.M_DnAt", "", fmt="fixed0", size=18, color=T["run"])
    yy += 52
    p.t(sx, yy, cw - 8, 16, "up held", size=11, color=T["dim"])
    p.v(sx, yy + 16, 50, 22, "M.M_UpT", fmt="fixed0", size=16)
    p.t(sx + 54, yy + 19, 70, 16, "/ %g s" % MS["up_delay"], size=11, color=T["dim"])
    p.t(sx + cw, yy, cw - 8, 16, "down held", size=11, color=T["dim"])
    p.v(sx + cw, yy + 16, 50, 22, "M.M_DnT", fmt="fixed0", size=16)
    p.t(sx + cw + 54, yy + 19, 70, 16, "/ %g s" % MS["down_delay"], size=11, color=T["dim"])
    p.t(sx + 2 * cw, yy, cw - 8, 16, "no row above", size=11, color=T["dim"], visible="M.M_UpAt < 0.0")
    p.t(sx + 2 * cw, yy + 18, cw - 8, 16, "no row below", size=11, color=T["dim"], visible="M.M_DnAt < 0.0")

    # ---- demand / supply chart of today
    Y4 = Y + Ht + 12
    H4 = H - 16 - Y4
    p.card(X, Y4, W - 32, H4, "Demand and supply today, 00..24 h, l/s (30 min buckets, model time)")
    nb = G.NB
    cx0, cy0, ch = X + 56, Y4 + 40, H4 - 82
    cwid = W - 32 - 56 - 200
    bw = cwid / float(nb)
    p.r(cx0, cy0 + ch, cwid, 1, fill=T["dim"])
    for q in range(0, QSCALE + 1, 100):
        yq = cy0 + ch - ch * q / float(QSCALE)
        p.r(cx0, yq, cwid, 1, fill=T["chip"]) if q else None
        p.t(cx0 - 48, yq - 7, 42, 14, "%d" % q, size=10, color=T["dim"], align="Right")
    nk = len(DS_ORDER)
    for b in range(1, nb + 1):
        bx = cx0 + (b - 1) * bw
        # the demand as a bracket around the stack: dark bar to DSD + 4 l/s, then the inside cleared to DSD
        past = "M.DSB >= %d" % b                   # buckets after now stay empty
        p.r(bx + 1, cy0, bw - 2, ch, fill=T["head"], grow=("M.DSD%d" % b, -4, QSCALE - 4), axis="y", visible=past)
        p.r(bx + 2.5, cy0, bw - 5, ch, fill=T["card"], grow=("M.DSD%d" % b, 0, QSCALE), axis="y", visible=past)
        for k in range(nk, 0, -1):                # highest k (all machines) behind, k = 1 in front
            p.r(bx + 2.5, cy0, bw - 5, ch, fill=MCOL[(k - 1) % len(MCOL)], grow=("M.DS%d_%d" % (k, b), 0, QSCALE),
                axis="y")
    p.hmark(cx0, cy0 + ch + 2, cwid, 6, "M.DSB", 0.5, nb + 0.5, 1.0, T["accent"], T["card"])
    for hr in range(0, 25, 2):
        p.t(cx0 + hr * 2 * bw - 14, cy0 + ch + 9, 28, 14, "%02d" % hr, size=10, color=T["dim"], align="Center")
    # legend
    lx = cx0 + cwid + 24
    p.t(lx, cy0, 170, 16, "SUPPLIED BY", size=10, weight=700, color=T["dim"])
    for k, c in enumerate(DS_ORDER, start=1):
        p.r(lx, cy0 + 4 + k * 24, 18, 14, fill=MCOL[(k - 1) % len(MCOL)], radius=3)
        p.t(lx + 26, cy0 + 2 + k * 24, 140, 18, "%s%s" % (c["tag"], " (trim)" if c["vsd"] else ""), size=12)
    y = cy0 + 18 + (nk + 1) * 24
    p.r(lx, y, 18, 14, fill=T["card"], line=T["head"], lw=2)
    p.t(lx + 26, y - 2, 140, 18, "demand (FT01)", size=12)
    p.t(lx, y + 24, 170, 14, "teal tick: now", size=10, color=T["dim"])
    return p


# ------------------------------------------------------------------------------------------------- quality
def quality_page():
    p = P("Quality")
    topbar(p, "Quality")
    Y = TOP + 10
    # ---- dryers
    Wd = 760
    p.card(16, Y, Wd, 300, "Dryers  ·  duty / standby, %g l/s each" % ST["dryers"]["q_nom"])
    for d in (1, 2):
        x = 32 + (d - 1) * 368
        D = "M.D%d_" % d
        p.r(x, Y + 36, 352, 200, fill=T["chip"], radius=10)
        p.t(x + 14, Y + 46, 140, 26, "Dryer D%d" % d, size=19, weight=700)
        p.lamp(x + 150, Y + 51, 18, "M.UAP1%d" % d)
        p.r(x + 250, Y + 46, 88, 24, fill=T["accent"], radius=12, visible="M.TR_Duty = %d" % d)
        p.t(x + 250, Y + 49, 88, 18, "DUTY", size=12, weight=700, color=WHITE, align="Center",
            visible="M.TR_Duty = %d" % d)
        p.t(x + 250, Y + 49, 88, 18, "standby", size=12, color=T["dim"], align="Center",
            visible="M.TR_Duty <> %d" % d)
        p.t(x + 14, Y + 84, 60, 18, "mode", size=12, color=T["dim"])
        p.per_value(x + 80, Y + 82, 120, 20, D + "Mode", D_MODE, size=15, weight=700)
        p.flag(x + 14, Y + 112, 18, D + "Running", T["run"], "running", 110)
        p.flag(x + 180, Y + 112, 18, D + "Fault", T["fault"], "fault", 110)
        p.flag(x + 14, Y + 142, 18, "M.DV%d_Opened" % d, T["run"], "valves open", 140)
        p.flag(x + 180, Y + 142, 18, "M.DV%d_Closed" % d, T["off2"], "valves closed", 140)
        p.t(x + 14, Y + 176, 120, 16, "run hours", size=11, color=T["dim"])
        p.v(x + 14, Y + 192, 90, 24, D + "RunHrs", fmt="fixed0", size=18, align="Left")
        p.t(x + 180, Y + 176, 120, 16, "starts", size=11, color=T["dim"])
        p.v(x + 180, Y + 192, 90, 24, D + "Starts", fmt=None, size=18, align="Left")
    p.b(32, Y + 248, 150, 36, "Swap duty", write=("M.TR_OpSwap", "TRUE"), size=14)
    p.t(196, Y + 257, 200, 18, "changeovers so far", size=12, color=T["dim"])
    p.v(330, Y + 254, 50, 22, "M.TR_NChg", fmt=None, size=16, align="Left")
    p.t(400, Y + 257, 360, 18, "standby starts, both run %g s, then the old one stops" % ST["dryers"]["cool_down"],
        size=11, color=T["dim"])
    # ---- changeover chain
    y = Y + 312
    p.card(16, y, Wd, 168, "Changeover")
    p.t(16 + Wd - 210, y + 10, 100, 18, "in step", size=12, color=T["dim"], align="Right")
    p.v(16 + Wd - 106, y + 7, 76, 22, "M.TR_ChTime", fmt="fixed0", size=15)
    p.t(16 + Wd - 28, y + 10, 12, 18, "s", size=12, color=T["dim"])
    p.chips(32, y + 38, Wd - 32, 32, "M.TR_ChStep", CH_STEPS, size=13)
    p.t(32, y + 84, 80, 18, "waits for", size=12, color=T["dim"])
    p.per_value(110, y + 84, Wd - 110, 18, "M.TR_ChCond", CH_COND, size=13)
    p.t(32, y + 112, 80, 18, "last cause", size=12, color=T["dim"])
    p.per_value(110, y + 112, Wd - 110, 18, "M.TR_ChCause", CH_CAUSE, size=13)
    p.t(32, y + 138, 230, 16, "cause to standby request, last time", size=11, color=T["dim"])
    p.v(254, y + 136, 50, 20, "M.TR_EvChgT", fmt="fixed0", size=13, align="Left")
    p.t(300, y + 138, 20, 16, "s", size=11, color=T["dim"])
    # ---- filters
    y = Y + 492
    p.card(16, y, Wd, H - 16 - y, "Filters  ·  differential pressure, warning 35, alarm 60 kPa")
    for f in (1, 2):
        fy = y + 40 + (f - 1) * 150
        F = "M.DPF%d_Pv" % f
        p.t(32, fy, 120, 24, "Filter F%d" % f, size=17, weight=700)
        p.lamp(132, fy + 4, 16, "M.UAP3%d" % f)
        p.t(32, fy + 24, 140, 16, "before the dryers" if f == 1 else "after the dryers", size=11, color=T["dim"])
        p.v(32, fy + 44, 80, 38, F, fmt="fixed1", size=28, align="Left")
        p.t(112, fy + 58, 40, 18, "kPa", size=13, color=T["dim"])
        bx, bw_ = 180, 380
        p.r(bx, fy + 8, bw_, 22, fill=T["chip"], radius=4)
        p.r(bx, fy + 8, bw_, 22, fill=T["run"], radius=4, grow=(F, 0, 80),
            fill_by=(F, [(-100, T["run"]), (35, T["wait"]), (60, T["fault"])]))
        for lim, col in ((35, T["wait"]), (60, T["fault"])):
            p.r(bx + bw_ * lim / 80.0 - 1, fy + 2, 2, 34, fill=col)
            p.t(bx + bw_ * lim / 80.0 - 20, fy + 38, 40, 14, "%d" % lim, size=10, color=col, align="Center")
        p.t(bx, fy + 38, 30, 14, "0", size=10, color=T["dim"])
        p.t(bx + bw_ - 30, fy + 38, 30, 14, "80", size=10, color=T["dim"], align="Right")
        p.t(bx, fy + 62, 200, 16, "clean at this flow", size=11, color=T["dim"])
        p.v(bx + 110, fy + 60, 50, 20, "M.TR_DpClean", fmt="fixed1", size=13)
        p.t(bx + 164, fy + 62, 30, 16, "kPa", size=11, color=T["dim"])
        p.t(bx, fy + 88, 360, 16, "extra energy above clean, a year:", size=11, color=T["dim"])
        p.v(bx + 200, fy + 82, 90, 26, "M.TR_Cost%d" % f, fmt="fixed0", size=20, color=T["orange"])
        p.t(bx + 294, fy + 88, 70, 16, "EUR/year", size=11, color=T["dim"])
        p.t(600, fy + 8, 160, 16, "cost note:", size=11, color=T["dim"])
        p.t(600, fy + 24, 170, 16, "10 kPa = 0.65 % energy", size=11, color=T["dim"])
        p.t(600, fy + 40, 170, 16, "%g h/year, %.2f EUR/kWh" % (ST["energy"]["hours_year"], ST["energy"]["price"]),
            size=11, color=T["dim"])
    # ---- dew point
    X2 = 16 + Wd + 16
    W2 = 380
    p.card(X2, Y, W2, 300, "Pressure dew point")
    p.lamp(X2 + W2 - 40, Y + 12, 22, "M.DEW_Pv", cols=[(-100, T["run"]), (7, T["wait"]), (10, T["fault"])])
    p.e(X2 + W2 - 40, Y + 12, 22, 22, fill=T["fault"], line=T["line"], lw=1, visible="M.TR_AlmDew")
    p.e(X2 + W2 - 40, Y + 12, 22, 22, fill=T["card"], line=T["line"], lw=1, visible="M.TR_AlmDew AND M.BLINK")
    p.v(X2 + 16, Y + 40, 200, 62, "M.DEW_Pv", fmt="fixed1", size=52, align="Right")
    p.t(X2 + 222, Y + 66, 40, 24, "°C", size=20, color=T["dim"])
    p.t(X2 + 16, Y + 108, W2 - 32, 18, "DEW POINT ALARM: above +10 °C for 5 min", size=12, weight=700,
        color=T["fault"], visible="M.TR_AlmDew")
    p.t(X2 + 16, Y + 108, W2 - 32, 18, "no dryer available", size=12, weight=700, color=T["fault"],
        visible="M.TR_AlmNoDry AND NOT M.TR_AlmDew")
    # scale -10..20 degC, marks 3 (target), 7 (changeover), 10 (alarm)
    sx, sw, sy = X2 + 24, W2 - 48, Y + 150
    dlo, dhi = -10.0, 20.0
    pxd = lambda d: sx + sw * (d - dlo) / (dhi - dlo)
    p.r(sx, sy, sw, 26, fill=T["chip"], radius=4)
    p.r(sx, sy, sw, 26, fill=T["run"], radius=4, grow=("M.DEW_Pv", dlo, dhi),
        fill_by=("M.DEW_Pv", [(-100, T["run"]), (7, T["wait"]), (10, T["fault"])]))
    for dv, lab, col in ((3, "target +3", T["run"]), (7, "change +7", T["wait"]), (10, "alarm +10", T["fault"])):
        p.r(pxd(dv) - 1, sy - 6, 2, 38, fill=col)
    p.t(pxd(3) - 70, sy + 36, 66, 14, "target +3", size=10, weight=700, color=T["run"], align="Right")
    p.t(pxd(7) - 30, sy + 52, 60, 14, "change +7", size=10, weight=700, color=T["wait"], align="Center")
    p.t(pxd(10) + 4, sy + 36, 70, 14, "alarm +10", size=10, weight=700, color=T["fault"])
    for dv in (-10, 0, 20):
        p.t(pxd(dv) - 16, sy - 22, 32, 14, "%+d" % dv if dv else "0", size=10, color=T["dim"], align="Center")
    p.t(X2 + 16, Y + 228, 200, 16, "peak since the last test reset", size=11, color=T["dim"])
    p.v(X2 + 230, Y + 225, 60, 20, "M.TR_DewPeak", fmt="fixed1", size=14)
    p.t(X2 + 294, Y + 227, 30, 16, "°C", size=11, color=T["dim"])
    p.t(X2 + 16, Y + 254, W2 - 32, 16, "ISO 8573-1 humidity class 4: +3 °C or drier", size=11, color=T["dim"])
    # ---- bypass
    X3 = X2 + W2 + 16
    W3 = W - 16 - X3
    p.card(X3, Y, W3, 300, "Dryer bypass  ·  manual only")
    p.r(X3 + 16, Y + 38, W3 - 32, 36, fill=T["ok_l"], radius=8, visible="NOT M.BV_Opened")
    p.t(X3 + 16, Y + 46, W3 - 32, 20, "closed", size=15, weight=700, color=T["run"], align="Center",
        visible="NOT M.BV_Opened")
    p.r(X3 + 16, Y + 38, W3 - 32, 36, fill=T["wait"], radius=8, visible="M.BV_Opened")
    p.t(X3 + 16, Y + 46, W3 - 32, 20, "OPEN: UNDRIED AIR", size=15, weight=700, color=WHITE, align="Center",
        visible="M.BV_Opened")
    p.flag(X3 + 16, Y + 88, 18, "M.TR_BypOk", T["wait"], "allowed now (no dryer available)", W3 - 60)
    p.t(X3 + 40, Y + 110, W3 - 60, 16, "only while both dryers are unavailable", size=11, color=T["dim"],
        visible="NOT M.TR_BypOk")
    bw3 = (W3 - 32 - 8) / 2.0
    p.b(X3 + 16, Y + 136, bw3, 38, "Request bypass", write=("M.TR_OpByp", "TRUE"), size=14)
    p.b(X3 + 24 + bw3, Y + 136, bw3, 38, "Confirm (10 s)", write=("M.TR_OpBypCfm", "TRUE"), size=14,
        visible="M.TR_BypArm", fill=T["wait_l"])
    p.t(X3 + 24 + bw3, Y + 146, bw3, 18, "confirm after request", size=11, color=T["dim"], align="Center",
        visible="NOT M.TR_BypArm")
    p.b(X3 + 16, Y + 184, W3 - 32, 38, "Close bypass", write=("M.TR_OpBypClose", "TRUE"), size=14)
    p.t(X3 + 16, Y + 236, 200, 16, "requests refused", size=11, color=T["dim"])
    p.v(X3 + 130, Y + 233, 40, 20, "M.TR_NBypRef", fmt=None, size=14, align="Left")
    p.t(X3 + 16, Y + 258, W3 - 32, 16, "wet-air halls close while it is open", size=11, color=T["dim"])
    # ---- halls
    y = Y + 312
    WH = W - 16 - X2
    p.card(X2, y, WH, 168, "Halls  ·  isolation on wet air (dew point alarm closes the zone valve)")
    nh = len(HALLS)
    hw = (WH - 32 - (nh - 1) * 12) / float(nh)
    for i, h in enumerate(HALLS):
        hx = X2 + 16 + i * (hw + 12)
        k = h["id"]
        p.r(hx, y + 34, hw, 122, fill=T["chip"], radius=8)
        p.t(hx + 10, y + 40, hw - 50, 20, h["name"], size=15, weight=700)
        p.lamp(hx + hw - 26, y + 42, 16, "M.UAP2%d" % k)
        p.t(hx + 10, y + 60, hw - 20, 14, "%s%s" % (h["use"], ", closes on wet air" if h["isolate_on_wet"] else ""),
            size=10, color=T["dim"])
        p.t(hx + 10, y + 86, 60, 16, "isolation", size=11, color=T["dim"])
        p.segmented(hx + 70, y + 80, 52, 28, "M.TR_IsoEn%d" % k,
                    [(1, "On", ("M.TR_IsoEn%d" % k, "TRUE")), (0, "Off", ("M.TR_IsoEn%d" % k, "FALSE"))], size=12)
        p.t(hx + 10, y + 126, 90, 20, "open", size=14, weight=700, color=T["run"], visible="M.TR_HallOk%d" % k)
        p.t(hx + 10, y + 126, 90, 20, "ISOLATED", size=14, weight=700, color=T["fault"],
            visible="NOT M.TR_HallOk%d" % k)
        p.b(hx + hw - 100, y + 120, 90, 30, "Reopen", write=("M.TR_OpIsoRst%d" % k, "TRUE"), size=13,
            visible="NOT M.TR_HallOk%d" % k)
    # ---- drains
    y = Y + 492
    p.card(X2, y, WH, H - 16 - y, "Condensate drains  ·  fault after %g s of alarm contact" % ST["dryers"]["drain_delay"])
    for n, name in enumerate(G.DRAINS, start=1):
        col, row = (n - 1) // 3, (n - 1) % 3
        dx, dy = X2 + 16 + col * (WH / 2.0), y + 44 + row * 56
        p.r(dx, dy, WH / 2.0 - 28, 44, fill=T["chip"], radius=8)
        p.lamp(dx + 12, dy + 12, 20, "M.UAP4%d" % n)
        p.t(dx + 42, dy + 12, 200, 20, cap(name), size=15, weight=700)
        p.t(dx + 220, dy + 13, 120, 20, "FAULT", size=14, weight=700, color=T["fault"], visible="M.TR_AlmDrain%d" % n)
        p.t(dx + 220, dy + 13, 120, 20, "ok", size=14, color=T["run"], visible="NOT M.TR_AlmDrain%d" % n)
    return p


# ---------------------------------------------------------------------------------------------------- leak
def leak_page():
    p = P("Leak")
    topbar(p, "Leak")
    Y = TOP + 10
    X, Wd, Ht = 16, 1110, 476
    p.card(X, Y, Wd, Ht, "Leak rate by week, l/s at 650 kPa  ·  measured outside production")
    lmax = 80.0
    gx, gy, gw, gh = X + 60, Y + 50, Wd - 90, 300
    py = lambda q: gy + gh - gh * q / lmax
    p.r(gx, gy + gh, gw, 1, fill=T["dim"])
    # threshold first, then median (lower), so the median's clearing bar does not cut the threshold line
    p.vmark(gx, gy, gw, gh, "M.LK_AlmThr", 0, lmax, 0.6, T["fault"], T["card"])
    p.vmark(gx, gy, gw, gh, "M.LK_Median4", 0, lmax, 0.6, T["accent"], T["card"])
    for q in range(0, int(lmax) + 1, 20):
        p.r(gx, py(q), gw, 1, fill=T["chip"]) if q else None
        p.t(gx - 44, py(q) - 7, 38, 14, "%d" % q, size=10, color=T["dim"], align="Right")
    nb = 13
    bw = gw / float(nb)
    for k in range(12):                              # W12 oldest at the left .. W1 newest at the right
        wk = 12 - k
        bx = gx + k * bw
        p.r(bx + 8, gy, bw - 16, gh, fill="#A62F6FD0", grow=("M.LK_W%d" % wk, 0, lmax), axis="y",
            visible="M.LK_NWeeks >= %d" % wk)
        p.v(bx, gy + gh + 4, bw, 16, "M.LK_W%d" % wk, fmt="fixed1", size=12, align="Center", visible="M.LK_NWeeks >= %d" % wk)
        p.v(bx, gy + gh + 22, bw - 24, 16, "M.LK_WP%d" % wk, fmt="fixed0", size=11, weight=400, color=T["dim"],
            visible="M.LK_NWeeks >= %d" % wk)
        p.t(bx + bw - 24, gy + gh + 23, 16, 14, "%", size=10, color=T["dim"], visible="M.LK_NWeeks >= %d" % wk)
        p.t(bx, gy + gh + 40, bw, 14, "-%d" % wk, size=10, color=T["faint"], align="Center")
    # this week so far
    bx = gx + 12 * bw
    p.r(bx + 8, gy, bw - 16, gh, fill="#A6E09A1A", grow=("M.LK_LeakNow", 0, lmax), axis="y")
    p.v(bx, gy + gh + 4, bw, 16, "M.LK_LeakNow", fmt="fixed1", size=12, align="Center", color=T["wait"])
    p.t(bx, gy + gh + 40, bw, 14, "this week", size=10, color=T["wait"], align="Center")
    p.t(gx, gy + gh + 58, 400, 14, "weeks ago; % = leak of the production mean flow", size=10, color=T["dim"])
    # legend
    lx = gx + 420
    p.r(lx, gy + gh + 64, 20, 3, fill=T["accent"])
    p.t(lx + 26, gy + gh + 58, 160, 14, "median of 4 weeks", size=10, color=T["dim"])
    p.r(lx + 170, gy + gh + 64, 20, 3, fill=T["fault"])
    p.t(lx + 196, gy + gh + 58, 160, 14, "alarm threshold", size=10, color=T["dim"])
    p.t(X + 16, Y + Ht - 24, Wd - 32, 14, "Alarm when the newest week is above %.2f x the median or %g l/s above it "
        "(whichever is lower)." % (ST["leak"]["alarm_factor"], ST["leak"]["alarm_abs"]), size=10, color=T["dim"])
    # ---- right: values
    X2, W2 = X + Wd + 16, W - 16 - (X + Wd + 16)
    p.card(X2, Y, W2, Ht, "This week and the reference")
    p.flag(X2 + 16, Y + 40, 20, "M.LK_LeakOk", T["run"], "measuring now", 200, size=14)
    p.t(X2 + 16, Y + 64, W2 - 32, 14, "no production, valves open, flow steady", size=10, color=T["dim"])
    cw = (W2 - 32 - 12) / 2.0
    p.cell(X2 + 16, Y + 88, cw, "LEAK THIS WEEK", "M.LK_LeakNow", "l/s", color=T["wait"])
    p.cell(X2 + 28 + cw, Y + 88, cw, "SAMPLES", "M.LK_NSamp", "", fmt=None)
    p.cell(X2 + 16, Y + 148, cw, "MEDIAN 4 WEEKS", "M.LK_Median4", "l/s", color=T["accent"],
           visible="M.LK_NWeeks >= 2")
    p.cell(X2 + 28 + cw, Y + 148, cw, "ALARM ABOVE", "M.LK_AlmThr", "l/s", color=T["fault"],
           visible="M.LK_NWeeks >= 2")
    p.t(X2 + 16, Y + 148, 2 * cw + 12, 16, "MEDIAN 4 WEEKS / ALARM ABOVE", size=11, color=T["dim"],
        visible="M.LK_NWeeks < 2")
    p.t(X2 + 16, Y + 170, 2 * cw + 12, 22, "no reference yet: needs two weeks kept", size=15, color=T["dim"],
        visible="M.LK_NWeeks < 2")
    p.cell(X2 + 16, Y + 208, cw, "FLOW MEAN 10 MIN", "M.LK_FlowAvg", "l/s")
    p.cell(X2 + 28 + cw, Y + 208, cw, "STD DEVIATION", "M.LK_FlowStd", "l/s")
    p.cell(X2 + 16, Y + 268, cw, "LEAK SHARE LAST WEEK", "M.LK_LeakPct", "%", fmt="fixed1")
    p.cell(X2 + 28 + cw, Y + 268, cw, "WEEKS KEPT", "M.LK_NWeeks", "", fmt=None)
    p.r(X2 + 16, Y + 336, W2 - 32, 44, fill=T["fault_l"], radius=8, visible="M.LK_AlmLeak")
    p.t(X2 + 16, Y + 348, W2 - 32, 20, "LEAK RATE RISING", size=15, weight=700, color=T["fault"], align="Center",
        visible="M.LK_AlmLeak")
    p.t(X2 + 16, Y + 348, W2 - 32, 20, "no leak alarm", size=14, color=T["dim"], align="Center",
        visible="NOT M.LK_AlmLeak")
    p.t(X2 + 16, Y + 396, W2 - 32, 14, "about 10 % is good, 20..30 % is common", size=10, color=T["dim"])
    # ---- hall test
    y = Y + Ht + 12
    hh = H - 16 - y
    p.card(X, y, W - 32, hh, "Hall leak test  ·  Saturday 10:00, one hall at a time, results in l/s at 650 kPa")
    hmax = 30.0
    rows = [(h["name"], "M.LK_HLeak%d" % h["id"], "M.LK_HDay%d" % h["id"]) for h in HALLS] + [("Main", "M.LK_MainLeak", None)]
    bx0, bw0 = X + 120, 420
    rh = min(44, (hh - 70) / float(len(rows)))
    for i, (name, var, day) in enumerate(rows):
        ry = y + 40 + i * rh
        p.t(X + 16, ry + 4, 100, 18, name, size=14, weight=700)
        p.r(bx0, ry + 4, bw0, 18, fill=T["chip"], radius=4)
        p.r(bx0, ry + 4, bw0, 18, fill=T["info"] if day else T["off2"], radius=4, grow=(var, 0, hmax))
        p.v(bx0 + bw0 + 6, ry + 2, 56, 20, var, fmt="fixed1", size=14)
        p.t(bx0 + bw0 + 64, ry + 4, 30, 18, "l/s", size=12, color=T["dim"])
        if day:
            p.t(bx0 + bw0 + 100, ry + 4, 36, 18, "day", size=12, color=T["dim"], visible="%s >= 0" % day)
            p.v(bx0 + bw0 + 130, ry + 2, 50, 20, day, fmt=None, size=14, align="Left", visible="%s >= 0" % day)
            p.t(bx0 + bw0 + 100, ry + 4, 100, 18, "no result", size=12, color=T["dim"], visible="%s < 0" % day)
        else:
            p.t(bx0 + bw0 + 100, ry + 4, 110, 18, "total - halls", size=12, color=T["dim"])
    for q in (0, 10, 20, 30):
        p.t(bx0 + bw0 * q / hmax - 14, y + 40 + len(rows) * rh, 28, 14, "%d" % q, size=10, color=T["dim"], align="Center")
    p.t(X + 16, y + hh - 26, 160, 16, "today is day", size=11, color=T["dim"])
    p.v(X + 96, y + hh - 28, 50, 20, "M.DAYNO", fmt=None, size=13, align="Left")
    # chain and buttons
    cx = X + 760
    cw = W - 16 - 16 - cx
    p.t(cx, y + 36, 200, 18, "TEST SEQUENCE", size=11, weight=700, color=T["dim"])
    p.t(cx + cw - 220, y + 36, 100, 18, "in step", size=12, color=T["dim"], align="Right")
    p.v(cx + cw - 116, y + 33, 80, 22, "M.LK_TTime", fmt="fixed0", size=15)
    p.t(cx + cw - 32, y + 36, 14, 18, "s", size=12, color=T["dim"])
    p.chips(cx, y + 60, cw, 30, "M.LK_TStep", T_STEPS, size=12)
    p.t(cx, y + 100, 74, 18, "waits for", size=12, color=T["dim"])
    p.per_value(cx + 74, y + 100, cw - 74, 18, "M.LK_TCond", T_COND, size=13)
    p.t(cx, y + 124, 74, 18, "hall", size=12, color=T["dim"])
    p.per_value(cx + 74, y + 124, 200, 18, "M.LK_THall", [(0, "-")] + [(h["id"], h["name"]) for h in HALLS],
                size=13, weight=700)
    p.b(cx, y + 156, 150, 38, "Start test", write=("M.LK_OpTest", "TRUE"), size=14)
    p.b(cx + 160, y + 156, 110, 38, "Abort", write=("M.LK_OpAbort", "TRUE"), size=14)
    p.r(cx + 284, y + 156, cw - 284, 38, fill=T["ok_l"], radius=8, visible="M.LK_TIlk = 0")
    p.r(cx + 284, y + 156, cw - 284, 38, fill=T["wait_l"], radius=8, visible="M.LK_TIlk <> 0")
    p.per_value(cx + 296, y + 165, cw - 300, 20, "M.LK_TIlk", T_ILK, size=13, weight=700)
    p.t(cx, y + 208, 120, 18, "last test", size=12, color=T["dim"])
    p.per_value(cx + 74, y + 208, cw - 74, 18, "M.LK_TEnd", T_END, size=13, weight=700)
    p.t(cx, y + 232, 200, 18, "tests done", size=12, color=T["dim"])
    p.v(cx + 74, y + 230, 40, 20, "M.LK_NTest", fmt=None, size=14, align="Left")
    p.t(cx + 140, y + 232, 260, 18, "valve open after the last abort in", size=12, color=T["dim"])
    p.v(cx + 340, y + 230, 50, 20, "M.LK_AbortT", fmt="fixed1", size=14)
    p.t(cx + 394, y + 232, 20, 18, "s", size=12, color=T["dim"])
    return p


# -------------------------------------------------------------------------------------------------- energy
def energy_page():
    p = P("Energy")
    topbar(p, "Energy")
    Y = TOP + 10
    tgt = ST["energy"]["target"]
    # ---- now
    p.card(16, Y, 520, 260, "Now")
    p.t(32, Y + 36, 200, 16, "STATION POWER", size=11, color=T["dim"])
    p.v(32, Y + 52, 170, 52, "M.EN_Pwr", fmt="fixed1", size=42)
    p.t(206, Y + 74, 40, 20, "kW", size=16, color=T["dim"])
    p.t(280, Y + 36, 240, 16, "SPECIFIC POWER", size=11, color=T["dim"])
    for cond, col in (("M.EN_SpecNow <= %g" % tgt, T["run"]), ("M.EN_SpecNow > %g" % tgt, T["orange"])):
        p.v(280, Y + 52, 130, 52, "M.EN_SpecNow", fmt="fixed2", size=42, color=col, visible=cond)
    p.t(414, Y + 66, 110, 16, "kW per", size=12, color=T["dim"])
    p.t(414, Y + 82, 110, 16, "m³/min", size=12, color=T["dim"])
    p.t(280, Y + 108, 240, 16, "target %.1f: green at or below" % tgt, size=11, color=T["dim"])
    cw = (520 - 32 - 24) / 3.0
    p.cell(32, Y + 140, cw, "COMPRESSORS, 1 MIN", "M.EN_PAvg", "kW")
    p.cell(32 + cw + 12, Y + 140, cw, "UNLOADED NOW", "M.SUM_UNL", "kW", color=T["wait"])
    p.cell(32 + 2 * (cw + 12), Y + 140, cw, "FLOW", "M.FT01_Pv", "l/s", fmt="fixed0", color=T["info"])
    p.t(32, Y + 210, 480, 16, "Specific power = station power / flow in m³/min (1 min filter)", size=11, color=T["dim"])
    # ---- today / yesterday
    X2 = 552
    W2 = 520
    p.card(X2, Y, W2, 260, "Today and yesterday (model days)")
    c1, c2 = X2 + W2 - 230, X2 + W2 - 120
    p.t(c1, Y + 34, 100, 16, "TODAY", size=11, weight=700, color=T["dim"], align="Right")
    p.t(c2, Y + 34, 100, 16, "YESTERDAY", size=11, weight=700, color=T["dim"], align="Right")
    rows = [("Specific power, kW/(m³/min)", "M.EN_SpecDay", "M.EN_SpecPrev", "fixed2"),
            ("Energy, kWh", "M.EN_KwhDay", "M.EN_KwhPrev", "fixed0"),
            ("Air, m³", "M.EN_M3Day", "M.EN_M3Prev", "fixed0"),
            ("Unloaded energy (waste), kWh", "M.EN_KwhUnlDay", "M.EN_KwhUnlPrev", "fixed1"),
            ("Unloaded machine hours", "M.EN_HrsUnlDay", None, "fixed2"),
            ("Cost, EUR", "M.EN_CostDay", None, "fixed0")]
    for k, (lab, a, b, fmt) in enumerate(rows):
        ry = Y + 54 + k * 28
        p.r(X2 + 12, ry - 3, W2 - 24, 26, fill=T["chip"], radius=6) if k % 2 == 0 else None
        p.t(X2 + 20, ry, 260, 20, lab, size=14)
        if k == 0:
            for cond, col in (("%s <= %g" % (a, tgt), T["run"]), ("%s > %g" % (a, tgt), T["orange"])):
                p.v(c1, ry - 2, 100, 24, a, fmt=fmt, size=17, color=col, visible=cond)
            for cond, col in (("%s <= %g" % (b, tgt), T["run"]), ("%s > %g" % (b, tgt), T["orange"])):
                p.v(c2, ry - 2, 100, 24, b, fmt=fmt, size=17, color=col, visible=cond)
        else:
            p.v(c1, ry - 2, 100, 24, a, fmt=fmt, size=17)
            if b:
                p.v(c2, ry - 2, 100, 24, b, fmt=fmt, size=17, color=T["dim"])
    p.t(X2 + 20, Y + 54 + 6 * 28, 200, 20, "Cost this month, EUR", size=14)
    p.v(c1, Y + 52 + 6 * 28, 100, 24, "M.EN_CostMon", fmt="fixed0", size=17)
    # ---- heat recovery
    X3 = X2 + W2 + 16
    W3 = W - 16 - X3
    p.card(X3, Y, W3, 260, "Heat recovery (estimate)")
    p.cell(X3 + 16, Y + 36, W3 - 32, "HOT WATER NOW", "M.EN_HeatKw", "kW", size=30)
    p.cell(X3 + 16, Y + 96, W3 - 32, "TODAY", "M.EN_HeatKwhDay", "kWh", fmt="fixed0")
    p.cell(X3 + 16, Y + 150, W3 - 32, "VALUE TODAY", "M.EN_HeatEur", "EUR", fmt="fixed2", color=T["run"])
    p.t(X3 + 16, Y + 212, W3 - 32, 16, "%g %% of compressor power, %.2f EUR/kWh" % (ST["energy"]["heat_fraction"] * 100,
                                                                              ST["energy"]["heat_price"]),
        size=11, color=T["dim"])
    # ---- per machine
    y = Y + 272
    n = len(COMPS)
    hc = 72 + n * 34
    p.card(16, y, 1056, hc, "Per machine, today")
    cols = [("KWH", 90, "KwhDay", "fixed1"), ("UNLOADED KWH", 120, "KwhUnlDay", "fixed1"),
            ("KWH YESTERDAY", 120, "KwhPrev", "fixed1"), ("HOURS LOADED", 110, "HrsLoad", "fixed1"),
            ("HOURS UNLOADED", 120, "HrsUnl", "fixed1"), ("HOURS RUNNING", 120, "HrsRun", "fixed1"),
            ("STARTS", 80, "StartsTot", None)]
    cx = X0 = 200
    for lab, w, _, _ in cols:
        p.t(cx, y + 36, w, 14, lab, size=10, weight=700, color=T["dim"], align="Right")
        cx += w + 12
    for i, c in enumerate(COMPS):
        C = "M.C%d_" % c["id"]
        ry = y + 56 + i * 34
        p.r(28, ry - 4, 1032, 30, fill=T["chip"], radius=6) if i % 2 == 0 else None
        p.e(36, ry + 3, 14, 14, fill=T["off"], fill_by=(C + "State", [(k, T[col]) for k, _, col in C_STATE]))
        p.t(58, ry, 40, 20, c["tag"], size=14, weight=700)
        p.t(96, ry + 2, 100, 16, "variable" if c["vsd"] else "%g l/s" % c["fad"], size=11, color=T["dim"])
        cx = X0
        for lab, w, var, fmt in cols:
            p.v(cx, ry - 1, w, 22, C + var, fmt=fmt, size=15, weight=400,
                color=T["wait"] if var == "KwhUnlDay" else None)
            cx += w + 12
    # ---- baseline comparison
    y2 = y + hc + 12
    p.card(16, y2, 1056, H - 16 - y2, "Master control against the cascade baseline (same demand, since restart)")
    c1, c2, c3 = 420, 620, 820
    for cx, lab in ((c1, "MASTER"), (c2, "CASCADE"), (c3, "BASELINE - MASTER")):
        p.t(cx, y2 + 36, 180, 14, lab, size=10, weight=700, color=T["dim"], align="Right")
    rows = [("Energy, kWh", "KwhTot", "fixed0"), ("Air, m³", "M3Tot", "fixed0"),
            ("Specific power, kW/(m³/min)", "SpecTot", "fixed2"), ("Unloaded energy, kWh", "KwhUnlTot", "fixed1")]
    for k, (lab, var, fmt) in enumerate(rows):
        ry = y2 + 56 + k * 30
        p.r(28, ry - 4, 1032, 28, fill=T["chip"], radius=6) if k % 2 == 0 else None
        p.t(40, ry, 300, 20, lab, size=14)
        p.v(c1, ry - 1, 180, 22, "M.EN_" + var, fmt=fmt, size=16)
        p.v(c2, ry - 1, 180, 22, "M.BE_" + var, fmt=fmt, size=16, color=T["dim"])
        p.v(c3, ry - 1, 180, 22, "M.BE_%s - M.EN_%s" % (var, var), fmt=fmt, size=16, color=T["run"])
    by = y2 + 56 + 4 * 30 + 6
    p.b(40, by, 230, 34, "Restart master totals", write=("M.EN_OpRst", "TRUE"), size=13)
    p.b(280, by, 230, 34, "Restart baseline totals", write=("M.BE_OpRst", "TRUE"), size=13)
    p.t(524, by + 9, 530, 16, "press both to compare from the same moment", size=11, color=T["dim"])
    # ---- right bottom: cost and waste
    X4 = 1088
    W4 = W - 16 - X4
    p.card(X4, y, W4, H - 16 - y, "Cost and waste")
    p.cell(X4 + 16, y + 36, W4 - 32, "COST TODAY", "M.EN_CostDay", "EUR", fmt="fixed2", size=30)
    p.cell(X4 + 16, y + 100, W4 - 32, "COST THIS MONTH", "M.EN_CostMon", "EUR", fmt="fixed0", size=30)
    p.cell(X4 + 16, y + 164, W4 - 32, "UNLOADED HOURS TODAY", "M.EN_HrsUnlDay", "h", fmt="fixed2")
    p.cell(X4 + 16, y + 220, W4 - 32, "UNLOADED KWH TODAY", "M.EN_KwhUnlDay", "kWh", fmt="fixed1", color=T["wait"])
    p.t(X4 + 16, y + 284, W4 - 32, 16, "price %.2f EUR/kWh" % ST["energy"]["price"], size=11, color=T["dim"])
    p.t(X4 + 16, y + 302, W4 - 32, 16, "unloaded running draws about 28 %", size=11, color=T["dim"])
    p.t(X4 + 16, y + 320, W4 - 32, 16, "of loaded power for no air", size=11, color=T["dim"])
    return p


# -------------------------------------------------------------------------------------------------- alarms
def alarms_page():
    p = P("Alarms")
    topbar(p, "Alarms")
    X, Y = 16, TOP + 10
    p.card(X, Y, W - 32, 64)
    for k, (label, var, col) in enumerate([("active", "M.NA_ALL", "ink"), ("unacknowledged", "M.NA_UNACK", "fault"),
                                           ("call-out (priority 1)", "M.NA_P1", "fault")]):
        p.v(X + 20 + k * 260, Y + 14, 56, 36, var, fmt=None, size=28, color=T[col])
        p.t(X + 84 + k * 260, Y + 24, 180, 20, label, size=14, color=T["dim"])
    p.b(W - 16 - 400, Y + 12, 180, 40, "Acknowledge all", write=("M.ACK_ALL", "TRUE"), size=15)
    p.b(W - 16 - 200, Y + 12, 180, 40, "Reset devices", write=("M.RST_ALL", "TRUE"), size=15)
    cols = [("PRIORITY", 30, 110), ("TIME", 150, 80), ("UNIT", 240, 170), ("ALARM", 420, 450),
            ("OPERATOR ACTION", 880, 400), ("STATE", 1290, 150)]
    hy = Y + 80
    for label, x, w in cols:
        p.t(x, hy, w, 16, label, size=11, weight=700, color=T["dim"])
    pcol = {1: "fault", 2: "orange", 3: "yellow"}
    units = unit_names()
    for r in range(1, G.NSLOT + 1):
        L = "M.SL%d" % r
        y = hy + 24 + (r - 1) * 76
        on = "%sN > 0" % L
        p.r(X, y, W - 32, 68, fill=T["card"], line=T["line"], lw=1, radius=10, visible=on)
        p.r(X, y, 8, 68, fill=T["fault"], visible="%s AND %sU" % (on, L))
        p.r(X, y, 8, 68, fill=T["card"], visible="%s AND %sU AND M.BLINK" % (on, L))
        for n, col in pcol.items():
            vis = "%s AND (%sPR = %d)" % (on, L, n)
            p.r(30, y + 18, 100, 32, fill=T[col], radius=16, visible=vis)
            p.t(30, y + 24, 100, 20, {1: "1 call-out", 2: "2", 3: "3"}[n], size=14, weight=700,
                color=WHITE if n != 3 else T["ink"], align="Center", visible=vis)
        p.gate = on
        p.hhmm(150, y + 18, L + "H", L + "M", 20, T["ink"])
        p.per_value(240, y + 22, 170, 22, L + "S", units, size=15)
        for n, (kind, prio, text, action) in enumerate(G.KINDS, start=1):
            vis = "%sK = %d" % (L, n)
            p.t(420, y + 12, 450, 22, cap(text.replace("degC", "°C")), size=15, weight=700, visible=vis)
            p.t(880, y + 12, 400, 22, cap(action), size=14, visible=vis)
        p.t(1290, y + 12, 150, 20, "active", size=14, weight=700, color=T["fault"], visible=L + "A")
        p.t(1290, y + 12, 150, 20, "cleared", size=14, color=T["dim"], visible="NOT " + L + "A")
        p.t(1290, y + 36, 150, 20, "unacknowledged", size=13, color=T["fault"], visible=L + "U")
        p.t(1290, y + 36, 150, 20, "acknowledged", size=13, color=T["dim"], visible="NOT " + L + "U")
        p.b(1450, y + 14, 116, 40, "Ack", write=("M.ACK_ROW", str(r)), size=14, visible=L + "U")
        p.gate = None
    p.t(X, hy + 44, W - 32, 24, "No alarms", size=18, color=T["dim"], align="Center",
        visible="(M.NA_ALL = 0) AND (M.NA_UNACK = 0)")
    p.t(X, H - 28, W - 32, 16, "Sorted by priority, then by alarm number; %d rows (more alarms wait for a free row). "
        "Time = model time of the alarm's start. Reset devices resets dryers, valves and measurements; a compressor "
        "is reset on its faceplate." % G.NSLOT, size=11, color=T["dim"])
    return p


def pages():
    return [overview_page(), band_page(), quality_page(), leak_page(), energy_page(), alarms_page()]
