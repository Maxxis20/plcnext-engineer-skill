#!/usr/bin/env python3
"""Stage B tests (the site, gen.py without --stage): T9..T16 of the task, over REST like tests.py.

    PXC_URL=https://<controller> EEV_BUILD=<project name> python3 tests_b.py T10

Each test starts from base_b() (the site model, I_set 225 A, the built-in price profile, every car unplugged,
WARP 1) and writes results/T<n>.txt / .csv like tests.py. The model clock starts at Monday 00:00 of week 0 = model
day 0, the profile's "today" (SP_PROFDAY 0). Times are model seconds; long parts run at a high WARP, and what
they judge is latched in the program (peak events with their time, the session log, meter counters)."""
import json, math, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tests as ta                                   # noqa: E402
from tests import Test, rd, r1, wr                    # noqa: E402

CHS = [c["id"] for c in json.load(open(os.path.join(HERE, "chargers.json")))["chargers"]]
CLS = {c["id"]: c["class"] for c in json.load(open(os.path.join(HERE, "chargers.json")))["chargers"]}
SITE = json.load(open(os.path.join(HERE, "site.json")))
H = 3600
D = 86400
ta.CH = CHS
Test.COLS = ["CLKS", "HOUR", "MINU", "S_IMPKW", "S_BLDKW", "S_PVKW", "EV_KW", "PK_FC", "PK_EKWH", "PK_STEP",
             "SP_SIGNAL", "SP_VALID", "LM_A1", "LM_A2", "LM_A3", "MT1", "MT2", "MT3", "CH05_ST", "CH05_OFFER", "CH05_I"]


def base_b():
    b = SITE["building"]
    kv = dict(WARP=1, BLD_MODE=1, ISET=225.0, PRICE_SRC=1, SP_FORCEINV=False, SP_TOMMISS=False, SP_PROFDAY=0,
              PK_LIMIT=float(SITE["peak"]["limit_kw"]), PK_PERIOD=60, PK_RAISE=False, S_NIGHTKW=float(b["night_kw"]),
              S_DAYKW=float(b["day_kw"]), S_STEPKW=0.0, S_NONOISE=False, S_CLOUD=0.0, S_EHDEM1=False, S_EHDEM2=False,
              S_EHDEM3=False, S_VENTON=True, MAIN_FREEZE=False, MAIN_BADST=False, MAIN_OFFS=0.0, IMB_MAX=20.0,
              STRAT=0, MON_ARM=False, MON_TOL=1.0)
    for c in CHS:
        kv.update({c + "_PLUG": False, c + "_CUT": False, c + "_FLT": False, c + "_PH": 3, c + "_CARPH": 1,
                   c + "_CARMAX": 16.0, c + "_SOC0": 20.0, c + "_CLS": CLS[c], c + "_EN": True, c + "_CAPOP": 16.0,
                   c + "_DEP": -1, c + "_MAXA": 16.0, c + "_FSA": 6.0, c + "_REQKWH": 0.0, c + "_PVMODE": 0})
    wr(**kv)
    end = time.time() + 90
    while True:
        s = rd("MC_OK", "LM_NPAUSED", *[c + "_ST" for c in CHS])
        if s["MC_OK"] and all(s[c + "_ST"] == 0 for c in CHS) and s["LM_NPAUSED"] == 0:
            return
        if time.time() > end:
            raise RuntimeError("base state not reached: %s" % s)
        time.sleep(0.5)


def clock(day, hour, minute=0, sec=0):
    wr(CLK_SET=int(day * D + hour * H + minute * 60 + sec))
    time.sleep(0.5)


def until_clk(t, target, warp, extra=(), every=1.0, wall=3600):
    wr(WARP=warp)
    s = t.sample(wall, every, extra=extra, stop=lambda r: r["CLKS"] >= target)
    wr(WARP=1)
    return s


# ---------------------------------------------------------------------------------------------------------------
def T10():
    """T10: cheapest hours by hand. CH05 alone (three-phase, SOC 20 %), plugs model day 0 (the profile's today) at
    18:00, departs tomorrow 07:00. 22 kWh -> plan tomorrow 02:00 and 03:00, 11.0 kWh each (spot 2.4, 2.2); 30 kWh
    -> those plus 8.0 kWh at 04:00 (2.6), planned spot cost 71.4 c. Then the night at WARP 60: the session log
    line has 30.0 kWh (+-0.1), its spot cost matches the plan (71.4 c +-0.5 %), departure met; the car charged
    only in the planned hours."""
    t = Test("T10", T10.__doc__)
    base_b()
    clock(0, 18)
    dep = D + 7 * H
    wr(S_NONOISE=True, CH05_SOC0=20.0, CH05_DEP=dep, CH05_REQKWH=22.0)
    wr(CH05_PLUG=True)
    time.sleep(3)
    pl = rd(*["PL%d" % h for h in range(48)], "CH05_PLANC", "CH05_SMODE", "CH05_ST")
    plan = {h: round(pl["PL%d" % h], 3) for h in range(48) if abs(pl["PL%d" % h]) > 1e-6}
    t.check("22 kWh: plan", "{26: 11.0, 27: 11.0} (tomorrow 02:00, 03:00)", plan, plan == {26: 11.0, 27: 11.0})
    t.check("22 kWh: waiting for the planned hours", "SMODE 2, state 1", (pl["CH05_SMODE"], pl["CH05_ST"]),
            pl["CH05_SMODE"] == 2 and pl["CH05_ST"] == 1)
    wr(CH05_REQKWH=30.0)
    time.sleep(3)
    pl = rd(*["PL%d" % h for h in range(48)], "CH05_PLANC")
    plan = {h: round(pl["PL%d" % h], 3) for h in range(48) if abs(pl["PL%d" % h]) > 1e-6}
    t.check("30 kWh: plan", "{26: 11.0, 27: 11.0, 28: 8.0}", plan, plan == {26: 11.0, 27: 11.0, 28: 8.0})
    t.check("30 kWh: planned spot cost", "71.40 c", "%.2f c" % pl["CH05_PLANC"], abs(pl["CH05_PLANC"] - 71.4) < 0.005)
    n0 = r1("SL_COUNT")
    s = until_clk(t, dep, 60, extra=("CH05_ST", "CH05_KWH", "CH05_OFFER"))
    wr(CH05_PLUG=False)
    time.sleep(2)
    e = rd("SL_COUNT", "SL_1_CH", "SL_1_KWH", "SL_1_SPOT", "SL_1_DEP", "SL_1_START", "SL_1_END")
    t.check("one log line", "count + 1, charger 5", (n0, e["SL_COUNT"], e["SL_1_CH"]), e["SL_COUNT"] == n0 + 1 and e["SL_1_CH"] == 5)
    t.check("energy", "30.0 +- 0.1 kWh", "%.3f kWh" % e["SL_1_KWH"], abs(e["SL_1_KWH"] - 30.0) <= 0.1)
    t.check("logged spot cost against the plan", "71.4 c +- 0.5 %", "%.2f c" % e["SL_1_SPOT"], abs(e["SL_1_SPOT"] - 71.4) <= 0.357)
    t.check("departure met", "DEP 1", e["SL_1_DEP"], e["SL_1_DEP"] == 1)
    hrs = sorted({(r["CLKS"] // H) - 24 for r in t.rows if r.get("CH05_ST") == 2})
    t.check("charged only in the planned hours", "hours 2, 3, 4 of tomorrow", hrs, set(hrs) <= {2, 3, 4} and {2, 3, 4} <= set(hrs))
    ta.CH = CHS
    base_b()
    return t.save()


def T11():
    """T11: departure infeasible: CH05 plugs at 10:00 with 40 kWh wanted in 3 h (11 kW gives 33 kWh): "at risk"
    within one 1 s cycle of the plug-in, and the car charges at once (state 2 within 90 s)."""
    t = Test("T11", T11.__doc__)
    base_b()
    clock(0, 10)
    now = r1("CLKS")
    wr(CH05_DEP=now + 3 * H + 5, CH05_REQKWH=40.0)
    wr(CH05_PLUG=True)
    s = t.sample(5, 0.2, extra=("CH05_RISK", "CH05_SMODE", "CH05_TPLUG", "SC_LASTS"), stop=lambda r: r["CH05_RISK"])
    t.check("at risk within one cycle", "RISK, SMODE 3, replan <= 1 s after the plug-in",
            (s["CH05_RISK"], s["CH05_SMODE"], s["SC_LASTS"] - s["CH05_TPLUG"]),
            s["CH05_RISK"] and s["CH05_SMODE"] == 3 and 0 <= s["SC_LASTS"] - s["CH05_TPLUG"] <= 1)
    s = t.sample(90, 1.0, extra=("CH05_ST",), stop=lambda r: r["CH05_ST"] == 2)
    t.check("charges at once", "state 2 within 90 s", s["CH05_ST"], s["CH05_ST"] == 2)
    base_b()
    return t.save()


def T12():
    """T12: peak limit 100 kW, one clock hour from 02:00 (night, the profile's cheap hour: hot water heats to 70
    degC). Running: CH05 (class 2) and CH11 (class 3) charging, hot water 18 kW, heating 1 (15 kW), ventilation;
    about 85 kW. Minute 10: +30 kW (115 kW); minute 40: back. Pass: stages shed in ladder order (rising numbers),
    restored in reverse; no stage restored before its minimum off, none shed longer than its maximum off, none shed
    again inside its minimum on; the clock hour's import <= 100.0 kWh. WARP 10."""
    t = Test("T12", T12.__doc__)
    base_b()
    clock(0, 1, 50)
    wr(S_NONOISE=True, S_NIGHTKW=27.0, S_EHDEM1=True, PK_LIMIT=100.0, CH11_PLUG=True, CH05_PLUG=True)
    until_clk(t, 2 * H - 5, 10)
    wr(PK_RESETMAX=True)
    t0 = 2 * H
    until_clk(t, t0 + 600, 10)
    t.note("load before the step: %.1f kW" % r1("S_IMPKW"))
    wr(S_STEPKW=30.0)
    until_clk(t, t0 + 2400, 10)
    wr(S_STEPKW=0.0)
    s = until_clk(t, t0 + H + 30, 10, extra=("PK_STEP",))
    e = rd(*["PK_EV%d" % k for k in range(1, 17)], *["PK_EVT%d" % k for k in range(1, 17)], "PK_EVN", "PK_LASTKWH")
    ev = [(e["PK_EV%d" % k], e["PK_EVT%d" % k] - t0) for k in range(1, e["PK_EVN"] + 1)]
    t.note("events (stage, model s after 02:00): %s" % ev)
    sheds = [k for k, _ in ev if 0 < k < 100]
    rest = [-k for k, _ in ev if k < 0]
    t.check("something was shed (the step acted)", ">= 1 shed", sheds, len(sheds) >= 1)
    t.check("shed in ladder order", "rising stage numbers", sheds, sheds == sorted(sheds))
    t.check("restored in reverse", "falling stage numbers, every shed stage back", rest,
            rest == sorted(rest, reverse=True) and sorted(rest) == sorted(sheds))
    lad = SITE["ladder"]
    bad = []
    when = {}
    for k, ts in ev:
        st = abs(k) % 100
        if 0 < k < 100:
            if st in when and when[st][1] is not None and ts - when[st][1] < lad[st - 1]["min_on_min"] * 60:
                bad.append("stage %d shed again after %d s on" % (st, ts - when[st][1]))
            when[st] = [ts, None]
        else:
            off = ts - when[st][0]
            if k < 0 and off < lad[st - 1]["min_off_min"] * 60:
                bad.append("stage %d back after %d s off" % (st, off))
            if lad[st - 1]["max_off_min"] and off > lad[st - 1]["max_off_min"] * 60 + 2:
                bad.append("stage %d off %d s" % (st, off))
            when[st][1] = ts
    t.check("minimum off / maximum off / minimum on kept", "no violation", bad or "none", not bad)
    t.check("clock hour's import", "<= 100.0 kWh", "%.2f kWh" % e["PK_LASTKWH"], 0 < e["PK_LASTKWH"] <= 100.0)
    base_b()
    return t.save()


def T13():
    """T13: interlocks. (a) limit 15 kW against about 100 kW (below what is left with every stage shed): the
    ladder sheds everything it has, then "peak limit not reachable"; the kitchen, lifts and the unmetered loads
    (never shed) stay on. (b) the fuse budget tight
    (I_set 8 A above the building on L1): CH05 at 6 A with stage 2 (every EV to 6 A) shed; the limit is lifted and
    the stage restored: the peak cap goes back to 16 A, the offer stays at what the fuse allows (<= 8 A)."""
    t = Test("T13", T13.__doc__)
    base_b()
    clock(0, 2, 0)
    wr(S_NONOISE=True, S_NIGHTKW=27.0, S_EHDEM1=True, S_EHDEM2=True, CH05_PLUG=True, CH11_PLUG=True)
    t.sample(60, 1.0)
    wr(PK_LIMIT=15.0, PK_RESETMAX=True)
    s = until_clk(t, 2 * H + 900, 5, extra=("PK_ALMNR", "S_KITKW", "S_UNMKW"), every=0.5)
    s = t.sample(120, 1.0, extra=("PK_ALMNR", "S_KITKW", "S_UNMKW"), stop=lambda r: r["PK_ALMNR"])
    e = rd("PK_ALMNR", "PK_STEP", "S_KITKW", "S_UNMKW", *["PK_SHED%d" % k for k in range(1, 8)],
           *["PK_AV%d" % k for k in range(1, 8)])
    left = [k for k in range(1, 8) if e["PK_AV%d" % k] and not e["PK_SHED%d" % k]]
    t.check("(a) ladder exhausted -> alarm", "ALMNR, no stage left with something to shed",
            "alarm %s, step %d, left %s" % (e["PK_ALMNR"], e["PK_STEP"], left), e["PK_ALMNR"] and not left)
    t.check("(a) never-shed loads on", "kitchen >= 1 kW, unmetered 2 kW", (e["S_KITKW"], e["S_UNMKW"]),
            e["S_KITKW"] >= 1.0 and abs(e["S_UNMKW"] - 2.0) < 0.01)
    base_b()
    clock(0, 2, 0)
    wr(S_NONOISE=True, S_NIGHTKW=12.0, S_VENTON=False)
    time.sleep(3)
    b1 = r1("BLD1")
    wr(ISET=round(b1 + 8.0, 1), PK_LIMIT=1.0)
    wr(CH05_PLUG=True)
    s = t.sample(180, 1.0, extra=("CH05_CAPPK", "PK_SHED2", "BLD1"), stop=lambda r: r["PK_SHED2"] and r["CH05_OFFER"] == 6.0)
    t.check("(b) stage 2 shed, CH05 at 6 A", "PK_SHED2, offer 6", (s["PK_SHED2"], s["CH05_OFFER"]), s["PK_SHED2"] and s["CH05_OFFER"] == 6.0)
    wr(PK_LIMIT=500.0)
    # limit 1 kW shed all seven stages; they come back in reverse order, one per 120 s: up to 14 model minutes.
    wr(WARP=5)
    s = t.sample(400, 1.0, extra=("CH05_CAPPK", "PK_SHED2", "CH05_ALLOC", "LM_A1"), stop=lambda r: not r["PK_SHED2"])
    wr(WARP=1)
    s = t.sample(60, 1.0, extra=("CH05_CAPPK", "PK_SHED2", "CH05_ALLOC", "LM_A1"))
    mx = max(r["CH05_OFFER"] for r in t.rows[-60:])
    t.check("(b) restored: cap 16, offer held by the fuse", "CAPPK 16, offer <= 8 A, alloc = floor(A1)",
            "cap %.0f, max offer %.0f, alloc %.0f, A1 %.1f" % (s["CH05_CAPPK"], mx, s["CH05_ALLOC"], s["LM_A1"]),
            not s["PK_SHED2"] and s["CH05_CAPPK"] == 16.0 and mx <= 8.0 and s["CH05_OFFER"] <= math.floor(s["LM_A1"]))
    base_b()
    return t.save()


def T14():
    """T14: PV surplus. Sunday 12:55 (an even model day: the profile's "today" prices, no cheap hour that would
    start the hot water heaters; sun at its height at 13:00 with the model's 06:00 sunrise and 14 h day), building
    30 kW, PV about 51 kW: CH05 in surplus-only mode. Pass: the PV session starts 300 s (+-2) after the surplus is
    there; cloud 0.9: once the surplus is below 3.5 kW the current is 0 at once and the PV session ends 600 s
    (-2..+10) later; EV energy taken from the grid
    <= 2 % of the EV energy. Then blend mode with the cloud: CH05 holds 6 A. WARP 5."""
    t = Test("T14", T14.__doc__)
    base_b()
    clock(6, 12, 55)
    wr(S_NONOISE=True, S_NIGHTKW=27.0, CH05_PVMODE=1)
    time.sleep(3)
    wr(CH05_PLUG=True, EV_KWH=0.0, EVGRID_KWH=0.0)
    t0 = r1("CLKS")
    ex = ("CH05_PVACT", "CH05_CAPPV", "PV_SURPLUS", "EV_KWH", "EVGRID_KWH")
    wr(WARP=5)
    s = t.sample(200, 0.2, extra=ex, stop=lambda r: r["CH05_PVACT"])
    d = s["CLKS"] - t0
    t.check("start after 5 min", "298..305 s", "%d s (surplus %.1f kW)" % (d, s["PV_SURPLUS"]), 298 <= d <= 305)
    s = t.sample(200, 1.0, extra=ex, stop=lambda r: r["CLKS"] - t0 >= 1200)
    t.check("charging on the surplus", "16 A", s["CH05_OFFER"], s["CH05_OFFER"] == 16.0)
    wr(S_CLOUD=0.9)
    t1 = r1("CLKS")
    s = t.sample(300, 0.2, extra=ex, stop=lambda r: not r["CH05_PVACT"])
    # the model's cloud has a 30 s filter: the surplus crosses the 3.5 kW stop level some 20 s after the cloud is
    # set. The 10 min count from that crossing (first sample below 3.5 kW, one model second apart at WARP 5).
    tb = min(r["CLKS"] for r in t.rows if r["CLKS"] >= t1 and r.get("PV_SURPLUS") is not None and r["PV_SURPLUS"] < 3.5)
    d = s["CLKS"] - tb
    zero = [r for r in t.rows if r.get("CH05_PVACT") and r["CLKS"] - tb > 2]
    t.check("cloud: current 0, PV session ends after 10 min", "offer 0 from 2 s after the surplus fell below 3.5 kW;"
            " ends 598..610 s after that", "%d s (cloud set %+d s before), offers %s" % (d, tb - t1, sorted({r["CH05_OFFER"] for r in zero})),
            598 <= d <= 610 and all(r["CH05_OFFER"] == 0 for r in zero))
    e = rd("EV_KWH", "EVGRID_KWH")
    pct = e["EVGRID_KWH"] / max(e["EV_KWH"], 1e-6) * 100
    t.check("EV grid import", "<= 2 % of the EV energy (EV energy > 1 kWh)", "%.3f of %.2f kWh (%.2f %%)" % (e["EVGRID_KWH"], e["EV_KWH"], pct),
            e["EV_KWH"] > 1.0 and pct <= 2.0)
    wr(CH05_PVMODE=2)
    s = t.sample(60, 1.0, extra=ex)
    t.check("blend: holds 6 A under the cloud", "offer 6", s["CH05_OFFER"], s["CH05_OFFER"] == 6.0)
    base_b()
    return t.save()


def T15():
    """T15: prices not valid. CH05 planned (plugs day 0 18:00, departs 07:00, 22 kWh: waiting). (a) not valid:
    alarm, signal normal, the car charges at once (scheduler mode 1, state 2) within 5 s; (b) valid again: the plan
    is back (mode 2, waiting); (c) tomorrow not published: no alarm at 17:59, the alarm at 18:00."""
    t = Test("T15", T15.__doc__)
    base_b()
    clock(0, 18)
    wr(CH05_DEP=D + 7 * H, CH05_REQKWH=22.0)
    wr(CH05_PLUG=True)
    t.sample(5, 1.0, extra=("CH05_SMODE", "SP_ALMINV", "CH05_ST"))
    wr(SP_FORCEINV=True)
    c0 = r1("CLKS")
    s = t.sample(10, 0.2, extra=("CH05_SMODE", "SP_ALMINV", "CH05_ST"), stop=lambda r: r["CH05_ST"] == 2)
    t.check("(a) not valid: alarm, normal, at once", "ALMINV, signal 0, SMODE 1, state 2 within 5 s",
            (s["SP_ALMINV"], s["SP_SIGNAL"], s["CH05_SMODE"], s["CH05_ST"], s["CLKS"] - c0),
            s["SP_ALMINV"] and s["SP_SIGNAL"] == 0 and s["CH05_SMODE"] == 1 and s["CH05_ST"] == 2 and s["CLKS"] - c0 <= 5)
    wr(SP_FORCEINV=False)
    s = t.sample(10, 0.5, extra=("CH05_SMODE", "SP_ALMINV", "CH05_ST"), stop=lambda r: r["CH05_SMODE"] == 2 and r["CH05_ST"] == 1)
    t.check("(b) valid again: plan back", "SMODE 2, state 1", (s["CH05_SMODE"], s["CH05_ST"]), s["CH05_SMODE"] == 2 and s["CH05_ST"] == 1)
    base_b()
    clock(0, 17, 59, 0)
    wr(SP_TOMMISS=True)
    time.sleep(2)
    a0 = r1("SP_ALMTOM")
    s = until_clk(t, 18 * H + 5, 10, extra=("SP_ALMTOM",), every=0.2)
    t.check("(c) tomorrow missing: alarm from 18:00", "no alarm at 17:59, alarm at 18:00", (a0, s["SP_ALMTOM"]), (not a0) and s["SP_ALMTOM"])
    base_b()
    return t.save()


def T16():
    """T16: counters. (a) import register preset 3 kWh below its maximum (entered as a meter replacement, so the
    jump is not refused): it wraps within the hour; one roll-over counted, no alarm, and the booked import of
    the whole run equals the model's own energy within 0.5 %. (b) a full model day at WARP 120 with cars charging:
    sub-meters + unmetered (2 kW x 24 h) against consumption (import - export + PV), the previous day's booked
    energies, within 0.5 %. (c) the PV register swapped to a new meter at 500 Wh without a replacement: nothing
    negative booked, alarm; the replacement entered: alarm off, booking goes on."""
    t = Test("T16", T16.__doc__)
    base_b()
    clock(0, 23, 50)
    for c in ("CH01", "CH05", "CH08"):
        wr(**{c + "_SOC0": 10.0})
    wr(CH01_PLUG=True, CH05_PLUG=True, CH08_PLUG=True)
    time.sleep(5)
    s0 = rd("MT_IMP_TOT", "TRUE_IMP", "MT_IMP_LAST", "MT_IMP_ROLLS", "REG_IMP")
    pre = 99999999 - 3000
    wr(MT_IMP_ROLD=s0["MT_IMP_LAST"], MT_IMP_RNEW=pre, MT_IMP_RAPPLY=True)
    time.sleep(0.3)
    wr(REG_SETIDX=1, REG_SETVAL=pre)
    s = until_clk(t, 2 * D + 30, 120, extra=("MT_IMP_ROLLS", "MT_IMP_ALM", "REG_IMP", "MT_IMP_TOT", "TRUE_IMP"), every=1.0)
    e = rd("MT_IMP_TOT", "TRUE_IMP", "MT_IMP_ROLLS", "MT_IMP_ALM", "MT_IMP_REJ")
    alm = any(r.get("MT_IMP_ALM") for r in t.rows)
    t.check("(a) one roll-over, no alarm", "ROLLS + 1, ALM never", (s0["MT_IMP_ROLLS"], e["MT_IMP_ROLLS"], alm),
            e["MT_IMP_ROLLS"] == s0["MT_IMP_ROLLS"] + 1 and not alm)
    booked = (e["MT_IMP_TOT"] - s0["MT_IMP_TOT"]) * 1000.0
    true = e["TRUE_IMP"] - s0["TRUE_IMP"]
    dev = abs(booked - true) / max(true, 1.0) * 100
    t.check("(a) booked import against the model", "within 0.5 % (and > 100 kWh)", "%.0f vs %d Wh (%.3f %%)" % (booked, true, dev),
            true > 100000 and dev <= 0.5)
    m = rd(*["MT_%s_PDAY" % x for x in ("IMP", "EXP", "PV", "HVAC", "LIGHT", "KIT", "EV", "LIFT")])
    cons = m["MT_IMP_PDAY"] - m["MT_EXP_PDAY"] + m["MT_PV_PDAY"]
    subs = sum(m["MT_%s_PDAY" % x] for x in ("HVAC", "LIGHT", "KIT", "EV", "LIFT")) + 2000 * 24
    dev = abs(subs - cons) / max(cons, 1) * 100
    t.note("previous day (model day 1), Wh: %s" % m)
    t.check("(b) sub-meters + unmetered against consumption", "within 0.5 % (EV > 0, PV > 0)",
            "%d vs %d Wh (%.3f %%)" % (subs, cons, dev), dev <= 0.5 and m["MT_EV_PDAY"] > 0 and m["MT_PV_PDAY"] > 0)
    clock(2, 12)
    time.sleep(3)
    p0 = rd("MT_PV_TOT", "MT_PV_REJ", "MT_PV_LAST", "REG_PV")
    wr(REG_SETIDX=3, REG_SETVAL=500)
    p = t.sample(30, 1.0, extra=("MT_PV_ALM", "MT_PV_TOT", "MT_PV_REJ"), stop=lambda r: r["MT_PV_ALM"])
    time.sleep(5)
    p1 = rd("MT_PV_TOT", "MT_PV_ALM", "MT_PV_REJ", "REG_PV")
    t.check("(c) swap: alarm, nothing negative booked", "ALM, TOT not below before, REJ up",
            (p1["MT_PV_ALM"], p0["MT_PV_TOT"], p1["MT_PV_TOT"], p1["MT_PV_REJ"] - p0["MT_PV_REJ"]),
            p1["MT_PV_ALM"] and p1["MT_PV_TOT"] >= p0["MT_PV_TOT"] - 0.001 and p1["MT_PV_REJ"] > p0["MT_PV_REJ"])
    wr(MT_PV_ROLD=p0["MT_PV_LAST"], MT_PV_RNEW=500, MT_PV_RAPPLY=True)
    time.sleep(3)
    wr(WARP=20)
    time.sleep(10)
    wr(WARP=1)
    p2 = rd("MT_PV_TOT", "MT_PV_ALM")
    t.check("(c) replacement entered: alarm off, booking on", "ALM off, TOT grows", (p2["MT_PV_ALM"], p1["MT_PV_TOT"], p2["MT_PV_TOT"]),
            not p2["MT_PV_ALM"] and p2["MT_PV_TOT"] > p1["MT_PV_TOT"])
    base_b()
    return t.save()


def T9():
    """T9: a weekday with 12 cars at WARP 60. Cars arrive 07:00..09:00 with departures 15:00..18:00 and 8..30 kWh
    (two class 1, two class 3 per chargers.json; three single-phase). Pass: never above the fuse (250 A), the main
    above I_set + 1 A for no run longer than 10 s (judged by the monitor: total time over, last time over); every
    feasible departure met (each car the scheduler planned: session log, the kWh reached before the departure),
    the at-risk ones listed with what they got, and at least one car
    planned rather than at once (otherwise the scheduler was not tested)."""
    t = Test("T9", T9.__doc__)
    base_b()
    clock(1, 6, 50)
    cars = []
    for i, c in enumerate(CHS):
        arr = 7 * H + i * 600
        dep = 15 * H + (i % 4) * H
        kwh = [8, 12, 15, 20, 25, 30][i % 6]
        ph = 1 if i in (3, 7, 10) else 3
        cars.append((c, arr, dep, kwh, ph))
        wr(**{c + "_PH": ph, c + "_SOC0": 15.0, c + "_DEP": D + dep, c + "_REQKWH": float(kwh)})
    wr(MON_ARM=True, MON_TOL=1.0)
    n0 = r1("SL_COUNT")
    plugged, gone, risk = set(), set(), set()
    wr(WARP=60)
    while len(gone) < len(cars):
        s = t.sample(1, 1.0, extra=tuple(c + "_RISK" for c in CHS))
        now = s["CLKS"] - D
        kv = {}
        for c, arr, dep, kwh, ph in cars:
            if s.get(c + "_RISK"):
                risk.add(c)
            if c not in plugged and arr <= now:
                kv[c + "_PLUG"] = True
                plugged.add(c)
            if c in plugged and c not in gone and dep <= now:
                kv[c + "_PLUG"] = False
                gone.add(c)
        if kv:
            wr(**kv)
        if now > 20 * H:
            break
    wr(WARP=1)
    time.sleep(2)
    m = rd("MON_MAXM", "MON_OVERFUSE", "MON_OVERS", "MON_MAXRUN", "SL_COUNT")
    t.check("never above the fuse", "max < 250 A", "%.1f A" % m["MON_MAXM"], m["MON_MAXM"] < 250.0 and m["MON_OVERFUSE"] == 0)
    t.check("no run above I_set + 1 A longer than 10 s", "longest run <= 10 s", "%.1f s (%.0f s over in all)"
            % (m["MON_MAXRUN"], m["MON_OVERS"]), m["MON_MAXRUN"] <= 10.0)
    n = m["SL_COUNT"] - n0
    res = {}
    for pg in range((n + 9) // 10):
        wr(SL_PAGE=pg)
        time.sleep(0.5)
        for ln in range(1, 11):
            r = rd(*["SL_%d_%s" % (ln, x) for x in ("NO", "CH", "KWH", "DEP", "RISK")])
            if r["SL_%d_NO" % ln] > n0:
                res["CH%02d" % r["SL_%d_CH" % ln]] = (r["SL_%d_DEP" % ln], r["SL_%d_RISK" % ln], round(r["SL_%d_KWH" % ln], 2))
    wr(SL_PAGE=0)
    t.note("sessions (dep met, at risk, kWh): %s; called at risk while plugged: %s" % (res, sorted(risk)))
    bad = [c for c, (dm, rk, k) in res.items() if dm != 1]
    planned = [c for c, (dm, rk, k) in res.items() if not rk]
    t.check("12 sessions logged", "12", len(res), len(res) == 12)
    t.check("the scheduler planned cars (not all at once)", ">= 1 session never at risk", planned, len(planned) >= 1)
    req = {c: kwh for c, arr, dep, kwh, ph in cars}
    t.check("every feasible departure met: each car the scheduler planned (never at risk)", "none missed",
            [c for c in bad if c in planned] or "none", not [c for c in bad if c in planned])
    t.note("at risk and missed (the day asks %d kWh against the peak limit's EV capacity; an at-risk car charges at "
           "once and is listed, as the task's T9 says): %s" % (sum(req.values()),
           {c: "%.2f of %d kWh" % (res[c][2], req[c]) for c in bad if c not in planned} or "none"))
    wr(MON_ARM=False)
    base_b()
    return t.save()


TESTS = {f.__name__: f for f in (T9, T10, T11, T12, T13, T14, T15, T16)}

if __name__ == "__main__":
    bad = 0
    for a in sys.argv[1:]:
        try:
            ok = TESTS[a.upper()]()
        except Exception as ex:
            print("%s ERROR %s" % (a, ex))
            try:
                base_b()
            except Exception:
                pass
            ok = False
        bad += 0 if ok else 1
    sys.exit(1 if bad else 0)
