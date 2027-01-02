#!/usr/bin/env python3
"""The common form of 2026-12-31 (devlib 2.0.0), offline: a port of LibPid's control path and LibAnalog's value path,
line by line from the blocks published in 1.x (PUBLISHED) and with the switch `new` (the common form), beside the
plain law with the true time. Checked first against the ST runner on the published sources (part check).

    python3 commonport.py check      the port (published) beside the ST runner on the published blocks, 200 runs
    python3 commonport.py proof      TS unwired / given, calls on time: published beside new beside the plain law
    python3 commonport.py states     every state a controller begins from, both signs; record results/commonport.txt
    python3 commonport.py slow       tasks slower than 1 s and calls missing
    python3 commonport.py sim        Sim with the largest step published (59 s) and new (30 s)
    python3 commonport.py filt       FiltT above 60 s (new LibAnalog)

The new form (`new=True`):
  (c) TS 0 (the new default): the step is the measured one; on a pause (more than 1 s and more than three times the
      usual step, the longest of the last three) it counts MAX(usual, 1 s); at most 30 s. Before three steps are
      measured, the usual step is the longest measured so far. The first call counts 0. A given TS counts as the
      pin, at most 30 s.
  (a) after a fault it begins at once with the PV of that call; the middle one of three only when three real good
      values are there. 'What came last counts': a fault sets the flag, a pause clears it, control clears it.
  (e) behind a pause and behind a healed fault D stands still for two good calls; with the third its memory is the
      middle one of the three.
  (d) FiltT at most 60 s.
Not in the port: ParLim, number guards, spoiled memory, the set value ramp, Cas, alarms, Sim (part sim separately)."""
import math
import os
import random
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def made_from():
    """the first line of a record of the port: the sources it was made from (the fingerprints tests.py gives a build:
    src/ and its library blocks), the port's own fingerprint and the published blocks compared"""
    import hashlib
    sys.path.insert(0, HERE)
    from tests import srcid
    port = hashlib.sha256(open(os.path.join(HERE, "commonport.py"), "rb").read()
                          + open(os.path.join(HERE, "steps.py"), "rb").read()).hexdigest()[:12]
    return "made from: sources %s, blocks %s (src/), port %s (commonport.py + steps.py), published blocks %s" % (
        srcid(os.path.join(HERE, "src")), srcid(os.path.join(HERE, "src"), "Lib"), port, PUB_REV)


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

sys.path.insert(0, HERE)
import steps  # noqa: E402  the edge of a pause (GAP_N, GAP_D)
PUB_REV = pub_rev("6180be2")   # the blocks of public 6180be2

_pk, _up = struct.Struct("f").pack, struct.Struct("f").unpack


F32 = os.environ.get("F32") == "1"
NO_E = os.environ.get("NO_E") == "1"   # diagnosis only: the new form without (e)
NEWFORM = os.environ.get("NEWFORM", "new")   # states: "new" = the port of the first round; "new:1s:raw" = the decided form
ANA_USUAL = os.environ.get("ANA_USUAL") == "1"
SAFE = 30.0        # SafeOut of the loops (part ffilt sets 0 and 30)
FAULT_S = 30.0     # the length of a fault in the states (part ffilt sets 30 and 60)   # diagnosis only: LibAnalog counts one usual step for a pause call


def f32(x):
    """a REAL: the ST runner computes in double precision (checked: 37.99 stays 37.99), and so does the port; F32=1
    rounds every REAL to single precision as the PLC stores it"""
    if not F32:
        return x
    try:
        return _up(_pk(x))[0]
    except OverflowError:
        return math.copysign(math.inf, x)


def mid(a, b, c):
    return max(min(a, b), min(max(a, b), c))


class Clock:
    """the block's TON and the step of the call. TS > 0.0005: the pin (new: at most 30 s). Else (new only) the true
    time. Published: a pin outside 0.0005..60 is the default 0.1 (the pin's guard keeps the last good one: here the
    port has only constant pins)"""

    def __init__(s, new, ts):
        s.new, s.ts, s.t0, s.old, s.iv, s.ran = new, ts, None, 0, [0.0, 0.0, 0.0], False
        s.ivms = [0, 0, 0]          # the same steps in whole ms (new: the pause test, steps.GAP_N / GAP_D)
        s.ana_usual = False         # the pause call counts one usual step (else MAX(usual, 1 s))
        s.plain = False             # the plain law's filter: the true time in every call, no pause rule

    def tick(s, now_ms):
        if s.t0 is None:
            s.t0 = now_ms
        et = now_ms - s.t0
        dtms = max(min(et - s.old, 100000000), 0) if s.new else min(et - s.old, 100000000)
        dt = f32(f32(float(dtms)) * f32(0.001))   # TO_REAL(ms) * 0.001: the literal is a REAL too
        given = 0.0005 < s.ts < (30.0001 if s.new else 60.0)
        if s.new and s.ts > 30.0:
            given, pin = True, 30.0
        else:
            pin = s.ts if given else 0.1
        if all(v > 0.0 for v in s.iv):
            usu = f32(max(s.iv))
        elif given or not s.new:
            usu = f32(pin)
        else:
            usu = max(s.iv)
        if s.new:                   # 2.0.0: whole ms, the edge set in steps.py
            if all(v > 0.0 for v in s.iv) or not given:
                usums = min(max(s.ivms), 100000000)
            else:
                usums = int(round(f32(f32(pin) * f32(1000.0))))
            gap = s.ran and usums > 0 and dtms > steps.GAP_FLOOR_MS and steps.GAP_N * dtms > steps.GAP_D * usums
        else:                       # published 1.x: in REAL
            gap = s.ran and dt > 1.0 and dt > f32(3.0 * usu)
        if s.ran:
            s.iv = [dt, s.iv[0], s.iv[1]]
            s.ivms = [dtms, s.ivms[0], s.ivms[1]]
        s.old = et
        if s.plain:
            step = dt if s.ran else 0.0
        elif given or not s.new:
            step = f32(pin)
        elif not s.ran:
            step = 0.0
        elif gap and s.ana_usual:
            step = f32(min(usu if usu > 0.0 else 1.0, dt, 30.0))
        elif gap:
            step = f32(min(max(usu, 1.0), dt, 30.0))   # never more than the true time
        elif usums <= 0:
            step = f32(min(dt, 1.0))                   # 2.1.0: no step measured yet (the second call): 1 s at most
        else:
            step = f32(min(dt, 30.0))
        return step, gap

    def started(s):
        s.ran = True


class Pid:
    """LibPid: P + I + D on the PV, error in % of the span 0..100, Dir FALSE, output limits 0..100, SpRate 0, no Cas"""

    def __init__(s, new, ts, kp, ti, td, badact=0, safe=30.0, opout=50.0, sp=50.0, pause_usual=False):
        s.new, s.c = new, Clock(new, ts)
        s.c.ana_usual = pause_usual
        s.kp, s.ti, s.td, s.badact, s.safe, s.sp = f32(kp), f32(ti), f32(td), badact, f32(safe), f32(sp)
        s.opout, s.out = f32(opout), 0.0
        s.init = False
        s.xold = s.x = 0.0
        s.pn = s.on = 0
        s.p1 = s.p2 = s.o1 = s.o2 = 0.0
        s.badr = s.pidold = s.waitold = False
        s.i, s.d = 0.0, 0.0
        s.soon = False          # new: a fault came last
        s.nnew, s.n1, s.n2 = 0, 0.0, 0.0
        s.gapold = False
        s.law = "L5" if new else "L1"   # the start behind a fault: L5 (2.1.0) the missed P action comes in, tau Ti/10 (5..10 s)
        s.p3, s.ef, s.can, s.miss = 0.0, 0.0, False, 0.0

    def run(s, pv, bad, mode, now_ms, trk=False, trkval=50.0):
        step, gap = s.c.tick(now_ms)
        if gap and not s.waitold:
            s.pn = 0
            s.on = 0
        x = f32(pv)
        zbad = bool(bad)
        if gap and not s.new:
            s.xold = x
        if not s.init:
            s.xold = x
            s.pn = s.on = 0
            s.out = f32(min(max(s.opout, 0.0), 100.0))
            s.init = True
            s.c.started()
        sp = s.sp
        # the start of the PID part
        if s.new:
            if gap:
                s.soon = False
            if zbad or s.badr:
                s.soon = True
        elif not zbad and s.badr:
            s.p1 = s.p2 = x
            s.pn = 2
        behind = (gap and not s.gapold) or (s.badr and not zbad)
        s.gapold = gap
        healed = s.badr and not zbad
        if s.law == "L5":
            if zbad and not s.badr:                     # the fault comes: the error then, the rest still missing
                s.can = s.pidold and s.pn >= 1
                if s.can:
                    pm = f32(mid(s.p1, s.p2, s.p3)) if s.pn >= 3 else (s.p2 if s.pn == 2 else s.p1)
                    s.ef = f32((sp - pm) / 100.0 * 100.0)
                    if abs(s.kp) > 0.000001:
                        s.ef = f32(s.ef + s.miss / s.kp)
                s.miss = 0.0
        s.badr = zbad
        begin = mode >= 2 and not trk and not zbad and not s.pidold
        if s.new:
            wait = begin and s.pn < 2 and not s.soon
            xe = x
            if begin and not wait and s.pn >= 2:
                xe = f32(mid(x, s.p1, s.p2))
        else:
            wait = begin and s.pn < 2
            xe = x
            if begin and not wait:
                xe = f32(mid(x, s.p1, s.p2))
        s.waitold = wait
        if zbad:
            s.pn = 0
        else:
            s.p3, s.p2, s.p1 = s.p2, s.p1, x
            s.pn = min(s.pn + 1, 3 if s.law == "L5" else 2)
        # (e): D stands still for two good calls behind a pause or a fault, the third starts from the middle one
        der = True
        if s.new and not NO_E:
            if behind:
                s.nnew = 3
            if s.nnew > 0 and not zbad:
                s.nnew -= 1
                if s.nnew > 0:
                    der = False
                else:
                    s.xold = f32(mid(x, s.n1, s.n2))
                s.n2, s.n1 = s.n1, x
        e = f32((sp - xe) / 100.0 * 100.0)
        dx = f32((s.xold - xe) / 100.0 * 100.0)
        s.xold = xe
        if s.td > 0.0 and step > 0.0 and not zbad:
            if der:
                dr = f32(s.kp * s.td * dx / step)
                s.d = f32(s.d + (dr - s.d) * step / (s.td / 10.0 + step))
        elif s.td > 0.0 and step <= 0.0 and not zbad and s.new:
            pass                                    # the first call: no step known, D stays
        else:
            s.d = 0.0
        # output by priority
        forced = zbad and mode >= 2 and not trk
        pid = False
        last = s.out
        if trk or forced or mode == 1 or wait:
            s.miss = 0.0
        if trk or mode == 1:
            s.can = False
        if trk:
            u = f32(min(max(trkval, 0.0), 100.0))
        elif forced:
            if s.badact == 1:
                u = s.safe
            elif s.pidold and s.on == 2:
                u = f32(mid(s.out, s.o1, s.o2))
            else:
                u = s.out
        elif mode == 1:
            s.opout = f32(min(max(s.opout, 0.0), 100.0))
            u = s.opout
        elif wait:
            u = s.out
        else:
            pid = True
            if not s.pidold:
                s.d = 0.0
                s.i = min(max(s.out, 0.0), 100.0) - f32(s.kp * e) - s.d
                s.miss = 0.0
                if s.can and s.law == "L5":
                    g = f32(e - s.ef)
                    g = min(max(g, 0.0), e) if e >= 0.0 else min(max(g, e), 0.0)
                    s.i = s.i + f32(s.kp * g)
                    s.miss = f32(-s.kp * g)
                s.can = False
            elif s.ti > 0.0:
                ke = f32(s.kp * e)
                if not ((s.out >= 100.0 - 0.0001 and ke > 0.0) or (s.out <= 0.0001 and ke < 0.0)):
                    s.i = s.i + s.kp * step / s.ti * e
            if s.pidold and s.miss != 0.0:
                tau = min(max(s.ti / 10.0, 5.0), 10.0)
                s.miss = f32(s.miss * math.exp(-step / tau))
                if abs(s.miss) < 0.000001:
                    s.miss = 0.0
            u = f32(f32(s.kp * e) + s.i + s.miss + s.d)
            u = min(max(u, 0.0), 100.0)
        s.pidold = pid
        if pid and s.new:
            s.soon = False
        s.out = u
        s.o2, s.o1 = s.o1, last
        s.on = min(s.on + 1, 2)
        if mode != 1 or trk:
            s.opout = u
        s.healed = healed
        return u


class Ana:
    """LibAnalog: 4..20 mA to 0..100 %, bad band 3.6..21, BadDly, filter FiltT, SubstMode 0 (hold)"""

    def __init__(s, new, ts, filt=2.0, baddly=0.5, rawmid=False, pause_usual=None, plain=False, fform=None):
        s.new, s.c = new, Clock(new, ts)
        s.c.ana_usual = ANA_USUAL if pause_usual is None else pause_usual
        s.c.plain = plain
        s.rawmid = rawmid           # the middle one of the last three good raw values in front of the filter (CODESYS
        s.r1 = s.r2 = None          # form): kept over a pause and over a fault; Bad goes with three good readings
        s.midseen = s.goodq_old = False
        s.gk = 0                    # good readings since the last bad one (2.1.0)
        s.rel = "2.1.0"             # the release of Bad: "2.0.0" one call after BadDly is over (release.py prices it)
        s.filt = f32(min(filt, 60.0) if new else filt)
        s.baddly = f32(baddly)
        s.ran = s.init = s.bad = s.gapold = False
        s.f = s.f1 = s.f2 = 0.0
        s.fn = 0
        s.badt = s.goodt = 0.0
        s.fform = fform             # the filter behind a fault (the names of all builds, 2027-01-01): F1 it goes on from
                                    # the value held through the fault (published 2.0.0, the dropped candidate, the plain
                                    # law); F2 (2.1.0, the common form) a bad reading while Bad is TRUE starts a wait: not
                                    # fed in its good calls, Bad held TRUE until the release, SET to the middle of the last
                                    # three good readings in the release call; F3 (78c860de, dropped) not fed in good calls
                                    # 1 and 2, begins AT the first middle of three since the last bad reading and runs on.
                                    # None: F2 with rel 2.1.0 and the raw middle, else F1
        s.wait = False              # F2: the ST's zWait / zWait2

    def run(s, raw, now_ms):
        step, gap = s.c.tick(now_ms)
        raw = f32(raw)
        oor = raw < f32(3.6) or raw > 21.0
        if oor and not s.ran:
            s.bad = True
            s.badt = s.baddly
        if not s.ran:
            s.ran = True
            s.c.started()
        bad0, gk0 = s.bad, s.gk                        # as they stood before this call (the ST's zBad0, zGoodK0)
        ff = s.fform or ("F2" if (s.rel == "2.1.0" and s.rawmid) else "F1")
        if ff == "F2" and s.wait:
            s.bad = True
        hold = ff == "F3" and bad0 and not oor and gk0 < 2
        begin = ff == "F3" and bad0 and not oor and gk0 == 2
        if oor:
            s.goodt = 0.0
            s.goodq_old = False
            s.badt = f32(s.badt + step)
            if s.badt >= s.baddly + step - 0.001:
                s.bad = True
                s.badt = s.baddly
        else:
            s.badt = 0.0
            s.goodt = f32(s.goodt + step)
        if not oor:
            q = s.goodt >= s.baddly + step - 0.001
            if q:
                s.goodt = s.baddly
                if not s.rawmid or (s.goodq_old if s.rel == "2.0.0" else
                                    (s.midseen or s.gk >= 2) if s.rel == "drop" else s.gk >= 2):
                    # 2.1.0: three good readings since the last bad one; 2.0.0 (rel): one call after BadDly is over;
                    # "drop": the candidate dropped on 2027-01-01 (a middle formed before the fault counted)
                    s.bad = False
            s.goodq_old = q
        s.gk = (0 if (oor and s.bad) else min(s.gk + (not oor), 3)) if s.rel == "drop" else (0 if oor else min(s.gk + 1, 3))
        if ff == "F2" and oor and s.bad:
            s.wait = True
        waitk = ff == "F2" and s.wait
        first = s.rawmid and not s.midseen
        m = raw
        if s.rawmid and not oor:
            if s.r1 is not None and s.r2 is not None:
                m = mid(raw, s.r1, s.r2)
                s.midseen = True
            s.r2, s.r1 = s.r1, raw
        if not oor:
            s.f2, s.f1 = s.f1, s.f
            if s.init and not (gap and not s.gapold) and not first and not hold and not begin and not waitk:
                s.fn = min(s.fn + 1, 2)
            else:
                s.fn = 0
        elif s.fn == 2:
            s.f = mid(s.f, s.f1, s.f2)
            s.f1 = s.f2 = s.f
        s.gapold = gap
        eu = f32(0.0 + (m - 4.0) * (100.0 - 0.0) / 16.0)
        if -0.01 < eu < 0.0:
            eu = 0.0
        if not s.init:
            if not oor:
                s.f = eu
                s.init = True
        elif not oor:
            if first:
                s.f = eu
                if waitk and not s.bad and gk0 >= 2:
                    s.wait = False
            elif waitk:
                if not s.bad and (gk0 >= 2 or not s.rawmid):   # (no raw middle: the plain law's ideal F2, set at its
                                                               # release to the reading as it is)
                    s.f = eu                           # F2: the release call: set to the middle of the last three
                    s.wait = False
            elif begin:
                s.f = eu                               # F3: begins AT the first middle of three since the fault
            elif hold:
                pass                                   # F3: good call 1 or 2 behind a fault: not fed
            elif s.filt > 0.001:
                s.f = s.f + (eu - s.f) * (1.0 - math.exp(-step / s.filt))
            else:
                s.f = eu
        return f32(s.f), s.bad


class Plain:
    """the plain law with the true time between calls: P + I + D on the PV, D filtered Td / 10, conditional
    integration, bumpless from the output it finds; on a bad PV it holds (BadAct 0) or gives SafeOut (1) and begins
    again bumplessly; Man holds the manual output"""

    def __init__(s, kp, ti, td, badact=0, safe=30.0, out=50.0):
        s.kp, s.ti, s.td, s.badact, s.safe = kp, ti, td, badact, safe
        s.i = s.d = 0.0
        s.xo, s.t, s.on, s.out = None, None, False, out

    def run(s, pv, bad, mode, now_ms, trk=False, trkval=50.0):
        now = now_ms * 0.001
        if bad:
            s.on = False
            s.out = s.safe if (s.badact == 1 and mode >= 2 and not trk) else s.out
            if trk:
                s.out = trkval
            return s.out
        dt = (now - s.t) if s.t is not None else 0.0
        s.t = now
        e = 50.0 - pv
        if s.xo is None:
            s.xo = pv
        if s.td > 0 and dt > 0:
            s.d += (s.kp * s.td * (s.xo - pv) / dt - s.d) * dt / (s.td / 10.0 + dt)
        s.xo = pv
        if trk or mode < 2:
            s.on = False
            if trk:
                s.out = trkval
            return s.out
        if not s.on:
            s.i, s.on = s.out - s.kp * e - s.d, True
        elif not ((s.out >= 100 and e > 0) or (s.out <= 0 and e < 0)):
            s.i += s.kp * dt / s.ti * e
        s.out = min(100.0, max(0.0, s.kp * e + s.i + s.d))
        return s.out


# ---------------------------------------------------------------- the check against the ST runner

def published_src():
    b = os.environ.get("BEFORE")
    if b:
        return os.path.join(b, "devlib", "src")
    top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=HERE, text=True).strip()
    rels = [os.path.relpath(os.path.join(HERE, "src", b), top) for b in ("LibPid", "LibAnalog")]
    d = tempfile.mkdtemp(prefix="pub-")
    tar = subprocess.run(["git", "archive", PUB_REV] + rels, cwd=top, capture_output=True)
    if tar.returncode:
        raise SystemExit("published blocks (%s) not in this repository: set REV or BEFORE" % PUB_REV)
    subprocess.run(["tar", "-x", "-C", d], input=tar.stdout, check=True)
    return os.path.join(d, os.path.dirname(rels[0]))


class StPid:
    def __init__(s, src, ts, kp, ti, td, badact=0, safe=30.0, opout=50.0, sp=50.0):
        sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
        import stsim
        s.stsim = stsim
        s.p = stsim.load(src, "LibPid")
        s.p.set(TS=ts, Kp=kp, Ti=ti, Td=td, Dir=False, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0, SpRate=0.0,
                OutLo=0.0, OutHi=100.0, OpSp=sp, OpOut=opout, OpMode=2, BadAct=badact, SafeOut=safe, DevLim=100.0)

    def run(s, pv, bad, mode, now_ms, trk=False, trkval=50.0):
        s.stsim.NOW_MS = now_ms
        s.p.set(Pv=pv, PvBad=bad, OpMode=mode, TrkOn=trk, TrkVal=trkval)
        s.p.run()
        return s.p.v("Out")


class StAna:
    def __init__(s, src, ts, filt=2.0, baddly=0.5):
        import stsim
        s.stsim = stsim
        s.a = stsim.load(src, "LibAnalog")
        s.a.set(TS=ts, FiltT=filt, BadDly=baddly, SubstMode=0)

    def run(s, raw, now_ms):
        s.stsim.NOW_MS = now_ms
        s.a.set(Raw=raw)
        s.a.run()
        return s.a.v("Pv"), s.a.v("Bad")


# ---------------------------------------------------------------- the loop

TUNE = {"A": (2.0, 60.0), "B": (4.0, 120.0), "C": (1.0, 30.0)}


def scenario(state, dt, wrong=(), pre=20.0, post=400.0):
    """the call pattern of one state: a list per call of (time ms, called, bad, mode, trk, wrong added). The event at
    `pre`; wrong readings (offset, call number counted from the event's first good call in Auto or after it)"""
    k0 = int(round(pre / dt))
    n = int(round((pre + post) / dt))
    nf = int(round(FAULT_S / dt))
    npz = max(1, int(round(5.0 / dt)))
    rows = []
    for k in range(n):
        t = int(round((k + 1) * dt * 1000))
        called, bad, mode, trk = True, False, 2, False
        if state == "first" and k < k0:
            called = False
        elif state in ("fault_held", "fault_safe") and k0 <= k < k0 + nf:
            bad = True
        elif state.startswith("faultman") and k < k0 + nf + int(state[-1]) - 1:
            mode = 1
            if k >= k0:
                bad = k < k0 + nf
        elif state == "restart_fault":
            if k < k0:
                called = False
            bad = k0 <= k < k0 + nf
        elif state == "man" and k < k0:
            mode = 1
        elif state == "trk" and k < k0:
            trk = True
        elif state.startswith("pause"):
            if k0 - npz <= k < k0:
                called = False
            if state == "pause_man" and k < k0:
                mode = 1
            if state == "pause_trk" and k < k0:
                trk = True
        elif state == "fault1" and k == k0:
            bad = True
        elif state == "fault2" and k0 <= k < k0 + 2:
            bad = True
        rows.append([t, called, bad, mode, trk, 0.0])
    # the first good call in Auto of the event
    first = {"fault_held": k0 + nf, "fault_safe": k0 + nf, "restart_fault": k0 + nf, "fault1": k0 + 1,
             "fault2": k0 + 2}.get(state, k0)
    if state.startswith("faultman"):
        first = k0 + nf                              # the first good call; Auto comes with good call 1, 2 or 3
    for off, j in wrong:
        if first + j < n:
            rows[first + j][5] += off
    return rows, first


def loop(form, rows, dt, chain, filt, plant, tune, td, load, loadt, badact, ts):
    """form: 'pub', 'new', 'plain', or a pair of ST blocks ('st', src). Returns PV and output per call"""
    kp, ti = TUNE[tune]
    if form == "plain":
        pid, ana = Plain(kp, ti, td, badact, safe=SAFE), None
        if chain:
            ana = Ana(True, 0.0, filt)               # the plain law gets the true-time analog block
    elif isinstance(form, str) and form == "plainset":     # the plain law whose filter is SET to the true value when
        pid = Plain(kp, ti, td, badact, safe=SAFE)           # its Bad goes (the ideal of F2): fed nothing before
        ana = Ana(True, 0.0, filt, plain=True, fform="F2") if chain else None
    elif isinstance(form, str) and form == "plainanew":    # the plain law whose filter begins anew after a fault
        pid = Plain(kp, ti, td, badact, safe=SAFE)
        ana = Ana(True, 0.0, filt, plain=True, fform="F3") if chain else None
    elif isinstance(form, str) and form == "plaintrue":
        pid = Plain(kp, ti, td, badact, safe=SAFE)
        ana = Ana(True, 0.0, filt, plain=True) if chain else None
    elif isinstance(form, str) and form.startswith("new:"):
        _, st, am, *ff = form.split(":")
        pid = Pid(True, ts, kp, ti, td, badact, safe=SAFE, pause_usual=(st == "usual"))
        ana = Ana(True, ts, filt, rawmid=(am == "raw"), pause_usual=(st == "usual"),
                  fform=(ff[0] if ff else None)) if chain else None
    elif isinstance(form, tuple):
        pid = StPid(form[1], ts, kp, ti, td, badact)
        ana = StAna(form[1], ts, filt) if chain else None
    else:
        new = form == "new"
        pid = Pid(new, ts, kp, ti, td, badact, safe=SAFE)
        ana = Ana(new, ts, filt) if chain else None
    y, u = 50.0, 50.0
    pv, out = [], []
    a_dt = 1.0 - math.exp(-dt / 60.0)
    for t, called, bad, mode, trk, w in rows:
        ld = load if t * 0.001 >= loadt else 0.0
        if called:
            meas = y + w
            if ana is not None:
                raw = 0.0 if bad else 4.0 + 0.16 * meas
                p, pb = ana.run(raw, t)
            else:
                p, pb = meas, bad
            u = pid.run(p, pb, mode, t, trk, 50.0)
        if plant == "self":
            y += (u + ld - y) * a_dt
        else:
            y += 0.02 * (u + ld - 50.0) * dt
        y = min(100.0, max(0.0, y))
        pv.append(y)
        out.append(u)
    return pv, out


def numbers(a, ref, i0, dt):
    """output %*s added up, output largest %, level %*s, level largest %, against the reference, from call i0"""
    po, oo = a
    pr, orf = ref
    return (sum(abs(x - r) for x, r in zip(oo[i0:], orf[i0:])) * dt,
            max(abs(x - r) for x, r in zip(oo[i0:], orf[i0:])),
            sum(abs(x - r) for x, r in zip(po[i0:], pr[i0:])) * dt,
            max(abs(x - r) for x, r in zip(po[i0:], pr[i0:])))


def over(a, b):
    """the level of a is over that of b: more than 10 % and 5 %*s added up, or more than 0.5 of peak"""
    return (a[2] > b[2] * 1.1 and a[2] > b[2] + 5.0) or a[3] > b[3] + 0.5


# ---------------------------------------------------------------- parts

def part_check(nruns=200, form="pub", src=None):
    """form 'pub': the port of the published blocks beside the ST runner on them (L0); form 'new:1s:raw': the decided
    form beside the ST runner on the new sources of src/ (S0)"""
    src = src or published_src()
    rnd = random.Random(20261231)
    states = ["first", "fault_held", "fault_safe", "faultman1", "faultman2", "faultman3", "restart_fault", "man",
              "trk", "pause_auto", "pause_man", "pause_trk", "fault1", "fault2", "none"]
    worst = 0.0
    bad = 0
    for r in range(nruns):
        dt = rnd.choice([0.1, 0.5, 1.0, 2.0, 5.0])
        st = rnd.choice(states)
        wrong = [(rnd.choice([30.0, -30.0]), rnd.randint(0, 4))] if rnd.random() < 0.7 else []
        if wrong and rnd.random() < 0.5:
            wrong.append((wrong[0][0], wrong[0][1] + 1))
        rows, first = scenario(st, dt, wrong, pre=20.0, post=60.0 if dt < 1 else 150.0)
        for i in range(len(rows)):                   # missed calls in some runs
            if rnd.random() < 0.02 and i > 5:
                rows[i][1] = False
        chain = rnd.random() < 0.5
        filt = rnd.choice([0.0, 2.0])
        plant = rnd.choice(["self", "int"])
        tune = rnd.choice("ABC")
        td = rnd.choice([0.0, 10.0])
        load = rnd.choice([0.0, 15.0, -15.0])
        badact = rnd.choice([0, 1]) if st != "fault_safe" else 1
        ts = rnd.choice([dt, 0.1]) if form == "pub" else rnd.choice([0.0, 0.0, dt])
        args = (rows, dt, chain, filt, plant, tune, td, load, 10.0, badact, ts)
        a = loop(form, *args)
        b = loop(("st", src), *args)
        d = max(abs(x - y) for x, y in zip(a[1], b[1]))
        worst = max(worst, d)
        if d > 1e-4:
            bad += 1
            print("  differs %.6f: %s dt %g chain %s filt %g %s %s Td %g load %g badact %d ts %g wrong %s" % (
                d, st, dt, chain, filt, plant, tune, td, load, badact, ts, wrong), flush=True)
    print("%s port (%s) beside the ST runner on %s: %d runs, %d over 1E-4, largest %.2e points" % (
        "L0" if form == "pub" else "S0", form, PUB_REV if form == "pub" else "src/", nruns, bad, worst))
    return bad == 0


STATES = ["first", "restart_fault", "fault_held", "fault_safe", "fault1", "fault2", "faultman1", "faultman2",
          "faultman3", "man", "trk", "pause_auto", "pause_man", "pause_trk"]


def loadtime(state, pre, moving):
    if moving:
        return pre - 10.0
    if state.startswith("pause"):
        return pre - 2.5
    if state in ("fault_held", "fault_safe", "restart_fault") or state.startswith("faultman"):
        return pre + 15.0
    return pre


def wrongs(dt):
    places = range(8) if dt < 0.2 else range(5)
    out = [()]
    for n in (1, 2):
        for sg in (30.0, -30.0):
            for j in places:
                out.append(tuple((sg, j + m) for m in range(n)))
    return out


def one_group(g):
    """every wrong pattern of one group: (state, chain, filt, td, dt, tune, plant, load, moving)"""
    state, chain, filt, td, dt, tune, plant, load, moving = g
    badact = 1 if state == "fault_safe" else 0
    lt = loadtime(state, 20.0, moving)
    rows0, first = scenario(state, dt, ())
    i0 = int(round(20.0 / dt))
    ref = loop("plain", rows0, dt, chain, filt, plant, tune, td, load, lt, badact, 0.0)
    res = []
    for w in wrongs(dt):
        rows, _ = scenario(state, dt, w)
        a = numbers(loop("pub", rows, dt, chain, filt, plant, tune, td, load, lt, badact, dt), ref, i0, dt)
        b = numbers(loop(NEWFORM, rows, dt, chain, filt, plant, tune, td, load, lt, badact, 0.0), ref, i0, dt)
        c = numbers(loop("plain", rows, dt, chain, filt, plant, tune, td, load, lt, badact, 0.0), ref, i0, dt)
        res.append((g, w, a, b, c))
    return res


def fmt(g, w):
    state, chain, filt, td, dt, tune, plant, load, moving = g
    wr = "none" if not w else "%d x %+g from call %d" % (len(w), w[0][0], w[0][1])
    return "%-13s %-12s Td %2g task %.1f %s %-4s load %+3g%s, wrong %s" % (
        state, "alone" if not chain else "FiltT %g" % filt, td, dt, tune, plant, load, " moving" if moving else "", wr)


def part_states():
    from multiprocessing import Pool
    groups = [(s, ch, f, td, dt, tu, pl, ld, mv)
              for s in STATES for (ch, f) in ((False, 0.0), (True, 0.0), (True, 2.0)) for td in (0.0, 10.0)
              for dt in (0.1, 0.5, 1.0) for tu in "AB" for pl in ("self", "int")
              for (ld, mv) in ((0.0, False), (15.0, False), (-15.0, True))]
    with Pool() as pool:
        allres = [r for rs in pool.imap_unordered(one_group, groups, chunksize=4) for r in rs]
    allres.sort(key=lambda r: (STATES.index(r[0][0]),) + tuple(str(x) for x in r[0][1:]) + (str(r[1]),))
    if os.environ.get("DUMP"):
        import pickle
        pickle.dump(allres, open(os.environ["DUMP"], "wb"))
    print("states: %d rows (%d groups); numbers against the plain law on clean readings: output %%*s, output %%, "
          "level %%*s, level %%" % (len(allres), len(groups)))
    lim = {}

    def add(name, row, broken):
        n, b, lst = lim.get(name, (0, 0, []))
        lim[name] = (n + 1, b + (1 if broken else 0), lst + ([row] if broken else []))

    for r in allres:
        g, w, a, b, c = r
        state, chain = g[0], g[1]
        if not w:
            add("L5 nothing wrong, level over published", r, over(b, a))
            if not chain:
                add("L6 nothing wrong, alone, over both plain and published", r, over(b, a) and over(b, c))
        if len(w) == 1 and chain:
            add("L7 one wrong behind LibAnalog, level over published", r, over(b, a))
        if w and not chain:
            add("L8 alone, one or two wrong, over both published and plain", r, over(b, a) and over(b, c))
        if (len(w) == 1 and w[0][1] == 0 and not chain and g[3] == 10.0
                and state in ("fault_held", "fault_safe", "restart_fault", "fault1", "fault2")):
            add("L9 after a fault, alone, one wrong first value, Td 10: new worse than published",
                r, any(y > x + 1e-6 for x, y in zip(a, b)))
    for name in sorted(lim):
        n, b, lst = lim[name]
        print("%s: %d rows, %d broken" % (name, n, b))
        for r in lst[:40]:
            g, w, a, b2, c = r
            print("    %s | pub %.1f %.2f %.1f %.2f | new %.1f %.2f %.1f %.2f | plain %.1f %.2f %.1f %.2f" % (
                (fmt(g, w),) + a + b2 + c))
        if len(lst) > 40:
            print("    ... %d more" % (len(lst) - 40))
    # the price of (e): TwinCAT's case, and the means
    print("TwinCAT's case: behind LibAnalog FiltT 0, two wrong from the FIRST call after a pause in Auto, Td 10, "
          "load 0 (output %*s / level largest %): published / new / plain")
    for r in allres:
        g, w, a, b, c = r
        if (g[0] == "pause_auto" and g[1] and g[2] == 0.0 and g[3] == 10.0 and g[7] == 0.0 and len(w) == 2
                and w[0][1] == 0):
            print("    %s: %.0f / %.0f / %.0f ; %.2f / %.2f / %.2f" % (fmt(g, w), a[0], b[0], c[0], a[3], b[3], c[3]))
    print("Worse / better than published by the level (over() either way), per state and wrong count:")
    for s in STATES:
        for nw in (0, 1, 2):
            sel = [r for r in allres if r[0][0] == s and len(r[1]) == nw]
            wo = sum(over(r[3], r[2]) for r in sel)
            be = sum(over(r[2], r[3]) for r in sel)
            mo = sum(r[3][0] - r[2][0] for r in sel) / len(sel)
            ml = sum(r[3][2] - r[2][2] for r in sel) / len(sel)
            pk = max(r[3][3] - r[2][3] for r in sel)
            print("    %-13s %d wrong: %4d rows, worse %4d, better %4d; mean new-published output %+7.1f %%*s, level "
                  "%+7.1f %%*s; largest level peak over published %+.2f" % (s, nw, len(sel), wo, be, mo, ml, pk))
    return all(b == 0 for k, (n, b, l) in lim.items() if not k.startswith("L8"))


def part_proof():
    ok = True
    worst1 = worst2 = 0.0
    for chain, filt in ((False, 0.0), (True, 0.0), (True, 2.0)):
        for state in ("none", "man", "trk", "first"):
            for tu in "ABC":
                for pl in ("self", "int"):
                    for td in (0.0, 10.0):
                        for ld in (0.0, 15.0, -15.0):
                            rows, _ = scenario(state, 0.1, (), post=200.0)
                            a = loop("pub", rows, 0.1, chain, filt, pl, tu, td, ld, 10.0, 0, 0.1)
                            b = loop("new", rows, 0.1, chain, filt, pl, tu, td, ld, 10.0, 0, 0.0)
                            worst1 = max(worst1, max(abs(x - y) for x, y in zip(a[1], b[1])))
                            for dt in (0.1, 0.5, 1.0, 2.0, 5.0, 20.0):
                                rows, _ = scenario(state, dt, (), post=200.0 if dt < 2 else 1200.0)
                                a = loop("pub", rows, dt, chain, filt, pl, tu, td, ld, 10.0, 0, dt)
                                b = loop("new", rows, dt, chain, filt, pl, tu, td, ld, 10.0, 0, dt)
                                worst2 = max(worst2, max(abs(x - y) for x, y in zip(a[1], b[1])))
    print("L1 TS unwired (published 0.1, new 0), task 0.1 s, on time, no fault or pause: largest difference %.2e "
          "points (limit 1E-4)" % worst1)
    print("L2 TS given = the task, 0.1 to 20 s, on time, no fault or pause: largest difference %.2e points (limit "
          "1E-6)" % worst2)
    ok = worst1 <= 1e-4 and worst2 <= 1e-6
    print("L3 / L4 TS unwired (published 0.1 = default, new 0) in slower tasks, LibPid alone and behind LibAnalog "
          "(FiltT 2), set value 50, load +15 % at 20 s; level added up against the plain law, %*s, and largest, %:")
    w3 = 0.0
    for chain in (False, True):
        for pl in ("self", "int"):
            for tu in "AB":
                for dt in (0.1, 0.5, 1.0, 2.0, 5.0, 20.0):
                    rows, _ = scenario("none", dt, (), post=600.0 if dt < 2 else 1800.0)
                    i0 = int(round(20.0 / dt))
                    ref = loop("plain", rows, dt, chain, 2.0, pl, tu, 10.0 if False else 0.0, 15.0, 20.0, 0, 0.0)
                    a = numbers(loop("pub", rows, dt, chain, 2.0, pl, tu, 0.0, 15.0, 20.0, 0, 0.1), ref, i0, dt)
                    b = numbers(loop("new", rows, dt, chain, 2.0, pl, tu, 0.0, 15.0, 20.0, 0, 0.0), ref, i0, dt)
                    if dt in (0.5, 1.0) or dt >= 2.0:
                        w3 = max(w3, b[1])
                    print("    %-12s %-4s %s task %4.1f s: published %8.1f %%*s, %6.2f %% | new %8.3f %%*s, %6.3f %%" % (
                        "behind LibAnalog" if chain else "alone", pl, tu, dt, a[2], a[3], b[2], b[3]))
    print("    largest output difference of the new to the plain law, tasks 0.5 to 20 s: %.2e points (L3/L4 1E-3)" % w3)
    return ok and w3 <= 1e-3


def part_slow():
    """L10: calls missing behind a load step (+15 % at 20 s, calls 1.. m after it left out), nothing wrong; published
    with TS given = the task, new with TS 0; numbers against the plain law on the same calls"""
    worse = n = 0
    print("L10 calls missing behind a load step of +15 %, nothing wrong; published TS = task, new TS 0, against the "
          "plain law (output %*s, output %, level %*s, level %):")
    for chain in (False, True):
        for td in (0.0, 10.0):
            for dt in (0.1, 0.5, 1.0):
                for m in (1, 2, 3, 5):
                    for pl in ("self", "int"):
                        for tu in "AB":
                            rows, _ = scenario("none", dt, (), post=400.0)
                            k0 = int(round(20.0 / dt))
                            for j in range(1, m + 1):
                                rows[k0 + j][1] = False
                            i0 = k0
                            ref = loop("plain", rows, dt, chain, 2.0, pl, tu, td, 15.0, 20.0, 0, 0.0)
                            a = numbers(loop("pub", rows, dt, chain, 2.0, pl, tu, td, 15.0, 20.0, 0, dt), ref, i0, dt)
                            b = numbers(loop("new", rows, dt, chain, 2.0, pl, tu, td, 15.0, 20.0, 0, 0.0), ref, i0, dt)
                            n += 1
                            w = any(y > x + 1e-3 for x, y in zip(a, b))
                            worse += w
                            if w or (pl == "int" and tu == "A"):
                                print("    %s %-16s Td %2g task %.1f %d missing %-4s %s: pub %7.2f %6.2f %7.2f %5.2f | new "
                                      "%7.2f %6.2f %7.2f %5.2f" % (("WORSE" if w else "     ",
                                                                    "behind LibAnalog" if chain else "alone", td, dt, m,
                                                                    pl, tu) + a + b))
    print("L10: %d rows, %d worse than published in any of the four numbers (limit 0)" % (n, worse))
    return worse == 0


def part_sim():
    """Sim: LibPid's loop-back x += (Out - x) * step / 30, in Auto, set value step 50 -> 60 at the 5th call, the
    largest step published (59 s, the pin's limit) and new (30 s); swing = largest |x - Sp| in calls 40..60"""
    print("Sim: loop-back of LibPid, set value 50 -> 60, Td 0, the largest step of a call:")
    for kp, ti in ((2.0, 60.0), (1.0, 30.0), (0.5, 60.0), (4.0, 120.0)):
        for step in (59.0, 30.0, 1.0):
            x, i, out, sp, sw = 50.0, None, 50.0, 50.0, 0.0
            for k in range(60):
                if k == 5:
                    sp = 60.0
                x = x + (out - x) * step / 30.0
                e = sp - x
                if i is None:
                    i = out - kp * e
                else:
                    if not ((out >= 100 and e > 0) or (out <= 0 and e < 0)):
                        i += kp * step / ti * e
                out = min(100.0, max(0.0, kp * e + i))
                if k >= 40:
                    sw = max(sw, abs(x - sp))
            print("    Kp %3g Ti %3g, step %4g s (%s): PV off the set value in calls 40..60 at most %.3f %%" % (
                kp, ti, step, "published, TS 59" if step == 59 else ("new, 30 s at most" if step == 30 else "1 s"), sw))


def part_filt():
    print("L12 FiltT above 60 s in the new LibAnalog: step 4 -> 12 mA at 10 s, task 1 s, the value after 60 s of it:")
    res = []
    for ft in (60.0, 61.0, 120.0, 1e9):
        a = Ana(True, 0.0, ft)
        v = None
        for k in range(1, 72):
            v, _ = a.run(4.0 if k < 10 else 12.0, k * 1000)
        res.append(v)
        print("    FiltT %g: %.6f %%" % (ft, v))
    print("L12: %s" % ("held" if max(res) - min(res) < 1e-9 else "BROKEN"))
    return max(res) - min(res) < 1e-9


FOUR = ["new:1s:pub", "new:usual:pub", "new:1s:raw", "new:usual:raw"]
FOURNAME = {"new:1s:pub": "1 s, no raw middle", "new:usual:pub": "usual step, no raw middle",
            "new:1s:raw": "1 s, raw middle", "new:usual:raw": "usual step, raw middle"}


def four_group(g):
    state, filt, td, dt, tune, plant, load = g
    lt = 1e9 if load == 0.0 else 10.0                   # moving: from 10 s before the end of the pause
    rows0, first = scenario(state, dt, ())
    i0 = int(round(20.0 / dt))
    ref = loop("plaintrue", rows0, dt, True, filt, plant, tune, td, load, lt, 0, 0.0)
    out = []
    for w in [()] + [tuple((sg, m) for m in range(n)) for n in (1, 2) for sg in (30.0, -30.0)]:
        rows, _ = scenario(state, dt, w)
        res = {"pub": numbers(loop("pub", rows, dt, True, filt, plant, tune, td, load, lt, 0, dt), ref, i0, dt),
               "plain": numbers(loop("plaintrue", rows, dt, True, filt, plant, tune, td, load, lt, 0, 0.0), ref, i0, dt)}
        for f in FOUR:
            res[f] = numbers(loop(f, rows, dt, True, filt, plant, tune, td, load, lt, 0, 0.0), ref, i0, dt)
        out.append((g, w, res))
    return out


def share(rawmid, usual, n_late=1):
    """the share of a 30 % wrong first reading after a pause of 5 s in the filter (task 0.1 s, FiltT 2): LibAnalog
    alone, a steady 50 %; the value in the pause call less 50, over 30"""
    a = Ana(True, 0.0, 2.0, rawmid=rawmid, pause_usual=usual)
    t = 0
    for k in range(200):
        t += 100
        a.run(12.0, t)
    t += 5100
    v, _ = a.run(12.0 + 0.16 * 30.0, t)
    return (v - 50.0) / 30.0 * 100.0


def part_four():
    from multiprocessing import Pool
    groups = [(s, f, td, dt, tu, pl, ld) for s in ("pause_auto", "pause_man") for f in (0.0, 2.0, 10.0)
              for td in (0.0, 10.0) for dt in (0.1, 1.0) for tu in "AB" for pl in ("self", "int")
              for ld in (0.0, 15.0, -15.0)]
    with Pool() as pool:
        R = [r for rs in pool.map(four_group, groups) for r in rs]
    print("four forms of the pause call, behind LibAnalog: %d rows (%d groups x 5 readings); against the clean plain "
          "law with the true time (true-time filter, no middle): output %%*s, output %%, level %%*s, level %%" % (
              len(R), len(groups)))
    print("share of a 30 %% wrong first reading in the filter, pause 5 s, 0.1 s, FiltT 2: 1 s no middle %.1f %%, "
          "usual step no middle %.1f %%, 1 s raw middle %.1f %%, usual step raw middle %.1f %%" % (
              share(False, False), share(False, True), share(True, False), share(True, True)))
    for nw in (0, 1, 2):
        for mv in ("standing", "moving"):
            sel = [r for r in R if len(r[1]) == nw and ((r[0][6] == 0.0) == (mv == "standing"))]
            print("%d wrong, process %s, %d rows:" % (nw, mv, len(sel)))
            for f in ["pub"] + FOUR:
                lv = sum(r[2][f][2] for r in sel) / len(sel)
                pk = max(r[2][f][3] for r in sel)
                if f == "pub":
                    print("    %-26s level mean %7.1f %%*s, largest peak %5.2f" % ("published", lv, pk))
                    continue
                op = sum(over(r[2][f], r[2]["pub"]) for r in sel)
                bp = sum(over(r[2]["pub"], r[2][f]) for r in sel)
                ol = sum(over(r[2][f], r[2]["plain"]) for r in sel)
                wp = max(r[2][f][3] - r[2]["pub"][3] for r in sel)
                wl = max(r[2][f][3] - r[2]["plain"][3] for r in sel)
                print("    %-26s level mean %7.1f %%*s, largest peak %5.2f; over published %4d (better %4d), worst peak "
                      "%+5.2f; over plain law %4d, worst %+5.2f" % (FOURNAME[f], lv, pk, op, bp, wp, ol, wl))
            if nw == 0:
                lv = sum(r[2]["plain"][2] for r in sel) / len(sel)
                print("    %-26s level mean %7.1f %%*s (zero: it is the reference)" % ("plain law", lv))
    print("E3 nothing wrong, moving, FiltT 2 and 10: rows in which 1 s is nearer the plain law than one usual step "
          "(level %*s; equal within 0.01 not counted):")
    for am in ("pub", "raw"):
        sel = [r for r in R if not r[1] and r[0][6] != 0.0 and r[0][1] > 0.0]
        a = sum(r[2]["new:1s:" + am][2] < r[2]["new:usual:" + am][2] - 0.01 for r in sel)
        b = sum(r[2]["new:usual:" + am][2] < r[2]["new:1s:" + am][2] - 0.01 for r in sel)
        print("    %s: 1 s nearer in %d, usual step nearer in %d, of %d" % (
            "raw middle" if am == "raw" else "no raw middle", a, b, len(sel)))
    print("Rows of the raw middle over published (one wrong), all:")
    for f in ("new:1s:raw", "new:usual:raw"):
        for r in R:
            if len(r[1]) == 1 and over(r[2][f], r[2]["pub"]):
                print("    %-24s %s %s FiltT %g Td %g %.1f s %s %s load %+g wrong %+g | pub %.1f %.2f | form %.1f %.2f" % (
                    FOURNAME[f], r[0][0], "", r[0][1], r[0][2], r[0][3], r[0][4], r[0][5], r[0][6], r[1][0][0],
                    r[2]["pub"][2], r[2]["pub"][3], r[2][f][2], r[2][f][3]))
    if os.environ.get("DUMP"):
        import pickle
        pickle.dump(R, open(os.environ["DUMP"], "wb"))


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "check"
    if part == "checknew":
        sys.exit(0 if part_check(int(sys.argv[2]) if len(sys.argv) > 2 else 200, "new:1s:raw",
                                 os.path.join(HERE, "src")) else 1)
    if part == "four":
        part_four()
    if part == "slow":
        sys.exit(0 if part_slow() else 1)
    if part == "sim":
        part_sim()
    if part == "filt":
        sys.exit(0 if part_filt() else 1)
    if part == "check":
        sys.exit(0 if part_check(int(sys.argv[2]) if len(sys.argv) > 2 else 200) else 1)
    if part == "proof":
        sys.exit(0 if part_proof() else 1)
    if part == "states":
        sys.exit(0 if part_states() else 1)
