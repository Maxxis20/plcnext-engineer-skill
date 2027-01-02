#!/usr/bin/env python3
"""The start of the pressure controller (PIC, LibPid of this example's src/) with ONE wrong measured value in the call
that starts it. Offline on the ST runner (../pumpstn/offline/stsim.py), the block alone with the tuning of MAIN (Kp 15,
Ti 20 s, Td 0, reverse acting, PV 0..1000 kPa, output 25..100 %, TS 0.1 s given as MAIN's DTS at WARP 1): the set
value 630 kPa from the master (Cas), the PV standing at 630 kPa, the output in Man at 60 %. Then Man to Cas, and in
that one call the PV is wrong by +30 or -30 kPa (3 % of span); the twin gets the right PV. The output's largest
distance from the twin's over the next 60 s must stay within 1 point of output (the published README's known fault:
the start takes ONE measured value; the device library's blocks from 2.0.0 on start from the middle one of three).

    python3 startrow.py [src folder]        exit 0 when both rows pass
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")


def pid():
    p = stsim.load(SRC, "LibPid")
    p.set(Kp=15.0, Ti=20.0, Td=0.0, Dir=False, PvLo=0.0, PvHi=1000.0, SpLo=0.0, SpHi=1000.0, SpRate=0.0, OutLo=25.0,
          OutHi=100.0, BadAct=0, SafeOut=60.0, TS=0.1, OpMode=1, OpOut=60.0, OpSp=630.0, SpExt=630.0, Pv=630.0)
    return p


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(HERE, "..", "devlib"))
    from tests import srcid
    where = os.path.relpath(SRC, HERE) if os.path.abspath(SRC).startswith(HERE + os.sep) else "a copy outside this folder"
    print("made from: sources %s, blocks %s (%s)" % (srcid(SRC), srcid(SRC, "Lib"), where))
    fails = 0
    for wrong in (30.0, -30.0):
        a, b = pid(), pid()
        for _ in range(50):
            stsim.NOW_MS += 100
            a.run()
            b.run()
        a.set(OpMode=3, Pv=630.0 + wrong)
        b.set(OpMode=3)
        worst, at = 0.0, 0
        for i in range(600):
            stsim.NOW_MS += 100
            a.run()
            b.run()
            a.set(Pv=630.0)
            d = abs(a.v("Out") - b.v("Out"))
            if d > worst:
                worst, at = d, i
        ok = worst <= 1.0
        fails += not ok
        print("  %s PV %+g kPa in the call Man -> Cas: output within 1 point of the twin over 60 s, got %.2f points "
              "(%.1f s after the switch)" % ("ok  " if ok else "FAIL", wrong, worst, at * 0.1))
    print("%d failed" % fails)
    sys.exit(1 if fails else 0)
