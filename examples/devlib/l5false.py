#!/usr/bin/env python3
"""The worst loop of line (f) of the price box (two wrong readings behind the fault, l5grid.py) and the rows that
show what it needs: 2.1.0 (src/) against the LibPid and LibAnalog published as 2.0.0 (commit 1dd17159) and the plain
law behind the same 2.1.0 LibAnalog (l5price.py's loop). The loop: integrating tank, SafeOut 30, calls of 1 s, Kp 2
Ti 10 Td 0, FiltT 10, load +15 from 10 s before a fault of 30 s, the readings 30 % too low in good calls 1 and 2
behind it, BadDly 0.5 s. Each row changes one thing; a row "L5 behind 2.0.0's LibAnalog" runs this LibPid behind the
LibAnalog of 2.0.0 (its filter goes on from the held value). Columns: added up % s / peak % / largest step.

    python3 l5false.py > results/l5false.txt"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv = sys.argv[:1]
import l5price as P  # noqa: E402

BD = [0.5]
_put = P.put


def put(p, **kv):
    if "BadDly" in kv:
        kv["BadDly"] = BD[0]
    _put(p, **kv)


P.put = put


def main():
    from tests import srcid
    pub = P.git_src("1dd17159")
    mix = tempfile.mkdtemp(prefix="l5false-")
    shutil.copytree(os.path.join(pub, "LibAnalog"), os.path.join(mix, "LibAnalog"))
    shutil.copytree(os.path.join(P.SRC, "LibPid"), os.path.join(mix, "LibPid"))
    print("made from: sources %s, blocks %s (src); 2.0.0: commit 1dd17159 (published 2.0.0)" % (
        srcid(P.SRC), srcid(P.SRC, "Lib")))
    base = dict(tank=1, act=1, safe=30.0, T=1.0, kp=2, ti=10, td=0, filt=10, load=15, wrong=(1, 2, -30.0))

    def row(n, kw, laws=(("2.1.0", P.SRC), ("2.0.0", pub), ("plain law", "plain"))):
        print("%-40s %s" % (n, "   ".join("%s %.1f / %.2f / %.2f" % ((lb,) + P.loop(s, **kw)) for lb, s in laws)))
    row("the loop", base)
    row("Ti 60", dict(base, ti=60))
    row("Ti 300", dict(base, ti=300))
    row("FiltT 0", dict(base, filt=0))
    row("FiltT 2", dict(base, filt=2))
    row("L5 behind 2.0.0's LibAnalog", base, (("L5 + LibAnalog 2.0.0", mix),))
    for bdly in (1.0, 2.0, 3.0, 4.0, 5.0):
        BD[0] = bdly
        row("BadDly %g s" % bdly, base)
    for bdly in (0.5, 2.0, 3.0, 4.0, 5.0):
        BD[0] = bdly
        row("from good call 0 (the first two), BadDly %g s" % bdly, dict(base, wrong=(0, 2, -30.0)))
    print("the placement against BadDly (the readings right: the same loop without wrong readings):")
    for k in (0, 1, 2, 3):
        for bdly in (0.5, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0):
            BD[0] = bdly
            a = P.loop(P.SRC, **dict(base, wrong=(k, 2, -30.0)))
            r = P.loop(P.SRC, **dict(base, wrong=None))
            print("  wrong in good calls %d and %d (counted from 0), BadDly %g s: 2.1.0 %.1f / %.2f, right readings %.1f / %.2f"
                  % (k, k + 1, bdly, a[0], a[1], r[0], r[1]))
    BD[0] = 0.5
    for k in (0, 2, 3, 4):
        row("the two wrong from good call %d" % k, dict(base, wrong=(k, 2, -30.0)))
    row("calls of 0.1 s", dict(base, T=0.1))


if __name__ == "__main__":
    main()
