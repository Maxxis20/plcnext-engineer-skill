#!/usr/bin/env python3
"""Run hours of this example's drive blocks (src/LibMotor, src/LibMotorVsd: ports of the library's blocks) with a
given TS, offline on the ST runner: the motor running (Auto, feedback on), 100 calls, the run hours beside the true
run time, 100 x TS, within one second (whole seconds are paid, a remainder below one second waits). The ports of 1.x
paid at most one second per call, so above TS 1 s they ran slow by the factor TS (the library's known fault of 1.x,
repaired in its 2.0.0 and here in the round after it). The rows of TS 0.1 and 1 s pass on the ports before the repair
too: they are guards. This example gives every call its step, at most 1 s (MAIN: DTS), so the fault never reached
the station; the rows drive the blocks alone.

    python3 offline/hrscheck.py [src folder]        exit 0 when all pass
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stsim  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "src")
fails = []

if __name__ == "__main__":
    sys.path.insert(0, os.path.join(HERE, "..", "..", "devlib"))
    from tests import srcid
    print("made from: sources %s, blocks %s" % (srcid(SRC), srcid(SRC, "Lib")))
    for blk in ("LibMotor", "LibMotorVsd"):
        for ts in (0.1, 1.0, 2.0, 5.0, 30.0):
            m = stsim.load(SRC, blk)
            m.set(OvlOk=True, OpMode=2, AutoCmd=True, RunFb=True, MaxStarts=0, TS=ts)
            m.run()                                    # the start
            h0 = m.v("RunHrs")
            for _ in range(100):
                stsim.NOW_MS += int(round(ts * 1000))
                m.run()
            got = (m.v("RunHrs") - h0) * 3600.0
            ok = abs(got - 100 * ts) <= 1.0 + 1e-3
            guard = " (GUARD: passes on the ports before the repair too)" if ts <= 1.0 else ""
            print("  %s %-11s TS %g s, 100 calls running: run hours add %g s%s, got %.1f s"
                  % ("ok  " if ok else "FAIL", blk, ts, 100 * ts, guard, got))
            if not ok:
                fails.append(blk)
    print("%d failed" % len(fails))
    sys.exit(1 if fails else 0)
