#!/usr/bin/env python3
"""Run hours with a given TS (LibMotor, LibMotorVsd). The blocks published as 1.x pay out at most one second of run
time per call, so with a given TS above 1 s their run hours run slow by the factor TS (their known fault; record
results/runhours-1.x.txt). 2.0.0 pays whole seconds: the rows are the true run time (results/runhours.txt).
Offline on the blocks of src/ (the ST runner of the pump station): the motor running (Auto, feedback on), TS given,
the run hours after 100 calls beside the true run time, 100 x TS.

    python3 runhours.py [src folder]        prints the rows (no verdict; exit 0)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")

if __name__ == "__main__":
    sys.path.insert(0, HERE)
    from tests import srcid
    print("made from: sources %s, blocks %s (%s)" % (srcid(SRC), srcid(SRC, "Lib"), os.path.relpath(SRC, HERE)))
    for blk in ("LibMotor", "LibMotorVsd"):
        for ts in (0.1, 1.0, 2.0, 5.0):
            m = stsim.load(SRC, blk)
            m.set(OvlOk=True, OpMode=2, AutoCmd=True, RunFb=True, MaxStarts=0, TS=ts)
            m.run()                                    # the start
            h0 = m.v("RunHrs")
            for _ in range(100):
                stsim.NOW_MS += int(round(ts * 1000))
                m.run()
            got = (m.v("RunHrs") - h0) * 3600.0
            print("  %-11s TS %.1f s, 100 calls running: run hours add %.1f s, true %.1f s (%.2f of it)"
                  % (blk, ts, got, 100 * ts, got / (100 * ts)))
