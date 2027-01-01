#!/usr/bin/env python3
"""A record without a verdict, offline on the blocks of src/ (LibAnalog and LibPid in the ST runner of the pump
station, TS 0): behind a sensor fault in the run, where does Pv stand when Bad goes? The filter of LibAnalog is held
through the fault and goes on from that value behind it, so with FiltT above 0 a part of the OLD value is still in Pv
when Bad goes, when the process moved during the fault.

Loop: an integrating level (0.02 %/s per % of output off 50), LibPid in Auto with BadAct 1, SafeOut 30 %, set value
50 %, a load of +15 or -15 % from 10 s before a fault of 30 s (0 mA), then 12 mA-scaled readings of the true level.
Tunings A (Kp 2, Ti 60 s) and B (Kp 4, Ti 120 s), Td 0 and 10 s; FiltT 0 (the cover), 2 and 10 s; BadDly 0 and 0.5 s; calls of 0.1
and 1 s; every reading right, or one reading 30 % of the span wrong (both signs) in good call 1, 2 or 3.
Per row: the good call in which Bad goes, Pv less the true level in that call, and the largest step of the output in
one call from the first good call on (the plain law on clean readings beside it: the same loop with LibAnalog left
out and the controller told of the fault, its largest step). The worst over all rows, with the row named.

    python3 filterfault.py [src folder]        prints the rows (exit 0)
"""
import os
import sys
from itertools import product
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "src")
TUNE = {"A": (2.0, 60.0), "B": (4.0, 120.0)}
PRE, FAULT, POST = 20.0, 30.0, 60.0


def one(x):
    import commonport as C
    load, tune, td, filt, dly, T, wc, w = x
    kp, ti = TUNE[tune]
    n0, nf, n = int(round(PRE / T)), int(round(FAULT / T)), int(round((PRE + FAULT + POST) / T))
    out = {}
    for form in ("st", "plain"):
        pid = C.StPid(SRC, 0.0, kp, ti, td, badact=1, safe=30.0) if form == "st" else \
            C.Plain(kp, ti, td, badact=1, safe=30.0)
        ana = C.StAna(SRC, 0.0, filt, dly) if form == "st" else None
        y, u, g, goes, dpv, step, last = 50.0, 50.0, 0, None, None, 0.0, None
        for k in range(n):
            t = int(round((k + 1) * T * 1000))
            ld = load if (k + 1) * T >= PRE - 10.0 else 0.0
            fault = n0 <= k < n0 + nf
            if not fault and k >= n0 + nf:
                g += 1
            if ana is not None:
                meas = y + (w if g == wc and wc else 0.0)
                p, pb = ana.run(0.0 if fault else 4.0 + 0.16 * meas, t)
                if g and goes is None and not pb:
                    goes, dpv = g, p - y
            else:
                p, pb = y, fault
            u = pid.run(p, pb, 2, t)
            if g and last is not None:
                step = max(step, abs(u - last))
            last = u
            y += 0.02 * (u + ld - 50.0) * T
            y = min(100.0, max(0.0, y))
        out[form] = (goes, dpv, step)
    return x, out


def name(x):
    load, tune, td, filt, dly, T, wc, w = x
    return "load %+g, tuning %s, Td %g, FiltT %g, BadDly %g, calls of %g s, %s" % (
        load, tune, td, filt, dly, T, ("%+g %% in good call %d" % (w, wc)) if wc else "right readings")


def main():
    from tests import srcid
    print("made from: sources %s, blocks %s (%s)" % (srcid(SRC), srcid(SRC, "Lib"), os.path.relpath(SRC, HERE)))
    rows = [(ld, tu, td, f, d, T, wc, w) for ld, tu, td, f, d, T in
            product((15.0, -15.0), "AB", (0.0, 10.0), (0.0, 2.0, 10.0), (0.0, 0.5), (0.1, 1.0))
            for wc, w in [(0, 0.0)] + [(c, s) for c in (1, 2, 3) for s in (30.0, -30.0)]]
    with Pool() as pool:
        res = pool.map(one, rows)
    for x, o in res:
        g, d, st = o["st"]
        print("  %s: Bad goes in good call %s, Pv less the true level there %+.2f %%, largest output step %.1f %% "
              "(the plain law %.1f %%)" % (name(x), g, d, st, o["plain"][2]))
    for T in (0.1, 1.0):
        s = [r for r in res if r[0][3] == 2.0 and r[0][4] == 0.5 and r[0][5] == T and not r[0][6]]
        a = max(s, key=lambda r: abs(r[1]["st"][1]))
        b = max(s, key=lambda r: r[1]["st"][2])
        print("the defaults (FiltT 2, BadDly 0.5), calls of %g s, every reading right (%d rows): Pv off the true level "
              "at the release %+.2f %% (%s); largest output step %.1f %% (%s; the plain law there %.1f %%)"
              % (T, len(s), a[1]["st"][1], name(a[0]), b[1]["st"][2], name(b[0]), b[1]["plain"][2]))
    for label, sel in (("every reading right", [r for r in res if not r[0][6]]),
                       ("one wrong reading", [r for r in res if r[0][6]]), ("all rows", res)):
        for fl in (0.0, 2.0, 10.0):
            s = [r for r in sel if r[0][3] == fl]
            a = max(s, key=lambda r: abs(r[1]["st"][1]))
            b = max(s, key=lambda r: r[1]["st"][2])
            print("worst, %s, FiltT %g (%d rows): Pv off the true level at the release %+.2f %% (%s); largest output "
                  "step %.1f %% (%s; the plain law there %.1f %%)" % (label, fl, len(s), a[1]["st"][1], name(a[0]),
                                                                    b[1]["st"][2], name(b[0]), b[1]["plain"][2]))


if __name__ == "__main__":
    main()
