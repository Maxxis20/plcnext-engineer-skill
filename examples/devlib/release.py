#!/usr/bin/env python3
"""When Bad of LibAnalog goes after a sensor fault: the blocks of src/ (the ST runner of the pump station, offline)
against the rule written below (the 4096-pattern comparison of the CODESYS build's pair/release.py, ported). TS 0, StartT 0 (this block has none), a good reading is 12 mA (50 %), a bad one 0 mA.

THE RULE (written here by hand, not taken from the block; the common form decided on 2027-01-01 for all builds):
Bad goes in a good call in which BadDly is over AND three good readings have come since the last bad one (two before
this call and this one), so the middle one of three stands on readings since the fault only: nothing kept from before
a fault enters a middle behind it. After a restart into a fault with BadDly 0 that is the third good call. BadDly is
counted as the block counts it (unchanged by this rule): a run of good calls is over when the steps of its calls
before this one (its first counts the time since the call before it) add up to BadDly (less 1 ms). A bad signal in
the first call after a start is Bad at once; a bad run sets Bad when the same count is over.
The candidate dropped on 2027-01-01 (the rule of the CODESYS build 2.2.0: a middle formed before the fault counted)
differs in the run; the two agree until the block has had three good readings since its start (part codesys).

  R1  every pattern of 12 calls of 1 s, good or bad, from the start on (4096), with BadDly 0, 0.5, 1, 1.1, 1.5, 2, 2.1,
      3 and 5 s: Bad of the block in every call against the rule. A pattern that differs is counted, with the side
      (the block's Bad goes EARLIER or LATER than the rule's, both signs), the good readings since the start up to that
      call and how many of them in a row; and how many differ again after three good readings in a row.
  R2  the good call in which Bad goes: after a restart into a fault (10 bad calls), after a start, one good call and a
      fault, after two good calls and a fault; BadDly 0 to 2 s in calls of 0.1 to 2 s.
  R3  one reading 30 % wrong (both signs: too high, too low) in good call 1, 2 or 3 after a restart into a fault and
      after a fault right behind the first good call, BadDly 0 and 0.5 s, calls of 0.1 and 1 s, FiltT 0: in no call
      in which Bad is FALSE does Pv show it (Pv within 1 % of 50).
  A row of R2 or R3 that passes on the LibAnalog published as 2.0.0 too (git history: public commit f804de9, commit
  1dd17159 of the source repository) is a GUARD, not a proof of the change, and its name says so. R1 and R4 fail on
  2.0.0 in every row. R5, R7 and R8 are judged against a candidate (named below); a row that passes there is a GUARD,
  and a row that fails there but passes on 2.0.0 says "GUARD against 2.0.0, fails on <the candidate>". The candidates
  were never published: in a clone of the public repository these rows are judged against 2.0.0 alone (oldsrc.py).

  R5  the stale middle: the process moved during a fault of 30 s (47.8 % before, 25.8 % after it, or the other way),
      FiltT 0, calls of 1 s and 0.1 s: with BadDly 0 and right readings, and with BadDly 0.5 s and one reading 30 %
      wrong in good call 1 (towards the old value, both signs): in no call after the fault in which Bad is FALSE is Pv
      more than 1 % off the true value. These rows FAIL on the candidate dropped on 2027-01-01 (commit 40a21889, its
      record results/release-2.1.0-dropped.txt); a row that passes there is a GUARD and named so.
  R4  one client write into ONE copy of a memory the rule reads, just before the second good call after a restart into
      a fault, BadDly 0: the count of good readings (zGoodN or zGoodN2 set to 2) and the flag of the first middle (zMid
      or zMid2 set TRUE; the rule does not read it, the rows stay): Bad does not go in that call (each memory is kept in two copies; the smaller count and both
      flags count). These memories are new in 2.1.0: on 2.0.0 the rows find no such memory and fail for that reason.

  P   the price, in a loop (no verdict): the port commonport.py (LibAnalog and LibPid, Kp 4, Ti 120, Td 10, as the
      CODESYS record) with the release of 2.0.0 (one call after BadDly is over) and of 2.1.0 (this rule), beside the
      plain law with right readings that knows the fault from its first to its last call; a tank and a process of
      60 s, output held (BadAct 0) and SafeOut 30, FiltT 0 and 2 s, a fault of 30 s with a load of 15 % from its middle
      on, 100 s after it. Events: a restart into the fault, the fault after one good call from a start, the fault in
      the run (60 s after the start); readings right, or one 30 % wrong (both signs) in good call 1, 2 or 3. Per event,
      BadDly and call: the level's largest distance from that of the plain law on each version, the worst case named.

    python3 release.py [src folder]        exit 0 when every row passes; prints every row with what it got
    python3 release.py price               the loops (part P), record results/release-price.txt
    python3 release.py codesys <port.py>   the rule beside the port of the CODESYS build (its pair/port.py, form
                                           2.2.0): all 4096 patterns x 9 BadDly and the 84 settings of R2; record
                                           results/release-codesys.txt
"""
import math
import os
import sys
from itertools import product
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "src")
GOOD, BAD = 12.0, 0.0
DLYS = (0.0, 0.5, 1.0, 1.1, 1.5, 2.0, 2.1, 3.0, 5.0)


def steps(n, T):
    """the step each call counts with TS 0 and calls every T s: 0, then T, the second call 1 s at most"""
    return [0.0] + [min(T, 1.0)] + [T] * (n - 2) if n > 1 else [0.0]


def rule(seq, dly, T):
    """Bad in every call of seq ('g' good, 'b' bad), by the rule in the head"""
    out, bad, ran, good, tb, tg = [], False, False, 0, None, None
    for c, st in zip(seq, steps(len(seq), T)):
        ok = c == "g"
        if ok:                                       # tg, tb: the steps of the run's calls before this one
            tb = None
            tg = 0.0 if tg is None else tg
            if bad and tg >= dly - 0.001 and good >= 2:
                bad = False
            tg += st
        else:
            tg = None
            tb = 0.0 if tb is None else tb
            if tb >= dly - 0.001 or not ran:
                bad = True
            tb += st
        ran = True
        good = min(good + 1, 3) if ok else 0
        out.append(bad)
    return out


def rule_cds(seq, dly, T):
    """the rule of the dropped candidate (CODESYS 2.2.0): a middle formed in an earlier call since the start counts"""
    out, bad, ran, had_mid, kept, good, tb, tg = [], False, False, False, 0, 0, None, None
    for c, st in zip(seq, steps(len(seq), T)):
        ok = c == "g"
        if ok:
            tb = None
            tg = 0.0 if tg is None else tg
            if bad and tg >= dly - 0.001 and (had_mid or good >= 2):
                bad = False
            tg += st
        else:
            tg = None
            tb = 0.0 if tb is None else tb
            if tb >= dly - 0.001 or not ran:
                bad = True
            tb += st
        ran = True
        good = 0 if (not ok and bad) else min(good + ok, 3)
        if ok:
            if kept >= 2:
                had_mid = True
            kept = min(kept + 1, 2)
        out.append(bad)
    return out


_CLS = {}
PUB_REV = "1dd17159"       # the private commit published as 2.0.0 (sources 6120fd6b175c, blocks 1ffa35068b0a)
DROP_REV = "40a21889"      # the candidate dropped on 2027-01-01 (the rule of CODESYS 2.2.0; never published)
F3_REV = "78c860de"        # filter form F3, tried and dropped on 2027-01-01 (never published)
_PUB = {}


def pub_src(rev=PUB_REV):
    """LibAnalog of a commit (the one published as 2.0.0 by default; oldsrc.py) in a temporary folder; None for a
    candidate that is not in this history"""
    import oldsrc
    if rev == PUB_REV:
        return oldsrc.pub(("LibAnalog",))
    return oldsrc.get(rev, ("LibAnalog",))


CAND = {DROP_REV: "the dropped rule", F3_REV: "filter form F3"}
_SKIP = set()


USE = [None]               # None: SRC; else the folder of the blocks the next fresh() takes


def fresh():
    """a new LibAnalog instance, as after a start (the sources are translated once per process and folder)"""
    src = USE[0] or SRC
    if src not in _CLS:
        _CLS[src] = type(stsim.load(src, "LibAnalog"))
    a = _CLS[src]()
    a.run = a._run_
    a.v = lambda name: getattr(a, name.lower())
    a.set = lambda **kv: [setattr(a, k.lower(), val) for k, val in kv.items()]
    return a


def block(seq, dly, T, wrong=None, filt=2.0, write=None, level=None):
    """Bad and Pv of the block in every call; wrong: {good call number: mA added}; write: (call index, name, value);
    level: (call index, % before it, % from it on): the good reading, else 50 %"""
    a = fresh()
    a.set(BadDly=dly, FiltT=filt)
    ms, out, pv, g = round(T * 1000), [], [], 0
    for i, c in enumerate(seq):
        raw = BAD
        if c == "g":
            g += 1
            base = GOOD if level is None else 4.0 + 0.16 * (level[1] if i < level[0] else level[2])
            raw = base + (wrong or {}).get(g, 0.0)
        a.set(Raw=raw)
        for wi in ([write] if write and not isinstance(write, list) else write or []):
            if wi[0] == i:
                setattr(a, wi[1].lower(), wi[2])
        stsim.NOW_MS += 0 if i == 0 else ms
        a.run()
        out.append(bool(a.v("Bad")))
        pv.append(a.v("Pv"))
    return out, pv


def pattern(x):
    dly, seqs = x[:2]
    USE[0] = x[2] if len(x) > 2 else None            # the folder of the blocks (a worker process starts afresh)
    first, again, n = {}, 0, 0
    for s in seqs:
        a, b = rule(s, dly, 1.0), block(s, dly, 1.0)[0]
        d = [i for i in range(len(s)) if a[i] != b[i]]
        if d:
            n += 1
            i = d[0]
            k = ("earlier" if a[i] else "later", s[:i + 1].count("g"), i + 1 - (s[:i + 1].rfind("b") + 1))
            first[k] = first.get(k, 0) + 1
            three = [j for j in range(2, len(s)) if s[j - 2:j + 1] == "ggg" and not a[j] and not b[j]]
            again += bool(three and any(j > three[0] for j in d))
    return dly, n, first, again


def goes(seq, dly, T, f):
    r = f(seq + "g" * 60, dly, T)
    r = r[0] if isinstance(r, tuple) else r
    tail = r[len(seq):]
    return tail.index(False) + 1 if False in tail else None


fails = []


def check(name, ok, got=""):
    print("  %s %s %s" % ("ok  " if ok else "FAIL", name, got))
    if not ok:
        fails.append(name)


def on_pub(f, rev=PUB_REV):
    """f() with the LibAnalog of commit rev (published as 2.0.0 by default) in place of SRC"""
    USE[0] = pub_src(rev)
    try:
        return f()
    finally:
        USE[0] = None


def row(name, f, rev=PUB_REV):
    """a row: f() gives (ok, got) on the blocks; a row that passes on the build before the change too (the blocks
    published as 2.0.0, or for R5, R7 and R8 the candidate named) is a GUARD (it proves no change), and its name says
    so. A row of a candidate that fails there but passes on 2.0.0 names both: it proves the change against the
    candidate only. A candidate not in this history: the row is judged against 2.0.0 alone, with a printed reason."""
    ok, got = f()
    if rev == PUB_REV:
        if on_pub(f)[0]:
            name = name.replace(" ", " GUARD ", 1)
    elif pub_src(rev) is None:
        if rev not in _SKIP:
            _SKIP.add(rev)
            import oldsrc
            print("  " + oldsrc.missing(rev, CAND[rev]) + "; the rows below are judged against 2.0.0 alone")
        if on_pub(f)[0]:
            name = name.replace(" ", " GUARD against 2.0.0 ", 1)
    elif on_pub(f, rev)[0]:
        name = name.replace(" ", " GUARD ", 1)
    elif on_pub(f)[0]:
        name = name.replace(" ", " GUARD against 2.0.0, fails on %s (commit %s) " % (CAND[rev], rev), 1)
    check(name, ok, got)


def main():
    sys.path.insert(0, HERE)
    from tests import srcid
    where = os.path.relpath(SRC, HERE) if SRC.startswith(HERE + os.sep) else "a copy outside this folder"
    print("made from: sources %s, blocks %s (%s)" % (srcid(SRC), srcid(SRC, "Lib"), where))
    print("release.py: LibAnalog against the rule of three good readings since the last bad one (the common form of 2027-01-01)")
    S = ["".join(p) for p in product("gb", repeat=12)]
    print("R1 all %d patterns of 12 calls of 1 s" % len(S))
    with Pool() as pool:
        res = pool.map(pattern, [(d, S) for d in DLYS])
    with Pool() as pool:                             # the same on the blocks published as 2.0.0: a GUARD if 0 there
        pubn = {d: n for d, n, _, _ in pool.map(pattern, [(d, S, pub_src()) for d in DLYS])}
    if True:
        for d, n, f, again in res:
            side = sorted({k[0] for k in f})
            check("R1 %sBadDly %g s: no pattern differs from the rule" % ("GUARD " if pubn[d] == 0 else "", d), n == 0,
                  "got %d differ%s%s; differ again after three good in a row: %d"
                  % (n, (", first difference: block " + " and ".join(side)) if side else "",
                     ("; good readings since the start %s, in a row %s" % (sorted({k[1] for k in f}),
                                                                           sorted({k[2] for k in f}))) if f else "",
                     again))
    print("R2 the good call in which Bad goes (rule / block)")
    for d, T in SETS:
        for name, s in (("restart into a fault", "b" * 10), ("start, one good call, fault", "g" + "b" * 10),
                        ("start, two good calls, fault", "gg" + "b" * 10)):
            r = goes(s, d, T, rule)

            def f(s=s, d=d, T=T, r=r):
                b = goes(s, d, T, block)
                return r == b, "got %s" % b
            row("R2 BadDly %g s, calls of %g s, %s: good call %s" % (d, T, name, r), f)
    print("R3 one reading 30 % wrong, FiltT 0: Pv while Bad is FALSE")
    for (name, s), d, T, k, sg in product((("restart into a fault", "b" * 10), ("start, one good call, fault",
                                                                               "g" + "b" * 10)),
                                          (0.0, 0.5), (0.1, 1.0), (1, 2, 3), (4.8, -4.8)):
        k2 = k + s.count("g")                          # good call number counted from the start

        def f(s=s, d=d, T=T, k2=k2, sg=sg):
            bad, pv = block(s + "g" * 30, d, T, wrong={k2: sg}, filt=0.0)
            shown = [round(p, 1) for p, q in zip(pv, bad) if not q and abs(p - 50.0) > 1.0]
            return not shown, "got Pv %s" % shown[:3] if shown else ""
        row("R3 %s, BadDly %g, calls of %g s, %+g %% in good call %d: never shown" % (name, d, T, sg / 0.16, k), f)
    print("R4 one client write into one copy, before the second good call after a restart into a fault, BadDly 0")
    for nm, v in (("zGoodN", 2), ("zGoodN2", 2), ("zMid", True), ("zMid2", True)):
        if not hasattr(fresh(), nm.lower()):
            check("R4 %s := %s: Bad goes in good call 3" % (nm, v), False, "got no memory %s in the block" % nm)
            continue
        bad, _ = block("b" * 10 + "g" * 5, 0.0, 1.0, write=(11, nm, v))
        got = [i - 9 for i in range(10, 15) if not bad[i]][:1]
        check("R4 %s := %s: Bad goes in good call 3" % (nm, v), got == [3], "got good call %s" % got)
    print("R5 the stale middle: the process moved during a fault of 30 s, FiltT 0: Pv while Bad is FALSE after it")
    for (lo, hi), T, (d, wrong) in product(((47.8, 25.8), (25.8, 47.8)), (1.0, 0.1), ((0.0, 0.0), (0.5, 1.0))):
        n0, nf = int(round(20.0 / T)), int(round(30.0 / T))
        sg = 30.0 if hi < lo else -30.0              # the wrong reading lies towards the old value
        w = sg * wrong

        def f(lo=lo, hi=hi, T=T, d=d, w=w, n0=n0, nf=nf):
            bad, pv = block("g" * n0 + "b" * nf + "g" * 40, d, T, wrong={n0 + 1: w * 0.16}, filt=0.0,
                            level=(n0, lo, hi))
            shown = [round(p, 2) for p, q in zip(pv[n0 + nf:], bad[n0 + nf:]) if not q and abs(p - hi) > 1.0]
            return not shown, "got Pv %s with Bad FALSE (true %.1f)" % (shown[:3], hi) if shown else ""
        row("R5 %.1f %% before the fault, %.1f %% after it, calls of %g s, BadDly %g, %s: never off by more than 1 %%"
            % (lo, hi, T, d, ("%+g %% in good call 1" % w) if w else "right readings"), f, DROP_REV)
    r6()
    r7()
    r8()
    print("%d failed" % len(fails))
    sys.exit(1 if fails else 0)


def r6():
    """R6 the filter behind a fault (form F2 of the common form, 2027-01-01): not fed in any good call while Bad holds,
    SET to the middle of the last three good readings in the call in which Bad goes, and the history of the held value
    starts again there; the process moved from lo to hi during a fault of 30 s (a safe value, a load), FiltT 2 and 10.
    (The names of all builds: F1 the filter goes on from the value held through the fault, published 2.0.0; F2 this;
    F3 begins at the first middle of three since the fault and runs on, tried in commit 78c860de and dropped.)"""
    print("R6 the filter behind a fault (F2): not fed while Bad holds, set to the middle of three in the release call")
    lo, hi = 47.8, 25.8
    for T, d, filt in product((1.0, 0.1), (0.0, 0.5, 2.0), (2.0, 10.0)):
        n0, nf = int(round(20.0 / T)), int(round(30.0 / T))
        for wc, w in ((0, 0.0), (1, 30.0), (2, -30.0), (3, 30.0)):
            def f(T=T, d=d, filt=filt, n0=n0, nf=nf, wc=wc, w=w):
                bad, pv = block("g" * n0 + "b" * nf + "g" * 80, d, T, wrong={n0 + wc: w * 0.16} if wc else None,
                                filt=filt, level=(n0, lo, hi))
                k = n0 + nf + bad[n0 + nf:].index(False)
                return abs(pv[k] - hi) < 0.01, "got Pv %.2f in the release call (good call %d), the middle %.1f" % (
                    pv[k], k - n0 - nf + 1, hi)
            row("R6 %.0f %% before, %.0f %% after the fault, calls of %g s, BadDly %g, FiltT %g, %s: Pv in the release "
                "call is the middle of three since the fault" % (lo, hi, T, d, filt,
                                                                  ("%+g %% in good call %d" % (w, wc)) if wc else
                                                                  "right readings"), f)
        def g(T=T, d=d, filt=filt, n0=n0, nf=nf):
            bad, pv = block("g" * n0 + "b" * nf + "g" * 80, d, T, filt=filt, level=(n0, lo, hi))
            h = pv[n0 + nf - 1]
            k = bad[n0 + nf:].index(False)
            got = [round(pv[n0 + nf + j], 2) for j in range(k)]
            return all(abs(x - h) < 0.005 for x in got), "held %.2f, got %s in good calls 1 to %d" % (h, got[:8], k)
        row("R6 calls of %g s, BadDly %g, FiltT %g: the filter is not fed in the good calls before the release"
            % (T, d, filt), g)
    for T in (1.0, 0.1):
        n0, nf = int(round(20.0 / T)), int(round(30.0 / T))
        for k in (1, 2, 3, 4):
            def f(T=T, n0=n0, nf=nf, k=k):
                bad, pv = block("g" * n0 + "b" * nf + "g" * k + "b" * nf, 0.5, T, wrong={2: 0.0}, filt=2.0,
                                level=(n0, lo, hi))
                held1 = pv[n0 + nf - 1]
                h = pv[-1]
                want = hi if False in bad[n0 + nf:n0 + nf + k] else held1
                return abs(h - want) < 0.01, "held over the second fault %.2f, want %.2f" % (h, want)
            row("R6 a fault right behind a fault, %d good call%s between, calls of %g s, BadDly 0.5, FiltT 2: held over "
                "the second the value held over the first, or the middle of three set at a release between" %
                (k, "s" if k > 1 else "", T), f)
        def r(T=T, nf=nf):
            bad, pv = block("b" * nf + "g" * 20, 0.5, T, wrong={1: 30.0 * 0.16}, filt=2.0, level=(0, lo, hi))
            k = nf + bad[nf:].index(False)
            return abs(pv[k] - hi) < 0.01, "got Pv %.2f in the release call" % pv[k]
        row("R6 a restart into a fault, calls of %g s, BadDly 0.5, FiltT 2, +30 %% in good call 1: Pv in the release "
            "call is the middle of three" % T, r)
        for d in (0.0, 0.5):
            def e(T=T, d=d, n0=n0, nf=nf):
                bad, pv = block("g" * n0 + "b" * nf + "ggb" * 40, d, T, filt=2.0)
                k = bad.index(True)
                return all(bad[k:]), "Bad FALSE in %d calls after it was set" % bad[k:].count(False)
            row("R6 a signal bad in every third call behind a fault, calls of %g s, BadDly %g: Bad never goes" % (T, d), e)
    for where, at in (("in good call 1 behind a fault", 1), ("in the run", -1)):
        for name, val in (("zGoodN", 3), ("zGoodN", 99), ("zGoodN2", -5), ("zGoodN", 0)):
            def wr(where=where, at=at, name=name, val=val):
                n0, nf = 20, 30
                i = n0 + nf + at - 1 if at > 0 else 10
                bad, pv = block("g" * n0 + "b" * nf + "g" * 20, 0.0, 1.0, filt=2.0, level=(n0, lo, hi),
                                write=(i, name, val))
                ref = block("g" * n0 + "b" * nf + "g" * 20, 0.0, 1.0, filt=2.0, level=(n0, lo, hi))
                dv = max(abs(a - b) for a, b in zip(pv, ref[1]))
                return dv < 0.005 and bad == ref[0], "Pv off by up to %.2f, Bad %s" % (
                    dv, "the same" if bad == ref[0] else "changed")
            row("R6 a client write %s := %d %s, calls of 1 s, BadDly 0, FiltT 2: Pv and Bad as without it"
                % (name, val, where), wr)
    n0, nf = 20, 30
    seq = "g" * n0 + "b" * nf + "g" * 20
    ref = lambda: block(seq, 0.0, 1.0, filt=2.0, level=(n0, lo, hi))
    for where, i, writes in (("in good call 1 behind a fault", n0 + nf, [("Bad", False)]),
                             ("in good call 1 behind a fault", n0 + nf, [("zBadC", False)]),
                             ("in good call 2 behind a fault", n0 + nf + 1, [("Bad", False)]),
                             ("in the fault", n0 + 5, [("Bad", False)]),
                             ("in the run", n0 + nf + 10, [("Bad", True)]),
                             ("in the run", n0 + nf + 10, [("zBadC", True)])):
        def wb(i=i, writes=writes):
            bad, pv = block(seq, 0.0, 1.0, filt=2.0, level=(n0, lo, hi), write=[(i, k, v) for k, v in writes])
            r = ref()
            dv = max(abs(a - b) for a, b in zip(pv, r[1]))
            return dv < 0.005 and bad == r[0], "Pv off by up to %.2f, Bad %s" % (
                dv, "the same" if bad == r[0] else "changed in %d calls" % sum(x != y for x, y in zip(bad, r[0])))
        row("R6 one client write %s %s, calls of 1 s, BadDly 0, FiltT 2: Pv and Bad as without it" % (
            " and ".join("%s := %s" % (k, "TRUE" if v else "FALSE") for k, v in writes), where), wb)
    bad, pv = block(seq, 0.0, 1.0, filt=2.0, level=(n0, lo, hi), write=[(n0 + nf, "Bad", False), (n0 + nf, "zBadC", False)])
    shown = [(j - n0 - nf + 1, round(pv[j], 2)) for j in range(n0 + nf, len(seq)) if not bad[j] and abs(pv[j] - hi) > 0.01]
    print("  (no verdict) R6 TWO client writes, Bad := FALSE and zBadC := FALSE in good call 1 behind a fault, calls of 1 s, "
          "BadDly 0, FiltT 2: Bad FALSE from good call %d; Pv with Bad FALSE off the true %.1f in good calls %s"
          % (bad[n0 + nf:].index(False) + 1, hi, shown[:6]))
    for T in (1.0, 0.1):
        k0 = int(round(20.0 / T))
        s1 = "g" * k0 + "b" + "g" * k0
        def gl(s1=s1, T=T):
            bad, pv = block(s1, 0.5, T, filt=2.0)
            r = block("g" * len(s1), 0.5, T, filt=2.0)
            dv = max(abs(a - b) for a, b in zip(pv, r[1]))
            return dv < 0.005 and not any(bad), "Pv off by up to %.2f, Bad TRUE in %d calls" % (dv, sum(bad))
        row("R6 one bad reading while Bad is FALSE (BadDly 0.5), calls of %g s, FiltT 2: Pv as without it, Bad not set"
            % T, gl)


SETS = [(0.0, t) for t in (0.1, 1.0, 2.0)] + [(0.3, t) for t in (0.1, 0.15, 0.2, 0.25, 0.3, 0.5)] + \
    [(0.5, t) for t in (0.1, 0.2, 0.25, 0.3, 0.4, 0.5, 1.0)] + [(1.0, t) for t in (0.1, 0.4, 0.5, 0.6, 0.8, 1.0, 2.0)] + \
    [(2.0, t) for t in (0.5, 0.8, 1.0, 1.5, 2.0)]


def price_loop(x):
    """-> level's largest distance from the plain law's, output's the same, peak of the level from the set value, the
    level's distance from the set value added up (% s)"""
    import commonport as cp
    rel, event, dly, T, tank, held, filt, wrong = x
    ms, nf = round(T * 1000), round(30 / T)
    pre = {"restart": 0, "one": 1, "run": round(60 / T)}[event]
    A = cp.Ana(True, 0.0, filt, baddly=dly, rawmid=True)
    A.rel = rel
    C = cp.Pid(True, 0.0, 4.0, 120.0, 10.0, badact=int(not held), safe=30.0)
    R = cp.Plain(4.0, 120.0, 10.0, badact=int(not held), safe=30.0)
    y = yr = 50.0
    lev = out = peak = area = 0.0
    g = 0
    for n in range(pre + nf + round(100 / T)):
        t = (n + 1) * ms
        fault = pre <= n < pre + nf
        if not fault and n >= pre + nf:
            g += 1
        w = wrong.get(g, 0.0) if not fault and n >= pre + nf else 0.0
        raw = 0.0 if fault else 4.0 + 0.16 * min(max(y + w, 0.0), 100.0)
        pv, bad = A.run(raw, t)
        u = C.run(pv, bad, 2, t, False, 50.0)
        ur = R.run(yr, fault, 2, t, False, 50.0)
        if n >= pre + nf:
            lev, out, peak = max(lev, abs(y - yr)), max(out, abs(u - ur)), max(peak, abs(y - 50.0))
            area += abs(y - 50.0) * T
        q = 15.0 if n >= pre + nf // 2 else 0.0
        if tank:
            y, yr = y + 0.02 * (u + q - 50.0) * T, yr + 0.02 * (ur + q - 50.0) * T
        else:
            a = 1.0 - math.exp(-T / 60.0)
            y, yr = y + (u + q - y) * a, yr + (ur + q - yr) * a
        y, yr = min(100.0, max(0.0, y)), min(100.0, max(0.0, yr))
    return lev, out, peak, area


def price():
    sys.path.insert(0, HERE)
    import commonport as cp
    from tests import srcid
    print(cp.made_from())
    print("release.py price: the level off the plain law (%), 2.0.0 -> 2.1.0, the worst case of each named")
    WR = [("right", [{}]), ("one 30 % wrong in good call 1 or 3", [{k: z} for k in (1, 3) for z in (30.0, -30.0)]),
          ("one 30 % wrong in good call 2", [{2: z} for z in (30.0, -30.0)])]
    names = {"restart": "restart into a fault", "one": "start, one good call, fault", "run": "fault in the run"}
    worst = {"2.0.0": (0, ""), "2.1.0": (0, ""), "further": (0, ""), "nearer": (0, ""), "peak": (0, ""),
             "area": (0, "")}
    with Pool() as pool:
        for event in ("restart", "one", "run"):
            for (d, T), (rd, ws) in product(((0.0, 0.1), (0.0, 1.0), (0.5, 0.1), (0.5, 0.3), (0.5, 1.0), (1.0, 0.5),
                                            (2.0, 1.0)), WR):
                X = [(event, d, T, tank, held, filt, w) for tank, held, filt, w in
                     product((True, False), (True, False), (0.0, 2.0), ws)]
                a = pool.map(price_loop, [("2.0.0",) + x for x in X])
                b = pool.map(price_loop, [("2.1.0",) + x for x in X])

                def case(x):
                    _, _, _, tank, held, filt, w = x
                    return "%s, %s, FiltT %g%s" % ("tank" if tank else "60 s process", "held" if held else "SafeOut 30",
                                                  filt, (", %+g %% in good call %d" % (list(w.values())[0],
                                                                                     list(w)[0])) if w else "")
                ia = max(range(len(X)), key=lambda i: a[i][0])
                ib = max(range(len(X)), key=lambda i: b[i][0])
                fu = max(range(len(X)), key=lambda i: b[i][0] - a[i][0])
                ne = max(range(len(X)), key=lambda i: a[i][0] - b[i][0])
                pk = max(range(len(X)), key=lambda i: b[i][2] - a[i][2])
                ar = max(range(len(X)), key=lambda i: b[i][3] - a[i][3])
                head = "%s, BadDly %g, calls of %g s, %s" % (names[event], d, T, rd)
                print("  %s: 2.0.0 %.2f (%s) -> 2.1.0 %.2f (%s); further by up to %.2f (%s), nearer by up to %.2f (%s); "
                      "peak from the set value greater by up to %.2f (%s); added up from the set value greater by up to %.1f %% s (%s)"
                      % (head, a[ia][0], case(X[ia]), b[ib][0], case(X[ib]), max(0.0, b[fu][0] - a[fu][0]),
                         case(X[fu]), max(0.0, a[ne][0] - b[ne][0]), case(X[ne]), max(0.0, b[pk][2] - a[pk][2]),
                         case(X[pk]), max(0.0, b[ar][3] - a[ar][3]), case(X[ar])))
                for k, v, i in (("2.0.0", a[ia][0], ia), ("2.1.0", b[ib][0], ib), ("further", b[fu][0] - a[fu][0], fu),
                                ("nearer", a[ne][0] - b[ne][0], ne), ("peak", b[pk][2] - a[pk][2], pk),
                                ("area", b[ar][3] - a[ar][3], ar)):
                    if v > worst[k][0]:
                        worst[k] = (v, "%s; %s" % (head, case(X[i])))
    print("worst over all cases (2.0.0, 2.1.0: the level off the plain law; further, nearer: its largest change; peak: "
          "the peak from the set value, greater by; area: added up from the set value, greater by, % s):")
    for k, (v, c) in worst.items():
        print("  %s: %.2f (%s)" % (k, v, c))


def codesys(port):
    sys.path.insert(0, os.path.dirname(os.path.abspath(port)))
    import importlib.util
    spec = importlib.util.spec_from_file_location("cdsport", port)
    P = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(P)

    def cds(seq, dly, T):
        a, o = P.Analog(0.0, 0.0, P.NEW, bad_dly=dly), []
        for c in seq:
            a.call(50.0, c == "g", round(T * 1000))
            o.append(a.bad)
        return o
    import hashlib
    import subprocess
    from tests import srcid
    rev = subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(port)), "log", "-1", "--format=%h", "--", "."],
                         capture_output=True, text=True).stdout.strip() or "unknown"
    print("made from: sources %s, blocks %s (src/; the rule is written in release.py, no block runs here)"
          % (srcid(SRC), srcid(SRC, "Lib")))
    print("the rule of release.py beside the CODESYS port pair/port.py of codesys-v3-skill, commit %s (form %s, "
          "sha256 %s)" % (rev, P.NEW, hashlib.sha256(open(port, "rb").read()).hexdigest()[:12]))
    S = ["".join(p) for p in product("gb", repeat=12)]

    def upto3(s):
        """the calls up to and with the third good reading since the start (before it no middle has formed)"""
        k = [i for i, c in enumerate(s) if c == "g"]
        return k[2] + 1 if len(k) >= 3 else len(s)
    n = nc = nd = 0
    for d in DLYS:
        k = sum(cds(s, d, 1.0)[:upto3(s)] != rule(s, d, 1.0)[:upto3(s)] for s in S)
        kall = sum(cds(s, d, 1.0) != rule(s, d, 1.0) for s in S)
        kd = sum(cds(s, d, 1.0) != rule_cds(s, d, 1.0) for s in S)
        n += k
        nc += kall
        nd += kd
        print("  BadDly %g s, all %d patterns of 12 calls of 1 s: up to the third good reading since the start %d "
              "differ; over all 12 calls %d differ (the run); the dropped candidate's rule beside the port: %d differ"
              % (d, len(S), k, kall, kd))
    m = mall = 0
    for d, T in SETS:
        for name, s in (("restart", "b" * 10), ("one good call", "g" + "b" * 10), ("two good calls", "gg" + "b" * 10)):
            a, b = goes(s, d, T, cds), goes(s, d, T, rule)
            if a != b:
                print("  differs: BadDly %g s, calls of %g s, %s, fault: CODESYS good call %s, this rule %s"
                      % (d, T, name, a, b))
            mall += a != b
            m += a != b and name != "two good calls"
    print("  the %d settings of R2 (the good call in which Bad goes): restart into a fault and one good call, fault: "
          "%d differ; with two good calls before the fault (a middle formed there: the run): %d differ"
          % (3 * len(SETS), m, mall - m))
    print("the restart corners: %d patterns and %d settings differ (the run: %d patterns, %d settings; the dropped "
          "candidate's rule: %d)" % (n, m, nc, mall - m, nd))
    return n + m + nd == 0


def r7():
    """R7 wrong readings behind a fault (the rows every build needs, 2027-01-01): the process NOT moved (50 %), output
    held; readings 30 % of the span wrong, one sign at a time. Covered: two and three wrong readings right behind the
    fault, wrong readings for 1 s with BadDly 2 s; BadDly 3 s as the cover at calls of 1 s (the release in good call 4); Pv in every call with Bad FALSE within 1 % of the true value.
    Not covered by any form (a known limit, recorded without verdict): wrong readings up to the release call (two of
    the three readings of the release call wrong); and noise at the release (the price of F2: it begins on one middle
    value)."""
    import random
    print("R7 wrong readings behind a fault, the process not moved: no call with Bad FALSE more than 1 % off")
    for T, d, filt in product((0.1, 1.0), (0.5, 2.0, 3.0), (2.0, 10.0)):
        n0, nf = int(round(20.0 / T)), int(round(30.0 / T))
        groups = [("two wrong in good calls 1 and 2", (1, 2)), ("two wrong in good calls 2 and 3", (2, 3)),
                  ("three wrong in good calls 1 to 3", (1, 2, 3))]
        if d > 1.0 and d != 3.0:
            groups.append(("wrong for 1 s from good call 1", tuple(range(1, int(round(1.0 / T)) + 1))))
        clean = block("g" * n0 + "b" * nf + "g" * 200, d, T, filt=filt)[0]
        kr = clean[n0 + nf:].index(False) + 1                # the release call without wrong readings
        for name, calls in groups:
            if len(set(calls) & {kr - 2, kr - 1, kr}) > 1:     # two of the three in the release call: no form covers it
                bad, pv = block("g" * n0 + "b" * nf + "g" * 200, d, T, wrong={n0 + c: 30.0 * 0.16 for c in calls},
                                filt=filt)
                peak = max(abs(pv[j] - 50.0) for j in range(n0 + nf, len(pv)) if not bad[j])
                print("  (no verdict, not covered by any form: two of the three readings of the release call, good call "
                      "%d, wrong) R7 %s (+30 %%), calls of %g s, BadDly %g, FiltT %g: Pv with Bad FALSE up to %.2f %% off"
                      % (kr, name, T, d, filt, peak))
                continue
            for sg in (30.0, -30.0):
                def f(T=T, d=d, filt=filt, n0=n0, nf=nf, calls=calls, sg=sg):
                    bad, pv = block("g" * n0 + "b" * nf + "g" * 200, d, T, wrong={n0 + c: sg * 0.16 for c in calls},
                                    filt=filt)
                    off = [(j - n0 - nf + 1, round(pv[j], 2)) for j in range(n0 + nf, len(pv))
                           if not bad[j] and abs(pv[j] - 50.0) > 1.0]
                    return not off, "shown with Bad FALSE (good call, Pv): %s" % off[:4] if off else ""
                row("R7 %s (%+g %%), calls of %g s, BadDly %g, FiltT %g" % (name, sg, T, d, filt), f, F3_REV)
    for T, d, filt in product((0.1, 1.0), (0.5, 2.0), (2.0, 10.0)):
        n0, nf = int(round(20.0 / T)), int(round(30.0 / T))
        bad, pv = block("g" * n0 + "b" * nf + "g" * 200, d, T, filt=filt)
        k = bad[n0 + nf:].index(False) + 1
        bad, pv = block("g" * n0 + "b" * nf + "g" * 200, d, T, wrong={n0 + c: 30.0 * 0.16 for c in range(1, k + 1)},
                        filt=filt)
        peak = max(abs(pv[j] - 50.0) for j in range(n0 + nf, len(pv)) if not bad[j])
        print("  (no verdict, a limit of every form) R7 wrong (+30 %%) up to and with the release call (good calls 1 to "
              "%d), calls of %g s, BadDly %g, FiltT %g: Pv with Bad FALSE up to %.2f %% off" % (k, T, d, filt, peak))
    for T, d, filt in product((0.1, 1.0), (0.5, 2.0), (2.0, 10.0)):
        n0, nf = int(round(20.0 / T)), int(round(30.0 / T))
        worst = 0.0
        for seed in range(40):
            rnd = random.Random(seed)
            noise = {g: rnd.gauss(0.0, 0.5) * 0.16 for g in range(1, n0 + nf + 201)}
            bad, pv = block("g" * n0 + "b" * nf + "g" * 200, d, T, wrong=noise, filt=filt)
            k = n0 + nf + bad[n0 + nf:].index(False)
            worst = max(worst, abs(pv[k] - 50.0))
        print("  (no verdict, the price of F2) R7 noise, sigma 0.5 %% of the span, 40 seeds, calls of %g s, BadDly %g, "
              "FiltT %g: Pv in the release call up to %.2f %% off the true value" % (T, d, filt, worst))


def r8():
    """R8 every way by which Bad becomes FALSE without the release (the corner TwinCAT found by reading): in this block
    Sim (it clears Bad) and client writes (Bad, zBadC, the wait flag zWait / zWait2). A restart is not one: the filter,
    the held value and the wait are not retained, the filter starts on the readings after the start. No StartT in this
    block. The process moved from 47.8 to 25.8 % during a fault of 30 s, calls of 1 s, BadDly 0.5, FiltT 2."""
    print("R8 Bad FALSE without the release: never a value from before the fault shown with Bad FALSE")
    lo, hi, n0, nf = 47.8, 25.8, 20, 30
    seq = "g" * n0 + "b" * nf + "g" * 30

    def shown(bad, pv, sim_from=None):
        return [(j - n0 - nf + 1, round(pv[j], 2)) for j in range(n0 + nf, len(seq))
                if not bad[j] and abs(pv[j] - hi) > 1.0 and (sim_from is None or j >= sim_from)]
    for j in range(0, 6):
        def f(j=j):
            on, off = n0 + nf - 5, n0 + nf + j
            bad, pv = block(seq, 0.5, 1.0, filt=2.0, level=(n0, lo, hi), write=[(on, "Sim", True), (off, "Sim", False)])
            got = shown(bad, pv, off)
            return not got, "shown after Sim off (good call, Pv): %s" % got[:4] if got else ""
        row("R8 Sim on in the fault, off in good call %d behind it: no value from before the fault shown with Bad FALSE"
            % (j + 1), f, F3_REV)
    for i, writes in ((n0 + nf, [("Bad", False), ("zBadC", False)]), (n0 + nf, [("zWait", False)]),
                      (n0 + nf, [("zWait2", False)]), (n0 + 5, [("zWait", False), ("zWait2", False)]),
                      (10, [("zWait", True)]), (10, [("zWait2", True)])):
        def w(i=i, writes=writes):
            bad, pv = block(seq, 0.5, 1.0, filt=2.0, level=(n0, lo, hi), write=[(i, k, v) for k, v in writes])
            got = shown(bad, pv)
            r = block(seq, 0.5, 1.0, filt=2.0, level=(n0, lo, hi))
            dv = max(abs(a - b) for a, b in zip(pv, r[1]))
            return not got and dv < 0.005, "Pv off the run without the write by up to %.2f; shown %s" % (dv, got[:3])
        row("R8 client write%s %s %s: Pv as without it, no value from before the fault shown with Bad FALSE" % (
            "s" if len(writes) > 1 else "", " and ".join("%s := %s" % (k, "TRUE" if v else "FALSE") for k, v in writes),
            "in good call 1 behind a fault" if i == n0 + nf else "in the fault" if i > n0 else "in the run"), w, F3_REV)
    bad, pv = block(seq, 0.5, 1.0, filt=2.0, level=(n0, lo, hi), write=[(n0 + nf, k, False) for k in
                                                                        ("Bad", "zBadC", "zWait", "zWait2")])
    print("  (no verdict) R8 FOUR client writes, Bad, zBadC, zWait and zWait2 := FALSE in good call 1 behind a fault: "
          "shown with Bad FALSE (good call, Pv): %s" % shown(bad, pv)[:6])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "price":
        SRC = os.path.join(HERE, "src")
        price()
    elif len(sys.argv) > 2 and sys.argv[1] == "codesys":
        SRC = os.path.join(HERE, "src")
        sys.exit(0 if codesys(sys.argv[2]) else 1)
    else:
        main()

