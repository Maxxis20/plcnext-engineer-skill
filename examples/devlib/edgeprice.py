#!/usr/bin/env python3
"""The price of the edge of a pause at three and a half usual steps (decided 2026-12-31 11:05, in 2.0.0), in the port of the sources named above
(commonport.py, form new:1s:raw, filter F3): a gap of 3.01, 3.25 and 3.49 usual steps counts the true time now, and
was a pause with the edge at three steps (both in whole ms, set through steps.GAP_N / GAP_D).

Rows: tasks 0.1, 0.5, 1, 2, 5 s; LibPid alone and behind LibAnalog (FiltT 2); plants integrating and self-regulating;
tunings A, B, C; Td 0, 10, 30; load +15 % at 30 s, the gap ending at 40 s; nothing wrong, or one reading +30 % or
-30 % in the first call after the gap. Measured from the SET VALUE (50): the level's largest distance from it, from
5 s before the gap to 300 s after. Price = true time minus pause, in % of the span (positive: true time is worse).

    python3 edgeprice.py     -> results/edgeprice.txt
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import commonport as cp  # noqa: E402
import steps  # noqa: E402

PRE, POST = 40.0, 300.0


def rows_for(dt, f, wrong):
    n = int(round((PRE + POST) / dt))
    k0 = int(round(PRE / dt))                   # the first call after the gap
    T = int(round(dt * 1000))
    g = int(round(f * T))
    m = g // T                                  # whole steps in the gap; the rest of it shifts later calls
    extra = g - m * T
    rows = []
    for k in range(n):
        t = int(round((k + 1) * dt * 1000)) + (extra if k >= k0 else 0)
        called = not (k0 - m < k < k0) if m >= 1 else True
        rows.append([t, called, False, 2, False, wrong if k == k0 else 0.0])
    return rows, k0


def peak(pv, i0):
    return max(abs(y - 50.0) for y in pv[i0:])


def one(dt, f, chain, plant, tune, td, wrong):
    rows, k0 = rows_for(dt, f, wrong)
    i0 = max(0, k0 - int(round(5.0 / dt)) - int(f))
    res = []
    for edge in ((2, 7), (1, 3)):
        steps.GAP_N, steps.GAP_D = edge
        pv, _ = cp.loop("new:1s:raw", rows, dt, chain, 2.0, plant, tune, td, 15.0, 30.0, 0, 0.0)
        res.append(peak(pv, i0))
    steps.GAP_N, steps.GAP_D = 2, 7
    return res[0] - res[1], res


def main():
    out = [__doc__.strip().split("\n\n")[0], ""]
    worst = {}
    allrows = 0
    for dt in (0.1, 0.5, 1.0, 2.0, 5.0):
        for f in (3.01, 3.25, 3.49):
            for chain in (False, True):
                for plant in ("int", "self"):
                    for tune in ("A", "B", "C"):
                        for td in (0.0, 10.0, 30.0):
                            for wrong in (0.0, 30.0, -30.0):
                                d, (a, b) = one(dt, f, chain, plant, tune, td, wrong)
                                allrows += 1
                                key = ("LibAnalog+LibPid" if chain else "LibPid alone", "nothing wrong" if wrong == 0
                                       else "one wrong reading", td)
                                w = worst.get(key)
                                if w is None or d > w[0]:
                                    worst[key] = (d, dt, f, plant, tune, wrong, a, b)
    out.append("%d rows, each with both edges. Largest price per group (true time minus pause, %% of span, of the "
               "level's peak from the set value):" % allrows)
    for key in sorted(worst):
        d, dt, f, plant, tune, wrong, a, b = worst[key]
        out.append("  %-17s %-18s Td %2g: %+6.2f  (task %g s, gap %.2f steps, plant %s, tuning %s, wrong %+g: "
                   "true time %.2f, pause %.2f)" % (key[0], key[1], key[2], d, dt, f, plant, tune, wrong, a, b))
    import commonport
    open(os.path.join(HERE, "results", "edgeprice.txt"), "w").write("\n".join([commonport.made_from()] + out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import commonport as _C
    print(_C.made_from(), flush=True)
    main()
