#!/usr/bin/env python3
"""The prices of L5 (LibPid 2.1.0, the start behind a sensor fault) and what they buy, offline: LibAnalog (F2) and
LibPid of src/ in the ST runner of the pump station, beside the same LibAnalog with LibPid of the L1 candidate (commit
BEFORE: the output begins where it stands, nothing of the fault comes in), and beside the plain law behind the same
measurement block. Plant: a 60 s lag or an integrating tank (0.02 per s per % off balance), load from 10 s before the
fault, staying or gone at its end; set value 50; calls of T; FiltT 0 unless named; BadDly 0.5 s.

Per loop, over 300 s behind the fault: the process's distance from the set value added up (% s) and at its peak (%),
and the largest output step in one call in the first 20 s. A price is a loop where L5 is worse than L1; what was
bought, where it is better. No verdict: a record for the README's box of prices (a) to (g).

    python3 l5price.py [src folder] [before commit]
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
sys.path.insert(0, HERE)
import stsim  # noqa: E402

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "src")
BEFORE = sys.argv[2] if len(sys.argv) > 2 else "18c8f9a6"
_CLS = {}


def git_src(rev):
    """LibPid and LibAnalog of a commit (oldsrc.py): 2.0.0 under its public or its source id; None for a candidate
    that is not in this history"""
    import oldsrc
    return oldsrc.pub() if rev == oldsrc.PUB else oldsrc.get(rev)


def inst(src, name):
    if (src, name) not in _CLS:
        _CLS[(src, name)] = type(stsim.load(src, name))
    p = _CLS[(src, name)]()
    p.run = p._run_
    return p


def put(p, **kv):
    for k, v in kv.items():
        setattr(p, k.lower(), v)


class PlainAt:
    """the plain law behind the measurement block: P + I + D, bumpless after a bad PV, BadAct as LibPid"""

    def __init__(s, kp, ti, td, act, safe):
        import commonport as C
        s.p = C.Plain(kp, ti, td, act, safe=safe)

    def __call__(s, pv, bad, t_ms, sp):
        return s.p.run(pv + 50.0 - sp, bad, 2, t_ms)


def loop(law, T=1.0, tank=1, act=0, safe=30.0, load=0.0, stays=True, kp=2.0, ti=60.0, td=0.0, fault=30.0, filt=0.0,
         moved=0, second=0.0, wrong=None, pause=0.0, loadmid=False, bdly=0.5):
    """law: a source folder (LibPid + LibAnalog of it) or "plain". moved 1: the set value goes to 60 in the middle of
    the fault, 2: to the process in the last call of the fault; loadmid: the load from the middle of the fault (not
    10 s before it); second: a second fault of 5 s, this many s behind the release; wrong: (first good call, count, how
    wrong %) behind the fault; bdly: BadDly of LibAnalog (s); pause: a pause in the calls of this many s in the middle of the fault (the plant stands still over it; the set value of
    moved changes in the call behind it)"""
    src = SRC if law == "plain" else law
    a = inst(src, "LibAnalog")
    put(a, TS=0.0, FiltT=filt, BadDly=bdly, SubstMode=0)
    if law == "plain":
        c = PlainAt(kp, ti, td, act, safe)
    else:
        c = inst(law, "LibPid")
        put(c, TS=0.0, Kp=kp, Ti=ti, Td=td, Dir=False, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0, SpRate=0.0,
            OutLo=0.0, OutHi=100.0, OpSp=50.0, OpOut=50.0, OpMode=2, BadAct=act, SafeOut=safe, DevLim=100.0)
    nf, n1, ns = round(fault / T), round(300 / T), round(20 / T)
    n0 = -nf - round(30 / T)
    y, sp, aa, u = 50.0, 50.0, math.exp(-T / 60), 50.0
    tot = peak = step = 0.0
    t = 0
    k2 = round(second / T) if second else None
    for n in range(n0, n1):
        ok = not (-nf <= n < 0) and not (k2 is not None and k2 <= n < k2 + round(5 / T))
        q = load if (n >= (-nf // 2 if loadmid else -nf - round(10 / T)) and (n < 0 or stays)) else 0.0
        if moved == 1 and n == -nf // 2:
            sp = 60.0
        if moved == 2 and n == -1:
            sp = y                           # the set value moved to the process in the last call of the fault
        x = y
        if wrong and 0 <= n - wrong[0] < wrong[1]:
            x += wrong[2]
        x = min(100.0, max(0.0, x))
        t += 0 if n == n0 else round(T * 1000) + (round(pause * 1000) if pause and n == -nf // 2 else 0)
        stsim.NOW_MS = t
        put(a, Raw=4.0 + 0.16 * x if ok else 0.0)
        a.run()
        last = u
        if law == "plain":
            u = c(a.pv, a.bad, t, sp)
        else:
            put(c, Pv=a.pv, PvBad=a.bad, OpSp=sp)
            c.run()
            u = c.out
        if n >= 0:
            if n < ns:
                step = max(step, abs(u - last))
            d = abs(y - sp)
            peak, tot = max(peak, d), tot + d * T
        y = y + 0.02 * (u + q - 50) * T if tank else u + q + (y - u - q) * aa
        y = min(100.0, max(0.0, y))
    return tot, peak, step


def show(title, loops):
    only = os.environ.get("L5PRICE_ONLY")
    if only and title.split(" ")[0].strip("()") not in only.split(","):
        return
    print(title)
    for name, kw in loops:
        r5, r0, rp = loop(SRC, **kw), loop(PUB, **kw), loop("plain", **kw)
        r6 = loop(ONE, **kw) if ONE else None
        r1 = loop(L1, **kw) if L1 else None
        na = "      -     -     -"
        print("  %-66s 2.1.0 %7.1f %%s peak %5.2f step %5.2f | tau 1 s %s | L1 %s | "
              "2.0.0 %7.1f %5.2f %5.2f | plain %7.1f %5.2f %5.2f | 2.1.0 - L1 %s, - 2.0.0 %+7.1f %%s" % (
                  name, *r5, "%7.1f %5.2f %5.2f" % r6 if r6 else na, "%7.1f %5.2f %5.2f" % r1 if r1 else na,
                  *r0, *rp, "%+7.1f" % (r5[0] - r1[0]) if r1 else "      -", r5[0] - r0[0]))

WORST = []
for _nm, _tt, _f, _tank, _act, _safe, _ld, _st, _kp, _td, _ti, _mv, _mid in (
        ("C1", 1.0, 10, 1, 0, 0, 15, 1, 4, 10, 60, 0, 0), ("C2 = T2, price (a)", 1.0, 2, 1, 0, 0, 15, 0, 1, 10, 300, 0, 0),
        ("C3 = T3, price (b)", 0.1, 2, 1, 1, 30, 15, 1, 1, 0, 300, 0, 0),
        ("C4 = T4, price (b)", 0.1, 2, 1, 1, 30, 15, 0, 1, 0, 300, 0, 0),
        ("C5", 1.0, 10, 1, 0, 0, -15, 1, 1, 0, 300, 2, 0), ("C6", 1.0, 0, 0, 0, 0, 15, 0, 4, 10, 120, 2, 1),
        ("C7", 0.1, 10, 1, 1, 0, 15, 1, 1, 10, 300, 2, 1), ("C8", 1.0, 10, 1, 1, 30, -15, 0, 1, 10, 300, 2, 0),
        ("C9", 0.1, 10, 1, 0, 0, 15, 1, 1, 0, 300, 1, 1), ("C10", 1.0, 10, 1, 0, 0, -15, 0, 2, 10, 60, 1, 0),
        ("C11", 0.1, 10, 1, 1, 100, -15, 1, 1, 10, 300, 1, 0), ("C12", 0.1, 10, 1, 1, 100, -15, 0, 1, 10, 300, 1, 0),
        ("T1", 0.1, 2, 1, 0, 0, -15, 1, 1, 10, 300, 0, 1), ("T5", 0.1, 10, 1, 0, 0, -15, 1, 1, 0, 300, 2, 0),
        ("T6", 1.0, 0, 1, 0, 0, -15, 0, 1, 0, 300, 2, 0), ("T9", 0.1, 10, 1, 0, 0, 15, 1, 1, 0, 300, 1, 0),
        ("T10", 0.1, 10, 1, 0, 0, -15, 0, 2, 10, 120, 1, 0)):
    WORST.append((_nm, "%s, %s, %s, load %+d %s%s, Kp %g Ti %g Td %g, FiltT %g, set value %s" % (
        "int" if _tank else "lag 60 s", "held" if not _act else "SafeOut %g" % _safe, "calls %g s" % _tt, _ld,
        "staying" if _st else "gone", " from the middle" if _mid else "", _kp, _ti, _td, _f,
        ("kept", "60", "moved to the process")[_mv]), _tt,
        dict(tank=_tank, act=_act, safe=float(_safe), load=float(_ld), stays=bool(_st), kp=float(_kp), td=float(_td),
             ti=float(_ti), filt=float(_f), moved=_mv, loadmid=bool(_mid))))


def main():
    global L1, PUB, ONE
    import oldsrc
    L1, PUB, ONE = git_src(BEFORE), git_src(oldsrc.PUB), git_src("263ac2d1")
    from tests import srcid
    where = os.path.relpath(SRC, HERE) if SRC.startswith(HERE) else "a copy outside this folder"
    print("made from: sources %s, blocks %s (%s); L1: LibPid and LibAnalog of commit %s; 2.0.0: of commit 1dd17159 "
          "(published 2.0.0, its filter goes on from the held value); tau 1 s: L5 of commit 263ac2d1 (tau not below 1 s, "
          "before the decision of 2027-01-01); columns: added up, peak, largest step" % (
        srcid(SRC), srcid(SRC, "Lib"), where, BEFORE))
    for d, rev, what in ((L1, BEFORE, "L1"), (ONE, "263ac2d1", "tau 1 s")):
        if d is None:
            print("  " + oldsrc.missing(rev, "the column " + what))
    P = "Kp 2 Ti 60"
    for T in (1.0, 0.1):
        print("== calls of %g s" % T)
        show("(a) output held, load gone at the end of the fault: the load's P action was missed and is no longer "
             "needed", [("held, tank, load %+d gone, %s" % (ld, P), dict(T=T, load=ld, stays=False)) for ld in (15, -15)]
             + [("held, lag 60 s, load %+d gone, %s" % (ld, P), dict(T=T, tank=0, load=ld, stays=False))
                for ld in (15, -15)])
        show("(b) a safe value that holds the balance (SafeOut 50, no load): the process did not move", [
            ("SafeOut 50, tank, no load, %s" % P, dict(T=T, act=1, safe=50.0)),
            ("SafeOut 50, lag 60 s, no load, %s" % P, dict(T=T, tank=0, act=1, safe=50.0))])
        show("(c) the set value moved to 60 in the middle of the fault", [
            ("held, tank, load %+d staying, set value 60, %s" % (ld, P), dict(T=T, load=ld, moved=1)) for ld in (0, 15, -15)])
        show("(d) a second fault of 5 s, 2 s behind the release", [
            ("%s, tank, load %+d staying, %s" % (w, ld, P), dict(T=T, act=a, load=ld, second=2.0))
            for w, a in (("held", 0), ("SafeOut 30", 1)) for ld in (15, -15)])
        show("(e) a fault of 300 s (tau 6 s; Ti 120 and 300: tau 10 s, the cap)", [
            ("%s, tank, load %+d staying, Kp 2 Ti %g" % (w, ld, ti), dict(T=T, act=a, load=ld, ti=ti, fault=300.0))
            for w, a in (("held", 0), ("SafeOut 30", 1)) for ld in (15, -15) for ti in (60.0, 120.0, 300.0)])
        show("(e2) a short Ti: tau 5 s (1 or 2 s before the decision), the load came in the fault, FiltT 0 and 2", [
            ("%s, tank, load %+d staying, Kp 2 Ti %g, FiltT %g" % (w, ld, ti, f), dict(T=T, act=a, load=ld, ti=ti, filt=f))
            for w, a in (("held", 0), ("SafeOut 30", 1)) for ld in (15, -15) for ti in (5.0, 10.0, 20.0)
            for f in (0.0, 2.0)])
        show("(f) two wrong readings in a row in the first good calls (30 % off), BadDly 0.5 s, FiltT 0", [
            ("%s, tank, load %+d staying, 2 x %+d from call %d, %s" % (w, ld, z, c1, P),
             dict(T=T, act=a, load=ld, wrong=(round(0.5 / T) + c1, 2, z)))
            for w, a in (("held", 0), ("SafeOut 30", 1)) for ld in (15, -15) for z in (30, -30) for c1 in (0, 1)])
        show("(g) one wrong reading (30 % off) with Td 10", [
            ("%s, tank, load %+d staying, 1 x %+d, Kp 2 Ti 60 Td 10" % (w, ld, z),
             dict(T=T, act=a, load=ld, td=10.0, wrong=(round(0.5 / T), 1, z)))
            for w, a in (("held", 0), ("SafeOut 30", 1)) for ld in (15, -15) for z in (30, -30)])
        show("(p) a pause in the calls in the middle of the fault (a pause for the block: an interval over 3.5 x the "
             "usual one); L5 keeps the error of when the fault came over it", [
            ("%s, tank, load %+d staying, pause %g s%s, %s" % (w, ld, pz, ", set value 60" if mv else "", P),
             dict(T=T, act=a, load=ld, pause=pz, moved=mv))
            for w, a in (("held", 0), ("SafeOut 30", 1)) for ld in (15, -15) for pz in (5.0, 20.0) for mv in (0, 1)])
        show("(w) the worst loops of L5 by name in the CODESYS and TIA tables (C: CODESYS, T: TIA, as those builds name "
             "them), fault 30 s, right readings", [
            ("%s: %s" % (nm, d), dict(kw, T=tt)) for nm, d, tt, kw in WORST if tt == T])
        show("(f2) two wrong readings with a short Ti (tau 5 s; 1 s before the decision), FiltT 0 and 2", [
            ("%s, tank, load %+d staying, 2 x %+d from call %d, Kp 2 Ti %g, FiltT %g" % (w, ld, z, c1, ti, f),
             dict(T=T, act=a, load=ld, ti=ti, filt=f, wrong=(round(0.5 / T) + c1, 2, z)))
            for w, a in (("held", 0), ("SafeOut 30", 1)) for ld in (15, -15) for z in (30, -30) for c1 in (0, 1)
            for ti in (10.0, 20.0) for f in (0.0, 2.0)])
        show("(g2) one wrong reading with Td 10 and a short Ti (tau 5 s; 1 s before the decision), FiltT 0 and 2", [
            ("%s, tank, load %+d staying, 1 x %+d, Kp 2 Ti %g Td 10, FiltT %g" % (w, ld, z, ti, f),
             dict(T=T, act=a, load=ld, ti=ti, td=10.0, filt=f, wrong=(round(0.5 / T), 1, z)))
            for w, a in (("held", 0), ("SafeOut 30", 1)) for ld in (15, -15) for z in (30, -30) for ti in (10.0, 20.0)
            for f in (0.0, 2.0)])
        show("bought: the load came in the fault and stays (FiltT 0 and 2)", [
            ("%s, %s, load %+d staying, %s, FiltT %g" % (w, "tank" if tk else "lag 60 s", ld, P, f),
             dict(T=T, act=a, tank=tk, load=ld, filt=f))
            for w, a in (("held", 0), ("SafeOut 30", 1), ("SafeOut 0", 1)) for tk in (1, 0) for ld in (15, -15)
            for f in (0.0, 2.0)])


if __name__ == "__main__":
    main()
