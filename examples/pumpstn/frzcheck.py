#!/usr/bin/env python3
"""Known fault of the station's frozen-transmitter check (code 2), offline (offline/stsim.py), found by reading.

The check wants a rise of the pumped flow "at least 120 s ago" and a pump still running. Its rise time counts from
the FIRST rise of the level's window, and a stop does not end the window: a pump that runs a short time, stops and
starts again later latches code 2 in the call of the second start, with no time for the level to answer.

Case: Station 1, Pump02/03 Off, the level held at 1.30 m (above the duty start). Pump01 in Auto starts; after one
call of running it is put Off for OFF s (argument, default 700: the second start after the 600 s window is full;
300 is the control: the latch then comes when the window is full, with the pump running 293 s, as designed),
then back to Auto. Printed: the call of the latch (seconds after the second
start), what the station does then (state, phase, pumps, floats) for 2 h, and what clears it.
Pass (the fault repaired): no latch within 120 s of the second start. FAILS on the sources of 2026-12-30.

    python3 frzcheck.py [OFF]                 the sources in src/
    python3 frzcheck.py two                   two pumps: A runs on, B starts and trips after 5 s
    PUMPSTN_SRC=<other sources> python3 frzcheck.py
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if "--offline" not in sys.argv:
    sys.argv.append("--offline")
import faults                                         # noqa: E402
from faults import Offline                            # noqa: E402

OFF = int(next((a for a in sys.argv[1:] if a.isdigit()), "700"))   # seconds Off between the starts
COLS = ["S1_LtCode", "S1_State", "S1_Phase", "S1_NRun", "S1P1_Running", "S1W_LoFloat", "S1W_HiFloat", "S1W_Lvl"]


def row(s):
    return [s.t] + [s.v(n) for n in COLS]


def frz(s):
    o = s.p.fbs1s
    return dict(zFrzT=round(o.zfrzt, 1), zFrzChg=bool(o.zfrzchg), zFrzRiseT=round(o.zfrzriset, 1))


def main():
    s = Offline()
    s.set(S1P2_OpMode=0, S1P3_OpMode=0, S1P1_OpMode=2)
    s.inj(1, LvlForce=1.30)
    t1 = s.run(1200, until=lambda s: s.v("S1P1_Running"))
    print("first start of Pump01 at t = %s s; %s" % (t1, frz(s)))
    s.run(1)
    s.set(S1P1_OpMode=0)
    s.run(1, until=None)
    print("Pump01 Off at t = %d s (ran %d s); %s" % (s.t, s.t - t1, frz(s)))
    s.run(OFF)
    print("Pump01 back to Auto at t = %d s; LtCode %d; %s" % (s.t, s.v("S1_LtCode"), frz(s)))
    s.set(S1P1_OpMode=2)
    t2 = s.run(1200, until=lambda s: s.v("S1P1_Running"))
    print("second start at t = %s s; LtCode %d; %s" % (t2, s.v("S1_LtCode"), frz(s)))
    tl = s.run(600, until=lambda s: s.v("S1_LtCode") == 2) if s.v("S1_LtCode") != 2 else s.t
    lat = None if tl is None or t2 is None else tl - t2
    print("code 2 latched at t = %s s: %s s after the second start" % (tl, lat))
    hist, last = [], None
    for _ in range(7200):
        s.run(1)
        r = row(s)
        if r[1:] != last:
            hist.append(r)
            last = r[1:]
    print("the 2 h after (changes only): t, " + ", ".join(COLS))
    for r in hist[:40]:
        print("  ", r)
    print("LtCode after 2 h: %d" % s.v("S1_LtCode"))
    s.set(S1_OpReset=True)
    s.run(2)
    print("after S1_OpReset: LtCode %d, NRun %d" % (s.v("S1_LtCode"), s.v("S1_NRun")))
    ok = lat is None or lat >= 120
    print("frzcheck %s: latch %s s after the second start (pass: none, or >= 120 s)" % ("PASS" if ok else "FAIL", lat))
    return 0 if ok else 1


def two():
    """the relative found by another build: pump A runs on, pump B starts and trips after 5 s, the level stands still
    (inflow = A's flow, here the level held at 1.60 m above the assist start, moved once to 1.61 m with A alone): pass: no latch within 1200 s"""
    s = Offline()
    s.set(S1P1_OpMode=2, S1P2_OpMode=0, S1P3_OpMode=0)
    s.inj(1, LvlForce=1.60)
    run = lambda s: [p for p in (1, 2) if s.v("S1P%d_Running" % p)]
    ta = s.run(1200, until=lambda s: len(run(s)) >= 1)
    a = run(s)[0]
    s.run(200)
    s.inj(1, LvlForce=1.61)            # the level moves once with A alone: the window starts again, A its floor
    s.run(2)
    print("A alone 200 s, the level moved 10 mm: %s" % frz(s))
    s.set(S1P2_OpMode=2)
    tb = s.run(1200, until=lambda s: len(run(s)) >= 2)
    b = 3 - a
    print("A = Pump%02d running at t = %s s, B = Pump%02d started at t = %s s; %s" % (a, ta, b, tb, frz(s)))
    s.run(5)
    s.inj(1, **{"Trip%d" % b: True})
    s.run(1)
    tt = s.t
    print("B tripped at t = %d s; running %s; %s" % (tt, run(s), frz(s)))
    tl = s.run(1200, until=lambda s: s.v("S1_LtCode") == 2)
    print("code 2 latched at t = %s s: %s s after the trip; running %s; %s" % (tl, None if tl is None else tl - tt,
                                                                             run(s), frz(s)))
    s.run(300)
    print("300 s later: LtCode %d, State %d, Phase %d, NRun %d" % (s.v("S1_LtCode"), s.v("S1_State"),
                                                                  s.v("S1_Phase"), s.v("S1_NRun")))
    ok = tl is None
    print("frzcheck two %s: latch %s s after the trip (pass: none within 1200 s)" % ("PASS" if ok else "FAIL",
                                                                                     None if tl is None else tl - tt))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(two() if "two" in sys.argv[1:] else main())
