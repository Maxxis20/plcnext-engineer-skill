"""guardcheck.py - offline checks of the number guards (guards.py) against three faults found in another build:

  G5  a memory bound below the largest right value: the totaliser at its largest legal gain (1E8 units per call,
      RollOver 2E9) for long enough to roll Total and TotalDay over: nothing thrown away, Total + Rolls and
      TotalDay follow the sum
  G6  a "last good" copy that starts at 0: every zg<pin> starts at the pin's declared default (all blocks), and a
      pin that is no number in the very first call works with that default (LIC01 Kp, TZ1 FailPos, TA1 LimHH)
  G7  an alarm limit parked far away (1E30, -1E30) to switch the alarm off: kept, in MAIN and in the block, no
      ParLim, no alarm
  G8  analog block, the output Pv and the filter memory zF both no number at a steady 75 %: Pv stays at the
      measurement (no climb from 0, no LL); each one alone too
  G9  VSD, SpdRef no number: running at 80 % it stays at 80 (not 0 and a ramp from there); in a ramp stop at 5 %
      it is not lifted to SpdMin; in a soft start below SpdMin neither; 1E10 (a number, but out of its range) in a
      ramp stop: the drive stops
  G10 positioning valve, PosRef no number at a steady 60 %: Out stays at 60; 1E10: Out stays within 0..100
  G11 PID, Sp or zXOld no number while Sp ramps (SpRate): neither Sp nor Out jumps

Runs MAIN in the offline ST runner of the pump station (../pumpstn/offline/stsim.py); no controller.

    python3 guardcheck.py [src folder]          exit 0 when all pass
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
sys.path.insert(0, HERE)
import stsim  # noqa: E402
import gen  # noqa: E402
import guards  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")
fails = []


def check(label, ok, value=""):
    print("%s %s %s" % ("ok  " if ok else "FAIL", label, value))
    if not ok:
        fails.append(label)


def fresh():
    p = stsim.load(SRC, "MAIN")
    p.set(RUN=True)
    return p


def fb(p, tag):
    return getattr(p, "fb" + tag.lower())


def num(x):
    return isinstance(x, float) and math.isfinite(x) and abs(x) < 1.1e12


# ---- G6: copies start at the declared default ---------------------------------------------------------------
bad = []
for block in guards.SPEC:
    var = open(os.path.join(SRC, block, "Variables.var")).read()
    decl = dict(re.findall(r"^\s+(\w+)\s*:\s*REAL\s*(?::=\s*([^;]+))?;", var, re.M))
    for n, d in decl.items():
        if n.startswith("zg") and n[2:] in decl and float(d or 0) != float(decl[n[2:]] or 0):
            bad.append("%s.%s %s, %s %s" % (block, n, d, n[2:], decl[n[2:]]))
check("G6 every zg<pin> starts at the pin's declared default", not bad, bad[:3])

cfg = gen.load()
GPI = {n: i for i, n in enumerate(gen.gpars(cfg), 1)}
for tag, pin, want in (("LIC01", "Kp", 2.0), ("TZ1", "FailPos", 0.0), ("TA1", "LimHH", 90.0)):
    p = fresh()
    p.set(T_PINK=1, T_PINSET=GPI["%s_%s" % (tag, pin)])     # NaN into the pin from the very first call on
    p._run_()
    got = getattr(fb(p, tag), "zg" + pin.lower())
    check("G6 %s.%s no number from the first call: the block works with its default %g" % (tag, pin, want),
          got == want and p.v("%s_ParLim" % tag), (got, p.v("%s_ParLim" % tag)))

# ---- G7: an alarm limit parked at +-1E30 -------------------------------------------------------------------
p = fresh()
for _ in range(20):
    p._run_()
p.set(TA1_Sim=True, TA1_SimVal=95.0, TA1_LimHH=1e30, TA1_LimH=1e30, TA1_LimL=-1e30, TA1_LimLL=-1e30,
      LIC01_DevLim=1e30)
for _ in range(100):                                         # 10 s: past every alarm delay
    p._run_()
a = fb(p, "TA1")
check("G7 TA1 limits parked at +-1E30: kept in MAIN and in the block",
      p.v("TA1_LimHH") == 1e30 and p.v("TA1_LimLL") == -1e30 and a.zglimhh == 1e30 and a.zglimll == -1e30,
      (p.v("TA1_LimHH"), a.zglimhh, p.v("TA1_LimLL"), a.zglimll))
check("G7 TA1 at 95 with the limits parked: no H, no HH, no ParLim",
      not p.v("TA1_H") and not p.v("TA1_HH") and not p.v("TA1_ParLim"),
      (p.v("TA1_H"), p.v("TA1_HH"), p.v("TA1_ParLim")))
check("G7 LIC01 DevLim parked at 1E30: kept, no ParLim",
      p.v("LIC01_DevLim") == 1e30 and fb(p, "LIC01").zgdevlim == 1e30 and not p.v("LIC01_ParLim"))

def block(name, **kw):
    """one library block alone in the runner, its pins set"""
    b = stsim.load(SRC, name)
    b.set(**kw)
    return b


NAN = float("nan")

# ---- G8: analog block, Pv and zF spoiled --------------------------------------------------------------------
for what in (("Pv", "zF"), ("Pv",), ("zF",)):
    a = block("LibAnalog", Raw=16.0, TS=0.1, FiltT=60.0, LimLL=10.0)
    for _ in range(1000):
        a.run()
    a.set(**{n: NAN for n in what})
    pv, ll = [], False
    for _ in range(100):
        a.run()
        pv.append(a.v("Pv"))
        ll = ll or a.v("LL")
    check("G8 analog at 75 %%, %s no number: Pv stays at 75 for 10 s, no LL" % " and ".join(what),
          all(num(x) and abs(x - 75.0) < 0.5 for x in pv) and not ll, (round(min(pv), 2), round(max(pv), 2), ll))


# ---- G9: VSD SpdRef spoiled ---------------------------------------------------------------------------------
def vsd(**kw):
    m = block("LibMotorVsd", OvlOk=True, DrvReady=True, DrvOk=True, OpMode=2, AutoCmd=True, AutoSpd=80.0, TS=0.1, **kw)
    for _ in range(5):
        m.run()
    for _ in range(200):
        m.set(RunFb=m.v("Out"), SpdFb=m.v("SpdRef"))
        m.run()
    return m


def step(m, n, fb=None):
    out = []
    for _ in range(n):
        m.set(RunFb=True, SpdFb=m.v("SpdRef") if fb is None else fb)
        m.run()
        out.append(m.v("SpdRef"))
    return out


m = vsd()
m.set(SpdRef=NAN)
x = step(m, 20)
check("G9 VSD running at 80 %, SpdRef no number: stays at 80", all(abs(v - 80.0) < 0.5 for v in x), (min(x), max(x)))
m = vsd(RampStop=True, SpdDevLim=0.0)
m.set(AutoCmd=False)
for _ in range(200):
    if step(m, 1)[0] <= 5.0:
        break
lo = m.v("SpdRef")
m.set(SpdRef=NAN)
x = step(m, 5)
check("G9 VSD ramp stop at %.1f %% (SpdMin 20), SpdRef no number: not lifted" % lo, max(x) <= lo + 0.01, x)
m = block("LibMotorVsd", OvlOk=True, DrvReady=True, DrvOk=True, OpMode=2, AutoCmd=False, AutoSpd=80.0, TS=0.1,
          RampUp=1.0, SpdDevLim=0.0)
for _ in range(5):
    m.run()
m.set(AutoCmd=True)
for _ in range(51):
    m.set(RunFb=m.v("Out"), SpdFb=m.v("SpdRef"))
    m.run()
lo = m.v("SpdRef")
m.set(SpdRef=NAN)
x = step(m, 3)
check("G9 VSD soft start at %.1f %% (below SpdMin), SpdRef no number: not lifted" % lo, max(x) <= lo + 0.5, x)
m = vsd(RampStop=True, SpdDevLim=0.0)
m.set(SpdRef=1.0e10, AutoCmd=False)
x = step(m, 600, fb=0.0)
check("G9 VSD SpdRef 1E10 in a ramp stop (SpdDevLim 0): within 0..101, the drive stops",
      max(x) <= 101.0 and not m.v("RunCmd"), (max(x), m.v("RunCmd")))

# ---- G10: valve PosRef spoiled ------------------------------------------------------------------------------
for what, x in (("no number", NAN), ("1E10", 1.0e10)):
    v = block("LibValvePos", FailPos=0.0, AutoPos=60.0, PosRate=2.0, TS=0.1, OpMode=2, PosFb=0.0)
    for _ in range(600):
        v.set(PosFb=v.v("Out"))
        v.run()
    v.set(PosRef=x)
    out = []
    for _ in range(50):
        v.set(PosFb=v.v("Out"))
        v.run()
        out.append(v.v("Out"))
    check("G10 valve at 60 %%, PosRef %s: Out stays at 60 for 5 s" % what,
          all(num(o) and abs(o - 60.0) < 0.5 for o in out), (round(min(out), 2), round(max(out), 2)))


# ---- G11: PID set value ramp, Sp or zXOld spoiled ------------------------------------------------------------
for n in ("Sp", "zXOld"):
    p = block("LibPid", Pv=50.0, OpMode=1, OpOut=50.0, OpSp=50.0, TS=0.1, Kp=2.0, Ti=100.0, SpRate=6.0, Dir=False)
    for _ in range(10):
        p.run()
    p.set(OpMode=2)                                      # Auto from 50 % (bumpless): an output that can jump
    for _ in range(100):
        p.run()
    p.set(OpSp=90.0)
    for _ in range(50):
        p.run()
    sp0, o0 = p.v("Sp"), p.v("Out")
    p.set(**{n: NAN})
    p.run()
    check("G11 PID, Sp ramping 50 to 90, %s no number: Sp and Out do not jump" % n,
          abs(p.v("Sp") - sp0) < 0.5 and abs(p.v("Out") - o0) < 0.5, (sp0, p.v("Sp"), o0, p.v("Out")))

# ---- G5: the totaliser at its largest legal gain -------------------------------------------------------------
p = fresh()
for _ in range(5):
    p._run_()
ts = p.v("TQ1_TS") if "TQ1_TS" in GPI else 0.1
p.set(TQ1_RollOver=2000000000, TQ1_Sim=True, TQ1_SimFlow=0.99e8 / ts, TQ1_Cutoff=0.0,
      TQ1_PulseQty=1e9)                     # a pulse every 10 calls: the pulse output (one per 2 calls) keeps up
q = fb(p, "TQ1")
q.zrwhole, q.zrdwhole = 1990000000, 1990000000             # just below both roll-overs
p._run_()
t0 = p.v("TQ1_TotalUnits") + 2e9 * p.v("TQ1_Rolls")
d0 = p.v("TQ1_TotalDay")
n0 = p.v("TQ1_Pulses")
gone, n = [], 300                                              # 300 x 1E8: both roll over, 15 times
for i in range(n):
    p._run_()
    for v in ("TQ1_Total", "TQ1_TotalDay", "TQ1_TotalPrev"):
        if not num(p.v(v)):
            gone.append((i, v, p.v(v)))
t1 = p.v("TQ1_TotalUnits") + 2e9 * p.v("TQ1_Rolls")
d1 = p.v("TQ1_TotalDay")
check("G5 1E8 units per call for %d calls: every total a number in every call" % n, not gone, gone[:3])
check("G5 Total and Rolls follow the sum (%d x 1E8)" % n, abs((t1 - t0) - n * 0.99e8) <= 1.0, (t1 - t0))
check("G5 TotalDay follows the sum modulo its 2E9 restart", abs(((d1 - d0) % 2e9) - (n * 0.99e8) % 2e9) <= 256.0,
      (d0, d1))
n1 = p.v("TQ1_Pulses")
check("G5 pulses: one per 1E9 units, none thrown away (%d x 0.99E8 = %.1f)" % (n, n * 0.99e8 / 1e9),
      abs((n1 - n0) - n * 0.99e8 / 1e9) <= 1.5, n1 - n0)
check("G5 no ParLim at the largest legal gain (0.99E8 per call)", not p.v("TQ1_ParLim"))

print("%d failed" % len(fails))
sys.exit(1 if fails else 0)
