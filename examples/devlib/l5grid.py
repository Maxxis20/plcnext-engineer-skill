#!/usr/bin/env python3
"""The grid behind every line of the price box of 2.1.0 (README, "What 2.1.0 costs and buys behind a sensor fault"):
each line run over one grid, 2.1.0 (src/) against the LibPid and LibAnalog published as 2.0.0 (commit 1dd17159), the
loops of l5price.py (LibAnalog in front of LibPid, BadDly 0.5 s, a fault of 30 s unless the line says otherwise, set
value 50, measure from the end of the fault over 300 s). Per line: the rows where 2.1.0's sum (% s) is larger / smaller
than 2.0.0's (by more than 1 % s), the WORST difference with its loop, the largest step in the first 20 s (rows
larger / smaller by more than 0.05 points, the worst with its loop).

The grid (every line): plant integrating (tank, 0.02 per s per % off balance) or a 60 s lag; calls of 0.1, 1 and 2 s;
Kp / Ti 2 / 60, 1 / 300, 4 / 20, 2 / 10; Td 0 and 10 s; FiltT 0, 2 and 10 s; the output held (BadAct 0), SafeOut 30
or SafeOut 0; load +15 or -15 (from 10 s before the fault, or from its middle). The line adds its own case.

After that grid, as the read of 2027-01-02 asked: the peak of every line (the process's largest distance from the set
value over the 300 s; rows larger / smaller by more than 0.05 points, the worst with its loop), the same grid with
calls of 5 s only (BadDly 0.5 s) and with BadDly 0 (calls of 0.1, 1 and 2 s), and per line the WORST over the three
grids by sum, step and peak, with its loop. For the worst loops the record gives what 2.0.0 and 2.1.0 do without the
line's own case (the wrong readings gone; BadDly 0.5 in place of 0): the measure is against 2.0.0, so it also counts
loops where 2.0.0 gains from its own wrong reading or its shorter BadDly rather than where 2.1.0 loses.

    python3 l5grid.py > results/l5grid.txt"""
import itertools
import multiprocessing as mp
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv = sys.argv[:1]
import l5price as P  # noqa: E402

PUB = None

ACTS = (("held", 0, 30.0), ("SafeOut 30", 1, 30.0), ("SafeOut 0", 1, 0.0))
TUNE = ((2.0, 60.0), (1.0, 300.0), (4.0, 20.0), (2.0, 10.0))


GRID = [(0.1, 1.0, 2.0), 0.5]      # the calls and BadDly of the grid now run (main() sets them per grid)


def base():
    for tank, T, (kp, ti), td, filt, (an, act, safe), load, mid in itertools.product(
            (1, 0), GRID[0], TUNE, (0.0, 10.0), (0.0, 2.0, 10.0), ACTS, (15.0, -15.0), (False, True)):
        kw = dict(tank=tank, T=T, kp=kp, ti=ti, td=td, filt=filt, act=act, safe=safe, load=load, loadmid=mid)
        if GRID[1] != 0.5:
            kw["bdly"] = GRID[1]
        yield kw, an


def name(kw, an):
    s = "%s, %s, %g s, Kp %g Ti %g Td %g, FiltT %g, load %+d %s%s" % (
        "int" if kw["tank"] else "lag", an, kw["T"], kw["kp"], kw["ti"], kw["td"], kw["filt"], kw["load"],
        "from the middle" if kw.get("loadmid") else "from 10 s before", "" if kw.get("stays", True) else ", gone")
    for k in ("moved", "second", "wrong", "pause", "fault"):
        if k in kw and kw[k]:
            s += ", %s %s" % (k, kw[k])
    if "bdly" in kw:
        s += ", BadDly %g" % kw["bdly"]
    return s


LINES = [
    ("bought: the load came in the fault and stays", lambda: [(dict(kw), an) for kw, an in base()]),
    ("(a) the load gone at the end of the fault", lambda: [(dict(kw, stays=False), an) for kw, an in base()]),
    ("(b) a safe value near the balance (SafeOut 30 / 40 / 50 against load +15 / 0, held nothing)", lambda: [
        (dict(kw, act=1, safe=s, load=ld), "SafeOut %g" % s) for kw, an in base() if an == "held" and kw["load"] > 0
        for s in (30.0, 40.0, 50.0) for ld in (15.0, 0.0)]),
    ("(c) the set value to 60 in the middle of the fault", lambda: [(dict(kw, moved=1), an) for kw, an in base()]),
    ("(c2) the set value moved to the process in the last call of the fault",
     lambda: [(dict(kw, moved=2), an) for kw, an in base()]),
    ("(d) a second fault of 5 s, 2 s behind the release", lambda: [(dict(kw, second=2.0), an) for kw, an in base()]),
    ("(e) a fault of 300 s", lambda: [(dict(kw, fault=300.0), an) for kw, an in base() if not kw["loadmid"]]),
    ("(f) two wrong readings (30 % off, both signs) from good call 0, 1, 2 or 3 behind the fault", lambda: [
        (dict(kw, wrong=(k, 2, w)), an) for kw, an in base() if not kw["loadmid"] for k in (0, 1, 2, 3)
        for w in (30.0, -30.0)]),
    ("(g) one wrong reading (30 % off, both signs) in good call 0, 1 or 2 behind the fault", lambda: [
        (dict(kw, wrong=(k, 1, w)), an) for kw, an in base() if not kw["loadmid"] for k in (0, 1, 2)
        for w in (30.0, -30.0)]),
    ("(p) a pause of 10 s in the calls in the middle of the fault (the plant stands still over it), set value to 60",
     lambda: [(dict(kw, pause=10.0, moved=1), an) for kw, an in base()]),
]


def one(job):
    kw, an = job
    a = P.loop(P.SRC, **kw)
    b = P.loop(PUB, **kw)
    return name(kw, an), kw, a, b


def init(pub):
    global PUB
    PUB = pub


def report(title, res):
    ds = [(a[0] - b[0], n) for n, kw, a, b in res]
    dp = [(a[2] - b[2], n) for n, kw, a, b in res]
    worse = sum(1 for d, _ in ds if d > 1.0)
    better = sum(1 for d, _ in ds if d < -1.0)
    up = sum(1 for d, _ in dp if d > 0.05)
    down = sum(1 for d, _ in dp if d < -0.05)
    w = max(ds)
    ws = max(dp)
    big = max(res, key=lambda r: r[2][0])
    print(title)
    print("  %d loops. Sum: 2.1.0 larger in %d, smaller in %d; WORST %+.1f %% s (%s)" % (len(res), worse, better,
                                                                                       w[0], w[1]))
    r = next(r for r in res if r[0] == w[1])
    print("      there 2.1.0 %.1f against 2.0.0 %.1f %% s, step %.2f against %.2f" % (r[2][0], r[3][0], r[2][2],
                                                                                    r[3][2]))
    print("  Step: 2.1.0 larger in %d, smaller in %d; WORST %+.2f points (%s)" % (up, down, ws[0], ws[1]))
    r = next(r for r in res if r[0] == ws[1])
    print("      there 2.1.0 %.2f against 2.0.0 %.2f, sum %.1f against %.1f %% s" % (r[2][2], r[3][2], r[2][0], r[3][0]))
    print("  The largest sum of 2.1.0 in the grid: %.1f %% s (2.0.0 %.1f; %s)" % (big[2][0], big[3][0], big[0]))
    WORSTS.setdefault(title, []).append(("sum", w[0], w[1], r_of(res, w[1])))
    WORSTS[title].append(("step", ws[0], ws[1], r_of(res, ws[1])))
    sub = [(a[2] - b[2], n) for n, kw, a, b in res if kw["filt"] == 0.0 and kw["ti"] >= 60.0 and kw["T"] == 1.0]
    if sub:
        m = max(sub)
        print("  FiltT 0, Ti 60 and more, calls of 1 s: step larger in %d of %d, worst %+.2f (%s)"
              % (sum(1 for d, _ in sub if d > 0.05), len(sub), m[0], m[1]))
    sys.stdout.flush()


WORSTS = {}


def r_of(res, n):
    return next(r for r in res if r[0] == n)


def peak(title, res):
    d = [(a[1] - b[1], n) for n, kw, a, b in res]
    w = max(d)
    r = r_of(res, w[1])
    WORSTS.setdefault(title, []).append(("peak", w[0], w[1], r))
    print("  Peak: 2.1.0 larger in %d, smaller in %d; WORST %+.2f points (%s)" % (
        sum(1 for x, _ in d if x > 0.05), sum(1 for x, _ in d if x < -0.05), w[0], w[1]))
    print("      there 2.1.0 %.2f against 2.0.0 %.2f, sum %.1f against %.1f %% s, step %.2f against %.2f" % (
        r[2][1], r[3][1], r[2][0], r[3][0], r[2][2], r[3][2]))
    sys.stdout.flush()


def own(kw):
    """the worst loop without the line's own case: the wrong readings gone, BadDly 0.5 in place of 0"""
    out = []
    if kw.get("wrong"):
        k = dict(kw, wrong=None)
        out.append(("without the wrong readings", P.loop(P.SRC, **k), P.loop(PUB, **k)))
    if "bdly" in kw:
        k = dict(kw)
        del k["bdly"]
        out.append(("with BadDly 0.5", P.loop(P.SRC, **k), P.loop(PUB, **k)))
    return out


def main():
    from tests import srcid
    pub = P.git_src("1dd17159")
    only = os.environ.get("L5GRID_ONLY")
    print("made from: sources %s, blocks %s (src); 2.0.0: LibPid and LibAnalog of commit 1dd17159 (published 2.0.0); "
          "l5price.py's loop; a difference counts above 1 %% s (sum) and 0.05 points (step)" % (srcid(P.SRC),
                                                                                            srcid(P.SRC, "Lib")))
    init(pub)
    grids = (("", (0.1, 1.0, 2.0), 0.5), ("calls of 5 s (the grid above with calls of 5 s only; BadDly 0.5 s)", (5.0,), 0.5),
             ("BadDly 0 (the grid above with BadDly 0; calls of 0.1, 1 and 2 s)", (0.1, 1.0, 2.0), 0.0))
    keep = {}
    with mp.Pool(8, initializer=init, initargs=(pub,)) as pool:
        for head, ts, bdly in grids:
            GRID[0], GRID[1] = ts, bdly
            if head:
                print("== " + head)
            for title, jobs in LINES:
                if only and not title.startswith(only):
                    continue
                res = pool.map(one, jobs(), chunksize=8)
                report(("" if not head else "[%s] " % head.split(" (")[0]) + title, res)
                if head:
                    peak("[%s] " % head.split(" (")[0] + title, res)
                else:
                    keep[title] = res
            if not head:
                print("== the peak of the grid above (the process's largest distance from the set value, %; a "
                      "difference counts above 0.05 points)")
                for title, res in keep.items():
                    print(title)
                    peak(title, res)
    print("== the WORST of every line over the three grids (calls of 0.1, 1, 2 s; calls of 5 s; BadDly 0), against "
          "2.0.0")
    for title, _ in LINES:
        if only and not title.startswith(only):
            continue
        print(title)
        for what in ("sum", "step", "peak"):
            c = [(d, n, r, g) for g, ws in WORSTS.items() if g.split("] ")[-1] == title for m, d, n, r in ws if m == what]
            d, n, r, g = max(c, key=lambda x: x[0])
            unit = "%% s" if what == "sum" else "points"
            i = {"sum": 0, "peak": 1, "step": 2}[what]
            print("  %s: WORST %+.*f %s, %s (%s)" % (what, 1 if what == "sum" else 2, d, unit.replace("%%", "%"),
                                                     g.split("] ")[0].strip("[") if "] " in g else "calls of 0.1, 1, 2 s",
                                                     n))
            print("      there 2.1.0 %.2f against 2.0.0 %.2f (sum %.1f / %.1f, peak %.2f / %.2f, step %.2f / %.2f)" % (
                r[2][i], r[3][i], r[2][0], r[3][0], r[2][1], r[3][1], r[2][2], r[3][2]))
            for lb, a, b in own(r[1]):
                print("      %s: 2.1.0 sum %.1f peak %.2f step %.2f, 2.0.0 sum %.1f peak %.2f step %.2f" % (lb, *a, *b))
        sys.stdout.flush()


if __name__ == "__main__":
    main()
