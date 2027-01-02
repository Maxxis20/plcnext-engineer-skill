#!/usr/bin/env python3
"""The states table of commonport.py (75600 rows: 14 states x chain/filter x Td x task x tuning x plant x load, every
wrong pattern of one or two readings 30 % wrong, BOTH signs, in the first calls of the state) on three forms beside
the plain law on clean readings: the blocks published as 1.x (port form 'pub'), the blocks published as 2.0.0 (port
form 'new:1s:raw' with the release of 2.0.0: one call after BadDly is over, checked against the ST runner on 4096
patterns) and this version (the same form with the release of 2.1.0: BadDly over AND three good readings since the
last bad one; the filter behind a fault form F2). Two measures per row, from the event on: (b) output %*s, output %
peak, level %*s, level % peak, all against the plain law on clean readings (its filter goes on from the value held
through a fault, form F1: so (b) favours F1), and (b2) the same against the plain law whose filter is SET to the true
value when its Bad goes (the ideal of F2); the largest step of the output in one call; (a) the level's distance from the SET VALUE (50 %), added up (%*s) and its peak (%), not against any law.

Per state, task and number of wrong readings, this version against 1.x and against 2.0.0, by both measures: rows
worse / better (commonport.over either way), the mean difference of the level added up, the worst difference of the
level peak with the row named (both signs: the worst for this version and the best). Then all states together, and the worst row over all rows against each. A record (no verdict); the
expectation is written before the run (results/2.1.0/states-expect.txt).

    python3 states3.py          record results/states-2.1.0.txt (about 15 minutes on 8 cores)
"""
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import commonport as C  # noqa: E402

_init = C.Ana.__init__
REL = ["2.1.0"]


def _ana_init(s, *a, **k):
    _init(s, *a, **k)
    s.rel = REL[0]


C.Ana.__init__ = _ana_init
_pinit = C.Pid.__init__


def _pid_init(s, *a, **k):
    _pinit(s, *a, **k)
    if REL[0] == "2.0.0":
        s.law = "L1"            # published 2.0.0 starts behind a fault by L1; 2.1.0 by L5


C.Pid.__init__ = _pid_init


def one(g):
    state, chain, filt, td, dt, tune, plant, load, moving = g
    badact = 1 if state == "fault_safe" else 0
    lt = C.loadtime(state, 20.0, moving)
    rows0, _ = C.scenario(state, dt, ())
    i0 = int(round(20.0 / dt))
    ref = C.loop("plain", rows0, dt, chain, filt, plant, tune, td, load, lt, badact, 0.0)
    ref2 = C.loop("plainset", rows0, dt, chain, filt, plant, tune, td, load, lt, badact, 0.0)
    out = []
    for w in C.wrongs(dt):
        rows, _ = C.scenario(state, dt, w)
        la = C.loop("pub", rows, dt, chain, filt, plant, tune, td, load, lt, badact, dt)
        a = C.numbers(la, ref, i0, dt)
        REL[0] = "2.0.0"
        lb = C.loop("new:1s:raw", rows, dt, chain, filt, plant, tune, td, load, lt, badact, 0.0)
        b = C.numbers(lb, ref, i0, dt)
        REL[0] = "2.1.0"
        lc = C.loop("new:1s:raw", rows, dt, chain, filt, plant, tune, td, load, lt, badact, 0.0)
        c = C.numbers(lc, ref, i0, dt)
        out.append((g, w, a, b, c, sv(la, i0, dt), sv(lb, i0, dt), sv(lc, i0, dt),
                    C.numbers(la, ref2, i0, dt), C.numbers(lb, ref2, i0, dt), C.numbers(lc, ref2, i0, dt)))
    return out


def sv(lp, i0, dt):
    """(a): the level's distance from the set value added up (%*s) and its peak (%), as numbers() orders them (index 2
    and 3), and the largest output step in one call (index 4)"""
    pv, out = lp
    return (0.0, 0.0, sum(abs(y - 50.0) for y in pv[i0:]) * dt, max(abs(y - 50.0) for y in pv[i0:]),
            max(abs(out[j] - out[j - 1]) for j in range(max(i0, 1), len(out))))


def line(sel, k, m=4):
    """this version (index m: 4 off the plain law, 7 from the set value) against index k (2 / 5: 1.x, 3 / 6: 2.0.0)"""
    wo = sum(C.over(r[m], r[k]) for r in sel)
    be = sum(C.over(r[k], r[m]) for r in sel)
    md = sum(r[m][2] - r[k][2] for r in sel) / len(sel)
    w = max(sel, key=lambda r: r[m][3] - r[k][3])
    b = min(sel, key=lambda r: r[m][3] - r[k][3])
    return "worse %4d better %4d mean %+8.1f worst %+6.2f (%s) best %+6.2f (%s)" % (
        wo, be, md, w[m][3] - w[k][3], C.fmt(w[0], w[1]), b[m][3] - b[k][3], C.fmt(b[0], b[1]))


def main():
    groups = [(s, ch, f, td, dt, tu, pl, ld, mv)
              for s in C.STATES for (ch, f) in ((False, 0.0), (True, 0.0), (True, 2.0)) for td in (0.0, 10.0)
              for dt in (0.1, 0.5, 1.0) for tu in "AB" for pl in ("self", "int")
              for (ld, mv) in ((0.0, False), (15.0, False), (-15.0, True))]
    with Pool() as pool:
        R = [r for rs in pool.imap_unordered(one, groups, chunksize=4) for r in rs]
    R.sort(key=lambda r: (C.STATES.index(r[0][0]),) + tuple(str(x) for x in r[0][1:]) + (str(r[1]),))
    print(C.made_from())
    print("states3.py: %d rows (%d groups), both signs; level against the plain law on clean readings; this version "
          "(2.1.0) against the published 1.x and against the published 2.0.0" % (len(R), len(groups)))
    for s in C.STATES:
        for dt in (0.1, 0.5, 1.0):
            for nw in (0, 1, 2):
                sel = [r for r in R if r[0][0] == s and r[0][4] == dt and len(r[1]) == nw]
                print("%-13s %.1f s %d wrong (%5d rows)" % (s, dt, nw, len(sel)))
                print("    (b) vs 1.x:   " + line(sel, 2))
                print("    (b) vs 2.0.0: " + line(sel, 3))
                print("    (a) vs 1.x:   " + line(sel, 5, 7))
                print("    (a) vs 2.0.0: " + line(sel, 6, 7))
                print("    (b2) vs 2.0.0: " + line(sel, 9, 10))
    print("all states together:")
    for nw in (0, 1, 2):
        sel = [r for r in R if len(r[1]) == nw]
        print("ALL %d wrong (%5d rows)" % (nw, len(sel)))
        print("    (b) vs 1.x:   " + line(sel, 2))
        print("    (b) vs 2.0.0: " + line(sel, 3))
        print("    (a) vs 1.x:   " + line(sel, 5, 7))
        print("    (a) vs 2.0.0: " + line(sel, 6, 7))
        print("    (b2) vs 1.x:   " + line(sel, 8, 10))
        print("    (b2) vs 2.0.0: " + line(sel, 9, 10))
    for k, name in ((2, "1.x"), (3, "2.0.0"), (4, "2.1.0")):
        w = max(R, key=lambda r: r[k][3])
        print("the level's worst peak off the plain law over all rows, %s: %.2f (%s)" % (name, w[k][3], C.fmt(w[0], w[1])))
    for k, name in ((5, "1.x"), (6, "2.0.0"), (7, "2.1.0")):
        w = max(R, key=lambda r: r[k][4])
        print("the largest output step in one call over all rows, %s: %.2f (%s)" % (name, w[k][4], C.fmt(w[0], w[1])))
    for nw in (0, 1, 2):
        sel = [r for r in R if len(r[1]) == nw]
        for k, name in ((2, "1.x"), (3, "2.0.0"), (4, "2.1.0")):
            w = max(sel, key=lambda r: r[k][3])
            print("  %d wrong, %s: %.2f (%s)" % (nw, name, w[k][3], C.fmt(w[0], w[1])))
    print("(a) against 2.0.0 ADDED UP (% s) and the output STEP, this version (2.1.0) against the published 2.0.0:")
    for nw in (0, 1, 2):
        sel = [r for r in R if len(r[1]) == nw]
        ws = max(sel, key=lambda r: r[7][2] - r[6][2])
        wp = max(sel, key=lambda r: r[7][3] - r[6][3])
        wt = max(sel, key=lambda r: r[7][4] - r[6][4])
        print("  %d wrong: sum worst %+.1f (%s; %.1f against %.1f); at the worst peak row the sum %+.1f (%.1f against "
              "%.1f); step larger in %d of %d rows (by more than 0.05), worst %+.2f (%s; %.2f against %.2f)" % (
                  nw, ws[7][2] - ws[6][2], C.fmt(ws[0], ws[1]), ws[7][2], ws[6][2], wp[7][2] - wp[6][2], wp[7][2],
                  wp[6][2], sum(1 for r in sel if r[7][4] - r[6][4] > 0.05), len(sel), wt[7][4] - wt[6][4],
                  C.fmt(wt[0], wt[1]), wt[7][4], wt[6][4]))


if __name__ == "__main__":
    main()
