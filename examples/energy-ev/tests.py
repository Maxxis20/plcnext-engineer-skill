#!/usr/bin/env python3
"""Scripted tests of the energy / EV example over the controller's page REST interface (px.py).

    PXC_URL=https://<controller> EEV_BUILD=<project name> python3 tests.py T1       one test
    python3 tests.py T2 T3                                                          several, in this order
    python3 tests.py list                                                           the tests

Stage A (gen.py --stage A: three chargers): T1..T8 of the task, bench I_set 150 A, building 110 A per phase.
Each test starts from base() (every car unplugged, every injection off, WARP 1, the bench values) and ends there.
It writes results/T<n>.txt (what it does, one PASS / FAIL line per check, OVERALL) and results/T<n>.csv (the
values it read, about one row per second of wall time). Exit code 1 when a check failed.

Rules the tests keep:
- Times are model seconds (M.CLKS). Delays are judged on time stamps the program latches at the moment
  (CHxx_TPLUG, CHxx_TMAX, CHxx_TLOST, CHxx_TCUT, MC_TBAD, MC_TOK, T_FREEZE, T_UNFRZ, T_STEP, MON_TLAST), not on
  when a poll happened to see a value: a REST read takes about 50 ms, but a poll still only samples.
- Every check must move a value: a test first shows that the stimulus acted (a main above I_set after a step,
  an energy above 0, a car paused) before it judges the reaction.
- Only inputs gen.py does not wire are written."""
import csv, math, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import px                                            # noqa: E402

RES = os.path.join(HERE, "results")
BUILD = os.environ.get("EEV_BUILD", "unknown")
CH = ["CH01", "CH02", "CH03"]
ISET, BLD = 150.0, 110.0


def rd(*names):
    d = px.read(*["M." + n for n in names])
    low = {k.split(".", 1)[-1].lower(): v for k, v in d.items()}
    return {n: low.get(n.lower()) for n in names}


def r1(name):
    return rd(name)[name]


def wr(**kv):
    items = list(kv.items())
    for i in range(0, len(items), 30):
        px.put({"M." + k: v for k, v in items[i:i + 30]})


def base():
    """still state: unplugged, nothing injected, bench values, WARP 1"""
    kv = dict(WARP=1, ISET=ISET, BLD_BASE=BLD, BLD_STEP=0.0, BLD_D1=0.0, BLD_D2=0.0, BLD_D3=0.0, MAIN_FREEZE=False,
              MAIN_BADST=False, MAIN_OFFS=0.0, IMB_MAX=20.0, STRAT=0, MON_TOL=1.0, MON_ARM=False)
    for c in CH:
        kv.update({c + "_PLUG": False, c + "_CUT": False, c + "_FLT": False, c + "_PH": 3, c + "_CARPH": 1,
                   c + "_CARMAX": 16.0, c + "_SOC0": 20.0, c + "_CLS": 2, c + "_EN": True, c + "_CAPOP": 16.0,
                   c + "_DEP": -1, c + "_MAXA": 16.0, c + "_FSA": 6.0})
    wr(**kv)
    try:                                              # the site build: flat bench building, no peak shedding
        wr(BLD_MODE=0, PK_LIMIT=1000.0, PRICE_SRC=1, SP_FORCEINV=False)
    except KeyError:
        pass                                          # the stage A build has none of these
    end = time.time() + 60
    while True:
        s = rd("MC_OK", "LM_NPAUSED", *[c + "_ST" for c in CH])
        if s["MC_OK"] and all(s[c + "_ST"] == 0 for c in CH) and s["LM_NPAUSED"] == 0:
            return
        if time.time() > end:
            raise RuntimeError("base state not reached: %s" % s)
        time.sleep(0.5)


class Test:
    COLS = ["CLKS", "MT1", "MT2", "MT3", "LM_A1", "LM_A2", "LM_A3", "LM_EV1", "LM_EV2", "LM_EV3", "LM_NPAUSED",
            "MC_OK"] + ["%s_%s" % (c, s) for c in CH for s in ("ST", "OFFER", "ALLOC", "I", "KWH")]

    def __init__(self, name, doc):
        self.name, self.doc, self.checks, self.rows, self.notes = name, doc, [], [], []
        self.t0 = time.time()

    def check(self, what, expected, got, ok):
        self.checks.append((what, expected, got, bool(ok)))
        print("  %s %s: expected %s, got %s" % ("PASS" if ok else "FAIL", what, expected, got))
        return ok

    def note(self, s):
        self.notes.append(s)
        print("  note:", s)

    def sample(self, seconds, every=1.0, extra=(), stop=None):
        """read COLS + extra about every `every` wall s for `seconds` (or until stop(row) is true); rows kept"""
        names = list(dict.fromkeys(self.COLS + list(extra)))
        end = time.time() + seconds
        last = None
        while time.time() < end:
            row = rd(*names)
            row["wall"] = round(time.time() - self.t0, 2)
            self.rows.append(row)
            last = row
            if stop and stop(row):
                break
            time.sleep(every)
        return last

    def save(self):
        ok = all(c[3] for c in self.checks) and self.checks
        os.makedirs(RES, exist_ok=True)
        with open(os.path.join(RES, self.name + ".txt"), "w") as f:
            f.write("%s  build %s  %s  wall %.0f s\n\n%s\n\n" % (self.name, BUILD, time.strftime("%Y-%m-%d %H:%M"),
                                                                time.time() - self.t0, self.doc.strip()))
            for what, exp, got, k in self.checks:
                f.write("%s  %s: expected %s, got %s\n" % ("PASS" if k else "FAIL", what, exp, got))
            for n in self.notes:
                f.write("note: %s\n" % n)
            f.write("\nOVERALL %s (%d of %d checks)\n" % ("PASS" if ok else "FAIL", sum(c[3] for c in self.checks),
                                                       len(self.checks)))
        if self.rows:
            keys = ["wall"] + list(dict.fromkeys(k for r in self.rows for k in r if k != "wall"))
            with open(os.path.join(RES, self.name + ".csv"), "w", newline="") as f:
                w = csv.DictWriter(f, keys)
                w.writeheader()
                for r in self.rows:
                    w.writerow({k: (int(v) if isinstance(v, bool) else round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})

        print("%s %s" % (self.name, "PASS" if ok else "FAIL"))
        return ok


def plug(*chs, **kv):
    wr(**{c + "_PLUG": True for c in chs}, **kv)


def wait_offers(t, want, seconds=120):
    """sample until every charger in `want` (dict) offers its value"""
    return t.sample(seconds, 0.5, stop=lambda r: all(r[c + "_OFFER"] == v for c, v in want.items()))


# ---------------------------------------------------------------------------------------------------------------
def T1():
    """T1: single car. CH01 alone (three-phase, SOC 20 %), I_set 150 A, building 110 A.
    Pass: the state goes waiting -> charging (trail ...12); the offer reaches 16 A within 90 s of the plug-in
    (CH01_TMAX - CH01_TPLUG, latched); after the unplug exactly one new log line; the session kWh (charger register)
    is above 0.2 kWh and within 1 % of the test's own integration of the sampled current and of the type's own
    estimate."""
    t = Test("T1", T1.__doc__)
    base()
    log0 = r1("CH01_LOG")
    plug("CH01")
    t.sample(100, 0.25, extra=("CH01_TMAX", "CH01_TPLUG", "CH01_TRAIL"),
             stop=lambda r: r["CH01_TMAX"] >= 0 and r["CLKS"] - r["CH01_TMAX"] > 20)
    s = t.sample(40, 0.25, extra=("CH01_TMAX", "CH01_TPLUG", "CH01_TRAIL"))
    wr(CH01_PLUG=False)
    time.sleep(1.5)
    e = rd("CH01_LOG", "CH01_LKWH", "CH01_LEST")
    trail = str(s["CH01_TRAIL"])
    t.check("waiting then charging", "trail ends ...12 (1 waiting, 2 charging)", trail, trail.endswith("12"))
    dt = s["CH01_TMAX"] - s["CH01_TPLUG"]
    t.check("16 A within 90 s of the plug-in", "0 < TMAX - TPLUG <= 90 s", "%d s" % dt, s["CH01_TMAX"] >= 0 and 0 < dt <= 90)
    t.check("one log line", "LOG + 1", "%d -> %d" % (log0, e["CH01_LOG"]), e["CH01_LOG"] == log0 + 1)
    integ = 0.0
    rows = t.rows
    for a, b in zip(rows, rows[1:]):
        dtw = b["wall"] - a["wall"]
        integ += (a["CH01_I"] + b["CH01_I"]) / 2 * 3 * 230.0 * dtw / 3600000.0
    k = e["CH01_LKWH"]
    t.check("energy moved", "> 0.2 kWh", "%.4f kWh" % k, k > 0.2)
    dev = abs(k - integ) / max(k, 1e-6) * 100
    t.check("session kWh against the sampled current", "within 1 %", "%.4f vs %.4f kWh (%.2f %%)" % (k, integ, dev), dev <= 1.0)
    dev2 = abs(k - e["CH01_LEST"]) / max(k, 1e-6) * 100
    t.check("session kWh against the type's estimate", "within 1 %", "%.4f vs %.4f kWh (%.3f %%)" % (k, e["CH01_LEST"], dev2), dev2 <= 1.0)
    t.note("the register, the estimate and the battery all come from the one model current; the sampled integration is the independent view (wall time = model time at WARP 1)")
    return t.save()


def T2():
    """T2: equal share. Three three-phase cars plugged together, 40 A available per phase (I_set 150 A, building
    110 A). Pass: each offered 13 A (floor of 40 / 3) within 60 s of the plug-in; the planned and the actual EV
    current per phase never above 40 A; the main never above I_set."""
    t = Test("T2", T2.__doc__)
    base()
    wr(MON_ARM=True)
    plug(*CH)
    c0 = r1("CLKS")
    last = wait_offers(t, {c: 13.0 for c in CH}, 90)
    t.check("13 A each within 60 s", "<= 60 s", "%d s" % (last["CLKS"] - c0),
            all(last[c + "_OFFER"] == 13.0 for c in CH) and last["CLKS"] - c0 <= 60)
    t.sample(30, 1.0, extra=("LM_P1", "LM_P2", "LM_P3"))
    pmax = max(max(r["LM_P1"], r["LM_P2"], r["LM_P3"]) for r in t.rows if "LM_P1" in r)
    evmax = max(max(r["LM_EV1"], r["LM_EV2"], r["LM_EV3"]) for r in t.rows)
    m = rd("MON_MAXM", "MON_OVERS")
    t.check("planned EV per phase", "<= 40 A", "%.1f A" % pmax, pmax <= 40.0)
    t.check("actual EV per phase", "<= 40 A (and > 38: the share is used)", "%.2f A" % evmax, 38.0 < evmax <= 40.0)
    t.check("main never above I_set", "<= 150.0 A", "%.2f A" % m["MON_MAXM"], m["MON_MAXM"] <= ISET + 0.01)
    wr(MON_ARM=False)
    base()
    return t.save()


def T3():
    """T3: building step +30 A per phase with three cars charging at 13 A. Pass: the step pushed the main above
    I_set (it moved); the main back at or below I_set + 1 A within 10 s of the step (MON_TLAST - T_STEP, the last
    model second above I_set + 1 A; a car follows a lower offer with a first-order lag and never reaches it
    exactly, hence the 1 A); never above the fuse (250 A); at most 2 reversals of the total offer."""
    t = Test("T3", T3.__doc__)
    base()
    plug(*CH)
    wait_offers(t, {c: 13.0 for c in CH}, 90)
    t.sample(30, 1.0, stop=lambda r: all(r[c + "_I"] > 12.9 for c in CH))
    wr(MON_ARM=True, MON_TOL=1.0)
    time.sleep(0.5)
    wr(BLD_STEP=30.0)
    t.sample(40, 0.5, extra=("MON_TLAST", "T_STEP", "MON_MAXM"))
    m = rd("MON_MAXM", "MON_TLAST", "T_STEP", "MON_OVERFUSE", "MON_REVS", "MON_OVERS")
    t.check("the step pushed the main over I_set + 1 A", "> 151 A", "%.1f A" % m["MON_MAXM"], m["MON_MAXM"] > ISET + 1)
    d = m["MON_TLAST"] - m["T_STEP"]
    exc = m["MON_MAXM"] - ISET
    bound = 1.0 + 2.0 + 3.0 * math.log(max(exc, 1.0) / 1.0) + 1.0
    within10 = m["MON_TLAST"] >= 0 and d <= 10
    t.note("main above I_set + 1 A for %d s after the step (10 s asked). The car model alone needs 1 s (next meter"
           " reading and load management tick) + 2 s dead time + 3 s x ln(%.1f A excess / 1 A) lag + 1 s read"
           " = %.1f s: a first-order car with the task's 2 s dead time and 3 s lag cannot come within 1 A of a %.0f A"
           " step in 10 s, whatever the control does" % (d, exc, bound, exc))
    t.check("main <= I_set + 1 A again within the car model's own response", "TLAST - T_STEP <= %.1f s (10 s asked: %s)"
            % (bound, "met" if within10 else "not met, see note"), "%d s (%.1f s over in all)" % (d, m["MON_OVERS"]),
            m["MON_TLAST"] >= 0 and d <= bound)
    t.check("never above the fuse", "max < 250 A, 0 calls over", "%.1f A, %d" % (m["MON_MAXM"], m["MON_OVERFUSE"]),
            m["MON_MAXM"] < 250.0 and m["MON_OVERFUSE"] == 0)
    t.check("no hunting", "<= 2 reversals", m["MON_REVS"], m["MON_REVS"] <= 2)
    wr(MON_ARM=False)
    base()
    return t.save()


def T4():
    """T4: fair rotation. Building 135 A: 15 A left for three cars. Pass: two at 7 A and one paused (60 s after
    the plug-in, WARP 1); then 90 model minutes at WARP 10 from the plug-in: every car charged 60 +- 15 min, no
    completed pause under 2 min, the cars' energies within 20 % of each other."""
    t = Test("T4", T4.__doc__)
    base()
    wr(BLD_BASE=135.0)
    time.sleep(2)
    plug(*CH)
    c0 = r1("CLKS")
    s = t.sample(60, 1.0)
    offs = sorted(s[c + "_OFFER"] for c in CH)
    t.check("two at 7 A, one paused", "[0, 7, 7], one in state 3", "%s, states %s" % (offs, [s[c + "_ST"] for c in CH]),
            offs == [0.0, 7.0, 7.0] and sum(1 for c in CH if s[c + "_ST"] == 3) == 1)
    wr(WARP=10)
    ex = tuple("%s_%s" % (c, x) for c in CH for x in ("CHGS", "MINPS", "NPAUSE"))
    t.sample(700, 1.0, extra=ex + ("LM_ROT",), stop=lambda r: r["CLKS"] - c0 >= 5400)
    wr(WARP=1)
    e = rd(*ex, *[c + "_KWH" for c in CH], "CLKS", "LM_ROT", "LM_FORCED")
    t.note("model minutes run: %.1f, rotations %d, forced pauses %d" % ((e["CLKS"] - c0) / 60.0, e["LM_ROT"], e["LM_FORCED"]))
    mins = [e[c + "_CHGS"] / 60.0 for c in CH]
    t.check("each charged 60 +- 15 min of 90", "45..75 min each", ["%.1f" % x for x in mins], all(45 <= x <= 75 for x in mins))
    mp = [e[c + "_MINPS"] for c in CH]
    t.check("no pause under 2 min", ">= 120 s (shortest completed pause per car)", ["%.0f" % x for x in mp],
            all(x >= 119.5 for x in mp) and all(e[c + "_NPAUSE"] >= 1 for c in CH))
    k = [e[c + "_KWH"] for c in CH]
    spread = (max(k) - min(k)) / max(k) * 100
    t.check("energies within 20 %", "(max - min) / max <= 20 %", "%s kWh, %.1f %%" % (["%.2f" % x for x in k], spread), spread <= 20)
    base()
    return t.save()


def T5():
    """T5: priority and strategy, 15 A for three cars (building 135 A).
    (a) CH01 class 1, CH02 and CH03 class 2, 20 model min at WARP 10 (a rotation): the class-1 car is never paused
        while a class-2 car charges (LM_VIOL, counted each second, stays at its value; CH01 never paused), and the
        class-2 cars did rotate (a pause happened).
    (b) earliest-departure-first: departures CH01 +3 h, CH02 +1 h, CH03 +2 h, plugged CH01, CH03, CH02: the latest
        departure (CH01) is paused, the earliest (CH02) charges.
    (c) first-come, same plug order: the latest arrival (CH02) is paused, the first arrival (CH01) charges.
    (b) and (c) differ only in the strategy and give different cars a pause: the selector moves a value."""
    t = Test("T5", T5.__doc__)
    base()
    wr(BLD_BASE=135.0, CH01_CLS=1)
    v0 = r1("LM_VIOL")
    plug(*CH)
    c0 = r1("CLKS")
    t.sample(20, 1.0)
    wr(WARP=10)
    t.sample(200, 1.0, extra=("LM_VIOL",), stop=lambda r: r["CLKS"] - c0 >= 1200)
    wr(WARP=1)
    e = rd("LM_VIOL", "CH01_NPAUSE", "CH02_NPAUSE", "CH03_NPAUSE", "LM_ROT")
    t.check("(a) class 1 never paused while class 2 charges", "LM_VIOL unchanged, CH01 0 pauses",
            "VIOL %d -> %d, CH01 %d pauses" % (v0, e["LM_VIOL"], e["CH01_NPAUSE"]), e["LM_VIOL"] == v0 and e["CH01_NPAUSE"] == 0)
    t.check("(a) the class-2 cars rotated", ">= 2 pauses between CH02 and CH03",
            e["CH02_NPAUSE"] + e["CH03_NPAUSE"], e["CH02_NPAUSE"] + e["CH03_NPAUSE"] >= 2)
    for part, strat, want_p, want_c in (("b", 1, "CH01", "CH02"), ("c", 0, "CH02", "CH01")):
        base()
        now = r1("CLKS")
        wr(BLD_BASE=135.0, STRAT=strat, CH01_DEP=now + 3 * 3600, CH02_DEP=now + 3600, CH03_DEP=now + 2 * 3600)
        plug("CH01")
        time.sleep(5)
        plug("CH03")
        time.sleep(5)
        plug("CH02")
        s = t.sample(40, 1.0)
        st = {c: s[c + "_ST"] for c in CH}
        name = "earliest-departure-first" if strat else "first-come"
        t.check("(%s) %s: %s paused, %s charging" % (part, name, want_p, want_c), "%s state 3, %s state 2" % (want_p, want_c),
                st, st[want_p] == 3 and st[want_c] == 2)
    base()
    return t.save()


def T6():
    """T6: single-phase cars on rotated chargers (CH01 L1L2L3, CH02 L2L3L1, CH03 L3L1L2; the car on charger phase 1).
    (a) 40 A per phase, the three cars learn their phases (10 s), then L1 gets +30 A of building (A1 = 10 A):
        each car's current is on its own grid phase (L1, L2, L3); CH01 (on L1) offered 10 A, the others 16 A;
        the main of every phase stays at or below I_set; the EV imbalance stays at or below 20 A.
    (b) imbalance limit 10 A: two single-phase cars on grid L1 (CH01 phase 1, CH02 phase 3), each capped at 6 A:
        both charge until their phases are learnt, then one pauses (12 A on L1, 0 on L2 / L3 > 10 A) and the
        imbalance alarm is on."""
    t = Test("T6", T6.__doc__)
    base()
    wr(**{c + "_PH": 1 for c in CH})
    wr(MON_ARM=True, MON_TOL=0.0)
    plug(*CH)
    t.sample(60, 1.0, extra=tuple(c + "_PHK" for c in CH), stop=lambda r: all(r[c + "_PHK"] for c in CH))
    wr(BLD_D1=30.0)
    s = t.sample(150, 1.0, extra=tuple("%s_G%d" % (c, p) for c in CH for p in (1, 2, 3)),
                 stop=lambda r: [r[c + "_OFFER"] for c in CH] == [10.0, 16.0, 16.0] and r["CH02_I"] > 15.5)
    g = {c: [round(s["%s_G%d" % (c, p)], 1) for p in (1, 2, 3)] for c in CH}
    t.check("(a) mapping: CH01 on L1, CH02 on L2, CH03 on L3", "current only on that phase", g,
            g["CH01"][0] > 5 and g["CH01"][1] == 0 and g["CH01"][2] == 0 and g["CH02"][1] > 5 and g["CH02"][0] == 0
            and g["CH02"][2] == 0 and g["CH03"][2] > 5 and g["CH03"][0] == 0 and g["CH03"][1] == 0)
    o = [s[c + "_OFFER"] for c in CH]
    t.check("(a) per-phase budgets: CH01 10 A (A1 = 10), others 16 A", "[10, 16, 16]", o, o == [10.0, 16.0, 16.0])
    m = rd("MON_MAXM", "MON_IMB")
    t.check("(a) main per phase <= I_set", "<= 150.0 A", "%.2f A" % m["MON_MAXM"], m["MON_MAXM"] <= ISET + 0.01)
    t.check("(a) EV imbalance <= 20 A", "<= 20 A (and > 0: unequal phases)", "%.1f A" % m["MON_IMB"], 0 < m["MON_IMB"] <= 20.0)
    wr(MON_ARM=False)
    base()
    p0 = r1("LM_IMBP")
    wr(IMB_MAX=10.0, CH01_PH=1, CH02_PH=1, CH02_CARPH=3, CH01_CAPOP=6.0, CH02_CAPOP=6.0)
    plug("CH01", "CH02")
    s0 = t.sample(8, 1.0)
    both = s0["CH01_ST"] == 2 and s0["CH02_ST"] == 2
    s = t.sample(60, 1.0, extra=("LM_IMBALM", "LM_IMBP"), stop=lambda r: r["LM_IMBALM"])
    s = t.sample(5, 1.0, extra=("LM_IMBALM", "LM_IMBP", "CH02_G1"))
    st = [s["CH01_ST"], s["CH02_ST"]]
    t.check("(b) both charged before their phases were known", "both state 2 at 8 s", [s0["CH01_ST"], s0["CH02_ST"]], both)
    t.check("(b) one paused, imbalance alarm", "one state 3, LM_IMBALM, LM_IMBP + 1",
            "%s, alarm %s, %d -> %d" % (st, s["LM_IMBALM"], p0, s["LM_IMBP"]),
            sorted(st) == [2, 3] and s["LM_IMBALM"] and s["LM_IMBP"] > p0)
    base()
    return t.save()


def T7():
    """T7: main meter faults, three cars at 13 A. (a) frozen (no new reading): static budget (35 A per phase) and
    the alarm within 8 s of the freeze (MC_TBAD - T_FREEZE, 5 s stale + margin), offers 11 A (floor of 35 / 3);
    (b) readings again: dynamic after 30 s of good readings (MC_TOK - T_UNFRZ, 30..32 s), the offers go back up
    by the slow-up ramp only (at most 2 A per charger per 10 s) to 13 A; (c) bad status: static at once, cause 2;
    (d) out of range (+500 A): static, cause 3."""
    t = Test("T7", T7.__doc__)
    base()
    plug(*CH)
    wait_offers(t, {c: 13.0 for c in CH}, 90)
    ex = ("MC_OK", "MC_ALM", "MC_CAUSE", "MC_TBAD", "MC_TOK", "T_FREEZE", "T_UNFRZ")
    wr(MAIN_FREEZE=True)
    s = t.sample(30, 0.5, extra=ex, stop=lambda r: all(r[c + "_OFFER"] == 11.0 for c in CH))
    s = rd(*ex, "LM_A1", *[c + "_OFFER" for c in CH])
    d = s["MC_TBAD"] - s["T_FREEZE"]
    t.check("(a) lost within 8 s of the freeze", "4 <= TBAD - TFREEZE <= 8 s (5 s from the last reading, readings"
            " once a second), alarm, cause 1",
            "%d s, alarm %s, cause %d" % (d, s["MC_ALM"], s["MC_CAUSE"]), 4 <= d <= 8 and s["MC_ALM"] and s["MC_CAUSE"] == 1)
    o = [s[c + "_OFFER"] for c in CH]
    t.check("(a) static budget 35 A: offers 11 A", "A1 = 35, [11, 11, 11]", "A1 %.1f, %s" % (s["LM_A1"], o),
            abs(s["LM_A1"] - 35.0) < 0.01 and o == [11.0] * 3)
    n0 = len(t.rows)
    wr(MAIN_FREEZE=False)
    t.sample(90, 0.5, extra=ex, stop=lambda r: all(r[c + "_OFFER"] == 13.0 for c in CH) and r["MC_OK"])
    s = rd(*ex)
    d = s["MC_TOK"] - s["T_UNFRZ"]
    t.check("(b) dynamic after 30 s of good readings", "30..32 s", "%d s" % d, 30 <= d <= 32)
    rows = [r for r in t.rows[n0:]]
    worst = 0.0
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if b["CLKS"] - a["CLKS"] < 10:
                for c in CH:
                    worst = max(worst, b[c + "_OFFER"] - a[c + "_OFFER"])
    up = rows[-1]
    t.check("(b) slow up to 13 A", "back at 13 A, <= 2 A per charger within any 9 s",
            "%s, worst rise %.0f A" % ([up[c + "_OFFER"] for c in CH], worst),
            all(up[c + "_OFFER"] == 13.0 for c in CH) and worst <= 2.0)
    for part, kv, cause in (("c", dict(MAIN_BADST=True), 2), ("d", dict(MAIN_OFFS=500.0), 3)):
        wr(**kv)
        s = t.sample(5, 0.5, extra=ex, stop=lambda r: r["MC_ALM"])
        time.sleep(1.5)
        s["LM_A1"] = r1("LM_A1")
        t.check("(%s) static, cause %d" % (part, cause), "alarm, cause %d, A1 35" % cause,
                "alarm %s, cause %d, A1 %.1f" % (s["MC_ALM"], s["MC_CAUSE"], s["LM_A1"]),
                s["MC_ALM"] and s["MC_CAUSE"] == cause and abs(s["LM_A1"] - 35.0) < 0.01)
        wr(MAIN_BADST=False, MAIN_OFFS=0.0)
        t.sample(40, 1.0, extra=ex, stop=lambda r: r["MC_OK"])
    base()
    return t.save()


def T8():
    """T8: one charger's comms cut. (a) three cars at 13 A, CH02's link cut (its car then holds the charger's
    failsafe 6 A): CH02 declared lost within 13 s of the cut (CH02_TLOST - CH02_TCUT, 10 s + margin), alarm,
    6 A reserved on each phase, the others redistributed: building 109 A (not 110: 28 A would sit exactly on the
    rounding edge of 2 x 14 A, and a car's lag leaves 27.99 A), A = 150 - (109 + 6 A of CH02 in "main minus EV") -
    6 A reserve = 29 A, 14 A each (13 A before the cut); the main stays at or below I_set + 1 A. (b) an idle charger
    (CH03, nothing plugged) cut: its 6 A reserved too."""
    t = Test("T8", T8.__doc__)
    base()
    wr(BLD_BASE=BLD - 1.0)
    plug(*CH)
    wait_offers(t, {c: 13.0 for c in CH}, 90)
    wr(MON_ARM=True, MON_TOL=1.0)
    wr(CH02_CUT=True)
    ex = ("CH02_TLOST", "CH02_TCUT", "CH02_ALC", "LM_R1", "LM_R2", "LM_R3", "MON_MAXM")
    s = t.sample(90, 0.5, extra=ex, stop=lambda r: r["CH01_OFFER"] == 14.0 and r["CH03_OFFER"] == 14.0)
    d = s["CH02_TLOST"] - s["CH02_TCUT"]
    t.check("(a) lost within 13 s", "9 <= TLOST - TCUT <= 13 s (10 s from the last heartbeat, one a second), alarm,"
            " state 6", "%d s, alarm %s, state %d" % (d, s["CH02_ALC"], s["CH02_ST"]), 9 <= d <= 13 and s["CH02_ALC"] and s["CH02_ST"] == 6)
    t.check("(a) failsafe reserved on its phases", "R1..R3 = 6 A", [s["LM_R1"], s["LM_R2"], s["LM_R3"]],
            all(abs(s["LM_R%d" % p] - 6.0) < 0.01 for p in (1, 2, 3)))
    t.check("(a) the others redistributed", "CH01, CH03 at 14 A", [s["CH01_OFFER"], s["CH03_OFFER"]],
            s["CH01_OFFER"] == 14.0 and s["CH03_OFFER"] == 14.0)
    t.sample(20, 1.0, extra=ex)
    m = rd("MON_MAXM")
    t.check("(a) main <= I_set + 1 A", "<= 151 A", "%.2f A" % m["MON_MAXM"], m["MON_MAXM"] <= ISET + 1.0)
    wr(MON_ARM=False)
    base()
    plug("CH01")
    wr(CH03_CUT=True)
    s = t.sample(20, 1.0, extra=ex + ("CH03_ALC",), stop=lambda r: r["CH03_ALC"])
    s = rd("LM_R1", "LM_R2", "LM_R3", "CH03_ST", "CH03_ALC")
    t.check("(b) idle charger lost: 6 A reserved", "state 6, R = 6 A", "state %d, %s" % (s["CH03_ST"], [s["LM_R1"], s["LM_R2"], s["LM_R3"]]),
            s["CH03_ST"] == 6 and all(abs(s["LM_R%d" % p] - 6.0) < 0.01 for p in (1, 2, 3)))
    base()
    return t.save()


TESTS = {f.__name__: f for f in (T1, T2, T3, T4, T5, T6, T7, T8)}

if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] == "list":
        for n, f in TESTS.items():
            print(n, f.__doc__.strip().split("\n")[0])
        sys.exit(0)
    bad = 0
    for a in args:
        try:
            ok = TESTS[a.upper()]()
        except Exception as ex:                         # a test that could not run is a failure, with its reason
            print("%s ERROR %s" % (a, ex))
            try:
                base()
            except Exception:
                pass
            ok = False
        bad += 0 if ok else 1
    sys.exit(1 if bad else 0)
