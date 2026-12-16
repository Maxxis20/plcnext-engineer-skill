"""Operator pages of the housing yard (instance M, every variable of gen.py flagged EHMI).

Pages (1280 x 800, the same top bar on each: page buttons, model date and time, time-warp, alarm and note counts):
    Site       the site plan (start page): the building with stairs A, B, C, sauna, laundry and drying room; 24
               parking places in two rows of 12 (a post with a plug each, lit warm while heating, minutes to the
               departure, a plug mark while a car is plugged, a strip in the colour of the place's state); ramp and
               entrance coloured by their snow melting step, snow marks only while it snows; yard, path, facade and
               stair lamps on / dimmed / off; the garage with zones Z1 / Z2 coloured by their stage, a fan per zone
               whose blades move only while it runs; the entrance alarm lamp; weather card, status card and the site
               power budget bar. A click on a place opens the outlet pop-up drawn over the page: ONE view for every
               place, bound to the copies M.P_* of the selected place M.OSEL (Close writes OSEL 0).
    Booking    week calendars of the sauna (Mon-Sat x 17..21) and the laundry (7 days x 07/10/13/16/19) with the
               apartment per slot and the live slot marked; a click selects a cell (BSEL), the edit bar writes BCMD;
               sauna card (temperature against the set value, heat-up trend, door, step), laundry card (machines,
               step, apartments), drying room card
    Sequences  every step chain as a row of step chips: the active step, its transition condition, its step time

Page expressions hold only names, comparisons, AND / OR / NOT, + and -. NEEDS records the variables gen.py added
for the pages, with the ST that computes them. STYLE picks the look of the site plan (and the
palette of every page): 1 plan on a card with cards beside and below it, 2 full-bleed drawn plan with side cards,
3 the night theme (dark) of 1.
"""
import json, math, os
from pxhmi import Page

STYLE = 1

HERE = os.path.dirname(os.path.abspath(__file__))
J = lambda f: json.load(open(os.path.join(HERE, f)))
OUT = J("outlets.json")["outlets"]
S = J("site.json")
LIGHTS = J("lights.json")
SAUNA_H = list(range(S["sauna"]["first_h"], S["sauna"]["first_h"] + S["sauna"]["slots"]))
LA_H = S["laundry"]["slot_h"]
MACH = [m["name"] for m in S["laundry"]["machines"]]
SN, SA, LA, DR, GS, SI = S["snow_set"], S["sauna"], S["laundry"], S["laundry"]["dry"], S["garage_set"], S["site"]

W, H, TOP = 1280, 800, 56
NONE, WHITE = "#00FFFFFF", "#FFFFFFFF"

# ------------------------------------------------------------------------------------------------ palette
LIGHT = dict(PAGE="#FFEEF1F4", CARD="#FFFFFFFF", LINE="#FFD9DEE3", INK="#FF1E252B", DIM="#FF66707A",
             FAINT="#FFB7BFC7", GREY_L="#FFE9EDF1", BTN="#FFE3E8ED", BAR="#FF1F2A35", BAR_DIM="#FFAFBBC6",
             GROUND="#FFF6F8FA", ASPH="#FFCBD2D9", WARMLOT="#FFFFE3A6", MARK="#FFFFFFFF", BLD="#FFDDE3E9",
             BLD_LINE="#FF5B6672", WIN="#FFB4BFCA", ROOM="#FFEBEFF3", VEIL="#B3263340", HATCH="#40263340",
             FLAKE="#FF6E9BC8", POST="#FF3A4652", LAMP_OFF="#FFB7BFC7", TRACK="#FFFFFFFF", OVERZ="#FFFBE3E1")
NIGHT = dict(PAGE="#FF0E141B", CARD="#FF18212A", LINE="#FF2A3642", INK="#FFE7ECF1", DIM="#FF94A1AE",
             FAINT="#FF55626F", GREY_L="#FF26313C", BTN="#FFC5CFD8", BAR="#FF070B10", BAR_DIM="#FF7F8C99",
             GROUND="#FF141D26", ASPH="#FF2C3640", WARMLOT="#FF6B5525", MARK="#FF4E5A66", BLD="#FF2A3643",
             BLD_LINE="#FF8796A6", WIN="#FF3A4756", ROOM="#FF222D38", VEIL="#CC05080C", HATCH="#4DE7ECF1",
             FLAKE="#FFCFE3F7", POST="#FF9AA8B6", LAMP_OFF="#FF3E4A56", TRACK="#FF2C3640", OVERZ="#FF4A2422")
C = dict(NIGHT if STYLE == 3 else LIGHT)
if STYLE == 2:
    C.update(PAGE="#FFE3E9EF", GROUND="#FFFAFCFD", ASPH="#FFC5CDD5")
PAGE, CARD, LINE, INK, DIM, FAINT, GREY_L, BTN = (C[k] for k in ("PAGE", "CARD", "LINE", "INK", "DIM", "FAINT",
                                                                 "GREY_L", "BTN"))
BAR, BAR_DIM = C["BAR"], C["BAR_DIM"]
SLATE, TEAL, OK, AMBER, RED, BLUE = "#FF263340", "#FF0F8B8D", "#FF2E9E5B", "#FFE09A1A", "#FFD2453B", "#FF2F6FD0"
ORANGE, PURPLE, GREY, DARK = "#FFE0701A", "#FF7A4FC2", "#FF9AA4AE", "#FF56616D"
WARM, DIMLAMP, GLOW, GLOW_D = "#FFFFC940", "#FFE9D49A", "#66FFD36B", "#33FFD36B"
if STYLE == 3:
    SLATE = "#FF3B4A5A"

# place state 0..9 (FB_OUTLET.State): word, colour
PST = [(0, "no departure", GREY), (1, "waiting", BLUE), (2, "heating", ORANGE), (3, "queued", AMBER),
       (4, "forced on", PURPLE), (5, "no load", RED), (6, "overload", RED), (7, "max on-time", RED),
       (8, "disabled", DARK), (9, "warm", TEAL)]
PST_LEG = [("no departure", GREY), ("waiting", BLUE), ("heating", ORANGE), ("queued", AMBER),
           ("forced on", PURPLE), ("fault", RED), ("disabled", DARK), ("warm", TEAL)]
# snow zone step 0..5 (FB_SNOW.Step): word, zone colour
SNS = [(0, "idle", "#FFDCE2E8"), (1, "hold", "#FFCFE0F5"), (2, "melting", "#FFFFC79A"), (3, "after-run", "#FFFFE2B0"),
       (4, "blocked", "#FFA9B3BD"), (5, "fallback", "#FFF4B7B2")]
# garage zone stage 0..2 (FB_GARAGE.Stage)
GST = [(0, "off", "#FFD5EEDD"), (1, "stage 1 · 50 %", "#FFFFF0BF"), (2, "stage 2 · 100 %", "#FFFFCF96")]
GALM = "#FFF4AFA9"
WHY = [(0, "clean air"), (1, "gas"), (2, "minimum air change"), (3, "sensor fault"), (4, "minimum stage time")]
SA_ST = [(0, "idle", GREY), (1, "pre-heat", AMBER), (2, "in slot", ORANGE), (3, "no start (door)", PURPLE),
         (4, "trip", RED), (5, "max on-time", RED)]
LA_ST = [(0, "idle", GREY), (1, "slot booked", BLUE), (2, "enabled", OK), (3, "finishing", AMBER),
         (4, "wrong tag", RED)]
DR_ST = [(0, "idle", GREY), (1, "slot", BLUE), (2, "run-on", TEAL), (3, "drying", ORANGE), (4, "held (price)", AMBER)]
PRICE = [(0, "Cheap", OK), (1, "Normal", "#FF8FA3B8"), (2, "Expensive", ORANGE)]
STAIRS = [(1, "A", "#FFCFE0F5"), (2, "B", "#FFD5EEDD"), (3, "C", "#FFFFE7BF")]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DSH = [d[:3] for d in DAYS]
LADDER = SI["ladder"]
# budget holders, stacked left to right: (label, variable, first ladder step that sheds it, colour)
HOLD = [("Snow melting", "ST_PSNOW", 6, "#FF5FA8D3"), ("Outlets", "ST_POUT", 5, ORANGE),
        ("Sauna", "ST_PSA", 4, "#FFC0563A"), ("Drying heater", "ST_PDRY", 3, PURPLE),
        ("EV points", "ST_PEV", 1, TEAL)]
BASE_C = "#FF8796A6"

NAV = [("Site", "Site plan"), ("Booking", "Bookings"), ("Sequences", "Sequences")]

# ------------------------------------------------------------------------------------------------------------
# Program variables gen.py added for the pages (all { EHMI }) and their ST: a record, gen.py writes them.
NEEDS = r"""
GAR_PH : BOOL;          (* fan blade phase for the site plan: toggles every 0.5 s (wall time) *)
GAR_PH := xFlash < 5;   (* in copies(), after the line xFlash := (xFlash + 1) MOD 10; *)

LA_LAPTS, LA_LAPTN : INT;    (* last closed laundry booking: stair 1..3 and number, for the booking page *)
LA_LAPTS := LA.LastApt / 100;
LA_LAPTN := LA.LastApt MOD 100;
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

    def t(self, x, y, w, h, text, size=13, color=None, weight=400, align="Left", visible=None):
        self.text(self.id(), x, y, w, h, text, size=size, color=color or INK, weight=weight, align=align,
                  visible=self.g(visible))

    def v(self, x, y, w, h, expr, fmt="fixed1", size=13, color=None, weight=700, align="Right", visible=None):
        self.value(self.id(), x, y, w, h, expr, fmt=fmt, size=size, color=color or INK, weight=weight, align=align,
                   visible=self.g(visible))

    def r(self, x, y, w, h, fill, line=None, lw=0, radius=0, visible=None, fill_by=None, grow=None, axis="x"):
        self.rect(self.id(), x, y, w, h, fill=fill, line=line or fill, line_width=lw, radius=radius,
                  visible=self.g(visible), fill_by=fill_by, grow=grow, axis=axis)

    def e(self, x, y, w, h, fill, line=None, lw=0, visible=None, fill_by=None):
        self.ellipse(self.id(), x, y, w, h, fill=fill, line=line or fill, line_width=lw, visible=self.g(visible),
                     fill_by=fill_by)

    def pg(self, pts, fill, line=None, lw=1, fill_by=None, visible=None):
        self.poly(self.id(), pts, fill=fill, line=line or fill, line_width=lw, fill_by=fill_by, visible=self.g(visible))

    def b(self, x, y, w, h, text, write=None, step=None, page=None, size=13, visible=None, fill=None, lw=1):
        self.button(self.id(), x, y, w, h, text, write=write, step=step, page=page, size=size,
                    visible=self.g(visible), fill=fill or BTN, line_width=lw)

    def click(self, x, y, w, h, write=None, page=None, visible=None):
        self.b(x, y, w, h, " ", write=write, page=page, fill=NONE, lw=0, visible=visible)

    # ---- building blocks
    def card(self, x, y, w, h, title=None, fill=None):
        self.r(x, y, w, h, fill=fill or CARD, line=LINE, lw=1, radius=12)
        if title:
            self.t(x + 18, y + 12, w - 36, 18, title.upper(), size=11, weight=700, color=DIM)

    def cell(self, x, y, w, label, expr, unit, fmt="fixed1", size=24, color=None, visible=None):
        """label above, large value right-aligned, the unit in its own text after it"""
        uw = int(len(unit) * 7.5) + 6 if unit else 0
        self.t(x, y, w, 16, label, size=11, color=DIM, visible=visible)
        self.v(x, y + 16, w - uw - 4, size + 8, expr, fmt=fmt, size=size, color=color, visible=visible)
        if unit:
            self.t(x + w - uw, y + 16 + size - 12, uw, 18, unit, size=13, color=DIM, visible=visible)

    def per_value(self, x, y, w, h, var, items, size=13, color=None, weight=400, align="Left", visible=None):
        for n, text in items:
            on = "%s = %d" % (var, n)
            self.t(x, y, w, max(h, size + 6), text, size=size, color=color, weight=weight, align=align,
                   visible="(%s) AND (%s)" % (visible, on) if visible else on)

    def lamp(self, x, y, d, expr, on=None, off=None, visible=None):
        self.e(x, y, d, d, fill=off or FAINT, line=LINE, lw=1, fill_by=(expr, [(0, off or FAINT), (1, on or RED)]),
               visible=visible)

    def pill(self, x, y, w, h, var, items, size=13):
        """a rounded label in the colour of the value, the word of the value in it: items = [(n, word, colour)]"""
        self.r(x, y, w, h, fill=items[0][2], radius=h / 2.0, fill_by=(var, [(n, c) for n, _, c in items]))
        self.per_value(x, y + (h - size - 6) / 2.0, w, size + 6, var, [(n, wd) for n, wd, _ in items], size=size,
                       color=WHITE, weight=700, align="Center")

    def hhmm(self, x, y, hvar, mvar, size, color=None, weight=700, visible=None):
        color = color or INK
        dw = size * 0.56
        bw = int(2 * dw + 3)
        self.v(x, y, bw, size + 8, hvar, fmt=None, size=size, color=color, weight=weight, visible=visible)
        cw = int(size * 0.35) + 2
        self.t(x + bw, y, cw, size + 8, ":", size=size, color=color, weight=weight, visible=visible)
        mx = x + bw + cw
        both = lambda a: "(%s) AND (%s)" % (visible, a) if visible else a
        self.t(mx, y, int(dw + 2), size + 8, "0", size=size, color=color, weight=weight, visible=both("%s < 10" % mvar))
        self.v(mx + int(dw), y, bw, size + 8, mvar, fmt=None, size=size, color=color, weight=weight, align="Left",
               visible=both("%s < 10" % mvar))
        self.v(mx, y, bw, size + 8, mvar, fmt=None, size=size, color=color, weight=weight, align="Left",
               visible=both("%s >= 10" % mvar))
        return mx + bw

    def apt(self, x, y, svar, nvar, size=15, color=None, weight=700, visible=None):
        """apartment as letter + number (stair 1..3 -> A..C)"""
        lw = int(size * 0.75) + 2
        for n, letter, _ in STAIRS:
            on = "%s = %d" % (svar, n)
            self.t(x, y, lw, size + 6, letter, size=size, color=color, weight=weight,
                   visible="(%s) AND (%s)" % (visible, on) if visible else on)
        nv = "%s > 0" % svar
        self.v(x + lw - 1, y, int(size * 1.3) + 4, size + 6, nvar, fmt=None, size=size, color=color, weight=weight,
               align="Left", visible="(%s) AND (%s)" % (visible, nv) if visible else nv)


# ------------------------------------------------------------------------------------------------ geometry
def rrect(cx, cy, length, thick, ang):
    """corners of a bar of length x thick centred on (cx, cy), turned by ang degrees"""
    a = math.radians(ang)
    ux, uy, vx, vy = math.cos(a) * length / 2, math.sin(a) * length / 2, -math.sin(a) * thick / 2, math.cos(a) * thick / 2
    return [(cx - ux - vx, cy - uy - vy), (cx + ux - vx, cy + uy - vy), (cx + ux + vx, cy + uy + vy),
            (cx - ux + vx, cy - uy + vy)]


def clip(poly, x0, y0, x1, y1):
    """polygon clipped to a rectangle (Sutherland-Hodgman)"""
    def cut(pts, inside, inter):
        out = []
        for i, cur in enumerate(pts):
            prev = pts[i - 1]
            if inside(cur):
                if not inside(prev):
                    out.append(inter(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(inter(prev, cur))
        return out
    ix = lambda xc: lambda a, b: (xc, a[1] + (b[1] - a[1]) * (xc - a[0]) / (b[0] - a[0]))
    iy = lambda yc: lambda a, b: (a[0] + (b[0] - a[0]) * (yc - a[1]) / (b[1] - a[1]), yc)
    for inside, inter in [(lambda q: q[0] >= x0, ix(x0)), (lambda q: q[0] <= x1, ix(x1)),
                          (lambda q: q[1] >= y0, iy(y0)), (lambda q: q[1] <= y1, iy(y1))]:
        poly = cut(poly, inside, inter) if poly else []
    return [(round(a, 1), round(b, 1)) for a, b in poly]


def hatch(p, x, y, w, h, visible, color=None, step=20, thick=5):
    """diagonal stripes over a box, shown while visible"""
    c = -h
    while c < w:
        pts = clip([(x + c, y + h), (x + c + thick, y + h), (x + c + thick + h, y), (x + c + h, y)], x, y, x + w, y + h)
        if len(pts) >= 3:
            p.pg(pts, fill=color or C["HATCH"], lw=0, visible=visible)
        c += step


def flake(p, cx, cy, r=5, visible="M.WX_SNOWING"):
    """a snowflake: three crossed bars"""
    for a in (0, 60, 120):
        p.pg(rrect(cx, cy, 2 * r, 1.6, a), fill=C["FLAKE"], lw=0, visible=visible)


def lamp_top(p, cx, cy, g, d=12):
    """a lamp seen from above: a circle, warm when on, pale when dimmed, grey when off, with a glow ring"""
    lv = "M.LT_%s_LVL" % g
    p.e(cx - d * 1.3, cy - d * 1.3, d * 2.6, d * 2.6, fill=NONE, fill_by=(lv, [(0, NONE), (1, GLOW_D), (50, GLOW)]))
    p.e(cx - d / 2.0, cy - d / 2.0, d, d, fill=C["LAMP_OFF"], line=C["POST"], lw=1,
        fill_by=(lv, [(0, C["LAMP_OFF"]), (1, DIMLAMP), (50, WARM)]))


def fan(p, cx, cy, z, r=22):
    """a fan: a circle with three blades; two blade drawings alternate on M.GAR_PH while the fan runs"""
    run = "M.%s_SPD > 0" % z
    p.e(cx - r, cy - r, 2 * r, 2 * r, fill="#FFF7F9FB", line="#FF3A4652", lw=2)
    for k, vis in enumerate(["(NOT (%s)) OR M.GAR_PH" % run, "(%s) AND (NOT M.GAR_PH)" % run]):
        for a in (90, 210, 330):
            a += 60 * k
            pts = [(cx, cy)]
            for da, rr in ((-28, 0.55), (0, 0.86), (28, 0.55)):
                pts.append((cx + rr * r * math.cos(math.radians(a + da)), cy - rr * r * math.sin(math.radians(a + da))))
            p.pg(pts, fill="#FF263340", lw=0, visible=vis)
    p.e(cx - 4, cy - 4, 8, 8, fill="#FF3A4652")


# ------------------------------------------------------------------------------------------------ top bar
def topbar(p, current):
    p.r(0, 0, W, TOP, fill=BAR)
    p.t(16, 16, 150, 26, "Housing yard", size=18, weight=700, color=WHITE)
    x = 170
    for name, label in NAV:
        if name == current:
            p.r(x, 10, 112, 36, fill=TEAL, radius=6)
            p.t(x, 18, 112, 20, label, size=13, weight=700, color=WHITE, align="Center")
        else:
            p.b(x, 10, 112, 36, label, page=name, size=13)
        x += 118
    # model date and time (x 530..700)
    p.t(530, 5, 100, 15, "MODEL TIME", size=10, weight=700, color=BAR_DIM)
    p.hhmm(530, 20, "M.CLK_H", "M.CLK_MI", 24, WHITE)
    p.per_value(608, 21, 40, 16, "M.CLK_DOW", list(enumerate(DSH)), size=12, color=WHITE, weight=700)
    p.v(608, 37, 18, 16, "M.CLK_D", fmt=None, size=12, color=BAR_DIM, weight=400)
    p.t(626, 37, 6, 16, ".", size=12, color=BAR_DIM)
    p.v(632, 37, 20, 16, "M.CLK_MO", fmt=None, size=12, color=BAR_DIM, weight=400, align="Left")
    # time-warp (x 690..960)
    p.t(690, 5, 90, 15, "TIME-WARP", size=10, weight=700, color=BAR_DIM)
    p.t(690, 25, 14, 24, "x", size=16, color=WHITE)
    p.v(702, 20, 56, 32, "M.WARP", fmt=None, size=22, color=WHITE, align="Left")
    for i, k in enumerate((1, 10, 60, 600)):
        bx = 762 + i * 50
        p.b(bx, 12, 46, 34, "x%d" % k, write=("M.WARP", str(k)), size=13)
        on = "M.WARP = %d" % k
        p.r(bx, 12, 46, 34, fill=TEAL, visible=on)
        p.t(bx, 20, 46, 20, "x%d" % k, size=13, weight=700, color=WHITE, align="Center", visible=on)
    # alarm and note counts (x 980..1270)
    p.e(980, 15, 26, 26, fill=DARK, line=WHITE, lw=1.5, fill_by=("M.AL_N", [(0, DARK), (1, RED)]))
    p.v(1010, 13, 40, 32, "M.AL_N", fmt=None, size=22, color=WHITE, align="Left")
    p.t(1048, 20, 60, 18, "alarms", size=12, color=BAR_DIM)
    p.e(1124, 15, 26, 26, fill=DARK, line=WHITE, lw=1.5, fill_by=("M.NT_N", [(0, DARK), (1, AMBER)]))
    p.v(1154, 13, 40, 32, "M.NT_N", fmt=None, size=22, color=WHITE, align="Left")
    p.t(1192, 20, 70, 18, "notes", size=12, color=BAR_DIM)


# ================================================================================== page 1: the site plan
PW_, PH_ = 840, 490                        # size of the drawn plan
PLACE_W, ROW1, ROWH, LANE_H = 50, 166, 86, 48


def place(p, i, o, x, y, up):
    """one parking place (50 x 86) at (x, y); up = the post stands at the top edge (row 1)"""
    X = "M.%s_" % o["place"]
    p.r(x + 2, y, PLACE_W - 4, ROWH, fill=C["ASPH"], fill_by=(X + "HEAT", [(0, C["ASPH"]), (1, C["WARMLOT"])]))
    sy = y + ROWH - 6 if up else y                              # state strip at the lane side
    p.r(x + 2, sy, PLACE_W - 4, 6, fill=GREY, fill_by=(X + "ST", [(n, c) for n, _, c in PST]))
    hy = y + 4 if up else y + ROWH - 16                         # post head
    p.r(x + 17, hy, 16, 12, fill=C["POST"], radius=3, line=C["MARK"], lw=1.5,
        fill_by=(X + "HEAT", [(0, C["POST"]), (1, ORANGE)]))
    # plug mark: cable and plug in one shape, while a car is plugged
    pv = X + "PLUG"
    k = 1 if up else -1
    y0 = hy + 12 if up else hy
    pts = [(x + 24, y0), (x + 26, y0), (x + 26, y0 + k * 7), (x + 30, y0 + k * 7), (x + 30, y0 + k * 14),
           (x + 20, y0 + k * 14), (x + 20, y0 + k * 7), (x + 24, y0 + k * 7)]
    p.pg(pts, fill=TEAL, lw=0, visible=pv)
    ty = y + 32 if up else y + 8
    p.t(x, ty, PLACE_W, 15, "P%02d" % i, size=10, weight=700, color=DIM, align="Center")
    dv = "%sTODEP >= 0" % X
    p.v(x, ty + 15, PLACE_W, 19, X + "TODEP", fmt="fixed0", size=14, color=INK, align="Center", visible=dv)
    p.t(x, ty + 33, PLACE_W, 14, "min", size=10, color=DIM, align="Center", visible=dv)
    p.click(x + 2, y, PLACE_W - 4, ROWH, write=("M.OSEL", str(i)), visible="M.OSEL = 0")


def plan(p, ox, oy):
    """the drawn site plan, 840 x 490, top left at (ox, oy)"""
    X = lambda v: ox + v
    Y = lambda v: oy + v
    ink = INK
    # ---- building: stairs A, B, C and the wing with sauna, laundry, drying room
    p.r(X(0), Y(0), 790, 104, fill=C["BLD"], line=C["BLD_LINE"], lw=2, radius=4)
    for k, s in enumerate("ABC"):
        sx = X(k * 170)
        if k:
            p.r(sx, Y(2), 1.5, 100, fill=C["BLD_LINE"])
        p.t(sx + 12, Y(8), 30, 30, s, size=24, weight=700, color=ink)
        p.t(sx + 12, Y(38), 60, 14, "stair", size=10, color=DIM)
        for j in range(3):                                       # windows; one lit after dark
            wx = sx + 70 + j * 30
            p.r(wx, Y(14), 18, 12, fill=C["WIN"], radius=2)
            p.r(wx, Y(36), 18, 12, fill=C["WIN"], radius=2)
        lit = [(1, 14), (2, 36), (0, 36)][k]
        p.r(sx + 70 + lit[0] * 30, Y(lit[1]), 18, 12, fill=WARM, radius=2, visible="M.LUX_DARK")
        p.r(sx + 75, Y(96), 20, 8, fill=C["POST"], radius=1)             # door
        lamp_top(p, sx + 85, Y(76), "STAIR" + s, d=11)
        lamp_top(p, sx + 140, Y(76), "FACADE", d=9)
    wing = [("Sauna", 510), ("Laundry", 603), ("Drying", 696)]
    for name, wx in wing:
        p.r(X(wx), Y(2), 1.5, 100, fill=C["BLD_LINE"])
        p.r(X(wx + 6), Y(8), 82, 88, fill=C["ROOM"], radius=3)
        p.t(X(wx + 12), Y(12), 74, 16, name, size=12, weight=700, color=ink)
        p.r(X(wx + 36), Y(96), 20, 8, fill=C["POST"], radius=1)
    # sauna: stove (warm while heating) and the room temperature
    p.r(X(522), Y(36), 22, 22, fill=C["POST"], radius=3, fill_by=("M.SA_HEAT", [(0, C["POST"]), (1, ORANGE)]))
    for j in range(3):
        p.e(X(524 + j * 6), Y(30), 6, 6, fill=GREY)
    p.v(X(546), Y(38), 30, 18, "M.SA_T", fmt="fixed0", size=13, align="Right")
    p.t(X(577), Y(40), 18, 16, "°C", size=10, color=DIM)
    p.t(X(518), Y(66), 76, 14, "door open", size=10, weight=700, color=AMBER, visible="M.SA_DOOR")
    # laundry: a washer, its drum teal while a machine runs
    p.r(X(618), Y(36), 26, 28, fill=C["CARD"], line=C["POST"], lw=1.5, radius=3)
    p.e(X(623), Y(43), 16, 16, fill=GREY_L, line=C["POST"], lw=1,
        fill_by=("M.LA_STEP", [(0, GREY_L), (2, TEAL), (4, GREY_L)]))
    p.per_value(X(650), Y(42), 44, 16, "M.LA_STEP", [(2, "in use"), (3, "ending")], size=10, color=DIM)
    # drying room: fan and heater lamps
    p.lamp(X(706), Y(40), 12, "M.DR_FAN", on=TEAL)
    p.t(X(722), Y(37), 50, 16, "fan", size=10, color=DIM)
    p.lamp(X(706), Y(60), 12, "M.DR_HEAT", on=ORANGE)
    p.t(X(722), Y(57), 50, 16, "heater", size=10, color=DIM)
    p.v(X(702), Y(76), 40, 16, "M.DR_RH", fmt="fixed0", size=11, align="Right")
    p.t(X(744), Y(77), 40, 14, "% RH", size=10, color=DIM)

    # ---- the walk in front, the main entrance (snow zone ENTR), path lamps
    ez = (X(205), Y(110), 100, 40)
    p.r(*ez, fill=SNS[0][2], line=C["BLD_LINE"], lw=1, radius=4, fill_by=("M.SN_ENTR_STEP", [(n, c) for n, _, c in SNS]))
    p.t(ez[0] + 6, ez[1] + 3, 88, 14, "Entrance", size=10, weight=700, color=SLATE)
    p.per_value(ez[0] + 6, ez[1] + 20, 88, 14, "M.SN_ENTR_STEP", [(n, w) for n, w, _ in SNS], size=10, color=SLATE)
    for fx, fy in ((X(340), Y(130)), (X(70), Y(142)), (X(800), Y(130))):
        flake(p, fx, fy)
    for lx in (30, 120, 440):
        lamp_top(p, X(lx), Y(130), "PATH", d=10)
    p.t(X(132), Y(122), 40, 14, "path", size=9, color=DIM)
    for lx in (165, 450, 590):
        lamp_top(p, X(lx), Y(156), "YARDA", d=10)
    p.t(X(462), Y(148), 50, 14, "yard A", size=9, color=DIM)

    # ---- the car park: two rows of 12 places, the lane, the ramp
    p.r(X(0), Y(ROW1 - 2), 664, 2 * ROWH + LANE_H + 4, fill=C["ASPH"], radius=4)
    lane_y = ROW1 + ROWH
    p.r(X(0), Y(lane_y), 610, LANE_H, fill=C["ASPH"])
    for k in range(8):
        p.r(X(14 + k * 75), Y(lane_y + LANE_H / 2.0 - 1), 40, 2, fill=C["MARK"])
    for i, o in enumerate(OUT, 1):
        up = i <= 12
        j = (i - 1) % 12
        place(p, i, o, X(j * PLACE_W), Y(ROW1 if up else lane_y + LANE_H), up)
    # ramp (snow zone RAMP) down to the garage, the garage entrance lamp and alarm lamp
    rz = (X(610), Y(lane_y), 52, LANE_H)
    p.r(*rz, fill=SNS[0][2], line=C["BLD_LINE"], lw=1, fill_by=("M.SN_RAMP_STEP", [(n, c) for n, _, c in SNS]))
    for k in range(3):
        p.r(rz[0] + 10 + k * 12, rz[1] + 6, 3, LANE_H - 12, fill="#33263340")
    flake(p, X(620), Y(lane_y + 12), r=4)
    flake(p, X(652), Y(lane_y + 36), r=4)
    p.t(X(606), Y(ROW1 + 4), 58, 14, "Ramp", size=10, weight=700, color=ink, align="Center")
    p.per_value(X(606), Y(ROW1 + 18), 58, 14, "M.SN_RAMP_STEP", [(n, w) for n, w, _ in SNS], size=9, color=DIM,
                align="Center")
    lamp_top(p, X(636), Y(ROW1 + 56), "GARENT", d=11)
    p.e(X(624), Y(lane_y + LANE_H + 14), 24, 24, fill=C["LAMP_OFF"], line=C["POST"], lw=1.5,
        fill_by=("M.GAR_LAMP", [(0, C["LAMP_OFF"]), (1, RED)]))
    p.t(X(606), Y(lane_y + LANE_H + 42), 58, 14, "gas alarm", size=9, color=DIM, align="Center")

    # ---- garage: zones Z1 / Z2, a fan each
    gx, gw = 668, 172
    p.r(X(gx), Y(ROW1 - 2), gw, 2 * ROWH + LANE_H + 4, fill=C["BLD"], line=C["BLD_LINE"], lw=2, radius=4)
    zh = (2 * ROWH + LANE_H - 8) / 2.0
    for k, z in enumerate(("Z1", "Z2")):
        zy = Y(ROW1 + 2 + k * (zh + 4))
        p.r(X(gx + 4), zy, gw - 8, zh, fill=GST[0][2], radius=3, fill_by=("M.%s_STG" % z, [(n, c) for n, _, c in GST]))
        p.r(X(gx + 4), zy, gw - 8, zh, fill=GALM, radius=3, visible="M.%s_ALMG OR M.%s_ALMF" % (z, z))
        fan(p, X(gx + 32), zy + zh / 2.0, z)
        tx = X(gx + 62)
        p.t(tx, zy + 8, 100, 18, "Garage " + z, size=12, weight=700, color=SLATE)
        p.per_value(tx, zy + 28, 104, 14, "M.%s_STG" % z, [(0, "fan off"), (1, "fan 50 %"), (2, "fan 100 %")],
                    size=10, color=SLATE)
        p.t(tx, zy + 46, 26, 14, "CO", size=10, color=SLATE)
        p.v(tx + 24, zy + 45, 36, 16, "M.%s_CO" % z, fmt="fixed0", size=11, color=SLATE)
        p.t(tx + 62, zy + 46, 30, 14, "ppm", size=10, color=SLATE)
        p.t(tx, zy + 64, 104, 14, "gas alarm", size=10, weight=700, color=RED, visible="M.%s_ALMG" % z)
        p.t(tx, zy + 64, 104, 14, "sensor fault", size=10, weight=700, color=RED,
            visible="M.%s_ALMF AND NOT M.%s_ALMG" % (z, z))

    # ---- yard B lamps under row 2
    yb = ROW1 + 2 * ROWH + LANE_H + 16
    for lx in (40, 300, 560):
        lamp_top(p, X(lx), Y(yb), "YARDB", d=10)
    p.t(X(52), Y(yb - 8), 50, 14, "yard B", size=9, color=DIM)
    flake(p, X(200), Y(yb), r=4)
    flake(p, X(430), Y(yb + 2), r=4)

    # ---- legend
    ly = PH_ - 46
    p.t(X(0), Y(ly), 60, 14, "places", size=10, weight=700, color=DIM)
    lx = 52
    for word, col in PST_LEG:
        p.r(X(lx), Y(ly + 3), 14, 8, fill=col, radius=2)
        p.t(X(lx + 18), Y(ly), 80, 14, word, size=10, color=DIM)
        lx += 24 + int(len(word) * 5.6)
    p.r(X(lx + 4), Y(ly + 1), 14, 12, fill=C["WARMLOT"], line=LINE, lw=1, radius=2)
    p.t(X(lx + 22), Y(ly), 80, 14, "lit: heating", size=10, color=DIM)
    p.t(X(52), Y(ly + 20), 700, 14, "the number in a place: minutes to its departure · a click on a place opens "
        "its outlet", size=10, color=DIM)


def weather(p, x, y, w, h):
    p.card(x, y, w, h, "Weather")
    p.v(x + 10, y + 32, 120, 44, "M.WX_TOUT", size=36)
    p.t(x + 134, y + 48, 30, 22, "°C", size=16, color=DIM)
    p.t(x + 180, y + 36, w - 196, 18, "outdoor", size=11, color=DIM)
    p.t(x + 180, y + 54, w - 196, 20, "snowing", size=15, weight=700, color=BLUE, visible="M.WX_SNOWING")
    p.t(x + 180, y + 54, w - 196, 20, "rain", size=15, weight=700, color=BLUE, visible="M.WX_RAIN AND M.WX_FALL > 0")
    p.t(x + 180, y + 54, w - 196, 20, "dry", size=15, weight=700, color=DIM, visible="M.WX_FALL <= 0")
    cw = (w - 36) / 3.0
    cells = [("snowfall", "M.WX_FALL", "mm/h", "fixed1"), ("cloud 0..1", "M.WX_CLOUD", "", "fixed1"),
             ("light", "M.WX_LUX", "lx", "fixed0")]
    for k, (lab, var, unit, f) in enumerate(cells):
        p.cell(x + 18 + k * cw, y + 88, cw - 12, lab, var, unit, fmt=f, size=18)
    yy = y + 144
    p.t(x + 18, yy, cw - 12, 16, "sunrise", size=11, color=DIM)
    p.hhmm(x + 18, yy + 16, "M.SUN_RH", "M.SUN_RM", 18)
    p.t(x + 18 + cw, yy, cw - 12, 16, "sunset", size=11, color=DIM)
    p.hhmm(x + 18 + cw, yy + 16, "M.SUN_SH", "M.SUN_SM", 18)
    p.cell(x + 18 + 2 * cw, yy, cw - 12, "lead time P01", "M.P01_LEAD", "h", fmt="fixed1", size=18)
    yy = y + h - 52
    p.t(x + 18, yy + 10, 90, 16, "electricity", size=11, color=DIM)
    p.pill(x + 100, yy + 4, 120, 28, "M.ST_PEFF", PRICE, size=13)
    p.t(x + 230, yy + 2, w - 246, 16, "price signal stale:", size=10, weight=700, color=AMBER, visible="M.ST_STALE")
    p.t(x + 230, yy + 18, w - 246, 16, "normal is used", size=10, color=AMBER, visible="M.ST_STALE")


def status(p, x, y, w, h):
    """status rows, as many as the height takes"""
    p.card(x, y, w, h, "Yard now")
    rows = []

    def row_out(yy):
        p.t(x + 18, yy, 120, 18, "outlets heating", size=12, color=DIM)
        p.v(x + 140, yy - 2, 30, 20, "M.OUT_NHEAT", fmt=None, size=15)
        p.t(x + 186, yy, 70, 18, "plugged", size=12, color=DIM)
        p.v(x + 248, yy - 2, 30, 20, "M.OUT_NPLUG", fmt=None, size=15)
        p.t(x + 282, yy, 50, 18, "of %d" % len(OUT), size=12, color=DIM)

    def row_grp(yy):
        p.t(x + 18, yy, 120, 18, "outlet group", size=12, color=DIM)
        p.v(x + 120, yy - 2, 50, 20, "M.GRP_KW", size=15)
        p.t(x + 174, yy, 30, 18, "of", size=12, color=DIM)
        p.v(x + 190, yy - 2, 50, 20, "M.GRP_LIM", size=15)
        p.t(x + 244, yy, 30, 18, "kW", size=12, color=DIM)
        p.v(x + 270, yy - 2, 24, 20, "M.GRP_NWAIT", fmt=None, size=15)
        p.t(x + 298, yy, 60, 18, "queued", size=12, color=DIM)

    def row_step(label, var, items, extra=None):
        def f(yy):
            p.t(x + 18, yy, 110, 18, label, size=12, color=DIM)
            p.per_value(x + 130, yy, 150, 18, var, items, size=13, weight=700)
            if extra:
                p.v(x + 260, yy - 2, 50, 20, extra[0], fmt=extra[1], size=15)
                p.t(x + 314, yy, 40, 18, extra[2], size=12, color=DIM)
        return f

    def row_alarms(yy):
        items = [("lux sensor", "M.LUX_FLT"), ("budget", "M.ST_ALM"), ("sauna trip", "M.SA_ALM")]
        for k, (lab, var) in enumerate(items):
            p.lamp(x + 18 + k * 112, yy + 2, 14, var)
            p.t(x + 38 + k * 112, yy, 90, 18, lab, size=12)

    def row_lamps(yy):
        lv = " OR ".join("M.LT_%s_ALM" % g["id"] for g in LIGHTS["groups"])
        p.e(x + 18, yy + 2, 14, 14, fill=FAINT, line=LINE, lw=1)
        p.e(x + 18, yy + 2, 14, 14, fill=RED, line=LINE, lw=1, visible=lv)
        p.t(x + 38, yy, 200, 18, "lamp fault", size=12)
        for k, g in enumerate(LIGHTS["groups"]):
            p.t(x + 120, yy, w - 140, 18, g["name"].lower(), size=12, weight=700, color=RED,
                visible="M.LT_%s_ALM" % g["id"])

    rows = [row_out, row_grp,
            row_step("ramp", "M.SN_RAMP_STEP", [(n, w_) for n, w_, _ in SNS], ("M.SN_RAMP_KW", "fixed1", "kW")),
            row_step("entrance", "M.SN_ENTR_STEP", [(n, w_) for n, w_, _ in SNS], ("M.SN_ENTR_KW", "fixed1", "kW")),
            row_step("garage Z1", "M.Z1_STG", [(n, w_) for n, w_, _ in GST]),
            row_step("garage Z2", "M.Z2_STG", [(n, w_) for n, w_, _ in GST]),
            row_step("sauna", "M.SA_STEP", [(n, w_) for n, w_, _ in SA_ST], ("M.SA_T", "fixed0", "°C")),
            row_step("laundry", "M.LA_STEP", [(n, w_) for n, w_, _ in LA_ST]),
            row_step("drying room", "M.DR_STEP", [(n, w_) for n, w_, _ in DR_ST], ("M.DR_RH", "fixed0", "% RH")),
            row_alarms, row_lamps]
    yy, step = y + 40, 26
    for f in rows:
        if yy + 20 > y + h - 8:
            break
        f(yy)
        yy += step


def budget_bar(p, bx, by, bw, bh=26, step=25):
    """the main meter against P_max: the over zone, the track up to P_max (grows with ST_PMAX), then the layers
    from the total down to the base load, each a grow bar to its running sum; a shed holder turns amber / grey"""
    FULL = 150.0
    k = bw / FULL
    p.r(bx, by, bw, bh, fill=C["OVERZ"], radius=4)
    p.r(bx, by, bw, bh, fill=C["TRACK"], line=LINE, lw=1, radius=4, grow=("M.ST_PMAX", 0, FULL))
    acc = "M.ST_PSITE"
    for lab, var, k_, col in reversed(HOLD):
        shed = [(0, col), (k_, GREY)]
        if var == "ST_PEV":
            shed = [(0, col), (1, AMBER), (2, GREY)]
        if var == "ST_PSNOW":
            shed = [(0, col), (6, AMBER)]
        p.r(bx, by + 3, bw, bh - 6, fill=col, grow=(acc, 0, FULL), fill_by=("M.ST_L", shed))
        acc += " - M." + var
    p.r(bx, by + 3, bw, bh - 6, fill=BASE_C, grow=("M.ST_PSITE - M.ST_FLEX", 0, FULL))
    for kw in range(0, int(FULL) + 1, step):
        tx = bx + kw * k
        p.r(tx, by + bh, 1, 4, fill=FAINT)
        p.t(tx - 20, by + bh + 4, 40, 14, "%d" % kw, size=10, color=DIM, align="Center")


def budget_chips(p, bx, cy, bw, ch):
    """base load and the five holders as chips; a shed one hatched, with the ladder step that shed it"""
    chips = [("Base load", None, 0, BASE_C)] + HOLD
    n, gap = len(chips), 8
    cw = (bw - gap * (n - 1)) / float(n)
    big = ch >= 60
    for i, (lab, var, k_, col) in enumerate(chips):
        cx = bx + i * (cw + gap)
        p.r(cx, cy, cw, ch, fill=GREY_L, radius=8)
        if k_:
            hatch(p, cx, cy, cw, ch, visible="M.ST_L >= %d" % k_)
        p.r(cx + 7, cy + 7, 10, 10, fill=col, radius=2)
        p.t(cx + 21, cy + 4, cw - 24, 16, lab, size=11, weight=700, color=DIM)
        expr = "M.ST_PSITE - M.ST_FLEX" if var is None else "M." + var
        if big:
            p.v(cx + 4, cy + 22, cw - 40, 26, expr, size=18)
            p.t(cx + cw - 34, cy + 28, 30, 18, "kW", size=12, color=DIM)
            sx, sy, sw, ss = cx + 8, cy + ch - 20, cw - 12, 10
        else:
            p.v(cx + 2, cy + 20, 44, 18, expr, size=13)
            p.t(cx + 48, cy + 22, 22, 16, "kW", size=10, color=DIM)
            sx, sy, sw, ss = cx + 70, cy + 22, cw - 74, 9
        if k_:
            word = {1: "to 6 A", 6: "to 50 %"}.get(k_, "shed")
            p.t(sx, sy, sw, 16, "step %d · %s" % (k_, word), size=ss, weight=700, color=RED,
                visible="M.ST_L >= %d" % k_ + (" AND M.ST_L < 2" if k_ == 1 else ""))
            if k_ == 1:
                p.t(sx, sy, sw, 16, "step 2 · paused", size=ss, weight=700, color=RED, visible="M.ST_L >= 2")
            p.t(sx, sy, sw, 16, "ladder step %d" % k_, size=ss, color=DIM, visible="M.ST_L < %d" % k_)
        else:
            p.t(sx, sy, sw, 16, "not on the ladder", size=ss, color=DIM)


def budget_head(p, x, y):
    p.v(x - 10, y, 110, 40, "M.ST_PSITE", size=32)
    p.t(x + 104, y + 16, 30, 20, "kW", size=14, color=DIM)
    p.t(x, y + 46, 40, 16, "limit", size=11, color=DIM)
    p.v(x + 30, y + 44, 44, 20, "M.ST_PMAX", fmt="fixed0", size=15)
    p.t(x + 78, y + 46, 22, 16, "kW", size=11, color=DIM)
    p.t(x + 102, y + 46, 40, 16, "shed", size=11, color=DIM)
    p.v(x + 130, y + 44, 20, 20, "M.ST_L", fmt=None, size=15)
    p.t(x + 154, y + 46, 30, 16, "of 6", size=11, color=DIM)
    p.t(x, y + 68, 180, 16, "nothing left to shed", size=11, weight=700, color=RED, visible="M.ST_ALM")
    p.t(x, y + 68, 180, 16, "over the limit", size=11, weight=700, color=RED, visible="M.ST_OVER AND NOT M.ST_ALM")


def budget(p, x, y, w, h):
    """site power budget as a card: figures at the left, the stacked bar, the holders as chips under it"""
    p.card(x, y, w, h, "Site power budget")
    budget_head(p, x + 18, y + 34)
    bx, bw = x + 226, w - 246
    p.t(bx + bw - 60, y + 14, 60, 14, "kW", size=10, color=DIM, align="Right")
    budget_bar(p, bx, y + 34, bw)
    budget_chips(p, bx, y + 86, bw, h - 98)


def budget_strip(p, x, y, w, h):
    """the same as a slim strip across the page (look 2)"""
    p.card(x, y, w, h)
    p.t(x + 18, y + 8, 180, 14, "SITE POWER", size=11, weight=700, color=DIM)
    budget_head(p, x + 18, y + 22)
    bx, bw = x + 226, w - 244
    budget_bar(p, bx, y + 12, bw, bh=20)
    budget_chips(p, bx, y + 54, bw, h - 62)


def page_site():
    p = P("Site")
    topbar(p, "Site")
    if STYLE == 2:
        budget_strip(p, 16, 64, 1248, 108)
        p.r(0, 180, 878, H - 180, fill=C["GROUND"])
        p.r(878, 180, 2, H - 180, fill=LINE)
        plan(p, 20, 240)
        weather(p, 892, 180, 372, 264)
        status(p, 892, 456, 372, 334)
    else:
        p.card(16, 66, 868, 530)
        p.r(24, 74, 852, 514, fill=C["GROUND"], radius=8)
        plan(p, 30, 94)
        weather(p, 896, 66, 368, 264)
        status(p, 896, 342, 368, 254)
        budget(p, 16, 608, 1248, 182)
    popup(p)
    return p


# ===================================================================================== the outlet pop-up
def popup(p):
    """ONE view for every place, drawn over the site plan while M.OSEL > 0; binds to the copies M.P_*"""
    p.gate = "M.OSEL > 0"
    p.r(0, 0, W, H, fill=C["VEIL"])
    X0, Y0, PW, PH = 170, 74, 940, 712
    p.r(X0, Y0, PW, PH, fill=PAGE, line=LINE, lw=1, radius=14)
    # header band
    p.r(X0, Y0, PW, 66, fill=SLATE, radius=14)
    p.r(X0, Y0 + 50, PW, 16, fill=SLATE)
    p.t(X0 + 22, Y0 + 8, 60, 14, "PLACE", size=10, weight=700, color=BAR_DIM)
    p.t(X0 + 22, Y0 + 24, 20, 32, "P", size=26, weight=700, color=WHITE)
    p.t(X0 + 40, Y0 + 24, 20, 32, "0", size=26, weight=700, color=WHITE, visible="M.P_NUM < 10")
    p.v(X0 + 57, Y0 + 24, 40, 32, "M.P_NUM", fmt=None, size=26, color=WHITE, align="Left", visible="M.P_NUM < 10")
    p.v(X0 + 40, Y0 + 24, 50, 32, "M.P_NUM", fmt=None, size=26, color=WHITE, align="Left", visible="M.P_NUM >= 10")
    p.t(X0 + 110, Y0 + 8, 90, 14, "APARTMENT", size=10, weight=700, color=BAR_DIM)
    p.apt(X0 + 110, Y0 + 26, "M.P_APTS", "M.P_APTN", size=22, color=WHITE)
    p.t(X0 + 200, Y0 + 8, 110, 14, "METER", size=10, weight=700, color=BAR_DIM)
    p.per_value(X0 + 200, Y0 + 30, 120, 20, "M.P_METER", [(0, "none"), (1, "current"), (2, "energy")], size=15,
                color=WHITE, weight=700)
    p.pill(X0 + 330, Y0 + 15, 170, 36, "M.P_ST", PST, size=15)
    p.e(X0 + 520, Y0 + 25, 16, 16, fill=DARK, line=WHITE, lw=1, fill_by=("M.P_OVL", [(0, DARK), (1, RED)]))
    p.t(X0 + 542, Y0 + 24, 80, 18, "overload", size=13, color=WHITE)
    p.e(X0 + 630, Y0 + 25, 16, 16, fill=DARK, line=WHITE, lw=1, fill_by=("M.P_HEAT", [(0, DARK), (1, ORANGE)]))
    p.t(X0 + 652, Y0 + 24, 80, 18, "heating", size=13, color=WHITE)
    p.b(X0 + PW - 106, Y0 + 15, 90, 36, "Close", write=("M.OSEL", "0"), size=14)

    L, CW = X0 + 16, 444
    R, RW = X0 + 476, 448
    # departure per weekday (editable)
    y = Y0 + 80
    p.card(L, y, CW, 330, "Departure by weekday")
    for k, day in enumerate(DAYS):
        yy = y + 40 + k * 40
        if k:
            p.r(L + 16, yy - 4, CW - 32, 1, fill=GREY_L)
        p.per_value(L + 18, yy + 6, 100, 18, "M.CLK_DOW", [(k, day)], size=14, weight=700, color=TEAL)
        p.t(L + 18, yy + 6, 100, 18, day, size=14, visible="M.CLK_DOW <> %d" % k)
        nv = "M.P_D%dN" % k
        p.hhmm(L + 122, yy + 2, "M.P_D%dH" % k, "M.P_D%dM" % k, 18, visible="NOT %s" % nv)
        p.t(L + 122, yy + 6, 80, 18, "none", size=14, color=FAINT, visible=nv)
        for j, (lab, cmd) in enumerate([("- 15", 2), ("+ 15", 1), ("none", 3)]):
            p.b(L + 222 + j * 70, yy, 64, 30, lab, write=("M.P_DCMD", str(k * 10 + cmd)), size=13)
    # one-off (editable)
    y = Y0 + 422
    p.card(L, y, CW, 126, "Leaving at (one-off)")
    p.hhmm(L + 18, y + 38, "M.P_OOH", "M.P_OOM", 26, visible="NOT M.P_OON")
    p.t(L + 110, y + 48, 120, 18, "tomorrow", size=13, color=DIM, visible="(NOT M.P_OON) AND M.P_OOTOM")
    p.t(L + 110, y + 48, 120, 18, "today", size=13, color=DIM, visible="(NOT M.P_OON) AND NOT M.P_OOTOM")
    p.t(L + 18, y + 44, 220, 22, "none", size=18, color=FAINT, visible="M.P_OON")
    for j, (lab, cmd, bw) in enumerate([("- 15", 2, 64), ("+ 15", 1, 64), ("Clear", 3, 80), ("Now + 1 h", 4, 108)]):
        bx = L + 18 + [0, 70, 140, 226][j]
        p.b(bx, y + 80, bw, 32, lab, write=("M.P_OCMD", str(cmd)), size=13)
    # now
    y = Y0 + 80
    p.card(R, y, RW, 196, "Now")
    p.t(R + 18, y + 36, 120, 16, "heating from", size=11, color=DIM)
    p.hhmm(R + 18, y + 52, "M.P_ONH", "M.P_ONM", 24, visible="NOT M.P_DEPN")
    p.t(R + 18, y + 58, 120, 20, "-", size=16, color=FAINT, visible="M.P_DEPN")
    p.t(R + 160, y + 36, 120, 16, "departure", size=11, color=DIM)
    p.hhmm(R + 160, y + 52, "M.P_DEPH", "M.P_DEPM", 24, visible="NOT M.P_DEPN")
    p.t(R + 160, y + 58, 120, 20, "none", size=16, color=FAINT, visible="M.P_DEPN")
    p.cell(R + 300, y + 36, 130, "in", "M.P_TODEP", "min", fmt="fixed0", size=24, visible="M.P_TODEP >= 0")
    p.cell(R + 18, y + 104, 120, "lead time", "M.P_LEAD", "h", size=20)
    p.cell(R + 160, y + 104, 120, "power", "M.P_KW", "kW", fmt="fixed2", size=20)
    p.cell(R + 300, y + 104, 130, "current", "M.P_I", "A", size=20, visible="M.P_METER = 1")
    p.t(R + 300, y + 104, 130, 16, "current", size=11, color=DIM, visible="M.P_METER <> 1")
    p.t(R + 300, y + 126, 130, 18, "no current meter", size=13, color=FAINT, visible="M.P_METER <> 1")
    p.t(R + 18, y + 166, RW - 36, 16, "estimated from the on-time (no meter)", size=11, color=DIM,
        visible="M.P_METER = 0")
    p.t(R + 18, y + 166, RW - 36, 16, "forced on: runs until forced off or max on-time", size=11, weight=700,
        color=PURPLE, visible="M.P_MAN")
    # energy
    y = Y0 + 288
    p.card(R, y, RW, 104, "Energy")
    p.cell(R + 18, y + 34, 160, "this month", "M.P_ETHIS", "kWh", size=24)
    p.cell(R + 196, y + 34, 140, "last month", "M.P_ELAST", "kWh", size=20)
    p.r(R + 352, y + 52, 80, 24, fill=AMBER, radius=12, visible="M.P_EST")
    p.t(R + 352, y + 55, 80, 18, "estimated", size=12, weight=700, color=WHITE, align="Center", visible="M.P_EST")
    # cabin heater allowance
    y = Y0 + 404
    p.card(R, y, RW, 144, "Cabin heater socket")
    hc = "M.P_HASCAB"
    p.lamp(R + 18, y + 42, 16, "M.P_CABEN", on=OK, visible=hc)
    p.t(R + 42, y + 40, 260, 20, "allowance on", size=15, weight=700, visible="%s AND M.P_CABEN" % hc)
    p.t(R + 42, y + 40, 260, 20, "allowance off", size=15, weight=700, color=DIM, visible="%s AND NOT M.P_CABEN" % hc)
    p.t(R + 18, y + 70, RW - 36, 16, "on in the last minutes before the departure, below 0 °C", size=11, color=DIM,
        visible=hc)
    p.lamp(R + 300, y + 42, 16, "M.P_CAB", on=ORANGE, visible=hc)
    p.t(R + 322, y + 40, 100, 20, "socket on", size=13, visible=hc)
    p.b(R + 18, y + 96, 200, 34, "Allowance on / off", write=("M.P_CMD", "4"), size=13, visible=hc)
    p.t(R + 18, y + 40, 360, 20, "no cabin socket at this place", size=14, color=FAINT, visible="NOT %s" % hc)
    # notes, alarms and commands
    y = Y0 + 560
    p.card(L, y, PW - 32, 136, "Notes, alarms and commands")
    for k, (lab, var, col) in enumerate([("overload trip", "M.P_OVL", RED), ("no load", "M.P_NOLOAD", AMBER),
                                         ("max on-time reached", "M.P_MAXN", AMBER)]):
        lx = L + 18 + k * 160
        p.lamp(lx, y + 42, 16, var, on=col)
        p.t(lx + 22, y + 40, 136, 20, lab, size=13)
    p.lamp(L + 498, y + 42, 16, "M.P_EN", on=OK, off=RED)
    p.t(L + 520, y + 40, 120, 20, "in service", size=13, visible="M.P_EN")
    p.t(L + 520, y + 40, 120, 20, "out of service", size=13, weight=700, color=RED, visible="NOT M.P_EN")
    p.lamp(L + 660, y + 42, 16, "M.P_PLUG", on=TEAL)
    p.t(L + 682, y + 40, 120, 20, "car plugged", size=13)
    for j, (lab, cmd) in enumerate([("Forced on", 1), ("Forced off", 2), ("Reset trip", 3), ("In / out of service", 5)]):
        bw = 190 if cmd == 5 else 140
        bx = L + 18 + j * 150
        p.b(bx, y + 80, bw, 38, lab, write=("M.P_CMD", str(cmd)), size=14)
    p.gate = None


# ===================================================================================== page 2: bookings
def calendar(p, x, y, w, title, ndays, slots, cell_w, first_idx, prefix, live):
    """week calendar: a column per day, a row per slot; cells coloured by stair, letter + number, click selects"""
    p.card(x, y, w, 320, title)
    lx, cx0 = x + 18, x + 84
    for d in range(ndays):
        hx = cx0 + d * (cell_w + 4)
        p.r(hx, y + 36, cell_w, 22, fill=TEAL, radius=4, visible="M.CLK_DOW = %d" % d)
        p.t(hx, y + 38, cell_w, 18, DSH[d], size=12, weight=700, color=WHITE, align="Center",
            visible="M.CLK_DOW = %d" % d)
        p.t(hx, y + 38, cell_w, 18, DSH[d], size=12, weight=700, color=DIM, align="Center",
            visible="M.CLK_DOW <> %d" % d)
    for j, (lab, _) in enumerate(slots):
        p.t(lx, y + 78 + j * 50, 64, 18, lab, size=12, color=DIM)
    for d in range(ndays):
        for j, (_, key) in enumerate(slots):
            i = first_idx + d * len(slots) + j
            c = "M.%s_%d_%d" % (prefix, d, key)
            bx, by, bh = cx0 + d * (cell_w + 4), y + 64 + j * 50, 46
            p.r(bx, by, cell_w, bh, fill=GREY_L, radius=6, fill_by=(c + "S", [(0, GREY_L)] + [(n, col) for n, _, col in STAIRS]))
            p.apt(bx + cell_w / 2.0 - 16, by + 12, c + "S", c + "N", size=15, color=SLATE)
            p.r(bx, by, cell_w, bh, fill=NONE, line=TEAL, lw=3, radius=6, visible=live % (d, key))
            p.r(bx + 3, by + 3, cell_w - 6, bh - 6, fill=NONE, line=INK, lw=2, radius=4, visible="M.BSEL = %d" % i)
            p.click(bx, by, cell_w, bh, write=("M.BSEL", str(i)))


def page_booking():
    p = P("Booking")
    topbar(p, "Booking")
    calendar(p, 16, 66, 532, "Sauna · 1 h slots", 6, [("%02d:00" % h, h) for h in SAUNA_H], 70, 1, "SB",
             "M.CLK_DOW = %d AND M.CLK_H = %d")
    calendar(p, 560, 66, 704, "Laundry · 3 h slots", 7, [("%02d-%02d" % (h, h + LA["slot_len_h"]), j)
                                                         for j, h in enumerate(LA_H)], 84, 31, "LB",
             "M.CLK_DOW = %d AND M.LA_SLOT = %d")
    # edit bar
    y = 396
    p.card(16, y, 1248, 62)
    p.t(34, y + 10, 90, 14, "SELECTED", size=10, weight=700, color=DIM)
    names = ["Sauna %s %02d:00" % (DSH[d], h) for d in range(6) for h in SAUNA_H] + \
            ["Laundry %s %02d:00" % (DSH[d], h) for d in range(7) for h in LA_H]
    p.per_value(34, y + 28, 200, 20, "M.BSEL", list(enumerate(names, 1)), size=15, weight=700)
    p.t(34, y + 28, 300, 20, "click a cell to edit it", size=14, color=FAINT, visible="M.BSEL = 0")
    sel = "M.BSEL > 0"
    p.apt(240, y + 24, "M.BSELS", "M.BSELN", size=22, visible=sel)
    p.t(240, y + 30, 70, 20, "empty", size=14, color=FAINT, visible="(M.BSEL > 0) AND (M.BSELS = 0)")
    bx = 330
    for n, letter, _ in STAIRS:
        p.b(bx, y + 12, 44, 38, letter, write=("M.BCMD", str(n)), size=16, visible=sel)
        bx += 50
    bx += 14
    for n in range(1, 10):
        p.b(bx, y + 12, 40, 38, str(n), write=("M.BCMD", str(10 + n)), size=16, visible=sel)
        bx += 46
    bx += 14
    p.b(bx, y + 12, 90, 38, "Clear", write=("M.BCMD", "99"), size=14, visible=sel)
    p.b(bx + 100, y + 12, 90, 38, "Done", write=("M.BSEL", "0"), size=14, visible=sel)
    p.t(bx + 200, y + 14, 1264 - bx - 216, 16, "letter = stair,", size=11, color=DIM, visible=sel)
    p.t(bx + 200, y + 32, 1264 - bx - 216, 16, "number = flat", size=11, color=DIM, visible=sel)

    # sauna card
    y = 470
    p.card(16, y, 532, 320, "Sauna")
    p.t(34, y + 34, 100, 16, "room", size=11, color=DIM)
    p.v(26, y + 48, 100, 44, "M.SA_T", size=36)
    p.t(130, y + 64, 30, 22, "°C", size=16, color=DIM)
    p.t(170, y + 34, 60, 16, "set", size=11, color=DIM)
    p.v(160, y + 52, 50, 28, "M.SA_SET", fmt="fixed0", size=20)
    p.t(212, y + 58, 26, 18, "°C", size=13, color=DIM)
    p.pill(34, y + 102, 168, 30, "M.SA_STEP", SA_ST, size=13)
    p.v(208, y + 106, 56, 20, "M.SA_STEPS", fmt="fixed0", size=14)
    p.t(268, y + 108, 20, 16, "s", size=11, color=DIM)
    p.t(34, y + 144, 110, 16, "timed start", size=11, color=DIM)
    p.hhmm(34, y + 160, "M.SA_STH", "M.SA_STM", 18, visible="M.SA_STH >= 0")
    p.t(34, y + 164, 120, 18, "none today", size=13, color=FAINT, visible="M.SA_STH < 0")
    p.t(150, y + 144, 110, 16, "apartment now", size=11, color=DIM)
    p.apt(150, y + 162, "M.SA_APTS", "M.SA_APTN", size=18, visible="M.SA_APTS > 0")
    p.t(150, y + 164, 110, 18, "free", size=13, color=FAINT, visible="M.SA_APTS = 0")
    for k, (lab, var, col) in enumerate([("door open", "M.SA_DOOR", AMBER), ("heater on", "M.SA_HEAT", ORANGE),
                                         ("trip", "M.SA_ALM", RED)]):
        p.lamp(34 + k * 92, y + 204, 14, var, on=col)
        p.t(52 + k * 92, y + 202, 74, 18, lab, size=12)
    p.t(34, y + 228, 240, 16, "no start: the door was open", size=11, weight=700, color=PURPLE, visible="M.SA_NOTE")
    p.t(34, y + 228, 240, 16, "trip: over temperature", size=11, weight=700, color=RED,
        visible="M.SA_ALM AND M.SA_CAUSE = 1")
    p.t(34, y + 228, 240, 16, "trip: sensor fault", size=11, weight=700, color=RED,
        visible="M.SA_ALM AND M.SA_CAUSE = 2")
    p.per_value(34, y + 252, 490, 16, "M.SA_STEP", [(n, "next: " + t_) for n, t_ in SA_TR], size=11, color=DIM)
    p.t(34, y + 274, 490, 16, SA_ANY, size=11, color=DIM)
    # heat-up trend, oldest left, 5 min apart; the set value as the dark bar at the left
    tx, ty, th, tw = 300, y + 52, 150, 220
    p.t(tx, y + 34, 220, 16, "last hour, every 5 min", size=11, color=DIM)
    for c in (0, 40, 80, 120):
        yy = ty + th - c * th / 120.0
        p.r(tx + 26, yy, tw - 26, 1, fill=GREY_L)
        p.t(tx - 8, yy - 8, 30, 14, "%d" % c, size=10, color=DIM, align="Right")
    p.r(tx + 28, ty, 6, th, fill=DIM, grow=("M.SA_SET", 0, 120), axis="y")
    bw = (tw - 40) / 13.0
    for k in range(13):
        bx = tx + 40 + (12 - k) * bw
        p.r(bx + 2, ty, bw - 4, th, fill=ORANGE, grow=("M.SA_TR%d" % k, 0, 120), axis="y",
            fill_by=("M.SA_TR%d - M.SA_SET" % k, [(-999, "#FFF2B27E"), (-2, ORANGE)]))
    p.t(tx + 34, ty + th + 4, 60, 14, "-60 min", size=10, color=DIM)
    p.t(tx + tw - 50, ty + th + 4, 50, 14, "now", size=10, color=DIM, align="Right")

    # laundry card
    p.card(560, y, 340, 320, "Laundry")
    p.pill(578, y + 34, 140, 28, "M.LA_STEP", LA_ST, size=13)
    p.v(722, y + 38, 50, 20, "M.LA_STEPS", fmt="fixed0", size=13)
    p.t(776, y + 40, 16, 16, "s", size=11, color=DIM)
    p.t(800, y + 30, 90, 14, "slot of", size=10, color=DIM)
    p.apt(800, y + 44, "M.LA_APTS", "M.LA_APTN", size=16, visible="M.LA_APTS > 0")
    p.t(800, y + 46, 90, 18, "free", size=13, color=FAINT, visible="M.LA_APTS = 0")
    p.t(694, y + 76, 56, 14, "enabled", size=10, color=DIM, align="Center")
    p.t(752, y + 76, 56, 14, "running", size=10, color=DIM, align="Center")
    p.t(812, y + 76, 70, 14, "left, min", size=10, color=DIM, align="Right")
    for k, name in enumerate(MACH, 1):
        yy = y + 94 + (k - 1) * 30
        p.t(578, yy, 116, 18, name, size=13)
        p.lamp(715, yy + 2, 14, "M.LA_EN%d" % k, on=OK)
        p.lamp(773, yy + 2, 14, "M.LA_RUN%d" % k, on=TEAL)
        p.v(812, yy - 1, 70, 20, "M.LA_LEFT%d" % k, fmt="fixed0", size=14, visible="M.LA_RUN%d" % k)
    p.r(578, y + 218, 304, 1, fill=GREY_L)
    p.t(578, y + 228, 100, 16, "in use by", size=11, color=DIM)
    p.apt(680, y + 226, "M.LA_SAPTS", "M.LA_SAPTN", size=14, visible="M.LA_SAPTS > 0")
    p.t(680, y + 228, 60, 16, "-", size=12, color=FAINT, visible="M.LA_SAPTS = 0")
    p.v(740, y + 226, 80, 18, "M.LA_SWH", fmt=None, size=14)
    p.t(824, y + 228, 30, 16, "Wh", size=11, color=DIM)
    p.t(578, y + 254, 100, 16, "last booking", size=11, color=DIM)
    p.apt(680, y + 252, "M.LA_LAPTS", "M.LA_LAPTN", size=14, visible="M.LA_LAPTS > 0")
    p.v(740, y + 252, 80, 18, "M.LA_LWH", fmt=None, size=14)
    p.t(824, y + 254, 30, 16, "Wh", size=11, color=DIM)
    p.per_value(578, y + 284, 310, 16, "M.LA_STEP", [(n, "next: " + t_) for n, t_ in LA_TR_SHORT], size=10,
                color=DIM)

    # drying room card
    p.card(912, y, 352, 320, "Drying room")
    p.pill(930, y + 34, 150, 28, "M.DR_STEP", DR_ST, size=13)
    p.v(1084, y + 38, 60, 20, "M.DR_STEPS", fmt="fixed0", size=13)
    p.t(1148, y + 40, 16, 16, "s", size=11, color=DIM)
    p.t(930, y + 76, 100, 16, "humidity", size=11, color=DIM)
    p.v(918, y + 90, 90, 44, "M.DR_RH", fmt="fixed0", size=36)
    p.t(1012, y + 106, 40, 20, "% RH", size=14, color=DIM)
    bx, by, bw = 930, y + 146, 316
    p.r(bx, by, bw, 12, fill=GREY_L, radius=6)
    p.r(bx, by, bw, 12, fill=BLUE, radius=6, grow=("M.DR_RH", 0, 100))
    for val, lab in ((DR["rh_off"], "off"), (DR["rh_on"], "on")):
        mx = bx + bw * val / 100.0
        p.r(mx - 1, by - 4, 2, 20, fill=INK)
    p.t(bx + bw * DR["rh_off"] / 100.0 - 64, by + 18, 60, 14, "off %d" % DR["rh_off"], size=10, color=DIM, align="Right")
    p.t(bx + bw * DR["rh_on"] / 100.0 + 4, by + 18, 60, 14, "on %d" % DR["rh_on"], size=10, color=DIM)
    p.t(bx, by + 18, 20, 14, "0", size=10, color=DIM)
    p.t(bx + bw - 30, by + 18, 30, 14, "100", size=10, color=DIM, align="Right")
    p.lamp(930, y + 200, 16, "M.DR_FAN", on=TEAL)
    p.t(952, y + 198, 80, 20, "fan", size=13)
    p.lamp(1060, y + 200, 16, "M.DR_HEAT", on=ORANGE)
    p.t(1082, y + 198, 80, 20, "heater", size=13)
    p.t(930, y + 230, 316, 16, "humid", size=12, weight=700, color=BLUE, visible="M.DR_HUMID")
    p.per_value(930, y + 256, 316, 16, "M.DR_STEP", [(n, t_) for n, t_ in DR_TR_SHORT], size=10, color=DIM)
    p.t(930, y + 274, 316, 16, "heater held back by the budget", size=10, weight=700, color=AMBER,
        visible="M.ST_L >= 3")
    return p


# ====================================================================================== page 3: sequences
SN_TR = [(0, "melting when the slab is below %g °C and wet; hold if enabled; blocked below %g °C outdoor; fallback on a "
             "sensor fault" % (SN["on_c"], SN["cut_lo_c"])),
         (1, "melting when the slab is below %g °C and wet; idle when the hold is off, the price is expensive or "
             "outdoor is above %g °C" % (SN["on_c"], SN["hold_max_c"])),
         (2, "after-run when the moisture sensor goes dry (blocked / fallback as from idle)"),
         (3, "melting when wet again; idle after %d min dry" % SN["after_min"]),
         (4, "idle when the outdoor temperature rises above %g °C" % SN["cut_hi_c"]),
         (5, "idle when both sensors are good again (runs on outdoor temperature and the snowfall input)")]
SA_TR = [(0, "pre-heat at the timed start (slot - %d min); no start (door) if the door is open" % SA["heatup_min"]),
         (1, "in slot at the slot start; idle if the booking is removed"),
         (2, "idle at the end of the booked slots"),
         (3, "idle at the end of the booked slots"),
         (4, "idle after a reset, once below %d °C and the sensor is good" % SA["trip_c"]),
         (5, "idle at the end of the booked slots")]
SA_ANY = "any step: trip above %d °C or on a sensor fault; max on-time %g h" % (SA["trip_c"], SA["max_h"])
LA_TR = [(0, "slot booked when a booked slot begins"),
         (1, "enabled when the slot's apartment shows its tag; wrong tag on another tag; idle at the slot end"),
         (2, "finishing at the slot end while a machine runs, else idle"),
         (3, "idle when the last machine stops, at most %d min past the slot end" % LA["finish_min"]),
         (4, "enabled when the right tag is shown; idle at the slot end")]
LA_TR_SHORT = [(0, "slot booked when a booked slot begins"), (1, "enabled when the right tag is shown"),
               (2, "finishing (or idle) at the slot end"), (3, "idle when the last machine stops"),
               (4, "enabled when the right tag is shown")]
DR_TR = [(0, "slot when a booked laundry slot begins"),
         (1, "run-on when the slot ends"),
         (2, "drying after %d min of run-on" % DR["run_on_min"]),
         (3, "idle below %g %% RH or %g h after the slot; held while the price is expensive" % (DR["rh_off"], DR["max_h"])),
         (4, "drying when the price is no longer expensive or after %d min; idle when dry" % DR["price_hold_min"])]
DR_TR_SHORT = [(0, "next: slot when a laundry slot begins"), (1, "next: run-on when the slot ends"),
               (2, "next: drying after %d min" % DR["run_on_min"]),
               (3, "next: idle below %g %% RH or after %g h" % (DR["rh_off"], DR["max_h"])),
               (4, "next: drying when the price drops (at most %d min)" % DR["price_hold_min"])]
G_TR = [(0, "up at once when gas, the minimum air change (%d-%d h, %d min each hour) or a sensor fault asks"
            % (GS["air_from_h"], GS["air_to_h"], GS["air_min"])),
        (1, "stage 2 at CO >= %g ppm, NO2 >= %g ppm or a sensor fault; off after %d s when gas < %g x threshold"
            % (GS["co2"], GS["no2"], GS["min_stage_s"], GS["down"])),
        (2, "down to stage 1 after %d s when gas < %g x the stage 2 threshold and the sensors are good"
            % (GS["min_stage_s"], GS["down"]))]
ST_TR = "shed the next step after %d s over P_max; restore the top step when it fits below P_max - %g kW for %d s, " \
        "after %d s off" % (SI["shed_s"], SI["margin_kw"], SI["restore_s"], SI["min_off_s"])


def chain(p, y, title, var, steps, trans, time_var=None, unit="s", extra=None, ladder=False):
    """a row: the chain's name and step time at the left, a chip per step, the active step's transition below"""
    p.card(16, y, 1248, 80)
    p.t(34, y + 10, 220, 18, title, size=13, weight=700)
    if time_var:
        p.v(26, y + 32, 90, 26, time_var, fmt="fixed0", size=20)
        p.t(120, y + 40, 136, 16, unit if " " in unit else "%s in the step" % unit, size=11, color=DIM)
    if extra:
        extra(y)
    x0, x1 = 268, 1248
    n = len(steps)
    gap = 10
    cw = min(170, (x1 - x0 - gap * (n - 1)) / float(n))
    for k, (val, word) in enumerate(steps):
        cx = x0 + k * (cw + gap)
        on = ("%s >= %d" % (var, val) if val else "%s = 0" % var) if ladder else "%s = %d" % (var, val)
        p.r(cx, y + 10, cw, 32, fill=GREY_L, line=LINE, lw=1, radius=16)
        p.r(cx, y + 10, cw, 32, fill=TEAL if not ladder or not val else AMBER, radius=16, visible=on)
        if ladder and val:
            p.r(cx, y + 10, cw, 32, fill=RED, radius=16, visible="%s = %d" % (var, val))
        lab = "%d  %s" % (val, word)
        p.t(cx, y + 17, cw, 18, lab, size=12, weight=700, color=WHITE, align="Center", visible=on)
        p.t(cx, y + 17, cw, 18, lab, size=12, color=DIM, align="Center", visible="NOT (%s)" % on)
        if k < n - 1:
            p.pg([(cx + cw + 2, y + 21), (cx + cw + 8, y + 26), (cx + cw + 2, y + 31)], fill=FAINT, lw=0)
    if isinstance(trans, str):
        p.t(x0, y + 52, x1 - x0, 18, trans, size=12, color=INK)
    else:
        p.per_value(x0, y + 52, x1 - x0, 18, var, [(n_, "next: " + t_) for n_, t_ in trans], size=12, color=INK)


def page_seq():
    p = P("Sequences")
    topbar(p, "Sequences")
    y, step = 64, 90
    snow = [(n, w_) for n, w_, _ in SNS]

    def snow_extra(z):
        def f(yy):
            p.t(34, yy + 60, 80, 14, "after-run left", size=10, color=DIM, visible="M.SN_%s_STEP = 3" % z)
            p.v(110, yy + 58, 50, 16, "M.SN_%s_AFTER" % z, fmt="fixed0", size=11, visible="M.SN_%s_STEP = 3" % z)
            p.t(164, yy + 60, 30, 14, "min", size=10, color=DIM, visible="M.SN_%s_STEP = 3" % z)
        return f

    chain(p, y, "Snow melting · ramp", "M.SN_RAMP_STEP", snow, SN_TR, "M.SN_RAMP_STEPS", extra=snow_extra("RAMP"))
    chain(p, y + step, "Snow melting · entrance", "M.SN_ENTR_STEP", snow, SN_TR, "M.SN_ENTR_STEPS",
          extra=snow_extra("ENTR"))
    chain(p, y + 2 * step, "Sauna", "M.SA_STEP", [(n, w_) for n, w_, _ in SA_ST], SA_TR, "M.SA_STEPS")
    chain(p, y + 3 * step, "Laundry", "M.LA_STEP", [(n, w_) for n, w_, _ in LA_ST], LA_TR, "M.LA_STEPS")
    chain(p, y + 4 * step, "Drying room", "M.DR_STEP", [(n, w_) for n, w_, _ in DR_ST], DR_TR, "M.DR_STEPS")
    for k, z in enumerate(("Z1", "Z2")):
        def why(yy, z=z):
            p.t(34, yy + 60, 40, 14, "why", size=10, color=DIM)
            p.per_value(64, yy + 60, 190, 14, "M.%s_WHY" % z, WHY, size=10, weight=700, color=DIM)
        chain(p, y + (5 + k) * step, "Garage fan · zone %s" % z[1], "M.%s_STG" % z,
              [(0, "off"), (1, "stage 1 · 50 %"), (2, "stage 2 · 100 %")], G_TR, "M.%s_STGS" % z, extra=why)

    def lad(yy):
        p.t(34, yy + 60, 40, 14, "over", size=10, color=DIM)
        p.v(62, yy + 58, 40, 16, "M.ST_OVERS", fmt="fixed0", size=11)
        p.t(106, yy + 60, 30, 14, "s", size=10, color=DIM)
        p.t(128, yy + 60, 40, 14, "fits", size=10, color=DIM)
        p.v(150, yy + 58, 40, 16, "M.ST_FITS", fmt="fixed0", size=11)
        p.t(194, yy + 60, 30, 14, "s", size=10, color=DIM)
    chain(p, y + 7 * step, "Site budget ladder", "M.ST_L", [(0, "none shed")] + list(enumerate(LADDER, 1)),
          ST_TR, "M.ST_STEPS", unit="s since the last change", extra=lad, ladder=True)
    return p


def pages():
    return [page_site(), page_booking(), page_seq()]
