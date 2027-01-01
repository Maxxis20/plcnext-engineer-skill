#!/usr/bin/env python3
"""A record without a verdict, offline on the blocks of src/ (the ST runner of the pump station), TS 0: LibAnalog
after a restart into a sensor fault (the first 10 calls 0 mA, then 12 mA = 50 %), FiltT 0, one reading 30 % wrong
(too high or too low) in good call 1, 2 or 3, BadDly 0 and 0.5 s, calls of 0.1 and 1 s: the good call in which Bad
goes, and Pv in every call in which Bad is FALSE that lies more than 1 % from 50.

    python3 restartwrong.py [src folder]        prints the rows (exit 0)
"""
import os
import sys
from itertools import product

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")


def main():
    sys.path.insert(0, HERE)
    from tests import srcid
    print("made from: sources %s, blocks %s (%s)" % (srcid(SRC), srcid(SRC, "Lib"), os.path.relpath(SRC, HERE)))
    for d, T, k, sg in product((0.0, 0.5), (0.1, 1.0), (1, 2, 3), (4.8, -4.8)):
        a = stsim.load(SRC, "LibAnalog")
        a.set(BadDly=d, FiltT=0.0)
        g, goes, shown = 0, None, []
        for i in range(40):
            raw = 0.0
            if i >= 10:
                g += 1
                raw = 12.0 + (sg if g == k else 0.0)
            a.set(Raw=raw)
            stsim.NOW_MS += 0 if i == 0 else round(T * 1000)
            a.run()
            if g and goes is None and not a.v("Bad"):
                goes = g
            if not a.v("Bad") and abs(a.v("Pv") - 50.0) > 1.0:
                shown.append("good call %d: Pv %.1f" % (g, a.v("Pv")))
        print("  BadDly %g, calls of %g s, %+.0f %% in good call %d: Bad goes in good call %s; shown: %s"
              % (d, T, sg / 0.16, k, goes, "; ".join(shown) or "none"))


if __name__ == "__main__":
    main()
