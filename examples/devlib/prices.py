"""The prices of the start of three values and of the pause rule, measured (offline, the ST runner): the cases in
which the new LibPid / LibAnalog are WORSE than the blocks published before (5a46fc4), with what the same rule buys.
Not a pass / fail check: each row prints the numbers the devlib README states. The published blocks come from git
(REV, default 5a46fc4) or from a folder BEFORE=<examples folder of that version>, as in startcheck.py.

    python3 prices.py                     all rows (about 10 minutes; on the blocks published as 1.x, public 6180be2)
    python3 prices.py 5                   row 5 only, on any version (TS given: a late call)

Setup of every row: closed loop, Kp 2, Ti 60 s, Td as named, PV and set value 50 %, output 0..100 %. Plants: self-
regulating (gain 1, lag 60 s) or integrating (0.02 %/s per % of output away from 50). Task 0.1, 1 or 2 s; the
time advances by the task per call. 'alone': the PV goes straight into LibPid; 'behind LibAnalog': raw mA (4..20 for
0..100 %) through LibAnalog (FiltT 2 s, BadDly 0.5 s). The event at 100 s. Measures from the event to 900 s: IAE of
the PV against the clean run of the PUBLISHED blocks (%*s), the largest PV deviation from it (% of span), and the
largest output deviation from it in the event's first 5 calls (points). The plain law: P + I + D on the PV with
the true time between calls, D filtered Td/10, conditional integration, bumpless from the output it finds. Row 5 (a
late call) is open loop with its own setup, in late()."""
import math
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def pub_rev(public):
    """the commit of the blocks as published: REV if set, else the public commit id (in a clone of the public skill),
    else the tag devlib-pub-<id> (the same blocks in the source repository)"""
    import subprocess
    if os.environ.get("REV"):
        return os.environ["REV"]
    for r in (public, "devlib-pub-" + public):
        if subprocess.run(["git", "cat-file", "-e", r + "^{commit}"], cwd=HERE, capture_output=True).returncode == 0:
            return r
    return public

sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim                                                    # noqa: E402

SRC = os.path.join(HERE, "src")


def published():
    b = os.environ.get("BEFORE")
    if b:
        return os.path.join(b, "devlib", "src")
    rev = pub_rev("5a46fc4")
    top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=HERE, text=True).strip()
    rels = [os.path.relpath(os.path.join(SRC, b), top) for b in ("LibPid", "LibAnalog")]
    d = tempfile.mkdtemp(prefix="before-")
    tar = subprocess.run(["git", "archive", rev] + rels, cwd=top, capture_output=True)
    if tar.returncode:
        raise SystemExit("the version before (%s) is not in this repository: set REV=<commit> or BEFORE=<folder>" % rev)
    subprocess.run(["tar", "-x", "-C", d], input=tar.stdout, check=True)
    return os.path.join(d, os.path.dirname(rels[0]))


def cut_takeover():
    """the new blocks with the D take-over after a pause cut out (the cause of the first price)"""
    d = tempfile.mkdtemp(prefix="cut-")
    for b in ("LibPid", "LibAnalog"):
        shutil.copytree(os.path.join(SRC, b), os.path.join(d, b))
    p = os.path.join(d, "LibPid", "Code.st")
    t = open(p).read()
    a = "IF zGap THEN\n    zXOld := zX;"
    assert t.count(a) == 1
    open(p, "w").write(t.replace(a, "IF FALSE THEN\n    zXOld := zX;"))
    return d


class Plain:
    def __init__(s, kp, ti, td):
        s.kp, s.ti, s.td, s.i, s.d, s.xo, s.out, s.t, s.on, s.pv = kp, ti, td, 0.0, 0.0, None, 50.0, None, False, 50.0

    def step(s, pv, now, auto=True):
        dt = (now - s.t) if s.t is not None else 0.1
        s.t = now
        e = 50.0 - pv
        if s.xo is None:
            s.xo = pv
        if s.td > 0:
            s.d += (s.kp * s.td * (s.xo - pv) / dt - s.d) * dt / (s.td / 10.0 + dt)
        s.xo = pv
        if not auto:
            s.on = False
            return s.out
        if not s.on:
            s.i, s.on = s.out - s.kp * e - s.d, True
        elif not ((s.out >= 100 and e > 0) or (s.out <= 0 and e < 0)):
            s.i += s.kp * dt / s.ti * e
        s.out = min(100.0, max(0.0, s.kp * e + s.i + s.d))
        return s.out


def run(src, chain, dt, kind, event, wrong, td, badact=1, load=0.0, loadt=1e9, T=900.0):
    """src None: the plain law. event: pause (not called 5 s before 100 s), fault (bad 100..130 s), man (Man until
    100 s), restart (not called until 100 s), none. The wrong value is in the first call of the event (for a fault:
    the first good call)."""
    stsim.NOW_MS = 0
    if src:
        pid = stsim.load(src, "LibPid")
        pid.set(TS=dt, Kp=2.0, Ti=60.0, Td=td, Dir=False, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0, SpRate=0.0,
                OutLo=0.0, OutHi=100.0, OpSp=50.0, OpOut=50.0, OpMode=2, BadAct=badact, SafeOut=30.0,
                DevLim=100.0, Pv=50.0)
        ana = stsim.load(src, "LibAnalog") if chain else None
        if ana:
            ana.set(TS=dt, FiltT=2.0, BadDly=0.5, SubstMode=0, Raw=12.0)
    else:
        pid, ana = Plain(2.0, 60.0, td), None
    y, ld, k0 = 50.0, 0.0, int(round(100.0 / dt))
    nf, npz = int(round(30.0 / dt)), int(round(5.0 / dt))
    pv, out = [], []
    u = 50.0
    for k in range(int(T / dt)):
        stsim.NOW_MS += int(round(dt * 1000))
        if k * dt >= loadt:
            ld = load
        meas, bad, call, auto = y, False, True, True
        if event == "pause" and k0 - npz <= k < k0:
            call = False
        if event == "restart" and k < k0:
            call = False
        if event == "fault" and k0 <= k < k0 + nf:
            bad = True
        if event == "man" and k < k0:
            auto = False
        first = (k == k0 + nf) if event == "fault" else (k == k0)
        if first:
            meas = y + wrong
        if call:
            if ana:
                ana.set(Raw=0.0 if bad else 4.0 + 0.16 * meas)
                ana.run()
                p, pb = ana.v("Pv"), ana.v("Bad")
            else:
                p, pb = meas, bad
            if src:
                pid.set(Pv=p, PvBad=pb, OpMode=2 if auto else 1)
                pid.run()
                u = pid.v("Out")
            else:
                u = pid.step(p, k * dt + dt, auto) if not pb else u
        if kind == "self":
            y += (u + ld - y) * (1 - math.exp(-dt / 60.0))
        else:
            y += 0.02 * (u + ld - 50.0) * dt
        y = min(100.0, max(0.0, y))
        pv.append(y)
        out.append(u)
    return pv, out, k0, nf if event == "fault" else 0


def measure(a, ref, dt):
    pv, out, k0, st = a
    i0 = k0 + st
    iae = sum(abs(x - r) for x, r in zip(pv[i0:], ref[0][i0:])) * dt
    peak = max(abs(x - r) for x, r in zip(pv[i0:], ref[0][i0:]))
    kick = max(abs(x - r) for x, r in zip(out[i0:i0 + 5], ref[1][i0:i0 + 5]))
    return iae, peak, kick


def row(title, args, kw, pub, cut=None, plain=False, ref_plain=False):
    ref = run(None if ref_plain else pub, *args[:4], 0.0, args[5], **kw)
    o = measure(run(pub, *args, **kw), ref, args[1])
    n = measure(run(SRC, *args, **kw), ref, args[1])
    s = "%-44s published IAE %7.1f peak %5.2f kick %6.2f | new IAE %7.1f peak %5.2f kick %6.2f" % ((title,) + o + n)
    if cut:
        c = measure(run(cut, *args, **kw), ref, args[1])
        s += " | take-over cut IAE %7.1f peak %5.2f" % c[:2]
    if plain:
        p = measure(run(None, *args, **kw), ref, args[1])
        s += " | plain law IAE %7.1f peak %5.2f" % p[:2]
    print(s, flush=True)


def late(src, ts, miss, td, rate):
    """open loop, the late call: Kp 4, Ti 120 s, set value 50, Auto from the first call, output limits -1000 / 1000
    (no clamp); the PV stands at 50 until 30 s, then moves at rate %/s; at 60 s 'miss' calls are left out (the next
    call comes (1 + miss) x the task later). src None: the plain law with the true time (D filtered Td/10)"""
    stsim.NOW_MS = 0
    if src:
        p = stsim.load(src, "LibPid")
        p.set(TS=ts, Kp=4.0, Ti=120.0, Td=td, Dir=False, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0, SpRate=0.0,
              OutLo=-1000.0, OutHi=1000.0, BadAct=0, OpMode=2, OpOut=0.0, OpSp=50.0, PvBad=False, DevLim=100.0)
    i, d, old, t, out = None, 0.0, None, 0.0, {}
    while t < 90.0:
        dt = ts * (1 + miss) if abs(t - 60.0) < 1e-6 else ts
        t = round(t + dt, 6)
        x = 50.0 + rate * (t - 30.0) if t > 30.0 else 50.0
        stsim.NOW_MS = int(round(t * 1000))
        if src:
            p.set(Pv=x)
            p.run()
            out[t] = p.v("Out")
        else:
            e = 50.0 - x
            o = x if old is None else old
            if td > 0:
                d += (4.0 * td * (o - x) / dt - d) * dt / (td / 10.0 + dt)
            old = x
            i = 0.0 if i is None else i + 4.0 / 120.0 * dt * e
            out[t] = 4.0 * e + i + d
    return out


def late_off(a, pl):
    """the largest output difference to the plain law from the late call to 15 s after it, less the difference in
    the call just before the late one (the two laws have drifted apart in the 30 s of the ramp by then)"""
    b0 = a[60.0] - pl[60.0]
    return max((a[t] - pl[t] - b0 for t in a if 60.0 < t <= 75.0), key=abs)


def row5():
    """row 5 alone, on any version of the blocks (it cuts nothing): a late call with TS given"""
    pub = published()
    print("5. A call one or two task cycles late (no pause), open loop, against the plain law with the true time; TS "
          "given = the task; published = the blocks of %s, new = src/" % pub_rev("5a46fc4"))
    for ts in (1.0, 0.5):
        for miss in (1, 2):
            for td in (10.0, 0.0):
                for rate in (0.7, -0.7):
                    pl = late(None, ts, miss, td, rate)
                    print("task %.1f s, %d missing, Td %4.1f, PV %+.1f %%/s: published %+7.2f new %+7.2f points"
                          % (ts, miss, td, rate, late_off(late(pub, ts, miss, td, rate), pl),
                             late_off(late(SRC, ts, miss, td, rate), pl)), flush=True)


def main():
    if sys.argv[1:2] == ["5"]:
        return row5()
    pub, cut = published(), cut_takeover()
    print("1. One wrong reading in the first call after a pause of 5 s, Td 10 s, self-regulating, steady")
    for chain in (False, True):
        for dt in (0.1, 1.0):
            for w in ((10.0, -10.0, 40.0, -40.0) if chain else (10.0, -10.0)):
                row("%s, task %.1f s, %+g %%" % ("behind LibAnalog" if chain else "LibPid alone", dt, w),
                    (chain, dt, "self", "pause", w, 10.0), {}, pub, cut, True)
    print("1b. What the take-over buys: a clean pause of 5 s while the process moves (load +20 % at 97 s), Td 10 s;"
          " here measured against the PLAIN LAW with the true time, not against the published blocks")
    for chain in (False, True):
        for dt in (0.1, 1.0):
            row("%s, task %.1f s, clean" % ("behind LibAnalog" if chain else "LibPid alone", dt),
                (chain, dt, "self", "pause", 0.0, 10.0), {"load": 20.0, "loadt": 97.0}, pub, cut, False, True)
    print("2. The held output (BadAct 0) while the loop moves: load +20 % 10 s before a fault of 30 s, clean")
    for chain, dt, td in ((False, 2.0, 0.0), (True, 1.0, 10.0), (True, 2.0, 10.0), (True, 0.1, 10.0), (False, 0.1, 0.0)):
        row("%s, task %.1f s, integrating, Td %g" % ("behind LibAnalog" if chain else "LibPid alone", dt, td),
            (chain, dt, "int", "fault", 0.0, td), {"badact": 0, "load": 20.0, "loadt": 90.0}, pub)
    print("3. A wrong value in the release call (Manual to Auto), behind LibAnalog, Td 10 s, self-regulating")
    for dt, w in ((0.1, 40.0), (0.1, -40.0), (0.1, 10.0), (0.1, -10.0), (1.0, 10.0), (1.0, -10.0)):
        row("task %.1f s, %+g %%" % (dt, w), (True, dt, "self", "man", w, 10.0), {}, pub)
    print("4. A release while the PV moves (load +20 % 10 s before), clean, behind LibAnalog, Td 0")
    for dt, kind, ev in ((1.0, "self", "man"), (2.0, "int", "man"), (2.0, "int", "restart")):
        row("task %.1f s, %s, %s" % (dt, kind, ev), (True, dt, kind, ev, 0.0, 0.0), {"load": 20.0, "loadt": 90.0},
            pub)
    print("5. A call one or two task cycles late (no pause), open loop, against the plain law with the true time")
    for ts in (1.0, 0.5):
        for miss in (1, 2):
            for td in (10.0, 0.0):
                for rate in (0.7, -0.7):
                    pl = late(None, ts, miss, td, rate)
                    print("task %.1f s, %d missing, Td %4.1f, PV %+.1f %%/s: published %+7.2f new %+7.2f points"
                          % (ts, miss, td, rate, late_off(late(pub, ts, miss, td, rate), pl),
                             late_off(late(SRC, ts, miss, td, rate), pl)), flush=True)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import commonport as _C
    print(_C.made_from(), flush=True)
    main()
