#!/usr/bin/env python3
"""A record without a verdict, offline on the blocks of src/ (the ST runner of the pump station), TS 0: what a second
call after a start that comes late reaches. Before a step is measured no call is a pause; 2.0.0 counted the true time
of the second call, at most 30 s (record results/secondlate-2.0.0.txt), 2.1.0 counts at most 1 s (results/
secondlate.txt). The second call 5 s or 30 s after the first, then a 0.1 s task:

  F  LibAnalog FiltT 2 s, the signal 20 % in the first call and 80 % from the second call on: Pv in the first 12
     calls, beside the same start with the second call counted 1 s (its time of the last call set 1 s before that
     call, as a client could write it). The filter is not reached: the first calls after a start show the signal as
     it is (no middle one of three stood before them), so Pv is the same either way.
  T  LibTotal at a flow of 10 units/s: what the second call adds.
  R  the run hours of LibMotor and LibMotorVsd (running, feedback on): what the second call adds.
  D  LibAnalog LimH 80, DlyHL 5 s, the value at 90 % from the first call on: when H comes, counted from the second
     call.

    python3 secondlate.py [src folder]        prints the rows (no verdict; exit 0)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")


def calls(b, steps_ms):
    for ms in steps_ms:
        stsim.NOW_MS += ms
        b.run()


def main():
    sys.path.insert(0, HERE)
    from tests import srcid
    print("made from: sources %s, blocks %s (%s)" % (srcid(SRC), srcid(SRC, "Lib"), os.path.relpath(SRC, HERE)))
    for late in (5000, 30000):
        print("second call %g s after the first" % (late / 1000.0))
        rows = {}
        for form in ("as built", "counted 1 s"):
            a = stsim.load(SRC, "LibAnalog")
            a.set(Raw=7.2, FiltT=2.0)                     # 20 % of 4..20 mA
            calls(a, [0])
            pv = [a.v("Pv")]
            a.set(Raw=16.8)                               # 80 %
            if form == "counted 1 s":
                et = getattr(a, "zcet") + late - 1000
                setattr(a, "zcetold", et)
                setattr(a, "zcetol2", et)
            calls(a, [late])
            cyc = float(getattr(a, "zcyc"))
            pv.append(a.v("Pv"))
            for _ in range(10):
                calls(a, [100])
                pv.append(a.v("Pv"))
            rows[form] = pv
            print("  F LibAnalog FiltT 2, 20 -> 80 %% at the second call, %s (counts %g s): Pv %s"
                  % (form, round(cyc, 3), " ".join("%.1f" % x for x in pv)))
        print("  F the same Pv either way: %s" % (rows["as built"] == rows["counted 1 s"]))
        t = stsim.load(SRC, "LibTotal")
        t.set(Flow=10.0)
        calls(t, [0])
        a0 = t.v("Total")
        calls(t, [late])
        print("  T LibTotal flow 10/s: the second call adds %.1f units" % (t.v("Total") - a0))
        for blk in ("LibMotor", "LibMotorVsd"):
            m = stsim.load(SRC, blk)
            m.set(OvlOk=True, OpMode=2, AutoCmd=True, RunFb=True, MaxStarts=0)
            calls(m, [0])
            h0 = m.v("RunHrs")
            calls(m, [late])
            print("  R %s running: the second call adds %.1f s of run hours" % (blk, (m.v("RunHrs") - h0) * 3600.0))
        a = stsim.load(SRC, "LibAnalog")
        a.set(Raw=18.4, LimH=80.0, LimHH=95.0, DlyHL=5.0)
        calls(a, [0, late])
        h = "in the second call" if a.v("H") else None
        t = 0
        while h is None and t < 10000:
            calls(a, [100])
            t += 100
            if a.v("H"):
                h = "%.1f s after the second call" % (t / 1000.0)
        print("  D LibAnalog DlyHL 5 s, above LimH from the first call: H %s" % h)


if __name__ == "__main__":
    main()
