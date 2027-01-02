#!/usr/bin/env python3
"""LibPid at the release of Bad, form L5 (the common form of all builds of this library, decided on 2027-01-01, as
the CODESYS build defines it): rows, offline, the block of src/ in the ST runner of the pump station, open
loop (the PV is given, no plant), Dir FALSE, span 0..100, set value 50, calls of T, TS 0.

L5: (1) when Bad goes and the controller takes over in Auto, the output begins where it stands (held or SafeOut),
without a jump; (2) then only the MISSED P action comes in: Kp x (error now - error when the fault came), cut to
between 0 and Kp x error now, fading in with tau = Ti / 10, at least 5 s and at most 10 s (Ti 0: 5 s; 1 s before the
decision of 2027-01-01); the integral runs on as always, nothing from before the fault is used but the error
then (the middle one of the last three good PVs, by the set value of then); (3) a second fault while the part still
comes in: the rest that had not come in is carried over and comes in with the new fade; (4) Manual or tracking during the fault, a start into a fault and Sim
switched in the fault: as L1, nothing comes in; a pause in the calls during the fault keeps the error of then (the
decision of 2027-01-01, L5; it was L1); (5) no new pin. The memories (the error then, the right to it, the part
still to come) are kept three times, two that agree win.

Expected from the definition, with the PV constant behind the fault (error e, error then ef, g = e - ef cut to between
0 and e): the output k calls behind the release = Out at the release + k x Kp T / Ti x e + Kp g (1 - exp(-k T / tau)).
Rows: that, 3 tau behind the release, within 0.05 %; the release call without a jump; the cut; the corners.
A row that passes on the build before (LibPid of commit BEFORE, L1) is named GUARD. Lines "(no verdict)" are records.

    python3 l5rows.py [src folder] [before commit]       exit 1 on a failed row
"""
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
sys.path.insert(0, HERE)
import stsim  # noqa: E402

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "src")
BEFORE = sys.argv[2] if len(sys.argv) > 2 else "18c8f9a6"   # 2.1.0 with L1 (LibPid as 2.0.0 but the second call)
_CLS, USE, fails = {}, [None], []


PUB = "1dd17159"           # the commit published as 2.0.0


def before_src(rev=None, edit=None):
    """LibPid of a commit (BEFORE by default; oldsrc.py, None if the commit is not in this history), or of src/ with
    one text change (edit: old, new), in a temporary folder"""
    if not edit:
        import oldsrc
        return oldsrc.get(rev or BEFORE, ("LibPid",))
    d = tempfile.mkdtemp(prefix="l5-before-")
    for pou in ("LibPid",):
        os.makedirs(os.path.join(d, pou))
        for f in ("Code.st", "Variables.var"):
            b = open(os.path.join(SRC, pou, f), "rb").read()
            if f == "Code.st":
                assert b.count(edit[0].encode()) == 1, edit[0]
                b = b.replace(edit[0].encode(), edit[1].encode())
            open(os.path.join(d, pou, f), "wb").write(b)
    return d


def pid(kp, ti, td=0.0, badact=0, safe=30.0):
    src = USE[0] or SRC
    if src not in _CLS:
        _CLS[src] = type(stsim.load(src, "LibPid"))
    p = _CLS[src]()
    p.run = p._run_
    p.set = lambda **kv: [setattr(p, k.lower(), v) for k, v in kv.items()]
    p.v = lambda n: getattr(p, n.lower())
    p.set(TS=0.0, Kp=kp, Ti=ti, Td=td, Dir=False, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0, SpRate=0.0,
          OutLo=0.0, OutHi=100.0, OpSp=50.0, OpOut=50.0, OpMode=2, BadAct=badact, SafeOut=safe, DevLim=100.0)
    return p


def run(p, calls, T, writes=()):
    """calls: list of (pv, bad, mode, trk, gap s before this call); writes: (call index, name, value). -> outputs"""
    out, t = [], 0
    for i, (pv, bad, mode, trk, gap) in enumerate(calls):
        for j, n, v in writes:
            if j == i:
                setattr(p, n.lower(), v)
        t += 0 if i == 0 else int(round((T + gap) * 1000))
        stsim.NOW_MS = t
        p.set(Pv=pv, PvBad=bad, OpMode=mode, TrkOn=trk, TrkVal=50.0)
        p.run()
        out.append(p.v("Out"))
    return out


def seq(T, pre, after, fault=30.0, man=False, trk=False, gap=0.0, pre_s=20.0, post_s=80.0):
    n0, nf, n1 = int(round(pre_s / T)), int(round(fault / T)), int(round(post_s / T))
    c = [(pre, False, 2, False, 0.0)] * n0
    for k in range(nf):
        c.append((0.0, True, 1 if man else 2, trk, gap if k == nf // 2 else 0.0))
    c += [(after, False, 2, False, 0.0)] * n1
    return c, n0 + nf


def tau_of(ti):
    return min(max(ti / 10.0, 5.0), 10.0)     # the decision of 2027-01-01 2027-01-01: not below 5 s (it was 1 s)


def check(name, ok, got=""):
    print("  %s %s %s" % ("ok  " if ok else "FAIL", name, got))
    if not ok:
        fails.append(name)


def row(name, f):
    ok, got = f()
    USE[0] = BEFORE_SRC
    try:
        if f()[0]:
            name = "GUARD " + name
    finally:
        USE[0] = None
    check(name, ok, got)


def fade(kp, ti, T, badact, pre, after, gwant, k=None, **kw):
    """the output k calls behind the release against the definition (k: 3 tau)"""
    p = pid(kp, ti, badact=badact)
    c, r = seq(T, pre, after, **kw)
    o = run(p, c, T)
    tau = tau_of(ti)
    k = k or int(round(3 * tau / T))
    e = 50.0 - after
    def expect(k):
        return o[r] + k * (kp * T / ti * e if ti > 0 else 0.0) + kp * gwant * (1.0 - math.exp(-k * T / tau))
    want = expect(k)
    if not 1.0 < want < 99.0:                  # the definition holds inside the output limits only: the last call
        k = max(1, int(round(tau / T)))        # inside them, 1 tau at most
        while k > 1 and not 1.0 < expect(k) < 99.0:
            k -= 1
        want = expect(k)
    jump = abs(o[r] - o[r - 1])
    return abs(o[r + k] - want) < 0.05 and jump < 0.005, "release call %.2f after %.2f; %d calls behind %.2f, want %.2f" % (
        o[r], o[r - 1], k, o[r + k], want)


def main():
    global BEFORE_SRC
    import oldsrc
    BEFORE_SRC = before_src()
    sys.path.insert(0, HERE)
    from tests import srcid
    where = os.path.relpath(SRC, HERE) if SRC.startswith(HERE) else "a copy outside this folder"
    print("made from: sources %s, blocks %s (%s); GUARD: passes on LibPid of commit %s (L1)"
          % (srcid(SRC), srcid(SRC, "Lib"), where, BEFORE))
    l1 = BEFORE_SRC is not None
    if not l1:
        BEFORE_SRC = oldsrc.pub(("LibPid",))
        print("  " + oldsrc.missing(BEFORE, "L1") + "; GUARD here: passes on LibPid of 2.0.0 instead")
    print("L1 the missed P action comes in with tau = Ti / 10 (5..10 s), the release call without a jump")
    for badact in (0, 1):
        for T in (0.1, 1.0):
            for ti in (60.0, 120.0, 300.0, 5.0, 0.0):
                for after in (40.0, 60.0):
                    e = 50.0 - after
                    row("L1 %s, calls of %g s, Kp 2 Ti %g (tau %g s), PV 50 before, %g after a fault of 30 s: the "
                        "missed part Kp x %g" % ("held" if badact == 0 else "SafeOut 30", T, ti, tau_of(ti), after, e),
                        lambda badact=badact, T=T, ti=ti, after=after, e=e: fade(2.0, ti, T, badact, 50.0, after, e))
    print("L1b tau = Ti / 10, not below 5 s, not above 10 s (the decision of 2027-01-01; it was 1 s)")
    for ti in (0.0, 5.0, 20.0, 49.0, 50.0, 60.0, 99.0, 100.0, 300.0):
        row("L1b tau of Ti %g: %g s, held, calls of 1 s, Kp 2, PV 50 before, 40 after" % (ti, tau_of(ti)),
            lambda ti=ti: fade(2.0, ti, 1.0, 0, 50.0, 40.0, 10.0))
    print("L2 the cut: g = error now - error then, between 0 and the error now")
    for pre, after, g, what in ((40.0, 46.0, 0.0, "the error shrank: nothing"),
                                (40.0, 35.0, 5.0, "the error grew: the growth"),
                                (40.0, 55.0, -5.0, "over to the other side: the error now, not the swing"),
                                (40.0, 50.0, 0.0, "the process at the set value: no push"),
                                (60.0, 50.0, 0.0, "the process at the set value from above: no push")):
        for badact in (0, 1):
            row("L2 %s, PV %g before, %g after, calls of 1 s, Kp 2 Ti 60: %s (Kp x %g)" % (
                "held" if badact == 0 else "SafeOut 30", pre, after, what, g),
                lambda pre=pre, after=after, g=g, badact=badact: fade(2.0, 60.0, 1.0, badact, pre, after, g))
    print("L3 nothing comes in: Manual or tracking during the fault; L3b a pause in the calls: L5")
    for what, kw in (("Manual during the fault", {"man": True}), ("tracking during the fault", {"trk": True})):
        row("L3 %s, held, PV 50 before, 40 after, calls of 1 s, Kp 2 Ti 60: as L1" % what,
            lambda kw=kw: fade(2.0, 60.0, 1.0, 0, 50.0, 40.0, 0.0, **kw))
    for badact in (0, 1):
        for T in (0.1, 1.0):
            row("L3b a pause of 10 s in the calls during the fault (the decision of 2027-01-01: L5; the error of when the fault "
                "came is kept over the pause), %s, calls of %g s, Kp 2 Ti 60, PV 50 before, 40 after: the missed part "
                "Kp x 10" % ("held" if badact == 0 else "SafeOut 30", T),
                lambda badact=badact, T=T: fade(2.0, 60.0, T, badact, 50.0, 40.0, 10.0, gap=10.0))
    def start():
        p = pid(2.0, 60.0)
        c = [(0.0, True, 2, False, 0.0)] * 30 + [(40.0, False, 2, False, 0.0)] * 40
        o = run(p, c, 1.0)
        want = o[30] + 18 * 2.0 / 60.0 * 10.0
        return abs(o[48] - want) < 0.05, "18 calls behind %.2f, want %.2f (L1)" % (o[48], want)
    row("L3 a start into a fault, calls of 1 s, Kp 2 Ti 60, PV 40 after it: as L1", start)

    def simrun(src, on, off):
        USE[0], keep = src, USE[0]
        try:
            p = pid(2.0, 60.0)
        finally:
            USE[0] = keep
        c, r = seq(1.0, 40.0, 40.0)
        o = []
        for i, (pv, bad, mode, trk, gap) in enumerate(c):
            stsim.NOW_MS = i * 1000
            p.set(Pv=pv, PvBad=bad, OpMode=mode, TrkOn=trk, TrkVal=50.0, Sim=on <= i < off)
            p.run()
            o.append(p.v("Out"))
        return o
    for on, off, what in ((30, 1000, "Sim on in the fault and kept on"), (30, 40, "Sim on in the fault, off 5 s before "
                                                                           "its end (a new fault from the measured PV)"),
                          (30, 55, "Sim on in the fault, off 5 s behind it")):
        def sim(on=on, off=off):
            a, b = simrun(None, on, off), simrun(BEFORE_SRC, on, off)
            d = max(abs(x - y) for x, y in zip(a, b))
            return d < 0.005, "output off L1 by up to %.3f" % d
        row("L3 %s (the PV from another source: TIA's corner), held, PV 40 before and after, calls of 1 s, Kp 2 Ti 60: "
            "as L1" % what, sim)
    print("L4 a second fault while the part still comes in: the rest is carried over and comes in with the new fade, nothing lost, nothing twice")
    for T in (1.0, 0.1):
        def second(T=T):
            p = pid(2.0, 60.0, badact=1)
            n0, nf, m = int(round(20 / T)), int(round(30 / T)), int(round(2 / T))
            c = [(50.0, False, 2, False, 0.0)] * n0 + [(0.0, True, 2, False, 0.0)] * nf + \
                [(40.0, False, 2, False, 0.0)] * m + [(0.0, True, 2, False, 0.0)] * int(round(5 / T)) + \
                [(40.0, False, 2, False, 0.0)] * int(round(80 / T))
            o = run(p, c, T)
            r2 = n0 + nf + m + int(round(5 / T))
            tau = 6.0
            rest = 10.0 * math.exp(-(m - 1) * T / tau)
            k = int(round(3 * tau / T))
            want = o[r2] + k * 2.0 * T / 60.0 * 10.0 + 2.0 * rest * (1.0 - math.exp(-k * T / tau))
            return abs(o[r2 + k] - want) < 0.05, "%d calls behind the second release %.2f, want %.2f (the rest Kp x %.2f)" % (
                k, o[r2 + k], want, rest)
        row("L4 SafeOut 30, PV 50 before, 40 after, calls of %g s, Kp 2 Ti 60, a second fault of 5 s 2 s behind the "
            "release: the rest comes in behind the second" % T, second)
    print("L5 client writes into the new memories (one write does nothing; two recorded)")
    T, n0, nf = 1.0, 20, 30
    c, r = seq(T, 50.0, 40.0)
    for i, name, val, when in ((n0 + 5, "zEf", 1e11, "in the fault"), (n0 + 5, "zEf2", float("nan"), "in the fault"),
                               (n0 + 5, "zCan", False, "in the fault"), (n0 + 5, "zCan3", False, "in the fault"),
                               (n0 + 5, "zEf3", -40.0, "in the fault"),
                               (r + 2, "zMiss", 0.0, "in the fade"), (r + 2, "zMiss2", float("nan"), "in the fade"),
                               (r + 2, "zMiss3", 1e11, "in the fade"), (10, "zMiss", 20.0, "in the run"),
                               (10, "zCan2", True, "in the run"), (10, "zEf", 30.0, "in the run")):
        def w(i=i, name=name, val=val):
            a = run(pid(2.0, 60.0), c, T, [(i, name, val)])
            b = run(pid(2.0, 60.0), c, T)
            d = max(abs(x - y) for x, y in zip(a, b))
            return d < 0.005, "output off the run without the write by up to %.3f" % d
        row("L5 one write %s := %s %s, held, PV 50 / 40, calls of 1 s, Kp 2 Ti 60: as without it" % (name, val, when), w)
    for ws, when in (([(r + 2, "zMiss", 0.0), (r + 2, "zMiss2", 0.0)], "in the fade"),
                     ([(n0 + 5, "zEf", 10.0), (n0 + 5, "zEf2", 10.0)], "in the fault"),
                     ([(n0 + 5, "zCan", False), (n0 + 5, "zCan2", False)], "in the fault")):
        a = run(pid(2.0, 60.0), c, T, ws)
        b = run(pid(2.0, 60.0), c, T)
        d = max(abs(x - y) for x, y in zip(a, b))
        step = max(abs(a[j] - a[j - 1]) for j in range(r, len(a)))
        print("  (no verdict) L5 two writes %s %s: output off by up to %.2f, largest step behind the release %.2f"
              % (" and ".join("%s := %s" % (n, v) for _, n, v in ws), when, d, step))
    print("L6 short tau and long calls (TwinCAT's corner 4, price (e)): the largest "
          "step of the output in one call behind the release, against the L1 candidate, published 2.0.0 and the plain "
          "law (it begins again bumplessly)")
    import commonport as C
    pub = oldsrc.pub(("LibPid",))
    for badact in (0, 1):
        for T, ti in ((0.1, 5.0), (0.1, 10.0), (0.1, 20.0), (1.0, 10.0), (2.0, 10.0), (5.0, 10.0), (2.0, 60.0),
                      (5.0, 60.0)):
            c, r = seq(T, 50.0, 40.0)
            st = []
            for src in (None, BEFORE_SRC, pub):
                USE[0] = src
                try:
                    o = run(pid(2.0, ti, badact=badact), c, T)
                finally:
                    USE[0] = None
                st.append(max(abs(o[j] - o[j - 1]) for j in range(r, len(o))))
            pl = C.Plain(2.0, ti, 0.0, badact, safe=30.0)
            t, po = 0, []
            for i, (pv, bad, mode, trk, gap) in enumerate(c):
                t += 0 if i == 0 else int(round(T * 1000))
                po.append(pl.run(pv, bad, mode, t))
            sp = max(abs(po[j] - po[j - 1]) for j in range(r, len(po)))
            print("  (no verdict) L6 calls of %g s, Kp 2 Ti %g (tau %g s), %s, PV 50 / 40: largest step %.2f, the L1 "
                  "candidate %s, published 2.0.0 %.2f, the plain law %.2f" % (
                      T, ti, tau_of(ti), "held" if badact == 0 else "SafeOut 30", st[0],
                      "%.2f" % st[1] if l1 else "-", st[2], sp))
    print("%d failed" % len(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
