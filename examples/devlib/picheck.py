#!/usr/bin/env python3
"""The small PI blocks of the examples side by side with the plain law.

The plain law is written here in Python, apart from the block: P + I, the integral integrates unless the output is at
the limit the P part pushes towards (conditional integration), only the output is limited. The block runs in stsim
with the same inputs. Cases: from tracking 40 % (FB_PI of ahu01 / confroom; dh-ex2 starts from 0) into control with
an error of +45, -45 and 0 (dh-ex2 has no tracking: its integral is set to 40 - P), then ONE sample of the
measurement 60 off either way. The outputs must agree within 0.5 % in every call. The form 'I := HI - P' fails: the bad
sample is taken into the integral, the output sits at a limit until TI has worked it back.

    python3 picheck.py [<dir with the FB_PI folders of ahu01 and dh-ex2>]   (default: the examples themselves)"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim                                         # noqa: E402

TS, KP, TI = 0.1, 2.0, 60.0
fails = []


def check(label, ok, value):
    print("%-4s %s %s" % ("ok" if ok else "FAIL", label, value))
    if not ok:
        fails.append(label)


class Plain:
    def __init__(self, i0):
        self.i = i0

    def run(self, e, lo=0.0, hi=100.0):
        p = KP * e
        u = p + self.i
        if not ((u >= hi and p > 0.0) or (u <= lo and p < 0.0)):
            self.i += KP * e * TS / TI
        return min(hi, max(lo, p + self.i))


def alone(src):
    """the FB_PI folder alone (stsim loads every folder of a source tree)"""
    import shutil, tempfile
    d = tempfile.mkdtemp(prefix="picheck-")
    shutil.copytree(os.path.join(src, "FB_PI"), os.path.join(d, "FB_PI"))
    return d


def ahu(src):
    p = stsim.load(alone(src), "FB_PI")
    p.set(KP=KP, TI=TI, DZ=0.0, REV=False, LO=0.0, HI=100.0, TS=TS, TRK=40.0, EN=False)
    return p


def dh(src):
    p = stsim.load(alone(src), "FB_PI")
    p.set(PBAND=100.0 / KP, TI=TI, DZ=0.0, TS=TS, ENABLE=False)
    return p


def case(kind, src, label, e0, bad):
    """into control at error e0 from 40 % (ahu: tracking 40; dh: its integral set to 40 - P, as if it had run
    there), then one sample of the measurement bad off at 10 s; 120 s side by side"""
    blk = ahu(src) if kind == "ahu" else dh(src)
    sp = 50.0
    blk.set(SP=sp, PV=sp - e0)
    blk.run()
    blk.set(**({"EN": True} if kind == "ahu" else {"ENABLE": True}))
    if kind == "dh":
        blk.set(rI=40.0 - KP * e0)
    ref = Plain(40.0 - KP * e0)
    worst = 0.0
    for k in range(1200):
        pv = sp - e0 + (bad if k == 100 else 0.0)
        blk.set(PV=pv)
        blk.run()
        u = ref.run(sp - pv)
        worst = max(worst, abs(blk.v("Y") - u))
    check("%s %s: %s, one sample %+g off: block and plain law agree in every call (worst %.2f %%; at 120 s %.2f / %.2f)"
          % (kind, os.path.relpath(src, os.path.join(HERE, "..")) if base_in(src) else src.split("/")[-1], label, bad, worst, blk.v("Y"), u), worst < 0.5, round(worst, 3))


def base_in(src):
    return os.path.abspath(src).startswith(os.path.abspath(os.path.join(HERE, "..")))


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else None
    srcs = {"ahu": [os.path.join(base or os.path.join(HERE, ".."), d) for d in
                    (("ahu",) if base else ("ahu01/src", "confroom/src"))],
            "dh": [os.path.join(base or os.path.join(HERE, ".."), d) for d in
                   (("dh",) if base else ("dh-ex2/src", "pidtune/dh/src"))]}
    for kind, dirs in srcs.items():
        for src in dirs:
            src = os.path.normpath(src)
            if not os.path.isdir(os.path.join(src, "FB_PI")):
                continue
            for e0 in (45.0, -45.0, 0.0):
                for bad in (60.0, -60.0):
                    case(kind, src, "from 40 %% into control at error %+g" % e0, e0, bad)
    print("%d failed" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
