#!/usr/bin/env python3
"""Tests of the rows found in the other builds of the same task after F1..F21 (the TIA build's R1..R15, its F22,
the CODESYS build's checks of them, the TwinCAT build's note on a pump that lost its impeller). The stimuli follow the
TIA build's tests, in this build's names. Each test fails while its fault is present.

    python3 rows.py --offline R5 R12          the sources in the offline ST runner (offline/stsim.py)
    PUMPSTN_SRC=<old sources> PUMPSTN_RES=<folder> python3 rows.py --offline all     the same tests on another copy

Offline only: the tests write values a REST client cannot (NaN, internal counters) and use the warm start of the
offline runner (a fresh program with only VAR RETAIN copied over; the plant model starts again at the level given).
Plant switches used (FB_WELL): RunStick<p> (run feedback hangs on), Weld<p> (contactor welded: turns with current),
DrvFail<p> (drive or starter not ready: the motor stops), DipHid (a voltage dip no signal shows: motors stop),
LoFlStick (low float never drops), ImpLost (the pump of that number has lost its impeller), with the older ones
(HiFlStick, LoFlBroken, LtLow, MainsFail, PumpVLoss, Rag, Trip, FlowZero, NanAt, MainK)."""
import math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if "--offline" not in sys.argv:
    sys.argv.append("--offline")                     # faults.py reads it at import
import faults                                         # noqa: E402
from faults import Result, Offline, alarms, gen       # noqa: E402

P3 = (1, 2, 3)


class Track:
    """a value followed while the plant runs: kind max, min, any (TRUE at some call), edges (calls where it became TRUE)"""

    def __init__(self, s, kind, f):
        self.kind, self.f, self.old = kind, f, False
        self.x = {"max": -1e30, "min": 1e30, "any": False, "edges": []}[kind]
        s.watch.append(self)

    def __call__(self, s):
        y = self.f(s)
        if self.kind == "max":
            self.x = max(self.x, y)
        elif self.kind == "min":
            self.x = min(self.x, y)
        elif self.kind == "any":
            self.x = self.x or bool(y)
        else:
            if y and not self.old:
                self.x.append(s.t)
            self.old = bool(y)


def iv(s, path):
    """an internal variable by its path from MAIN, e.g. fbS1W.zRun"""
    o = s.p
    for a in path.lower().split("."):
        o = getattr(o, a)
    return o


def v(s, n, default=None):
    try:
        return s.v(n)
    except AttributeError:
        return default


def inq(s, q):
    s.inj(1, InflowFix=q)


def setlvl(s, lvl):
    """the level put to lvl, then free"""
    s.inj(1, LvlForce=lvl)
    s.run(2)
    s.inj(1, LvlForce=-1.0)


def until(s, sec, f):
    return s.run(sec, until=f)


def running_pump(s):
    r = [p for p in P3 if s.v("S1W_RunFb%d" % p)]
    return r[0] if r else 0


def energised(s):
    """motors that turn (the plant's own state, not the feedback)"""
    z = iv(s, "fbS1W.zRun")
    return sum(1 for p in P3 if z[p])


def pfault(s):
    return [bool(s.v("S1P%d_Fault" % p)) for p in P3]


def restart(s, keep=None):
    """warm start (VAR RETAIN kept); the plant model starts again at the level it had, the test switches given set again"""
    lvl = s.v("S1W_Lvl")
    s.warmstart()
    s.set(S1W_LvlInit=lvl)
    for k, x in (keep or {}).items():
        s.inj(1, **{k: x})


def prio1(s):
    return any(pr == 1 and k != "hifloat" and k != "high" and k != "ovf" for k, p, pr in alarms(s))


# ---------------------------------------------------------------------------------------------------------------
def R1():
    """over a warm start: a blocked pump stays blocked until it is reset, the start limit still counts the old starts"""
    r, s = Result("R1", R1.__doc__), Offline()
    s.set(S1P2_OpMode=0, S1P3_OpMode=0)
    s.inj(1, RagSticky1=True, Rag1=1.0, InflowFix=14.0)
    setlvl(s, 1.15)
    t = until(s, 1800, lambda s: s.v("S1P1_Blocked"))
    r.check("Pump01 blocked", "within 1800 s", t, t is not None)
    s.run(60)
    restart(s, {"RagSticky1": True, "Rag1": 1.0, "InflowFix": 14.0})
    ran = Track(s, "any", lambda s: s.v("S1W_RunFb1"))
    off = Track(s, "any", lambda s: not s.v("S1P1_Blocked"))
    s.run(1800)
    r.check("30 min after the warm start: Pump01 ran, its block was off", [False, False], [ran.x, off.x],
            not ran.x and not off.x)
    s.set(S1P1_OpReset=True)
    s.run(5)
    r.check("after the reset: blocked", False, s.v("S1P1_Blocked"), not s.v("S1P1_Blocked"))
    s = Offline()
    s.set(S1P1_MaxStarts=1, S1P2_MaxStarts=1, S1P3_MaxStarts=1)
    inq(s, 15.0)
    t = until(s, 3000, lambda s: s.v("S1P1_StartLim") and s.v("S1P2_StartLim"))
    r.check("Pump01 and Pump02 at their start limit", "within 3000 s", t, t is not None)
    restart(s, {"InflowFix": 15.0})
    s.run(5)
    x = [bool(s.v("S1P1_StartLim")), bool(s.v("S1P2_StartLim")), int(s.v("S1P1_MaxStarts"))]
    r.check("after the warm start: at the limit, MaxStarts", [True, True, 1], x, x == [True, True, 1])
    return r.done(s)


def R2():
    """two faults together: the high float hangs and the transmitter is dead: the backup goes on, no overflow"""
    r, s = Result("R2", R2.__doc__), Offline()
    s.inj(1, HiFlStick=True, LtLow=True, InflowFix=20.0)
    m = Track(s, "max", lambda s: s.v("S1W_Lvl"))
    s.run(4 * 3600)
    n = [int(s.v("S1P%d_StartsHr" % p)) for p in P3]
    r.check("4 h: highest level, overflow m3", "< 2.6 m, 0", [round(m.x, 2), round(s.v("S1W_VOvf"), 1)],
            m.x < 2.6 and s.v("S1W_VOvf") < 0.1)
    r.check("starts in the last hour", "<= 10 each", n, max(n) <= 10)
    s = Offline()
    s.inj(1, HiFlStick=True, InflowFix=20.0)
    s.run(3 * 3600)
    s.inj(1, LtLow=True)
    m = Track(s, "max", lambda s: s.v("S1W_Lvl"))
    s.run(2 * 3600)
    r.check("the transmitter dies 3 h later: highest level, overflow m3", "< 2.6 m, 0",
            [round(m.x, 2), round(s.v("S1W_VOvf"), 1)], m.x < 2.6 and s.v("S1W_VOvf") < 0.1)
    s = Offline()
    s.inj(1, LtLow=True, InflowFix=60.0)
    setlvl(s, 2.35)
    s.run(120)
    for _ in range(2):
        s.inj(1, LoFlBroken=True)
        s.run(1)
        s.inj(1, LoFlBroken=False)
        s.run(100)
    t0 = s.t
    t = until(s, 900, lambda s: s.v("S1_NRun") >= 1)
    r.check("storm, dead transmitter, the low float's wire flickers twice: a pump runs again", "within 360 s",
            t and t - t0, t is not None and t - t0 <= 360)
    return r.done(s)


def R3():
    """a motor trip with its contact still open, then warm starts: counted once, no lockout"""
    r, s = Result("R3", R3.__doc__), Offline()
    s.run(5)
    s.inj(1, Trip1=True)
    s.run(20)
    out = [int(s.v("S1P1_ThTrips"))]
    for _ in range(3):
        restart(s, {"Trip1": True})
        s.run(20)                                   # (the first call of the plant reads the contact open: no edge)
        out.append(int(s.v("S1P1_ThTrips")))
    r.check("trips counted after 0, 1, 2, 3 warm starts", [1, 1, 1, 1], out, out == [1, 1, 1, 1])
    r.check("locked out", False, s.v("S1P1_ThLock"), not s.v("S1P1_ThLock"))
    return r.done(s)


def R4():
    """the meter fails while the level stands still (inflow = pumped flow, three pumps): a meter fault, no transmitter
    fault"""
    r = Result("R4", R4.__doc__)
    s = None
    for name, f in (("NaN", {"NanAt": 2}), ("0", {"FlowZero": True})):
        s = Offline()
        inq(s, 60.0)
        setlvl(s, 1.9)
        until(s, 3600, lambda s: s.v("S1_NRun") == 3 and s.v("S1W_Lvl") >= 2.0)
        s.run(300)
        inq(s, s.v("S1W_QOut"))
        s.run(60)
        inq(s, s.v("S1W_QOut"))
        s.run(900)
        s.inj(1, **f)
        a = Track(s, "any", lambda s: s.v("S1_LtCode") != 0)
        s.run(1800)
        r.check("meter %s, 30 min: transmitter fault, meter alarm" % name, [False, True],
                [a.x, bool(s.v("S1_AlmFm"))], not a.x and s.v("S1_AlmFm"))
    return r.done(s)


def R5():
    """the pump limit on the generator while a pump without a request is in its minimum run, and with a pump in Man"""
    r, s = Result("R5", R5.__doc__), Offline()
    s.inj(1, LvlForce=1.3, MainsFail=True)
    until(s, 900, lambda s: s.v("S1_NRun") == 1)
    s.run(15)
    m = Track(s, "max", lambda s: energised(s))
    s.inj(1, LtLow=True)
    s.run(3)
    s.inj(1, LtLow=False)
    s.run(100)
    r.check("limit 1, a 3 s glitch of the transmitter just after the start: turning at most", 1, m.x, m.x == 1)
    s = Offline()
    s.inj(1, LvlForce=1.3, MainsFail=True)
    until(s, 900, lambda s: s.v("S1_NRun") == 1)
    s.run(10)
    s.inj(1, LvlForce=0.5)
    s.run(8)
    m = Track(s, "max", lambda s: energised(s))
    s.inj(1, LvlForce=1.3)
    s.run(60)
    r.check("limit 1, level down and up in the minimum run: turning at most", 1, m.x, m.x == 1)
    out = []
    for gap in (0, 1, 2):
        s = Offline()
        s.set(S1_GenMax=2)
        s.inj(1, LvlForce=1.0, MainsFail=True)
        until(s, 900, lambda s: s.v("S1_PwrStep") == 4)
        s.set(S1P1_OpMode=1, S1P2_OpMode=1)
        s.run(2)
        s.set(S1P1_OpStart=True)
        s.run(30)
        m = Track(s, "max", lambda s: energised(s))
        s.inj(1, LvlForce=1.4)
        s.run(gap)
        s.set(S1P2_OpStart=True)
        s.run(60)
        out.append(m.x)
    r.check("limit 2, one in Man, a second start by hand 0..2 s after the level start: turning at most", 2, out,
            max(out) == 2)
    return r.done(s)


def R6():
    """on the generator a run feedback hangs, then the mains returns: the change-over goes on"""
    r, s = Result("R6", R6.__doc__), Offline()
    s.inj(1, InflowFix=20.0, MainsFail=True)
    until(s, 3600, lambda s: s.v("S1_NRun") == 1 and running_pump(s))
    s.run(20)
    p = running_pump(s)
    s.inj(1, **{"RunStick%d" % p: True})
    s.run(5)
    s.inj(1, MainsFail=False)
    t = until(s, 1800, lambda s: s.v("S1_PwrStep") == 0)
    r.check("back on the mains", "within 1800 s", t, t is not None)
    s.run(3 * 3600)
    r.check("overflow in 3 h, m3", 0, round(s.v("S1W_VOvf"), 1), s.v("S1W_VOvf") < 0.1)
    return r.done(s)


def bad_values(s):
    """REAL members of MAIN that are no number (beyond +-1.1E12, infinity, NaN), the test hooks not counted"""
    out = []
    for k, x in vars(s.p).items():
        if isinstance(x, float) and not (-1.1e12 < x < 1.1e12) and "_tnan" not in k and "_tbig" not in k \
                and "_tneg" not in k and "xneg" not in k:
            out.append(k)
    return out


def R7():
    """no number written into the time base (WARP, CLK_SET): the program runs on, no value becomes no number, the clock
    keeps its time"""
    r = Result("R7", R7.__doc__)
    s = None
    for n, x in (("CLK_SET", math.nan), ("CLK_SET", math.inf), ("CLK_SET", 3e38), ("CLK_SET", 1e6),
                 ("WARP", 0), ("WARP", -32768), ("WARP", 32767)):
        dt = 3 * (60 if x == 32767 else 1)          # WARP above 600 counts as 600 (3 calls of 60 s)
        s = Offline()
        s.run(100)
        c0 = s.v("CLK")
        try:
            s.set(**{n: x})
            s.run(3)
            s.set(WARP=10)
            s.run(100)
            b, c = bad_values(s), s.v("CLK")
            r.check("%s = %s: values that are no number, clock" % (n, x), "none, %.0f +- 30" % (c0 + 100 + dt),
                    "%d, %.0f" % (len(b), c), not b and abs(c - (c0 + 100 + dt)) <= 30)
        except Exception as e:                       # the program stopped (an index, an overflow)
            r.check("%s = %s: the program runs" % (n, x), "runs", "stopped: %s" % str(e)[:80], False)
    return r.done(s)


def R8():
    """the drives lose their ready contact with the voltage: after the outage the pumps run without a reset"""
    r, s = Result("R8", R8.__doc__), Offline()
    inq(s, 20.0)
    until(s, 1200, lambda s: s.v("S1_NRun") == 1)
    s.inj(1, PumpVLoss=True, **{"DrvFail%d" % p: True for p in P3})
    s.run(300)
    s.inj(1, PumpVLoss=False, **{"DrvFail%d" % p: False for p in P3})
    t = until(s, 900, lambda s: s.v("S1_NRun") >= 1)
    r.check("a pump runs again", "within 900 s", t, t is not None)
    r.check("pump faults", [False] * 3, pfault(s), not any(pfault(s)))
    return r.done(s)


def R8b():
    """the ready contacts of the drives come late, or go before the voltage: no fault, a pump runs again; a real drive
    fault is one"""
    r = Result("R8b", R8b.__doc__)
    s = None
    for name, dip, late, early, mains in (("dip 1 s, ready 5 s later", 1, 5, 0, False),
                                          ("dip 2 s, ready 5 s later", 2, 5, 0, False),
                                          ("mains failure 60 s, ready gone 1 s before, back 20 s late", 60, 20, 1, True)):
        s = Offline()
        inq(s, 20.0)
        until(s, 1200, lambda s: s.v("S1_NRun") == 1)
        s.run(20)
        s.inj(1, **{"DrvFail%d" % p: True for p in P3})
        if early:
            s.run(early)
        s.inj(1, **({"MainsFail": True} if mains else {"PumpVLoss": True}))
        s.run(dip)
        s.inj(1, MainsFail=False, PumpVLoss=False)
        s.run(late)
        s.inj(1, **{"DrvFail%d" % p: False for p in P3})
        t = until(s, 900, lambda s: s.v("S1_NRun") >= 1)
        r.check(name + ": a pump runs again, pump faults", "within 900 s, none", [t, pfault(s)],
                t is not None and not any(pfault(s)))
    s = Offline()
    inq(s, 20.0)
    until(s, 1200, lambda s: s.v("S1_NRun") == 1)
    s.run(20)
    p = running_pump(s)
    t0 = s.t
    s.inj(1, **{"DrvFail%d" % p: True})
    t = until(s, 60, lambda s: s.v("S1P%d_Fault" % p))
    u = until(s, 120, lambda s: s.v("S1_NRun") == 1 and not s.v("S1W_RunFb%d" % p))
    r.check("a real drive fault on Pump0%d: its fault, another pump runs" % p, "within 20 s, within 120 s",
            [t and t - t0, u and u - t0], t is not None and t - t0 <= 20 and u is not None)
    s = Offline()
    inq(s, 20.0)
    until(s, 1200, lambda s: s.v("S1_NRun") == 1)
    s.run(20)
    a = Track(s, "any", lambda s: s.v("S1_AlmNoPump"))
    s.inj(1, PumpVLoss=True, **{"DrvFail%d" % p: True for p in P3})
    s.run(2)
    s.inj(1, PumpVLoss=False)
    s.run(10)
    s.inj(1, **{"DrvFail%d" % p: False for p in P3})
    s.run(60)
    r.check("drives ready 10 s after a dip: call-out 'no pump can run'", False, a.x, not a.x)
    a = Track(s, "any", lambda s: s.v("S1P1_Fault"))
    s.set(S1P2_OpMode=0, S1P3_OpMode=0)
    for _ in range(30):
        s.inj(1, DrvFail1=True)
        s.run(10)
        s.inj(1, DrvFail1=False)
        s.run(50)
    r.check("ready contact of Pump01 gone 10 s in every minute, 30 min: fault reported", True, a.x, a.x)
    return r.done(s)


def R8c():
    """a dip of 5 s (offline one call is 1 s; the drive's feedback loss takes 3 s) that the voltage signal does not show: two or three pumps running together: no pump fault, they run
    again without a reset; one pump alone: its own fault, the next one runs"""
    r = Result("R8c", R8c.__doc__)
    s = None
    for n, lvl in ((3, 2.3), (2, 1.9)):
        s = Offline()
        if n == 2:
            s.set(S1P3_OpMode=0)
        s.inj(1, LvlForce=lvl)
        t = until(s, 1800, lambda s: s.v("S1_NRun") == n)
        s.run(20)
        r.check("%d pumps run" % n, "within 1800 s", t, t is not None and s.v("S1_NRun") == n)
        s.inj(1, DipHid=True)
        s.run(5)
        s.inj(1, DipHid=False)
        t = until(s, 900, lambda s: s.v("S1_NRun") == n)
        r.check("%d pumps, dip 5 s: all run again, pump faults" % n, "within 900 s, none", [t, pfault(s)],
                t is not None and not any(pfault(s)))
    s = Offline()
    inq(s, 20.0)
    until(s, 1200, lambda s: s.v("S1_NRun") == 1)
    s.run(20)
    p = running_pump(s)
    s.inj(1, DipHid=True)
    s.run(5)
    s.inj(1, DipHid=False)
    s.run(10)
    t = until(s, 300, lambda s: s.v("S1_NRun") == 1 and not s.v("S1W_RunFb%d" % p))
    r.check("one pump alone: its fault, another runs", "fault, within 300 s", [bool(s.v("S1P%d_Fault" % p)), t],
            s.v("S1P%d_Fault" % p) and t is not None)
    return r.done(s)


def R8d():
    """Pump02 pulls the supply down 5 s after each of its starts, the voltage signal does not show it: it is kept out
    with its own alarm, the others pump on; after a reset it runs again. The same dips without a link to a start keep
    no pump out"""
    r, s = Result("R8d", R8d.__doc__), Offline()
    inq(s, 40.0)
    n, t0 = 0, s.t
    while s.t < t0 + 6 * 3600:
        if until(s, 1800, lambda s: s.v("S1W_RunFb2") and iv(s, "fbS1P2.zRunT") > 5) is None:
            continue
        n += 1
        s.inj(1, DipHid=True)
        s.run(2)
        s.inj(1, DipHid=False)
        if n > 20:
            break
    m = Track(s, "max", lambda s: s.v("S1_NRun"))
    s.run(1800)
    r.check("dips in 6 h", "1..4", n, 1 <= n <= 4)
    out = [int(s.v("S1P%d_FaultCode" % p)) for p in P3]
    r.check("fault codes: Pump02 alone kept out (14)", [0, 14, 0], out, out == [0, 14, 0])
    r.check("pumps running at most in the last 30 min, overflow m3", "2, < 100", [m.x, round(s.v("S1W_VOvf"), 1)],
            m.x == 2 and s.v("S1W_VOvf") < 100)
    restart(s, {"InflowFix": 40.0})
    s.run(60)
    r.check("warm start: still out", 14, int(s.v("S1P2_FaultCode")), s.v("S1P2_FaultCode") == 14)
    s.set(S1P2_OpReset=True)
    t = until(s, 3600, lambda s: s.v("S1W_RunFb2"))
    r.check("after the reset it runs", "within 1 h", t, t is not None)
    s = Offline()                                    # two dips just after a start, good runs in between: not in a row
    for k in range(2):
        s.inj(1, LvlForce=1.9)
        until(s, 1800, lambda s: s.v("S1_NRun") == 2)
        s.run(3)
        s.inj(1, DipHid=True)
        s.run(2)
        s.inj(1, DipHid=False)
        until(s, 1800, lambda s: s.v("S1_NRun") == 2)
        s.run(200)
        s.inj(1, LvlForce=0.4)
        until(s, 900, lambda s: s.v("S1_NRun") == 0)
    x = [int(s.v("S1P%d_FaultCode" % p)) for p in P3]
    r.check("two dips with good runs of 200 s in between: fault codes", [0, 0, 0], x, not any(x))
    s = Offline()
    inq(s, 85.0)                                     # three pumps from LStart3 down to LStop (about 100 l/s)
    for k in range(6):
        setlvl(s, 2.0)
        until(s, 1800, lambda s: s.v("S1_NRun") == 3)
        s.run(60)
        s.inj(1, DipHid=True)
        s.run(2)
        s.inj(1, DipHid=False)
        s.run(60)
    t = until(s, 1800, lambda s: s.v("S1_NRun") == 3)
    r.check("six dips 60 s after the last start: all three run", "within 1800 s", t, t is not None)
    s.set(S1P1_MaxStarts=0, S1P2_MaxStarts=0, S1P3_MaxStarts=0)
    s.inj(1, LvlForce=1.6)
    for k in range(12):
        until(s, 900, lambda s: s.v("S1_NRun") == 2)
        s.run(3)
        s.inj(1, DipHid=True)
        s.run(2)
        s.inj(1, DipHid=False)
        s.run(20)
    until(s, 1800, lambda s: s.v("S1_NRun") >= 2)
    x = [int(s.v("S1P%d_FaultCode" % p)) == 14 for p in P3]
    r.check("a dip after every second start, whichever pump: kept out, running", "<= 1, >= 2",
            [x, int(s.v("S1_NRun"))], sum(x) <= 1 and s.v("S1_NRun") >= 2)
    return r.done(s)


def R9():
    """the totals go on counting after years: run hours, pumped m3 and kWh of a pump, the station's m3 (whole units in a
    DINT, the rest in a REAL; offline REAL is 64-bit, so the test also reads the type of the store)"""
    r, s = Result("R9", R9.__doc__), Offline()
    s.set(S1P1_OpMode=1, S1P2_OpMode=0, S1P3_OpMode=0, S1P1_OpSpd=100.0)
    s.inj(1, LvlForce=1.4)                          # Pump01 by hand: a held level is a frozen transmitter
    s.run(2)
    s.set(S1P1_OpStart=True)
    s.run(100)
    iv(s, "fbS1P1.zVsd").zsec = 3000 * 3600
    iv(s, "fbS1P1.zTotM3").zrwhole = 400000
    iv(s, "fbS1P1.zTotKwh").zrwhole = 60000
    iv(s, "fbS1S.fbM3").zrwhole = 900000            # (it rolls over at 1 000 000)
    s.run(3600)
    d = [s.v("S1P1_RunHrs") - 3000.0, iv(s, "fbS1P1.M3") - 400000.0, iv(s, "fbS1P1.Kwh") - 60000.0,
         s.v("S1_M3Tot") - 900000.0]
    r.check("one hour more: run hours, m3, kWh, station m3", "about 1, > 60, > 8, > 60", [round(x, 2) for x in d],
            0.98 < d[0] < 1.02 and d[1] > 60 and d[2] > 8 and d[3] > 60)
    import re
    t = {}
    for blk, name in (("LibTotal", "zrWhole"), ("LibMotor", "zSec"), ("LibMotorVsd", "zSec")):
        m = re.search(r"\b%s\s*:\s*(\w+)" % name, open(os.path.join(faults.SRC, blk, "Variables.var")).read())
        t["%s.%s" % (blk, name)] = m and m.group(1)
    r.check("store of the whole units", "DINT", t, all(x == "DINT" for x in t.values()))
    return r.done(s)


def R10():
    """a low float that never makes: the backup does not run the pumps dry; a broken low float wire with a dead
    transmitter gives a call-out; healthy floats with a dead transmitter give none"""
    r, s = Result("R10", R10.__doc__), Offline()
    s.inj(1, LoFlStick=True, InflowFix=5.0)
    setlvl(s, 2.35)
    m = Track(s, "min", lambda s: s.v("S1W_Lvl"))
    d = Track(s, "max", lambda s: sum(s.v("S1P%d_DryCnt" % p) for p in P3))
    s.run(3 * 3600)
    r.check("lowest level, dry-run stops", ">= 0.32 m, 0", [round(m.x, 2), d.x], m.x >= 0.32 and d.x == 0)
    s = Offline()
    s.inj(1, InflowFix=4.0, LtLow=True, LoFlBroken=True)
    t = until(s, 3 * 3600, lambda s: prio1(s))
    r.check("(the high float is still off)", False, s.v("S1W_HiFloat"), not s.v("S1W_HiFloat"))
    r.check("dead transmitter and broken wire: a priority 1 alarm", "within 35 min", t, t is not None and t <= 2100)
    s = Offline()
    s.inj(1, InflowFix=5.0, LtLow=True)
    a = Track(s, "any", lambda s: prio1(s))
    s.run(6 * 3600)
    r.check("healthy floats, dead transmitter, 6 h: priority 1 alarm (not the floats')", False, a.x, not a.x)
    return r.done(s)


def R10b():
    """a low float that never makes AND a dead transmitter: the first dry stop ends the emptying, no pump locks, no
    overflow, an alarm says so"""
    r = Result("R10b", R10b.__doc__)
    s = None
    for q in (8.0, 40.0):
        s = Offline()
        s.inj(1, InflowFix=q, LtLow=True, LoFlStick=True)
        h = Track(s, "edges", lambda s: s.v("S1W_HiFloat") and s.v("S1B_Act"))
        d = [Track(s, "edges", lambda s, p=p: s.v("S1P%d_DryRun" % p)) for p in P3]
        a = Track(s, "any", lambda s: prio1(s))
        if q > 10:
            s.run(3 * 3600)
            r.check("%g l/s: pumps running, dry stops" % q, "2, 0",
                    [int(s.v("S1_NRun")), sum(len(x.x) for x in d)],
                    s.v("S1_NRun") == 2 and not sum(len(x.x) for x in d))
            inq(s, 8.0)
        s.run(24 * 3600)
        n = sum(len(x.x) for x in d)
        lk = [s.v("S1P%d_FaultCode" % p) == 11 for p in P3]
        r.check("%g l/s: overflow m3, pumps locked" % q, "0, none", [round(s.v("S1W_VOvf"), 1), lk],
                s.v("S1W_VOvf") < 0.1 and not any(lk))
        r.check("%g l/s: dry stops for %d fillings" % (q, len(h.x)), "at most one a filling", n,
                len(h.x) >= 3 and n <= len(h.x) + 1)
        r.check("%g l/s: a priority 1 alarm" % q, True, a.x, a.x)
    return r.done(s)


def R10c():
    """float backup with two pumps and the main partly shut: little current with a full well is not dry: no dry stop
    at the high float, pumps running"""
    r = Result("R10c", R10c.__doc__)
    s = None
    for k, q in ((3.5, 25.0), (4.0, 24.0), (5.0, 25.0)):
        s = Offline()
        s.inj(1, InflowFix=q, LtLow=True, MainK=k)
        setlvl(s, 2.35)
        n = Track(s, "edges", lambda s: s.v("S1W_HiFloat") and any(s.v("S1P%d_DryRun" % p) for p in P3))
        s.run(8 * 3600)
        r.check("main x %g, %g l/s: dry stops at the high float, pumps running" % (k, q), "0, 2",
                [len(n.x), int(s.v("S1_NRun"))], not n.x and s.v("S1_NRun") == 2)
    return r.done(s)


def R10d():
    """the impeller of the running pump is lost while the well is high (high float lifted), on the generator (one pump
    allowed): it gives its place to another pump, the stop is not counted against the others; with no other pump it
    runs on"""
    r, s = Result("R10d", R10d.__doc__), Offline()
    s.inj(1, InflowFix=20.0, MainsFail=True)
    until(s, 3600, lambda s: s.v("S1_NRun") == 1 and running_pump(s))
    s.run(30)
    p = running_pump(s)
    s.inj(1, ImpLost=p)
    m = Track(s, "max", lambda s: s.v("S1W_Lvl"))
    s.run(2 * 3600)
    others = [q for q in P3 if q != p]
    ran = any(s.v("S1W_RunFb%d" % q) for q in others)
    r.check("2 h: another pump runs, highest level, overflow m3", "yes, < 2.6 m, 0",
            [ran, round(m.x, 2), round(s.v("S1W_VOvf"), 1)], ran and m.x < 2.6 and s.v("S1W_VOvf") < 0.1)
    return r.done(s)


def R11():
    """Man pressed in the reverse run, then Start without a new speed: forwards at 100 %, not the 30 % of the reverse"""
    r, s = Result("R11", R11.__doc__), Offline()
    s.set(S1P2_OpMode=0, S1P3_OpMode=0)
    s.inj(1, Rag1=1.0, RagSticky1=True, InflowFix=15.0)
    setlvl(s, 1.19)
    until(s, 1800, lambda s: s.v("S1P1_SeqStep") == 3 and s.v("S1P1_Rev") and s.v("S1W_RunFb1"))
    s.run(3)
    s.set(S1P1_OpMode=1)
    s.run(20)
    until(s, 600, lambda s: s.v("S1P1_RestWait") <= 0.0)   # the minimum rest holds a start by hand too
    s.run(2)                                        # (RestWait shows 0 one call before the rest ends)
    s.set(S1P1_OpStart=True)
    s.run(20)
    got = [bool(s.v("S1W_RunFb1")), bool(s.v("S1P1_Rev")), round(s.v("S1P1_SpdRef"))]
    r.check("20 s later: running, reverse, speed", [True, False, 100], got, got == [True, False, 100])
    s.set(S1P1_OpMode=2)
    return r.done(s)


def R12():
    """a hanging run feedback on the generator (one pump allowed) while the mains stays off: another pump runs; also
    with that pump switched Off by the operator, or with its thermal contact open too"""
    r = Result("R12", R12.__doc__)
    s = None
    for off in (False, True, "thermal trip"):
        s = Offline()
        s.inj(1, InflowFix=20.0, MainsFail=True)
        until(s, 3600, lambda s: s.v("S1_NRun") == 1 and running_pump(s))
        s.run(20)
        p = running_pump(s)
        s.inj(1, **{"RunStick%d" % p: True})
        if off == "thermal trip":
            s.inj(1, **{"Trip%d" % p: True})
        s.run(900)
        if off is True:
            s.set(**{"S1P%d_OpMode" % p: 0})
        s.run(3 * 3600)
        r.check("3 h%s: overflow, m3" % {False: "", True: ", that pump Off"}.get(off, ", its thermal contact open too"),
                0, round(s.v("S1W_VOvf"), 1), s.v("S1W_VOvf") < 0.1)
    return r.done(s)


def R12b():
    """a welded contactor of the fixed-speed pump on the generator (one pump allowed): it turns, with current, and keeps
    the place: no second pump"""
    r, s = Result("R12b", R12b.__doc__), Offline()
    s.set(S1P1_OpMode=0, S1P2_OpMode=0)             # Pump03 (fixed speed, contactor) runs first
    s.inj(1, InflowFix=20.0, MainsFail=True)
    until(s, 3600, lambda s: s.v("S1_NRun") == 1 and running_pump(s))
    s.run(20)
    p = running_pump(s)
    s.set(S1P1_OpMode=2, S1P2_OpMode=2)
    s.inj(1, **{"Weld%d" % p: True})
    setlvl(s, 0.7)
    s.run(120)
    setlvl(s, 1.5)
    m = Track(s, "max", lambda s: energised(s))
    s.run(3600)
    r.check("Pump0%d welded: pumps turning on the generator at a time" % p, 1, m.x, p == 3 and m.x == 1)
    r.check("the welded pump turns", True, bool(s.v("S1W_RunFb%d" % p)), s.v("S1W_RunFb%d" % p))
    return r.done(s)


def R13():
    """hours after a storm, and hours after a high float was found hanging, a glitch of 1 s of the transmitter does
    not start the float backup"""
    r, s = Result("R13", R13.__doc__), Offline()
    inq(s, 5.0)
    setlvl(s, 2.35)
    s.run(3 * 3600)
    r.check("3 h after: backup at rest", False, bool(s.v("S1B_Act")), not s.v("S1B_Act"))
    for hang in (False, True):
        if hang:
            s = Offline()
            s.inj(1, HiFlStick=True, InflowFix=5.0)
            s.run(4 * 3600)
            s.inj(1, HiFlStick=False)
            s.run(60)
        s.inj(1, LvlForce=1.0)
        s.run(30)
        a = Track(s, "any", lambda s: s.v("S1B_Act"))
        s.inj(1, LtLow=True)
        s.run(1)
        s.inj(1, LtLow=False)
        s.run(120)
        r.check("glitch%s: backup" % (" after a hanging high float" if hang else ""), False, a.x, not a.x)
    return r.done(s)


def R14():
    """dead transmitter, high float hanging, two pumps down to the low float: a wave that frees the float again starts no
    pump"""
    r, s = Result("R14", R14.__doc__), Offline()
    s.inj(1, HiFlStick=True, LtLow=True, InflowFix=20.0)
    s.run(3600)
    n = 0
    for k in range(6):
        until(s, 3600, lambda s: s.v("S1_NRun") == 2)
        until(s, 3600, lambda s: not s.v("S1W_LoFloat"))
        down = until(s, 60, lambda s: s.v("S1_NRun") == 0)
        s.inj(1, LvlForce=0.32)                     # the wave: the float lifts again for 10 s
        s.run(10)
        s.inj(1, LvlForce=-1.0)
        a = Track(s, "any", lambda s: s.v("S1_NRun") > 0)
        s.run(120)
        s.watch.remove(a)
        n += 1 if down is None or a.x else 0
    r.check("low floats, of six, after which a pump ran again within 130 s", 0, n, n == 0)
    return r.done(s)


def R15():
    """a transmitter that was dead while pumps ran and comes back at the same reading: not frozen, no reset needed"""
    r, s = Result("R15", R15.__doc__), Offline()
    inq(s, 20.0)
    s.run(3600)
    for hold in (900, 5400):
        until(s, 3600, lambda s: s.v("S1_NRun") == 1)
        s.run(60)
        x = s.v("S1W_Lvl")
        s.inj(1, LtFreeze=True)                     # the signal stays where it was while the plant goes on
        s.inj(1, LtLow=True)
        s.run(hold)
        until(s, 3600, lambda s: s.v("S1_NRun") == 0)
        s.inj(1, InflowFix=0.0, LvlForce=x)
        s.run(2)
        s.inj(1, LvlForce=-1.0, LtLow=False, LtFreeze=False)
        a = Track(s, "any", lambda s: s.v("S1_LtCode") == 2)
        s.run(1800)
        s.watch.remove(a)
        r.check("dead %d s, back at %.2f m: transmitter code, 'frozen' seen" % (hold, x), "0, False",
                [int(s.v("S1_LtCode")), a.x], s.v("S1_LtCode") == 0 and not a.x)
        inq(s, 20.0)
    return r.done(s)


def R16():
    """a thermal trip waiting for its automatic reset, then a warm start: no reset in the first cycles, the pump does not
    run before the reset time is over"""
    r, s = Result("R16", R16.__doc__), Offline()
    s.set(S1P2_OpMode=0, S1P3_OpMode=0)
    s.inj(1, LvlForce=1.4)
    until(s, 600, lambda s: s.v("S1W_RunFb1"))
    s.inj(1, Trip1=True)
    s.run(10)
    s.inj(1, Trip1=False)
    s.run(300)
    restart(s, {"LvlForce": 1.4})
    t0 = s.t
    t = until(s, 1800, lambda s: s.v("S1W_RunFb1"))
    r.check("Pump01 runs again after the warm start, s", "300..1000 (the rest of 900 s or a new 900 s)", t and t - t0,
            t is not None and 300 <= t - t0 <= 1000)
    return r.done(s)


def F22():
    """every whole number and every Real of station 1, its pumps and the clock written with values out of any range
    (some are array indexes): the program runs on"""
    r, s = Result("F22", F22.__doc__), Offline()
    import re
    names = []
    for line in open(os.path.join(faults.SRC, "MAIN", "Variables.var")):
        m = re.match(r"\s+((?:S1|CLK|WARP|DAYNO|MT|AL_|FCMD|FP|NET)\w*)\s*:\s*(INT|DINT|REAL)\b.*\{\s*EHMI", line)
        if m and not m.group(1).startswith(("S1W_", "S1_TNan", "S1_TNeg", "S1_TBig")):
            names.append((m.group(1), m.group(2)))
    jobs = [(n, x) for n, t in names if t in ("INT", "DINT") for x in (-1, 0, 33, 32767)]
    jobs += [(n, x) for n, t in names if t == "REAL" for x in (math.nan, -1e9, 3e38)]
    inq(s, 20.0)
    s.run(600)
    bad = []
    for n, x in jobs:
        try:
            old = s.v(n)
            s.set(**{n: x})
            s.run(2)
            s.set(**{n: old})
            s.run(1)
        except Exception as e:
            bad.append("%s = %s: %s" % (n, x, str(e)[:70]))
            s = Offline()
            inq(s, 20.0)
            s.run(300)
    r.check("%d writes: the program stopped at" % len(jobs), "none", bad[:8] + (["... %d" % len(bad)] if len(bad) > 8 else []),
            not bad)
    return r.done(s)


TESTS = "R1 R2 R3 R4 R5 R6 R7 R8 R8b R8c R8d R9 R10 R10b R10c R10d R11 R12 R12b R13 R14 R15 R16 F22".split()
if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args == ["all"]:
        args = TESTS
    if not args or args == ["list"]:
        for n in TESTS:
            print(n, globals()[n].__doc__.split("\n")[0])
        sys.exit(0)
    bad = 0
    for n in args:
        try:
            if not globals()[n]():
                bad += 1
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("%s ERROR: %s" % (n, e), flush=True)
            bad += 1
    sys.exit(1 if bad else 0)
