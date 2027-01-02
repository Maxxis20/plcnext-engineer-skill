#!/usr/bin/env python3
"""Two records without a verdict, offline on the blocks of src/ (the ST runner of the pump station), TS 0:

  G1  what a pause leaves out of a sum of time. A pause call counts MIN(true time, MAX(usual step, 1 s)), 30 s at
      most, so a totaliser or a run-hours counter loses the rest of the gap. LibTotal at a steady flow of 10 units/s,
      and the run hours of LibMotor and LibMotorVsd (running, feedback on), after 50 calls of the task: one call comes
      late, and the sum it adds in that call stands beside the true time of the gap. 1.x counted one TS per call,
      whatever the gap: it lost more (a 0.1 s task, a gap of 5 s: 1.x adds 1 unit).
  G2  the second call after a start, late. Before a step is measured no call is a pause; the second call counts the
      true time, at most 1 s (from 2.1.0 on; 2.0.0: at most 30 s). LibPid with the bench's tuning (Kp 2, Ti 60, Td 0, Dir FALSE, set value 50), PV
      48 standing (an error of 2 %), Auto from the first call; the second call 5 s or 30 s after the first, then a
      0.1 s task: the output beside the same start whose second call counts 1 s (its time of the last call set 1 s
      before that call, as a client could write it), at the second call and 10 s, 60 s and 300 s after it. The
      outputs agree: the second call enters the controller bumpless, its step is never integrated.

    python3 gaploss.py [src folder]        prints the rows (no verdict; exit 0)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")


def calls(p, steps_ms):
    for ms in steps_ms:
        stsim.NOW_MS += ms
        p.run()


def g1():
    print("G1 a pause and a sum of time: the sum added in the late call against the true time of the gap")
    for task, gap in ((100, 5000), (100, 30000), (1000, 10000), (2000, 9000)):
        t = stsim.load(SRC, "LibTotal")
        t.set(Flow=10.0)                                   # Run: TRUE by default
        calls(t, [0] + [task] * 50)
        a0 = t.v("Total")
        calls(t, [gap])
        add = t.v("Total") - a0
        print("  LibTotal, flow 10/s, %g s task, one call %g s after the last: adds %.1f units, true %.1f (lost %.1f)"
              % (task / 1000.0, gap / 1000.0, add, 10.0 * gap / 1000.0, 10.0 * gap / 1000.0 - add))
    for blk in ("LibMotor", "LibMotorVsd"):
        for task, gap in ((100, 5000), (100, 30000), (2000, 9000)):
            m = stsim.load(SRC, blk)
            m.set(OvlOk=True, OpMode=2, AutoCmd=True, RunFb=True, MaxStarts=0)
            calls(m, [0] + [task] * 50)
            h0 = m.v("RunHrs")
            calls(m, [gap])
            add = (m.v("RunHrs") - h0) * 3600.0
            print("  %s running, %g s task, one call %g s after the last: run hours add %.2f s, true %.1f s"
                  % (blk, task / 1000.0, gap / 1000.0, add, gap / 1000.0))


def g2():
    print("G2 the second call after a start, late: LibPid Kp 2, Ti 60, Td 0, Dir FALSE, set value 50, PV 48, Auto")
    for late in (5000, 30000):
        outs = {}
        for form in ("true", "1s"):
            p = stsim.load(SRC, "LibPid")
            p.set(Kp=2.0, Ti=60.0, Td=0.0, Dir=False, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0, SpRate=0.0,
                  OutLo=0.0, OutHi=100.0, OpSp=50.0, OpMode=2, OpOut=50.0, Pv=48.0, BadAct=0)
            calls(p, [0])
            if form == "1s":                               # the time of the last call 1 s before the second call
                et = getattr(p, "zcet") + late - 1000
                setattr(p, "zcetold", et)
                setattr(p, "zcetol2", et)
            calls(p, [late])
            row = [p.v("Out"), round(float(getattr(p, "zcyc")), 3)]
            for n in (100, 500, 2400):                     # 10 s, 60 s, 300 s after the second call
                calls(p, [100] * n)
                row.append(p.v("Out"))
            outs[form] = row
        a, b = outs["true"], outs["1s"]
        print("  second call %g s after the first: counted %g s / %g s; output at it %.3f / %.3f, 10 s after %.3f / "
              "%.3f, 60 s after %.3f / %.3f, 300 s after %.3f / %.3f (as built / counted 1 s)"
              % (late / 1000.0, a[1], b[1], a[0], b[0], a[2], b[2], a[3], b[3], a[4], b[4]))
    print("  the same output either way: the second call enters the controller bumpless (the integral is taken from the "
          "output), so its step never reaches the integral. LibAnalog's filter does not take it either (the first calls "
          "after a start show the signal as it is); the delays and the totals count what the call counts "
          "(secondlate.py)")


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    import commonport
    print(commonport.made_from())
    g1()
    g2()
