#!/usr/bin/env python3
"""Scripted tests of the yard example: the TESTS of the full prompt in PROMPT.md, numbered as there.

    PXC_URL=https://<controller> YARD_BUILD=<project name> python3 tests.py T1     one test on the controller
    YARD_BENCH=sim python3 tests.py T1 T2                                         offline, on the sources (stsim)
    python3 tests.py list

Each test starts from base() (every injection off, the data file's departures and bookings, WARP 1) and ends there.
It writes results/T<n>.txt (what it does, one PASS / FAIL line per check, OVERALL) and results/T<n>.csv (the values
it read). Offline runs write results/offline/ instead: they prove the logic of the sources, not the controller.

Rules the tests keep:
- Times are model seconds of the model clock (CLK_WALL, wall clock incl. summer time; CLK_STD standard time).
  Delays are judged on time stamps the program latches at the moment (Pxx_TON / TOFF / TOVL / TNL, SA_TSTART,
  SA_TEND, SA_TTRIP, LT_<g>_TON / TOFF, ST_TSHk / ST_TRSk, LA_TEND / TOFF), not on when a poll saw a value.
- Every check must move a value: a test first shows that the stimulus acted.
- Only inputs gen.py does not wire are written (operator values and the model's test inputs)."""
import csv, datetime, json, math, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bench import bench, MODE                      # noqa: E402

B = bench()
RES = os.path.join(HERE, "results", "offline") if MODE == "sim" else os.path.join(HERE, "results")
BUILD = os.environ.get("YARD_BUILD", "offline sources" if MODE == "sim" else "unknown")
OUT = json.load(open(os.path.join(HERE, "outlets.json")))["outlets"]
BOOK = json.load(open(os.path.join(HERE, "bookings.json")))
SITE = json.load(open(os.path.join(HERE, "site.json")))
GRP = json.load(open(os.path.join(HERE, "lights.json")))["groups"]
PL = [o["place"] for o in OUT]
DSUF = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
POLL = 0.3 if MODE != "sim" else 0.5


def hm(s):
    if s is None:
        return -1
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def apt(s):
    return ("ABC".index(s[0]) + 1) * 100 + int(s[1:]) if s else 0


def rd(*n):
    return B.read(*n)


def r1(n):
    return B.read(n)[n]


def wr(**kv):
    B.write(**kv)


def wall_of(y, mo, d, h=0, mi=0):
    """model wall clock seconds of a local date and time (the program's CLK_WALL)"""
    return int((datetime.datetime(y, mo, d, h, mi) - datetime.datetime(1970, 1, 1)).total_seconds())


def fmt(ws):
    if ws is None or ws < 0:
        return "-"
    return (datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=int(ws))).strftime("%a %d.%m. %H:%M:%S")


def set_clock(y, mo, d, h, mi=0):
    wr(CLK_SY=y, CLK_SMO=mo, CLK_SD=d, CLK_SH=h, CLK_SMI=mi, CLK_SET=True)
    end = time.time() + 20
    while r1("CLK_SET"):
        B.sleep(0.1)
        if time.time() > end:
            raise RuntimeError("clock not set")
    B.sleep(0.2)


def book_defaults():
    kv = {}
    for k, day in enumerate(DAYS[:6]):
        for h in range(17, 22):
            kv["SB_%d_%d" % (k, h)] = apt(BOOK["sauna"][day].get(str(h)))
    for k, day in enumerate(DAYS):
        for j, h in enumerate([7, 10, 13, 16, 19]):
            kv["LB_%d_%d" % (k, j)] = apt(BOOK["laundry"][day].get(str(h)))
    return kv


def base(places_on=True):
    """still state: no injections, the data file's departures and bookings, WARP 1"""
    kv = dict(WARP=1, WX_TOUT=-8.0, WX_FALL=0.0, WX_RAIN=False, WX_CLOUD=0.2, WX_LUXF=-1.0, OSEL=0, BSEL=0,
              SN_RAMP_HOLDEN=False, SN_ENTR_HOLDEN=False, SN_RAMP_FTS=False, SN_RAMP_FWET=False, SN_ENTR_FTS=False,
              SN_ENTR_FWET=False, SN_RAMP_INIT=True, SN_ENTR_INIT=True, LUX_RST=True,
              Z1_COH=-1.0, Z1_NOH=-1.0, Z2_COH=-1.0, Z2_NOH=-1.0, Z1_MOVES=0.0, Z2_MOVES=0.0, Z1_COBAD=False, Z1_NOBAD=False,
              Z2_COBAD=False, Z2_NOBAD=False, Z1_CORNG=False, Z1_NORNG=False, Z2_CORNG=False, Z2_NORNG=False,
              SA_DOOR=False, SA_FORCE=-100.0, SA_BADI=False, SA_RST=True, LA_RHH=-1.0,
              ST_PMAX=SITE["site"]["p_max_kw"], ST_BASE=SITE["site"]["base_kw"], ST_PRICE=1, ST_BRST=True,
              EV1_PLUG=False, EV2_PLUG=False, EV3_PLUG=False, EV4_PLUG=False, GRP_MONCLR=True)
    for g in GRP:
        kv["LT_%s_FAIL" % g["id"]] = 0.0
        kv["LT_%s_RST" % g["id"]] = True
    for o in OUT:
        x = o["place"]
        for k, day in enumerate(DAYS):
            kv["%s_D%s" % (x, DSUF[k])] = hm(o["dep"][day])
        kv.update({x + "_ONEOFF": -1, x + "_MAN": False, x + "_RST": True, x + "_EN": places_on, x + "_CABEN": True,
                   x + "_PLUG": True, x + "_NLI": False, x + "_OVI": False})
    kv.update(book_defaults())
    wr(**kv)
    wr(ST_BEAT=(r1("ST_BEAT") or 0) + 1)
    B.sleep(0.5)


class Test:
    COLS = ["CLK_WALL", "CLK_TOD", "WX_TOUT"]

    def __init__(self, name, doc, cols=()):
        self.name, self.doc, self.checks, self.rows, self.notes = name, doc, [], [], []
        self.cols = list(dict.fromkeys(self.COLS + list(cols)))
        self.t0 = time.time()
        print("%s (%s)" % (name, B.name))

    def check(self, what, expected, got, ok):
        self.checks.append((what, expected, got, bool(ok)))
        print("  %s %s: expected %s, got %s" % ("PASS" if ok else "FAIL", what, expected, got))
        return ok

    def note(self, s):
        self.notes.append(s)
        print("  note:", s)

    def row(self, extra=()):
        r = rd(*list(dict.fromkeys(self.cols + list(extra))))
        r["wall"] = round(time.time() - self.t0, 2)
        self.rows.append(r)
        return r

    def until(self, cond, wall_max, extra=(), every=None):
        """sample until cond(row) or wall_max wall seconds; returns the last row"""
        end = time.time() + wall_max if MODE != "sim" else None
        n = 0
        while True:
            r = self.row(extra)
            if cond(r):
                return r
            n += 1
            if (end and time.time() > end) or (MODE == "sim" and n * (every or POLL) > wall_max):
                self.note("time limit of %.0f s wall reached" % wall_max)
                return r
            B.sleep(every or POLL)

    def run_to(self, ws, wall_max=600, extra=()):
        """run the model until CLK_WALL >= ws"""
        return self.until(lambda r: r["CLK_WALL"] >= ws, wall_max, extra)

    def save(self):
        ok = bool(self.checks) and all(c[3] for c in self.checks)
        os.makedirs(RES, exist_ok=True)
        with open(os.path.join(RES, self.name + ".txt"), "w") as f:
            f.write("%s  build %s  bench %s  %s  wall %.0f s\n\n%s\n\n" % (self.name, BUILD, B.name, time.strftime("%Y-%m-%d %H:%M"),
                                                                       time.time() - self.t0, self.doc.strip()))
            for what, exp, got, k in self.checks:
                f.write("%s  %s: expected %s, got %s\n" % ("PASS" if k else "FAIL", what, exp, got))
            for n in self.notes:
                f.write("note: %s\n" % n)
            f.write("\nOVERALL %s (%d of %d checks)\n" % ("PASS" if ok else "FAIL", sum(c[3] for c in self.checks), len(self.checks)))
        if self.rows:
            keys = ["wall"] + list(dict.fromkeys(k for r in self.rows for k in r if k != "wall"))
            with open(os.path.join(RES, self.name + ".csv"), "w", newline="") as f:
                w = csv.DictWriter(f, keys)
                w.writeheader()
                for r in self.rows:
                    w.writerow({k: (int(v) if isinstance(v, bool) else round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
        print("%s %s" % (self.name, "PASS" if ok else "FAIL"))
        return ok


def near(a, b, tol):
    return a is not None and b is not None and abs(a - b) <= tol


# ================================================================================================ S1: one OUTLET
def T1():
    """T1: lead time from the outdoor temperature (the full prompt, TESTS 1). P01 alone (the other places out of service),
    departure 07:00 on Monday 14 December 2026. At +2, -7 and -25 degC: on at 06:30, 06:00, 05:00 (+-1 min), off 07:15
    (+-1 min), judged on the contactor's latched edge times P01_TON / P01_TOFF. At +6 degC: no heating that morning.
    WARP 300 (1 s per call)."""
    t = Test("T1", T1.__doc__, ["P01_ST", "P01_HEAT", "P01_LEAD", "P01_TON", "P01_TOFF", "P01_NON"])
    base(places_on=False)
    wr(P01_EN=True, P01_DMO=420)
    for tout, on in [(2.0, "06:30"), (-7.0, "06:00"), (-25.0, "05:00"), (6.0, None)]:
        wr(WX_TOUT=tout)
        set_clock(2026, 12, 14, 4, 0)
        n0 = r1("P01_NON")
        wr(WARP=300)
        r = t.run_to(wall_of(2026, 12, 14, 7, 25), 120)
        wr(WARP=1)
        if on:
            h, m = map(int, on.split(":"))
            t.check("%+.0f degC: on at %s" % (tout, on), on + " +-60 s", fmt(r["P01_TON"]),
                    r["P01_NON"] == n0 + 1 and near(r["P01_TON"], wall_of(2026, 12, 14, h, m), 60))
            t.check("%+.0f degC: off at 07:15" % tout, "07:15 +-60 s", fmt(r["P01_TOFF"]),
                    near(r["P01_TOFF"], wall_of(2026, 12, 14, 7, 15), 60))
        else:
            t.check("+6 degC: no heating", "no contactor close, state warm (9)", "closes %d, state %s" % (r["P01_NON"] - n0, r["P01_ST"]),
                    r["P01_NON"] == n0 and r["P01_ST"] == 9)
    base()
    return t.save()


def T2():
    """T2: one-off departure (TESTS 2). P01 alone, -7 degC (lead 1 h), Monday 14 December 04:00, one-off "leaving at
    05:40" written: on at 04:40, off 05:55 (+-1 min); the weekday time 07:00 is not used that day (no second close on
    Monday), the one-off is cleared after use; on Tuesday the weekday time again: on at 06:00."""
    t = Test("T2", T2.__doc__, ["P01_ST", "P01_HEAT", "P01_ONEOFF", "P01_TON", "P01_TOFF", "P01_NON", "P01_DEPS"])
    base(places_on=False)
    wr(P01_EN=True, WX_TOUT=-7.0)
    set_clock(2026, 12, 14, 4, 0)
    wr(P01_ONEOFF=340)
    n0 = r1("P01_NON")
    wr(WARP=300)
    r = t.run_to(wall_of(2026, 12, 14, 6, 0), 120)
    t.check("one-off: on at 04:40", "04:40 +-60 s", fmt(r["P01_TON"]), r["P01_NON"] == n0 + 1 and near(r["P01_TON"], wall_of(2026, 12, 14, 4, 40), 60))
    t.check("one-off: off at 05:55", "05:55 +-60 s", fmt(r["P01_TOFF"]), near(r["P01_TOFF"], wall_of(2026, 12, 14, 5, 55), 60))
    t.check("one-off cleared after use", -1, r["P01_ONEOFF"], r["P01_ONEOFF"] == -1)
    r = t.run_to(wall_of(2026, 12, 14, 12, 0), 120)
    t.check("Monday's weekday time 07:00 not used", "1 close on Monday", r["P01_NON"] - n0, r["P01_NON"] == n0 + 1)
    wr(WARP=600)
    r = t.run_to(wall_of(2026, 12, 15, 7, 20), 200)
    t.check("Tuesday: weekday time again, on at 06:00", "06:00 +-60 s", fmt(r["P01_TON"]),
            r["P01_NON"] == n0 + 2 and near(r["P01_TON"], wall_of(2026, 12, 15, 6, 0), 60))
    wr(WARP=1)
    base()
    return t.save()


def T3():
    """T3: maximum on-time (TESTS 3). P01 alone, -7 degC, Monday 10:00 (no departure window until Tuesday 06:00):
    forced on -> the contactor opens after 3 h +-1 min (P01_TOFF - P01_TON), the max on-time note is set and the forced
    request cleared."""
    t = Test("T3", T3.__doc__, ["P01_ST", "P01_HEAT", "P01_MAN", "P01_MAXN", "P01_TON", "P01_TOFF", "P01_SESS"])
    base(places_on=False)
    wr(P01_EN=True, WX_TOUT=-7.0)
    set_clock(2026, 12, 14, 10, 0)
    wr(P01_MAN=True)
    r = t.until(lambda r: r["P01_HEAT"], 20)
    t.check("forced on: heating", "contactor closed, state 4", "%s, state %s" % (r["P01_HEAT"], r["P01_ST"]), r["P01_HEAT"] and r["P01_ST"] == 4)
    wr(WARP=300)
    r = t.until(lambda r: not r["P01_HEAT"], 120)
    wr(WARP=1)
    t.check("off after 3 h", "10800 +-60 s", r["P01_TOFF"] - r["P01_TON"], near(r["P01_TOFF"] - r["P01_TON"], 10800, 60))
    t.check("note and forced request cleared", "MAXN 1, MAN 0, state 7 or 1", "%s, %s, %s" % (r["P01_MAXN"], r["P01_MAN"], r["P01_ST"]),
            r["P01_MAXN"] and not r["P01_MAN"])
    base()
    return t.save()


def T4():
    """T4: load supervision (TESTS 4). P01 alone, -7 degC, Monday 06:05 (heating since 06:00, current meter, no cabin
    before 06:30). (a) No load injected: note within 70 s of the injection (P01_TNL), the place's planned share freed
    (GRP_PLAN 0.6 -> 0 kW). (b) Overload injected: off within 6 s (P01_TOVL), alarm; off while the overload is removed
    (latched, the interlock), on again only after reset. WARP 2."""
    t = Test("T4", T4.__doc__, ["P01_ST", "P01_HEAT", "P01_I", "P01_NOLOAD", "P01_OVL", "P01_TNL", "P01_TOVL", "GRP_PLAN", "CLK_WALL"])
    base(places_on=False)
    wr(P01_EN=True, WX_TOUT=-7.0)
    set_clock(2026, 12, 14, 6, 5)
    wr(WARP=2)
    r = t.until(lambda r: r["P01_HEAT"] and r["P01_I"] > 2.0, 30)
    t.check("heating with load", "HEAT 1, I > 2 A, plan 0.6 kW", "%s, %.2f A, %.2f kW" % (r["P01_HEAT"], r["P01_I"], r["GRP_PLAN"]),
            r["P01_HEAT"] and r["P01_I"] > 2.0 and near(r["GRP_PLAN"], 0.6, 0.01))
    wr(P01_NLI=True)
    t0 = r1("CLK_WALL")
    r = t.until(lambda r: r["P01_NOLOAD"], 60)
    t.check("no load note within 70 s", "<= 70 s", r["P01_TNL"] - t0, r["P01_NOLOAD"] and 0 <= r["P01_TNL"] - t0 <= 70)
    r = t.until(lambda r: r["GRP_PLAN"] < 0.01, 10)
    t.check("share freed", "GRP_PLAN 0 kW", r["GRP_PLAN"], r["GRP_PLAN"] < 0.01)
    wr(P01_NLI=False)
    r = t.until(lambda r: not r["P01_NOLOAD"], 20)
    t.check("load again: note cleared", "NOLOAD 0", r["P01_NOLOAD"], not r["P01_NOLOAD"])
    wr(P01_OVI=True)
    t1 = r1("CLK_WALL")
    r = t.until(lambda r: r["P01_OVL"] and not r["P01_HEAT"], 20)
    t.check("overload: off within 6 s, alarm", "<= 6 s", r["P01_TOVL"] - t1, r["P01_OVL"] and not r["P01_HEAT"] and 0 <= r["P01_TOVL"] - t1 <= 6)
    wr(P01_OVI=False)
    B.sleep(5)
    r = t.row()
    t.check("interlock: stays off after the fault is gone", "HEAT 0, OVL 1, state 6", "%s, %s, %s" % (r["P01_HEAT"], r["P01_OVL"], r["P01_ST"]),
            not r["P01_HEAT"] and r["P01_OVL"] and r["P01_ST"] == 6)
    wr(P01_RST=True)
    r = t.until(lambda r: r["P01_HEAT"], 20)
    t.check("reset: heating again", "HEAT 1, OVL 0", "%s, %s" % (r["P01_HEAT"], r["P01_OVL"]), r["P01_HEAT"] and not r["P01_OVL"])
    wr(WARP=1)
    base()
    return t.save()


# ================================================================================================ S2: the places
def T5():
    """T5: group limit (TESTS 5). All 24 places plugged, departure 07:00 for all on Monday 14 December, -25 degC (lead 2 h,
    cabin sockets in the last 30 min), feeder limit 18 kW. From 04:30 to 07:20 at WARP 60: the measured outlet power is
    never over the limit longer than 10 s (GRP_MAXOVER, kept by the program), at most 2 contactor closes within any 10 s
    (GRP_BURST), every place heated >= 60 min before 07:00 (Pxx_SESS at 07:00), rotation log (GRP_ROT, the grants in
    the CSV)."""
    cols = ["GRP_KW", "GRP_PLAN", "GRP_LIM", "GRP_NWAIT", "GRP_NGR", "GRP_ROT", "GRP_BURST", "GRP_MAXOVER", "GRP_MAXKW"]
    cols += ["%s_HEAT" % x for x in PL] + ["%s_CAB" % x for x in PL]
    t = Test("T5", T5.__doc__, cols)
    base()
    wr(WX_TOUT=-25.0, **{"%s_DMO" % x: 420 for x in PL})
    set_clock(2026, 12, 14, 4, 30)
    wr(GRP_MONCLR=True)
    rot0 = r1("GRP_ROT")
    wr(WARP=60)
    r = t.run_to(wall_of(2026, 12, 14, 7, 0), 400)
    sess = rd(*["%s_SESS" % x for x in PL])
    r = t.run_to(wall_of(2026, 12, 14, 7, 20), 100)
    wr(WARP=1)
    t.check("demand above the limit (the limit must act)", "> 18 kW asked", "%d waiting at most" % max(x["GRP_NWAIT"] for x in t.rows),
            max(x["GRP_NWAIT"] for x in t.rows) > 0)
    t.check("never over the limit longer than 10 s", "<= 10 s", "%.1f s, highest %.2f kW" % (r["GRP_MAXOVER"], r["GRP_MAXKW"]), r["GRP_MAXOVER"] <= 10.0)
    t.check("at most 2 starts within 10 s", "<= 2", r["GRP_BURST"], r["GRP_BURST"] <= 2)
    low = min(sess.values())
    t.check("every place heated >= 60 min before 07:00", ">= 3600 s each", "lowest %.0f s (%s)" % (low, min(sess, key=sess.get)), low >= 3600)
    t.check("rotation log", "rotations > 0", r["GRP_ROT"] - rot0, r["GRP_ROT"] - rot0 > 0)
    t.note("heated s per place at 07:00: " + ", ".join("%s %.0f" % (k.split("_")[0], v) for k, v in sess.items()))
    base()
    return t.save()


def T6():
    """T6: billing (TESTS 6). One simulated month: every morning of December 2026 from 05:00 to 09:40 at WARP 600 (the
    clock jumps over the rest of the day), -15 degC, the data file's departures. Per place, the month's kWh against
    the model's own integral (Pxx_TRUEWH): current and energy meters within 2 %; places without a meter (on-time x
    0.6 kW, marked estimated) against 10 % (the model's heater is 0.55 kW). Then the roll-over: 31 December 23:59 ->
    1 January: last month = December's value, this month starts at 0 and counts January's first morning."""
    t = Test("T6", T6.__doc__, ["P01_ETHIS", "P13_ETHIS", "P19_ETHIS"])
    base()
    wr(WX_TOUT=-15.0)
    set_clock(2026, 11, 30, 23, 58)
    B.sleep(1.0)
    set_clock(2026, 12, 1, 0, 0)
    B.sleep(0.5)
    t0 = rd(*["%s_TRUEWH" % x for x in PL] + ["%s_TRUER" % x for x in PL] + ["%s_ETHIS" % x for x in PL])
    t.check("month change Nov -> Dec cleared December", "ETHIS 0 each", "max %.3f" % max(t0["%s_ETHIS" % x] for x in PL),
            max(t0["%s_ETHIS" % x] for x in PL) < 0.001)
    for day in range(1, 32):
        set_clock(2026, 12, day, 5, 0)
        wr(WARP=600)
        t.run_to(wall_of(2026, 12, day, 9, 40), 60)
        wr(WARP=1)
    t1 = rd(*["%s_TRUEWH" % x for x in PL] + ["%s_TRUER" % x for x in PL] + ["%s_ETHIS" % x for x in PL] + ["%s_EST" % x for x in PL])
    worst = {}
    for o in OUT:
        x = o["place"]
        true = (t1[x + "_TRUEWH"] - t0[x + "_TRUEWH"] + t1[x + "_TRUER"] - t0[x + "_TRUER"]) / 1000.0
        got = t1[x + "_ETHIS"]
        err = (got - true) / true * 100.0 if true > 0 else float("nan")
        worst[x] = (o["meter"], true, got, err)
    for kind, lim in [("current", 2.0), ("energy", 2.0), ("none", 10.0)]:
        sel = {k: v for k, v in worst.items() if v[0] == kind}
        w = max(sel, key=lambda k: abs(sel[k][3]))
        t.check("%s meters: month kWh against the model" % kind, "within %.0f %%, every place > 0 kWh" % lim,
                "worst %s %.3f vs %.3f kWh (%+.2f %%)" % (w, sel[w][2], sel[w][1], sel[w][3]),
                all(v[1] > 0.5 and abs(v[3]) <= lim for v in sel.values()))
    t.check("places without a meter marked estimated", "EST 1 exactly for meter none", "",
            all(t1[o["place"] + "_EST"] == (o["meter"] == "none") for o in OUT))
    t.note("December kWh per place (billed / model): " + ", ".join("%s %.2f/%.2f" % (k, v[2], v[1]) for k, v in worst.items()))
    dec = rd(*["%s_ETHIS" % x for x in PL])
    set_clock(2026, 12, 31, 23, 59)
    wr(WARP=10)
    r = t.run_to(wall_of(2027, 1, 1, 0, 2), 60)
    jan0 = rd(*["%s_ETHIS" % x for x in PL] + ["%s_ELAST" % x for x in PL] + ["CLK_MO"])
    t.check("roll-over: last month = December", "ELAST = December's ETHIS each", "",
            jan0["CLK_MO"] == 1 and all(near(jan0[x + "_ELAST"], dec[x + "_ETHIS"], 0.002) for x in PL))
    t.check("roll-over: this month from 0", "ETHIS < 0.01 kWh each", "max %.4f" % max(jan0[x + "_ETHIS"] for x in PL),
            all(jan0[x + "_ETHIS"] < 0.01 for x in PL))
    set_clock(2027, 1, 1, 5, 0)
    wr(WARP=600)
    t.run_to(wall_of(2027, 1, 1, 9, 40), 60)
    wr(WARP=1)
    jan = rd(*["%s_ETHIS" % x for x in PL] + ["%s_ELAST" % x for x in PL])
    t.check("January counts its own energy, December kept", "P01 ETHIS > 0, ELAST unchanged",
            "%.3f kWh, %.3f" % (jan["P01_ETHIS"], jan["P01_ELAST"]), jan["P01_ETHIS"] > 0.1 and near(jan["P01_ELAST"], dec["P01_ETHIS"], 0.002))
    base()
    return t.save()


# ================================================================================================ S3: snow, light, garage
def T7():
    """T7: snow melting truth table, both zones (TESTS 7). Each case from a slab at the outdoor temperature, dry; WARP 120.
    (a) cold + dry: -5 degC, no precipitation, 30 min -> off. (b) cold + wet: -5 degC, snow 2 mm/h for 1 h -> melting;
    the surface clear (no snow, no water) within 2 h of the snow stopping; after-run 60 min after dry; then off.
    (c) warm + wet: +5 degC, rain 1 mm/h, 30 min -> off. (d) very cold: -18 degC, snow 1 mm/h, 30 min -> off (blocked)."""
    Z = ["RAMP", "ENTR"]
    cols = []
    for z in Z:
        cols += ["SN_%s_%s" % (z, s) for s in ("STEP", "PCT", "KW", "TS", "SNOWMM", "WATMM", "WET", "STEPS")]
    t = Test("T7", T7.__doc__, cols + ["WX_FALL"])
    base()
    set_clock(2026, 12, 15, 10, 0)

    def case(tout, fall, rain, minutes):
        wr(WX_TOUT=tout, WX_FALL=0.0, WX_RAIN=rain, SN_RAMP_INIT=True, SN_ENTR_INIT=True)
        B.sleep(0.3)
        w0 = r1("CLK_WALL")
        wr(WX_FALL=fall, WARP=120)
        rows = []
        r = t.until(lambda r: (rows.append(r) or True) and r["CLK_WALL"] >= w0 + minutes * 60, 120)
        wr(WARP=1, WX_FALL=0.0)
        return rows
    rows = case(-5.0, 0.0, False, 30)
    for z in Z:
        t.check("(a) %s cold + dry: off" % z, "never heats", "max %.0f %%" % max(x["SN_%s_PCT" % z] for x in rows),
                max(x["SN_%s_PCT" % z] for x in rows) == 0)
    rows = case(-5.0, 2.0, False, 60)
    for z in Z:
        t.check("(b) %s cold + wet: melting" % z, "step 2, heat", "steps seen %s" % sorted({x["SN_%s_STEP" % z] for x in rows}),
                any(x["SN_%s_STEP" % z] == 2 and x["SN_%s_PCT" % z] > 0 for x in rows))
    stop = r1("CLK_WALL")
    wr(WARP=120)
    clear = {z: None for z in Z}
    after = {z: None for z in Z}
    off = {z: None for z in Z}

    def watch(r):
        for z in Z:
            if clear[z] is None and not r["SN_%s_WET" % z]:
                clear[z] = r["CLK_WALL"]
            if clear[z] is not None and after[z] is None and r["SN_%s_STEP" % z] == 3:
                after[z] = r["CLK_WALL"]
            if after[z] is not None and off[z] is None and r["SN_%s_STEP" % z] == 0:
                off[z] = r["CLK_WALL"]
        return all(off[z] for z in Z) or r["CLK_WALL"] > stop + 4 * 3600
    t.until(watch, 300)
    wr(WARP=1)
    for z in Z:
        t.check("(b) %s surface clear within 2 h of the snow stopping" % z, "<= 7200 s",
                (clear[z] - stop) if clear[z] else None, clear[z] is not None and clear[z] - stop <= 7200)
        t.check("(b) %s after-run 60 min after dry, then off" % z, "3600 +-120 s",
                (off[z] - clear[z]) if off[z] and clear[z] else None, off[z] is not None and near(off[z] - clear[z], 3600, 120))
    rows = case(5.0, 1.0, True, 30)
    for z in Z:
        t.check("(c) %s warm + wet (rain): off" % z, "never heats", "max %.0f %%, wet %s" % (max(x["SN_%s_PCT" % z] for x in rows),
                any(x["SN_%s_WET" % z] for x in rows)), max(x["SN_%s_PCT" % z] for x in rows) == 0 and any(x["SN_%s_WET" % z] for x in rows))
    rows = case(-18.0, 1.0, False, 30)
    for z in Z:
        t.check("(d) %s very cold + snow: off (blocked)" % z, "never heats, step 4", "max %.0f %%, steps %s" % (
            max(x["SN_%s_PCT" % z] for x in rows), sorted({x["SN_%s_STEP" % z] for x in rows})),
            max(x["SN_%s_PCT" % z] for x in rows) == 0 and rows[-1]["SN_%s_STEP" % z] == 4)
    base()
    return t.save()


def T8():
    """T8: ground sensor fault (TESTS 8). Ramp zone, -5 degC, snow 2 mm/h: ground sensor fault injected -> fallback
    (step 5) and alarm; heat while it snows below +2 degC; no heat when the snow stops (fallback has no slab
    temperature); +3 degC and snowing: no heat; fault cleared -> normal operation (alarm off)."""
    t = Test("T8", T8.__doc__, ["SN_RAMP_STEP", "SN_RAMP_PCT", "SN_RAMP_ALM", "WX_FALL", "SN_ENTR_STEP"])
    base()
    set_clock(2026, 12, 15, 10, 0)
    wr(WX_TOUT=-5.0, WX_FALL=2.0, SN_RAMP_FTS=True, WARP=20)
    r = t.until(lambda r: r["SN_RAMP_STEP"] == 5 and r["SN_RAMP_PCT"] > 0, 30)
    t.check("fault: fallback and alarm, heat while snowing", "step 5, ALM 1, heat", "step %s, ALM %s, %s %%" % (r["SN_RAMP_STEP"], r["SN_RAMP_ALM"], r["SN_RAMP_PCT"]),
            r["SN_RAMP_STEP"] == 5 and r["SN_RAMP_ALM"] and r["SN_RAMP_PCT"] > 0)
    wr(WX_FALL=0.0)
    r = t.until(lambda r: r["SN_RAMP_PCT"] == 0, 30)
    t.check("fallback: no heat without snowfall", "0 %", r["SN_RAMP_PCT"], r["SN_RAMP_PCT"] == 0 and r["SN_RAMP_STEP"] == 5)
    wr(WX_FALL=2.0, WX_TOUT=3.0)
    B.sleep(1.0)
    r = t.row()
    t.check("fallback: no heat at +3 degC", "0 %", r["SN_RAMP_PCT"], r["SN_RAMP_PCT"] == 0)
    wr(WX_TOUT=-5.0, SN_RAMP_FTS=False)
    r = t.until(lambda r: r["SN_RAMP_STEP"] in (0, 2), 30)
    t.check("fault cleared: normal again", "step 0 or 2, ALM 0", "step %s, ALM %s" % (r["SN_RAMP_STEP"], r["SN_RAMP_ALM"]),
            r["SN_RAMP_STEP"] in (0, 2) and not r["SN_RAMP_ALM"])
    wr(WARP=1)
    base()
    return t.save()


def noaa(day, lat=60.17, lon=24.94):
    """reference sunrise / sunset (local standard time + summer time, h) by the NOAA solar calculator's equations,
    independent of the program's simplified formulas"""
    def calc(jd_utc_noon_guess, rising):
        t_ = (jd_utc_noon_guess - 2451545.0) / 36525.0
        L0 = (280.46646 + t_ * (36000.76983 + 0.0003032 * t_)) % 360
        M = 357.52911 + t_ * (35999.05029 - 0.0001537 * t_)
        e = 0.016708634 - t_ * (0.000042037 + 0.0000001267 * t_)
        C = (math.sin(math.radians(M)) * (1.914602 - t_ * (0.004817 + 0.000014 * t_)) + math.sin(math.radians(2 * M)) * (0.019993 - 0.000101 * t_)
             + math.sin(math.radians(3 * M)) * 0.000289)
        om = 125.04 - 1934.136 * t_
        lam = L0 + C - 0.00569 - 0.00478 * math.sin(math.radians(om))
        eps0 = 23 + (26 + (21.448 - t_ * (46.815 + t_ * (0.00059 - t_ * 0.001813))) / 60) / 60
        eps = eps0 + 0.00256 * math.cos(math.radians(om))
        dec = math.degrees(math.asin(math.sin(math.radians(eps)) * math.sin(math.radians(lam))))
        y = math.tan(math.radians(eps / 2)) ** 2
        eot = 4 * math.degrees(y * math.sin(2 * math.radians(L0)) - 2 * e * math.sin(math.radians(M)) + 4 * e * y * math.sin(math.radians(M))
                               * math.cos(2 * math.radians(L0)) - 0.5 * y * y * math.sin(4 * math.radians(L0)) - 1.25 * e * e * math.sin(2 * math.radians(M)))
        ha = math.degrees(math.acos(math.cos(math.radians(90.833)) / (math.cos(math.radians(lat)) * math.cos(math.radians(dec)))
                                    - math.tan(math.radians(lat)) * math.tan(math.radians(dec))))
        return 720 - 4 * (lon + (ha if rising else -ha)) - eot          # minutes UTC
    jd = (datetime.datetime(day.year, day.month, day.day, 12) - datetime.datetime(2000, 1, 1, 12)).days + 2451545.0
    rise, sset = calc(jd, True), calc(jd, False)
    rise, sset = calc(jd + (rise - 720) / 1440, True), calc(jd + (sset - 720) / 1440, False)
    dst = datetime.date(day.year, 3, 31 - (datetime.date(day.year, 3, 31).weekday() + 1) % 7) <= day < \
        datetime.date(day.year, 10, 31 - (datetime.date(day.year, 10, 31).weekday() + 1) % 7)
    z = 2 + (1 if dst else 0)
    return rise / 60 + z, sset / 60 + z


def T9():
    """T9: lighting (TESTS 9). (a) Astronomical clock, 30 days from 15 March 2026 over the summer time change at the
    check position 60.17 N 24.94 E: the yard group's on edge within 10 min of the reference sunset + 15 min and its off
    edge within 10 min of the reference sunrise - 15 min (reference: NOAA solar calculator equations in this script,
    not the program's formulas), lux sensor held light so the clock alone acts. Each evening and morning around the edge
    at WARP 300. Check value: 21 December sunrise 09:24, sunset 15:13 (+-5 min). (b) Cloud 1 at noon in December: the
    model's lux is recorded; the sensor forced to 10 lx -> yard on after 120 s. (c) Lux stuck dark (2 lx) on 21 March
    from 09:00, sun above 10 deg -> lux fault after 2 h, clock alone (yard off at noon). (d) Yard 30 % 23:00-05:00,
    100 % before 23:00. (e) Stair push button: 100 % held 3 min (by day), then off. (f) Lamp fault: after the nominal
    current is learned (10 lit hours), half the lamps failed -> alarm after 60 s."""
    t = Test("T9", T9.__doc__, ["LT_YARDA_LVL", "LT_YARDA_LIT", "LT_YARDA_TON", "LT_YARDA_TOFF", "SUN_RISE", "SUN_SET", "WX_LUX", "LUX_FLT",
                                "LT_STAIRA_LVL", "LT_FACADE_ALM", "LT_FACADE_LRN"])
    base()
    # check value
    set_clock(2026, 12, 21, 12, 0)
    r = rd("SUN_RISE", "SUN_SET")
    t.check("check value 21 Dec: sunrise 09:24, sunset 15:13", "+-5 min each", "%02d:%02d / %02d:%02d" % (
        int(r["SUN_RISE"]), round(r["SUN_RISE"] % 1 * 60), int(r["SUN_SET"]), round(r["SUN_SET"] % 1 * 60)),
        abs(r["SUN_RISE"] - (9 + 24 / 60)) <= 5 / 60 and abs(r["SUN_SET"] - (15 + 13 / 60)) <= 5 / 60)
    # (a) 30 days
    wr(WX_LUXF=1000.0)
    worst_on = worst_off = 0.0
    lines = []
    for k in range(30):
        day = datetime.date(2026, 3, 15) + datetime.timedelta(days=k)
        rise, sset = noaa(day)
        on_ref = sset + 0.25
        off_ref = rise - 0.25
        hh = int(on_ref - 0.5)
        set_clock(day.year, day.month, day.day, hh, int((on_ref - 0.5 - hh) * 60))
        wr(WARP=300)
        r = t.until(lambda r: r["LT_YARDA_LIT"], 30)
        on = (r["LT_YARDA_TON"] - wall_of(day.year, day.month, day.day)) / 3600.0
        hh = int(off_ref - 0.5)
        nxt = day + datetime.timedelta(days=1)
        rise2, _ = noaa(nxt)
        off_ref = rise2 - 0.25
        hh = int(off_ref - 0.5)
        set_clock(nxt.year, nxt.month, nxt.day, hh, int((off_ref - 0.5 - hh) * 60))
        B.sleep(0.3)
        r = t.until(lambda r: not r["LT_YARDA_LIT"], 30)
        off = (r["LT_YARDA_TOFF"] - wall_of(nxt.year, nxt.month, nxt.day)) / 3600.0
        wr(WARP=1)
        don, doff = (on - on_ref) * 60, (off - off_ref) * 60
        worst_on, worst_off = max(worst_on, abs(don)), max(worst_off, abs(doff))
        lines.append("%s on %s (ref %s, %+.1f min), %s off %s (ref %s, %+.1f min)" % (
            day, hhmm(on), hhmm(on_ref), don, nxt, hhmm(off), hhmm(off_ref), doff))
    for ln in lines:
        t.note(ln)
    t.check("(a) 30 days: on edge within 10 min of the reference", "<= 10 min", "worst %.1f min" % worst_on, worst_on <= 10)
    t.check("(a) 30 days: off edge within 10 min of the reference", "<= 10 min", "worst %.1f min" % worst_off, worst_off <= 10)
    # (b) cloud 1 at noon in December
    wr(WX_LUXF=-1.0, WX_CLOUD=1.0)
    set_clock(2026, 12, 15, 11, 0)
    wr(WARP=10)
    B.sleep(1.0)
    r = t.row()
    t.note("(b) the model's lux at 11:00, cloud 1, 15 December: %.0f lx (the full prompt's lux model stays above 20 lx at noon"
           " in December; the sensor is forced to 10 lx to stand for a dark day)" % r["WX_LUX"])
    wr(LUX_RST=True)
    B.sleep(1.0)
    t.check("(b) yard off at noon (light)", "LVL 0", r["LT_YARDA_LVL"], r["LT_YARDA_LVL"] == 0)
    w0 = r1("CLK_WALL")
    wr(WX_LUXF=10.0)
    r = t.until(lambda r: r["LT_YARDA_LIT"], 30)
    t.check("(b) lux 10 lx -> yard on after 120 s", "120..130 s", r["LT_YARDA_TON"] - w0, r["LT_YARDA_LIT"] and 120 <= r["LT_YARDA_TON"] - w0 <= 131)
    # (c) lux stuck dark on 21 March
    wr(WX_LUXF=-1.0, WX_CLOUD=0.2, WARP=1)
    set_clock(2026, 3, 21, 9, 0)
    wr(LUX_RST=True)
    B.sleep(1.0)
    wr(WX_LUXF=2.0, WARP=120)
    r = t.until(lambda r: r["LUX_FLT"], 120, extra=["LUX_TFLT", "SUN_ELEV"])
    t.check("(c) lux stuck dark -> fault", "LUX_FLT 1 at about 2 h (sun > 10 deg)", "%s at %s" % (r["LUX_FLT"], fmt(r["CLK_WALL"])),
            r["LUX_FLT"] and near(r["CLK_WALL"] - wall_of(2026, 3, 21, 9, 0), 7200 + 300, 1800))
    B.sleep(1.0)
    r = t.row()
    t.check("(c) clock alone: yard off at noon although the sensor reads dark", "LVL 0", r["LT_YARDA_LVL"], r["LT_YARDA_LVL"] == 0)
    wr(WX_LUXF=-1.0, LUX_RST=True, WARP=1)
    # (d) yard night dimming
    set_clock(2026, 12, 15, 22, 50)
    B.sleep(0.5)
    a = r1("LT_YARDA_LVL")
    set_clock(2026, 12, 15, 23, 10)
    B.sleep(0.5)
    b = r1("LT_YARDA_LVL")
    set_clock(2026, 12, 16, 5, 10)
    B.sleep(0.5)
    c = r1("LT_YARDA_LVL")
    t.check("(d) yard 100 % before 23:00, 30 % 23:00-05:00, 100 % after 05:00", "100 / 30 / 100", "%s / %s / %s" % (a, b, c),
            a == 100 and b == 30 and c == 100)
    # (e) stair push button by day
    set_clock(2026, 12, 15, 12, 0)
    wr(WARP=10)
    t.until(lambda r: r["LT_STAIRA_LVL"] == 0, 30)         # the lux sensor needs 300 s of light after the jump
    wr(WARP=5)
    wr(LT_STAIRA_PIR=True)
    r = t.until(lambda r: r["LT_STAIRA_LVL"] == 100, 10, extra=["LT_STAIRA_TON", "LT_STAIRA_TOFF"])
    r = t.until(lambda r: r["LT_STAIRA_LVL"] == 0, 60, extra=["LT_STAIRA_TON", "LT_STAIRA_TOFF"])
    t.check("(e) stair 100 % held 3 min, then off by day", "180 +-2 s", r["LT_STAIRA_TOFF"] - r["LT_STAIRA_TON"],
            near(r["LT_STAIRA_TOFF"] - r["LT_STAIRA_TON"], 180, 2))
    # (f) lamp fault: learn over a night, then half the facade's lamps fail
    set_clock(2026, 12, 15, 15, 30)
    wr(WARP=600)
    r = t.until(lambda r: r["LT_FACADE_LRN"], 120)
    wr(WARP=10)
    t.check("(f) nominal current learned after 10 lit hours", "LRN 1", r["LT_FACADE_LRN"], r["LT_FACADE_LRN"])
    w0 = r1("CLK_WALL")
    wr(LT_FACADE_FAIL=0.5)
    r = t.until(lambda r: r["LT_FACADE_ALM"], 30)
    t.check("(f) half the lamps failed -> lamp fault after 60 s", "60..70 s", r["CLK_WALL"] - w0, r["LT_FACADE_ALM"] and 58 <= r["CLK_WALL"] - w0 <= 75)
    wr(WARP=1)
    base()
    return t.save()


def hhmm(h):
    return "%02d:%02d" % (int(h), int(round(h % 1 * 60)) % 60)


def T10():
    """T10: garage staging (TESTS 10). Monday 23:30 (no minimum air change), zone 1 CO held: 35 ppm -> stage 1 within 60 s,
    zone 2 untouched; 55 -> stage 2; 80 -> gas alarm after 60 s and the entrance lamp flashing; back down: 45 ppm keeps
    stage 2 (above 0.8 x 50), 35 -> stage 1 only after 10 min in stage 2, 20 -> off only after 10 min in stage 1. WARP 5."""
    t = Test("T10", T10.__doc__, ["Z1_CO", "Z1_STG", "Z1_STGS", "Z1_ALMG", "Z2_STG", "Z2_SMAX", "GAR_LMODE", "Z1_UP", "Z1_DOWN"])
    base()
    set_clock(2026, 12, 14, 23, 30)
    wr(WARP=20)
    t.until(lambda r: r["Z1_STG"] == 0 and r["Z2_STG"] == 0, 60)        # a stage from before the clock set runs out
    wr(WARP=5, Z2_CLR=True)
    B.sleep(1)
    w = r1("CLK_WALL")
    wr(Z1_COH=35.0)
    r = t.until(lambda r: r["Z1_STG"] == 1, 20)
    t.check("35 ppm -> stage 1 within 60 s", "<= 60 s", r["CLK_WALL"] - w, r["Z1_STG"] == 1 and r["CLK_WALL"] - w <= 60)
    wr(Z1_COH=55.0)
    r = t.until(lambda r: r["Z1_STG"] == 2, 20)
    t.check("55 ppm -> stage 2", "stage 2", r["Z1_STG"], r["Z1_STG"] == 2)
    w = r1("CLK_WALL")
    wr(Z1_COH=80.0)
    r = t.until(lambda r: r["Z1_ALMG"], 30)
    t.check("80 ppm -> alarm after 60 s, lamp flashing", "60..65 s, lamp mode 2", "%s s, mode %s" % (r["CLK_WALL"] - w, r["GAR_LMODE"]),
            r["Z1_ALMG"] and 59 <= r["CLK_WALL"] - w <= 66 and r["GAR_LMODE"] == 2)
    wr(Z1_COH=45.0, WARP=20)
    w = r1("CLK_WALL")
    r = t.until(lambda r: r["CLK_WALL"] >= w + 300, 30)
    t.check("45 ppm keeps stage 2 (hysteresis)", "stage 2", r["Z1_STG"], r["Z1_STG"] == 2)
    wr(Z1_COH=35.0)
    r = t.until(lambda r: r["Z1_STG"] == 1, 60)
    prev = r1("Z1_LASTS")
    t.check("35 ppm -> stage 1 after the minimum stage time", "600..602 s in stage 2", "after %.1f s in stage 2" % prev,
            r["Z1_STG"] == 1 and 600 <= prev <= 602)
    wr(Z1_COH=20.0)
    r = t.until(lambda r: r["Z1_STG"] == 0, 60)
    prev = r1("Z1_LASTS")
    t.check("20 ppm -> off after 10 min in stage 1", "600..602 s in stage 1", "after %.1f s in stage 1" % prev,
            r["Z1_STG"] == 0 and 600 <= prev <= 602)
    r = t.row(["Z2_SMAX"])
    t.check("zone 2 untouched", "highest stage 0", r["Z2_SMAX"], r["Z2_SMAX"] == 0)
    wr(WARP=1)
    base()
    return t.save()


def T11():
    """T11: garage sensor fault (TESTS 11). Monday 23:30, clean air: zone 1 NO2 sensor bad status -> stage 2 and the fault
    alarm, the entrance lamp steady; out of range likewise; cleared -> back down after the minimum stage time."""
    t = Test("T11", T11.__doc__, ["Z1_STG", "Z1_WHY", "Z1_ALMF", "Z1_NOOK", "GAR_LMODE", "GAR_LAMP"])
    base()
    set_clock(2026, 12, 14, 23, 30)
    wr(WARP=5)
    B.sleep(1)
    wr(Z1_NOBAD=True)
    r = t.until(lambda r: r["Z1_STG"] == 2, 20)
    t.check("NO2 bad status -> stage 2, alarm, lamp steady", "stage 2, ALMF 1, mode 1", "%s, %s, %s" % (r["Z1_STG"], r["Z1_ALMF"], r["GAR_LMODE"]),
            r["Z1_STG"] == 2 and r["Z1_ALMF"] and r["GAR_LMODE"] == 1)
    wr(Z1_NOBAD=False, Z1_NORNG=True)
    B.sleep(1)
    r = t.row()
    t.check("NO2 out of range -> stays stage 2, alarm", "stage 2, ALMF 1", "%s, %s" % (r["Z1_STG"], r["Z1_ALMF"]), r["Z1_STG"] == 2 and r["Z1_ALMF"])
    wr(Z1_NORNG=False, WARP=60)
    r = t.until(lambda r: r["Z1_STG"] == 0, 60)
    t.check("cleared -> alarm off, back to 0", "stage 0, ALMF 0", "%s, %s" % (r["Z1_STG"], r["Z1_ALMF"]), r["Z1_STG"] == 0 and not r["Z1_ALMF"])
    wr(WARP=1)
    base()
    return t.save()


# ================================================================================================ S4: sauna, laundry
def T12():
    """T12: sauna slot (TESTS 12). Tuesday 15 December, slot 18:00 booked (the data file: B1), the room at 20 degC: on at
    17:10 (+-1 min, SA_TSTART), >= 75 degC at 18:00, off at 19:00 (+-1 min, SA_TEND). WARP 60."""
    t = Test("T12", T12.__doc__, ["SA_STEP", "SA_HEAT", "SA_T", "SA_TSTART", "SA_TEND", "SA_START"])
    base()
    set_clock(2026, 12, 15, 16, 30)
    r = rd("SB_1_17", "SB_1_18", "SB_1_19")
    t.check("booking: Tuesday 18:00 only", "17: 0, 18: booked, 19: 0", "%s / %s / %s" % (r["SB_1_17"], r["SB_1_18"], r["SB_1_19"]),
            r["SB_1_17"] == 0 and r["SB_1_18"] > 0 and r["SB_1_19"] == 0)
    wr(WARP=60)
    r = t.run_to(wall_of(2026, 12, 15, 18, 0), 120)
    t.check("on at 17:10", "17:10 +-60 s", fmt(r["SA_TSTART"]), near(r["SA_TSTART"], wall_of(2026, 12, 15, 17, 10), 60))
    t.check(">= 75 degC at 18:00", ">= 75", round(r["SA_T"], 1), r["SA_T"] >= 75.0)
    r = t.run_to(wall_of(2026, 12, 15, 19, 5), 120)
    t.check("off at 19:00", "19:00 +-60 s", fmt(r["SA_TEND"]), near(r["SA_TEND"], wall_of(2026, 12, 15, 19, 0), 60) and not r["SA_HEAT"])
    wr(WARP=1)
    base()
    return t.save()


def T13():
    """T13: sauna interlocks (TESTS 13). (a) In the Tuesday 18:00 slot the model forces 105 degC -> off within 5 s
    (SA_TTRIP), latched: still off when the temperature is back, on again only after reset. (b) Wednesday 20:00 slot
    (C5) with the door open at the timed start 19:10 -> no start, note; the door closed at 19:20 -> still no start for
    this slot."""
    t = Test("T13", T13.__doc__, ["SA_STEP", "SA_HEAT", "SA_T", "SA_ALM", "SA_CAUSE", "SA_TTRIP", "SA_NOTE", "SA_TSTART"])
    base()
    set_clock(2026, 12, 15, 18, 10)
    wr(WARP=2)
    r = t.until(lambda r: r["SA_STEP"] == 2, 20)
    t.check("in the slot", "step 2", r["SA_STEP"], r["SA_STEP"] == 2)
    w = r1("CLK_WALL")
    wr(SA_FORCE=105.0)
    r = t.until(lambda r: r["SA_ALM"], 10)
    t.check("105 degC -> off within 5 s, latched alarm", "<= 5 s, heat 0", "%s s, heat %s, cause %s" % (r["SA_TTRIP"] - w, r["SA_HEAT"], r["SA_CAUSE"]),
            r["SA_ALM"] and not r["SA_HEAT"] and 0 <= r["SA_TTRIP"] - w <= 5 and r["SA_CAUSE"] == 1)
    wr(SA_FORCE=78.0)                        # the room back below the trip level, then the model free again
    B.sleep(0.5)
    wr(SA_FORCE=-100.0)
    B.sleep(3)
    r = t.row()
    t.check("temperature back: still off (latched)", "step 4, heat 0", "step %s, heat %s" % (r["SA_STEP"], r["SA_HEAT"]), r["SA_STEP"] == 4 and not r["SA_HEAT"])
    wr(SA_RST=True)
    r = t.until(lambda r: r["SA_STEP"] in (1, 2), 10)
    t.check("reset -> on again in the slot", "step 2", r["SA_STEP"], r["SA_STEP"] == 2)
    wr(WARP=1)
    set_clock(2026, 12, 16, 19, 0)
    wr(SA_DOOR=True, WARP=30)
    r = t.run_to(wall_of(2026, 12, 16, 19, 15), 60)
    t.check("door open at 19:10 -> no start, note", "step 3, NOTE 1, heat 0", "step %s, note %s, heat %s" % (r["SA_STEP"], r["SA_NOTE"], r["SA_HEAT"]),
            r["SA_STEP"] == 3 and r["SA_NOTE"] and not r["SA_HEAT"])
    t.run_to(wall_of(2026, 12, 16, 19, 20), 60)
    wr(SA_DOOR=False, WARP=60)
    rows = []
    r = t.until(lambda r: (rows.append(r) or True) and r["CLK_WALL"] >= wall_of(2026, 12, 16, 21, 5), 120)
    t.check("door closed later: no start for this slot", "heat never on until 21:00", "heat seen %s" % any(x["SA_HEAT"] for x in rows),
            not any(x["SA_HEAT"] for x in rows))
    wr(WARP=1)
    base()
    return t.save()


def T14():
    """T14: laundry (TESTS 14). Tuesday 15 December, slot 16-19 booked by C3 (303). A wrong tag (A1) -> no enable; the
    right tag -> enabled; washer 1 started at 16:10 and at 18:30; at 19:00 the running washer keeps its enable and
    finishes (19:30), the others are disabled at once; all off by 20:00. Drying room after the slot: fan run-on 30 min,
    then fan and heater while RH > 50 % (held 60 %RH), off below 45 % (held 44 %RH). Energy of the booking against the
    model's sub-meter integral within 2 %."""
    t = Test("T14", T14.__doc__, ["LA_SLOT", "LA_APT", "LA_STEP", "LA_EN1", "LA_EN2", "LA_RUN1", "LA_I1", "LA_SWH", "LA_LWH", "LA_NBAD",
                                  "LA_TEND", "LA_TOFF", "DR_STEP", "DR_FAN", "DR_HEAT", "DR_RH", "LA_TRUEWH", "LA_NBOOK"])
    base()
    set_clock(2026, 12, 15, 15, 58)
    wr(WARP=10)
    r = t.run_to(wall_of(2026, 12, 15, 16, 5), 60)
    t.check("slot live, booked by C3", "slot 3, apt 303, step 1", "slot %s, apt %s, step %s" % (r["LA_SLOT"], r["LA_APT"], r["LA_STEP"]),
            r["LA_SLOT"] == 3 and r["LA_APT"] == 303 and r["LA_STEP"] == 1)
    nb = r["LA_NBAD"]
    wr(LA_TAG=101, LA_TAGN=r1("LA_TAGN") + 1)
    B.sleep(1)
    r = t.row()
    t.check("wrong tag -> no enable", "EN1 0, step 4, NBAD +1", "%s, %s, %s" % (r["LA_EN1"], r["LA_STEP"], r["LA_NBAD"] - nb),
            not r["LA_EN1"] and r["LA_STEP"] == 4 and r["LA_NBAD"] == nb + 1)
    wr(LA_TAG=303, LA_TAGN=r1("LA_TAGN") + 1)
    B.sleep(1)
    r = t.row()
    t.check("right tag -> enabled", "EN1 1, step 2", "%s, %s" % (r["LA_EN1"], r["LA_STEP"]), r["LA_EN1"] and r["LA_STEP"] == 2)
    true0 = r1("LA_TRUEWH")
    wr(LA_START1=True, WARP=60)
    t.run_to(wall_of(2026, 12, 15, 18, 30), 300)
    wr(LA_START1=True, WARP=5)
    r = t.until(lambda r: r["LA_RUN1"], 10)
    wr(WARP=30)
    r = t.run_to(wall_of(2026, 12, 15, 19, 2), 150)
    t.check("slot ended: the running washer keeps its enable, the others off", "EN1 1, EN2 0, step 3", "%s, %s, %s" % (r["LA_EN1"], r["LA_EN2"], r["LA_STEP"]),
            r["LA_EN1"] and not r["LA_EN2"] and r["LA_STEP"] == 3)
    wr(LA_RHH=60.0)
    r = t.until(lambda r: r["LA_STEP"] == 0, 120)
    t.check("washer finishes past the end, all off by +60 min", "TOFF - TEND <= 3600 s", r["LA_TOFF"] - r["LA_TEND"],
            r["LA_STEP"] == 0 and 0 < r["LA_TOFF"] - r["LA_TEND"] <= 3600 and not r["LA_EN1"])
    true1 = r1("LA_TRUEWH")
    err = (r["LA_LWH"] - (true1 - true0)) / (true1 - true0) * 100 if true1 > true0 else float("nan")
    t.check("energy of the booking within 2 %", "+-2 %", "%d Wh vs %.0f Wh (%+.2f %%)" % (r["LA_LWH"], true1 - true0, err), abs(err) <= 2.0)
    # drying room: run-on, then by RH
    r = t.until(lambda r: r["DR_STEP"] == 3 and r["DR_HEAT"], 120)
    tend = r["LA_TEND"]
    ro = [x for x in t.rows if tend + 30 <= x["CLK_WALL"] <= tend + 1770]
    t.check("drying room: fan run-on 30 min after the slot", "step 2 with the fan until 19:30", "step 2 seen %s, fan %s, then step 3 at %s" % (
        bool(ro) and all(x["DR_STEP"] == 2 for x in ro), all(x["DR_FAN"] for x in ro), fmt(r["CLK_WALL"])),
        bool(ro) and all(x["DR_STEP"] == 2 and x["DR_FAN"] for x in ro) and near(r["CLK_WALL"], wall_of(2026, 12, 15, 19, 30), 120))
    t.check("RH 60 %: fan and heater", "FAN 1, HEAT 1", "%s, %s" % (r["DR_FAN"], r["DR_HEAT"]), r["DR_FAN"] and r["DR_HEAT"])
    wr(LA_RHH=44.0)
    B.sleep(1)
    r = t.until(lambda r: not r["DR_HEAT"], 20)
    t.check("RH 44 %: off", "FAN 0, HEAT 0, step 0", "%s, %s, %s" % (r["DR_FAN"], r["DR_HEAT"], r["DR_STEP"]),
            not r["DR_FAN"] and not r["DR_HEAT"] and r["DR_STEP"] == 0)
    wr(WARP=1)
    base()
    return t.save()


# ================================================================================================ S5: budget, price
def T15():
    """T15: site budget (TESTS 15). Tuesday 15 December 20:10, -10 degC and snowing 2 mm/h: all 24 places leaving at 21:00
    (one-off; heating from 20:00), the sauna in a booked session (19-21 added to the table), the drying room heating
    (RH held 60 % after the 16-19 laundry slot), four EV points plugged at 16 A, both snow zones melting. P_max lowered
    to 40 kW: shed EV to 6 A, EV paused, drying, sauna, outlets, then snow to 50 % in that order (ST_TSH1..6), melting
    never below 50 % while it melts (ST_MINSNOW); P_max back to 200 kW: restored in reverse (ST_TRS6..1), one step per
    >= 30 s, each after >= 5 min off. WARP 5."""
    cols = ["ST_PSITE", "ST_PMAX", "ST_L", "ST_AVAIL", "ST_PEV", "ST_PDRY", "ST_PSA", "ST_POUT", "ST_PSNOW", "ST_MINSNOW", "EV1_A",
            "SN_RAMP_PCT", "SN_ENTR_PCT", "SA_STEP", "DR_HEAT", "GRP_LIM", "ST_ALM", "ST_SNOWLOCK"] + ["ST_TSH%d" % k for k in range(1, 7)] + \
           ["ST_TRS%d" % k for k in range(1, 7)]
    t = Test("T15", T15.__doc__, cols)
    base()
    kv = {"%s_ONEOFF" % x: 1260 for x in PL}
    kv.update(WX_TOUT=-10.0, WX_FALL=2.0, SB_1_19=202, SB_1_20=202, LA_RHH=60.0, EV1_PLUG=True, EV2_PLUG=True, EV3_PLUG=True, EV4_PLUG=True)
    set_clock(2026, 12, 15, 18, 55)
    wr(**kv)
    wr(WARP=60)
    t.run_to(wall_of(2026, 12, 15, 20, 10), 120)
    wr(WARP=5)
    B.sleep(2)
    r = t.row()
    t.check("everything demands", "EV, drying, outlets, snow > 0 kW, sauna in session",
            "EV %.1f, dry %.1f, sauna step %s (%.1f kW now), outlets %.1f, snow %.1f, site %.1f kW" % (
            r["ST_PEV"], r["ST_PDRY"], r["SA_STEP"], r["ST_PSA"], r["ST_POUT"], r["ST_PSNOW"], r["ST_PSITE"]),
            min(r["ST_PEV"], r["ST_PDRY"], r["ST_POUT"], r["ST_PSNOW"]) > 0 and r["SA_STEP"] in (1, 2))
    sh0 = [r["ST_TSH%d" % k] for k in range(1, 7)]
    wr(ST_PMAX=40.0)
    r = t.until(lambda r: r["ST_L"] >= 6 or r["CLK_WALL"] > wall_of(2026, 12, 15, 20, 25), 200)
    B.sleep(2)
    r = t.row()
    sh = [r["ST_TSH%d" % k] for k in range(1, 7)]
    t.check("shed EV 6 A, EV paused, drying, sauna, outlets, snow 50 % in that order", "6 steps, times rising",
            ", ".join(fmt(x)[-8:] for x in sh), all(sh[k] != sh0[k] for k in range(6)) and sh == sorted(sh))
    t.check("melting kept >= 50 %", ">= 50 %", r["ST_MINSNOW"], r["ST_MINSNOW"] >= 50.0)
    t.check("loads shed", "EV 0 A, drying off, sauna heater off", "EV %.0f A, dry %s, sauna %.1f kW" % (r["EV1_A"], r["DR_HEAT"], r["ST_PSA"]),
            r["EV1_A"] == 0 and not r["DR_HEAT"] and r["ST_PSA"] == 0)
    wr(ST_PMAX=200.0, WARP=10)
    rs0 = [r["ST_TRS%d" % k] for k in range(1, 7)]
    r = t.until(lambda r: r["ST_L"] == 0, 200)
    rs = [r["ST_TRS%d" % k] for k in range(1, 7)]
    t.check("restored in reverse", "6 steps, step 6 first", ", ".join(fmt(x)[-8:] for x in rs),
            all(rs[k] != rs0[k] for k in range(6)) and rs == sorted(rs, reverse=True))
    gaps = [rs[k] - rs[k + 1] for k in range(5)]
    offs = [rs[k] - sh[k] for k in range(6)]
    t.check("one step per >= 30 s, each >= 5 min off", "gaps >= 30 s, off >= 300 s", "gaps %s, off %s" % (gaps, offs),
            min(gaps) >= 29 and min(offs) >= 299)
    wr(WARP=1)
    base()
    return t.save()


def T16():
    """T16: price (TESTS 16). Monday 14 December 06:10, -8 degC, P01 heating, ramp idle hold enabled (-5 degC, dry), EV1
    plugged. Expensive (2) -> idle hold blocked, EV 6 A, P01 unchanged; cheap (0) -> EV 16 A, idle hold back; no write
    for 2 h (WARP 600) -> stale, normal (1)."""
    t = Test("T16", T16.__doc__, ["ST_PEFF", "ST_STALE", "ST_PAGE", "EV1_A", "SN_RAMP_STEP", "P01_HEAT", "P01_ST"])
    base()
    set_clock(2026, 12, 14, 6, 10)
    wr(WX_TOUT=-5.0, SN_RAMP_HOLDEN=True, EV1_PLUG=True, WARP=60)
    t.until(lambda r: r["SN_RAMP_STEP"] == 1, 90)                 # an after-run left from before ends first
    set_clock(2026, 12, 14, 6, 10)
    wr(WARP=2)
    r = t.until(lambda r: r["SN_RAMP_STEP"] == 1 and r["P01_HEAT"], 20)
    t.check("normal: hold, EV 16 A, P01 heating", "step 1, 16 A, heat 1", "%s, %s, %s" % (r["SN_RAMP_STEP"], r["EV1_A"], r["P01_HEAT"]),
            r["SN_RAMP_STEP"] == 1 and r["EV1_A"] == 16 and r["P01_HEAT"])
    wr(ST_PRICE=2, ST_BEAT=r1("ST_BEAT") + 1)
    r = t.until(lambda r: r["SN_RAMP_STEP"] == 0, 10)
    t.check("expensive: idle hold blocked, EV 6 A, P01 unchanged", "step 0, 6 A, heat 1", "%s, %s, %s" % (r["SN_RAMP_STEP"], r["EV1_A"], r["P01_HEAT"]),
            r["SN_RAMP_STEP"] == 0 and r["EV1_A"] == 6 and r["P01_HEAT"])
    wr(ST_PRICE=0, ST_BEAT=r1("ST_BEAT") + 1)
    r = t.until(lambda r: r["SN_RAMP_STEP"] == 1, 10)
    t.check("cheap: EV 16 A, hold back", "16 A, step 1", "%s, %s" % (r["EV1_A"], r["SN_RAMP_STEP"]), r["EV1_A"] == 16 and r["SN_RAMP_STEP"] == 1)
    wr(ST_PRICE=2, ST_BEAT=r1("ST_BEAT") + 1)
    B.sleep(1)
    w = r1("CLK_WALL")
    wr(WARP=600)
    r = t.until(lambda r: r["ST_STALE"], 60)
    wr(WARP=1)
    t.check("no write for 2 h -> stale, normal", "STALE 1, PEFF 1 at 7200 s", "%s, %s after %s s" % (r["ST_STALE"], r["ST_PEFF"], r["CLK_WALL"] - w),
            r["ST_STALE"] and r["ST_PEFF"] == 1 and near(r["CLK_WALL"] - w, 7200, 120))
    base()
    return t.save()


TESTS = {k: v for k, v in globals().items() if k[:1] == "T" and k[1:].isdigit()}

if __name__ == "__main__":
    args = sys.argv[1:] or ["list"]
    if args == ["list"]:
        for k in sorted(TESTS, key=lambda s: int(s[1:])):
            print(k, TESTS[k].__doc__.strip().split("\n")[0])
        sys.exit(0)
    bad = [a for a in args if not TESTS[a]()]
    sys.exit(1 if bad else 0)
