#!/usr/bin/env python3
"""Second port: the filter after a fault. Forms of LibAnalog (commonport.Ana fform): F3 now (the filter goes on
from its pre-fault value), F1 (holds in good calls 1, 2; set to the middle of three fresh raw values in good call 3),
F2 (holds in good call 1; set to the raw middle in good call 2). Only after a fault that set Bad.
Rows: fault with SafeOut 0 / 30 (BadAct 1) and held output (BadAct 0), fault 30 / 60 s, FiltT 0 / 2 / 5 / 10, tasks
0.1 / 0.5 / 1 s, self-regulating and integrating plant, tunings A and B, Td 0, no load: the process moves as the safe
output moves it. Readings: nothing wrong; one wrong (+-30 %) in good call 1, 2 or 3; two wrong (+-30 %) in two of
good calls 1..3. Level from the fault's first call, added up %*s and largest %, against the published blocks, the
plain law (its filter goes on after the fault, commonport 'plain') and the plain law whose filter begins anew
('plainanew'). Part 'other': every other beginning, the forms beside F3, must be identical.
    python3 ffilt.py [other]        record results/ffilt.txt"""
import itertools
import os
import sys

import commonport as C

FORMS = ("new:1s:raw:F3", "new:1s:raw:F1", "new:1s:raw:F2")


def rows_of():
    for state, badact, safe in (("fault_held", 0, 30.0), ("fault_safe", 1, 0.0), ("fault_safe", 1, 30.0)):
        for fs in (30.0, 60.0):
            for filt in (0.0, 2.0, 5.0, 10.0):
                for dt in (0.1, 0.5, 1.0):
                    for plant in ("self", "int"):
                        for tune in "AB":
                            yield state, badact, safe, fs, filt, dt, plant, tune


def wrongs():
    yield "none", ()
    for s in (30.0, -30.0):
        for j in (0, 1, 2):
            yield "one", ((s, j),)
        for a, b in itertools.combinations((0, 1, 2), 2):
            yield "two", ((s, a), (s, b))


def main():
    res = []
    for state, badact, safe, fs, filt, dt, plant, tune in rows_of():
        C.SAFE, C.FAULT_S = safe, fs
        for nw, w in wrongs():
            rows, first = C.scenario(state, dt, w, post=400.0)
            clean, _ = C.scenario(state, dt, (), post=400.0)
            i0 = int(round(20.0 / dt))
            ref = C.loop("plain", clean, dt, True, filt, plant, tune, 0.0, 0.0, 20.0, badact, 0.0)
            refn = C.loop("plainanew", clean, dt, True, filt, plant, tune, 0.0, 0.0, 20.0, badact, 0.0)
            runs = {"pub": C.loop("pub", rows, dt, True, filt, plant, tune, 0.0, 0.0, 20.0, badact, dt)}
            for f in FORMS:
                runs[f[-2:]] = C.loop(f, rows, dt, True, filt, plant, tune, 0.0, 0.0, 20.0, badact, 0.0)
            refsp = ([50.0] * len(ref[0]), ref[1])     # the set value: level 50 %
            runs["plain"], runs["anew"] = ref, refn
            num = {k: (C.numbers(v, ref, i0, dt), C.numbers(v, refn, i0, dt), C.numbers(v, refsp, i0, dt))
                   for k, v in runs.items()}
            res.append(((state if badact == 0 else "safe %g" % safe), fs, filt, dt, plant, tune, nw, w, num))
    return res


def table(res):
    L = ["Second port: the filter after a fault (offline, commonport.py, forms in Ana; ffilt.py). Every number is "
         "the level from 20 s (the fault's first call) on. 'FROM THE SET VALUE': |level - 50 %|, added up %*s and "
         "largest %; 'FROM THE PLAIN LAW': |level - level of the plain law on clean readings|. Lines 'X against Y': "
         "rows where X is worse / better than Y by over(), the mean of X minus Y (added up, %*s) and the worst / best "
         "difference of the largest (%), each from the reference named."]

    def blk(sel, a, b, k):
        """form a against b, both measured from reference k (0 the plain law, 2 the set value): a minus b"""
        wo = sum(C.over(r[8][a][k], r[8][b][k]) for r in sel)
        be = sum(C.over(r[8][b][k], r[8][a][k]) for r in sel)
        md = sum(r[8][a][k][2] - r[8][b][k][2] for r in sel) / len(sel)
        pk = [r[8][a][k][3] - r[8][b][k][3] for r in sel]
        return "worse %4d better %4d mean %+8.1f worst %+6.2f best %+6.2f" % (wo, be, md, max(pk), min(pk))

    def off(sel, a, k):
        return "%7.1f / %5.2f" % (sum(r[8][a][k][2] for r in sel) / len(sel), max(r[8][a][k][3] for r in sel))

    groups = [("ALL", lambda r: True)]
    for st in ("fault_held", "safe 0", "safe 30"):
        groups.append((st, lambda r, st=st: r[0] == st))
    for st in ("fault_held", "safe 0", "safe 30"):
        for dt in (0.1, 0.5, 1.0):
            for filt in (0.0, 2.0, 5.0, 10.0):
                groups.append(("%s %.1f s FiltT %g" % (st, dt, filt),
                               lambda r, st=st, dt=dt, filt=filt: r[0] == st and r[3] == dt and r[2] == filt))
    for name, g in groups:
        for nw in ("none", "one", "two"):
            sel = [r for r in res if g(r) and r[6] == nw]
            L.append("%-28s %-4s (%4d rows)" % (name, nw, len(sel)))
            L.append("    level FROM THE SET VALUE (mean %%*s / largest %%): pub %s | F3 %s | F1 %s | F2 %s | plain %s | "
                     "plain anew %s" % (off(sel, "pub", 2), off(sel, "F3", 2), off(sel, "F1", 2), off(sel, "F2", 2),
                                        off(sel, "plain", 2), off(sel, "anew", 2)))
            L.append("    level FROM THE PLAIN LAW (its filter goes on):  pub %s | F3 %s | F1 %s | F2 %s" % (
                off(sel, "pub", 0), off(sel, "F3", 0), off(sel, "F1", 0), off(sel, "F2", 0)))
            for a, b in (("F1", "pub"), ("F2", "pub"), ("F3", "pub"), ("F1", "F3"), ("F2", "F3"), ("F1", "F2")):
                L.append("    %s against %-3s, from the set value: %s" % (a, b, blk(sel, a, b, 2)))
                L.append("    %s against %-3s, from the plain law: %s" % (a, b, blk(sel, a, b, 0)))
    return "\n".join(L) + "\n"


def other():
    """every other beginning: the forms beside F3, identical"""
    worst = 0.0
    n = 0
    for state in ("first", "man", "trk", "pause_auto", "pause_man", "pause_trk", "fault1", "fault2"):
        for filt in (0.0, 2.0, 10.0):
            for dt in (0.1, 0.5, 1.0):
                for nw, w in wrongs():
                    rows, _ = C.scenario(state, dt, w, post=200.0)
                    base = C.loop(FORMS[0], rows, dt, True, filt, "int", "A", 10.0, 15.0, 20.0, 0, 0.0)
                    for f in FORMS[1:]:
                        o = C.loop(f, rows, dt, True, filt, "int", "A", 10.0, 15.0, 20.0, 0, 0.0)
                        d = max(abs(x - y) for x, y in zip(base[1], o[1]))
                        worst = max(worst, d)
                        n += 1
                        if d > 1e-9:
                            print("    DIFFERS %s FiltT %g %.1f s %s %s: %.3g" % (state, filt, dt, w, f, d))
    print("other beginnings (first, Man, tracking, pause in Auto / Man / tracking, faults of one and two calls that "
          "do not set Bad at 0.1 s): %d runs, F1 and F2 beside F3, largest output difference %.3g" % (n, worst))
    return worst


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import commonport as _C
    print(_C.made_from(), flush=True)
    if sys.argv[1:2] == ["other"]:
        other()
    else:
        import pickle
        import os, tempfile
        dump = os.path.join(tempfile.gettempdir(), "ffilt.pkl")     # the last run, for "ffilt.py table"
        if sys.argv[1:2] == ["table"]:
            r = pickle.load(open(dump, "rb"))
        else:
            r = main()
            pickle.dump(r, open(dump, "wb"))
        print(table(r))
