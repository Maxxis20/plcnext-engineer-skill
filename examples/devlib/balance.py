#!/usr/bin/env python3
"""The balance of the raw middle: from the two states tables of commonport.py (DUMP of 'states' with the
first-round form, NEWFORM=new, and with the decided form, NEWFORM=new:1s:raw), behind LibAnalog only (the middle is
not in front of LibPid alone): per state, task and number of wrong readings, the new form against the published
blocks and against the plain law with the true time on the same readings: rows worse / better (over() either way),
the mean difference of the level added up (%*s), the worst and the best difference of the level peak (%).

    python3 balance.py first.pkl decided.pkl"""
import pickle
import os
import sys

import commonport as C

STATES = ["first", "fault_held", "fault_safe", "man", "trk", "pause_auto", "pause_man", "restart_fault", "fault1",
          "fault2", "faultman1", "faultman2", "faultman3", "pause_trk"]


def line(sel, k):
    """k 2: against published, 4: against the plain law"""
    wo = sum(C.over(r[3], r[k]) for r in sel)
    be = sum(C.over(r[k], r[3]) for r in sel)
    md = sum(r[3][2] - r[k][2] for r in sel) / len(sel)
    pk = [r[3][3] - r[k][3] for r in sel]
    return "worse %4d better %4d mean %+8.1f worst %+6.2f best %+6.2f" % (wo, be, md, max(pk), min(pk))


def main():
    a = pickle.load(open(sys.argv[1], "rb"))
    b = pickle.load(open(sys.argv[2], "rb"))
    for s in STATES:
        for dt in (0.1, 0.5, 1.0):
            for nw in (0, 1, 2):
                for name, R in (("no raw middle", a), ("raw middle   ", b)):
                    sel = [r for r in R if r[0][0] == s and r[0][1] and r[0][4] == dt and len(r[1]) == nw]
                    print("%-13s %.1f s %d wrong, %s (%4d rows) | vs published: %s | vs plain: %s" % (
                        s, dt, nw, name, len(sel), line(sel, 2), line(sel, 4)))
    print("all states together:")
    for nw in (0, 1, 2):
        for name, R in (("no raw middle", a), ("raw middle   ", b)):
            sel = [r for r in R if r[0][1] and len(r[1]) == nw]
            print("ALL %d wrong, %s (%5d rows) | vs published: %s | vs plain: %s" % (nw, name, len(sel), line(sel, 2),
                                                                                    line(sel, 4)))


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import commonport as _C
    print(_C.made_from(), flush=True)
    main()
