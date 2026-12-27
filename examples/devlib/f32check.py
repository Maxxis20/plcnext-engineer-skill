#!/usr/bin/env python3
"""f32check.py - offline: slow memories in single precision (REAL is 32 bit on the controller).

A first-order filter Y := Y + (X - Y) * k with a small k stops short of its input for good when the step falls below half
a unit of the last place of Y; an integral I := I + Kp * TS / Ti * e stops for small errors the same way. Both grow
worse with a shorter cycle. These blocks keep that memory in an LREAL (LibAnalog zF, LibPid zI). The test runs one
block alone at a 1 ms cycle (TS 0.001), every REAL operation rounded to 32 bit (STSIM_F32=1 in the runner):

  F1 LibAnalog, FiltT 900 s, steady at 75 %, the input steps to 72 %: in 60 s the filter moves 0.19 % (exact first
     order). In a REAL memory it does not move at all (the gap of 3 % is below the stall limit at 75 %).
  F2 LibPid, Kp 1, Ti 900 s, Auto at 50 % output, a steady error of 1 %: in 60 s the output rises 0.067 %. With a
     REAL integral it stays at 50 %.

  F3 LibMotor, LibMotorVsd: a start age 32 760 s old at a 1 ms cycle goes on (32 820 s after 60 s) and frees a
     start in a window of 32 800 s. A REAL age stands still at 32 768 s (+0.001 is below half a unit of its last
     place there) and the start never comes free; from 16 384 s to there it runs twice as fast (+0.001 rounds up to
     +0.002).

    python3 f32check.py [src folder]          exit 0 when all pass
The numbers over 20 time constants (a transcription of the block in numpy.float32, 25 -> 15.5 at FiltT 900 s): stops
0.0043 short at a 100 ms cycle, 0.043 at 10 ms, 0.86 at 1 ms."""
import math, os, sys

os.environ["STSIM_F32"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")
TS = 0.001
fails = 0


def check(name, ok, info=""):
    global fails
    print("%s %s %s" % ("ok  " if ok else "FAIL", name, info))
    fails += 0 if ok else 1


# ---- F1: LibAnalog filter, FiltT 900 s at 1 ms ----------------------------------------------------------------
a = stsim.load(SRC, "LibAnalog")
a.set(Raw=16.0, TS=TS, FiltT=900.0)                   # 4..20 mA -> 0..100 %: 75 %
for _ in range(10):
    a.run()
p0 = a.v("Pv")
a.set(Raw=4.0 + 0.72 * 16.0)                          # 72 %
n = int(60.0 / TS)
for _ in range(n):
    a.run()
want = (p0 - 72.0) * (1.0 - math.exp(-60.0 / 900.0))
moved = p0 - a.v("Pv")
check("F1 LibAnalog FiltT 900 s, TS 1 ms, 75 -> 72 %%: moves %.3f %% in 60 s (first order)" % want,
      abs(moved - want) < 0.05 * want, "moved %.4f, Pv %.4f" % (moved, a.v("Pv")))

# ---- F2: LibPid integral, Ti 900 s at 1 ms ---------------------------------------------------------------------
c = stsim.load(SRC, "LibPid")
c.set(Pv=50.0, Kp=1.0, Ti=900.0, Td=0.0, Dir=False, SpRate=0.0, TS=TS, OpMode=1, OpOut=50.0, OpSp=51.0)
for _ in range(10):
    c.run()
c.set(OpMode=2)
for _ in range(10):
    c.run()
o0 = c.v("Out")
for _ in range(n):
    c.run()
want = 1.0 * 60.0 / 900.0 * 1.0                      # Kp x t / Ti x e
rise = c.v("Out") - o0
check("F2 LibPid Kp 1, Ti 900 s, TS 1 ms, error 1 %%: output rises %.4f %% in 60 s" % want,
      abs(rise - want) < 0.05 * want, "rose %.5f, Out %.5f (from %.5f)" % (rise, c.v("Out"), o0))
# ---- F3: LibMotor start age near 16 384 s at 1 ms ---------------------------------------------------------------
for typ in ("LibMotor", "LibMotorVsd"):
    m = stsim.load(SRC, typ)
    m.set(TS=TS, OpMode=2, MaxStarts=1, StartWin=32800.0, AutoCmd=True, RunFb=True)
    for _ in range(50):
        m.run()
    m.set(AutoCmd=False, RunFb=False)
    for _ in range(50):
        m.run()
    m.za[1] = 32760.0                                 # the last start 32 760 s ago (a long window: starts per day)
    for _ in range(int(60.0 / TS)):
        m.run()
    check("F3 %s start age at TS 1 ms, 32 760 s + 60 s: %.0f s, the start is free again (window 32 800 s)" % (typ, 32820),
          abs(m.za[1] - 32820.0) < 1.0 and not m.v("StartInh"), "age %.3f, StartInh %s" % (m.za[1], m.v("StartInh")))
print("%d failed" % fails)
sys.exit(1 if fails else 0)
