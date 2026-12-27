#!/usr/bin/env python3
"""lagcheck.py - offline: the slow memories of FB_LAG1, FB_PI, FB_DELAY in single precision (REAL is 32 bit on the controller).

Y := Y + (X - Y) * TS / TAU stops short of X for good when the step falls below half a unit of the last place of Y.
FB_LAG1 keeps Y in an LREAL. The test runs the block alone, every REAL operation rounded to 32 bit (STSIM_F32=1 in
the runner of ../pumpstn/offline), TAU 900 s (TOUT_FILT_T):

  L1 at a 1 ms cycle: filtered 16.3 degC, the input steps to 15.5: in 60 s the output moves 0.052 K (first order).
     With a REAL memory it does not move at all (the gap of 0.8 K is below the stall limit near 16 degC).
  L2 at the published 100 ms cycle (task Cyclic100): 25 -> 15.5 over 20 time constants (5 h): ends within 0.001 K.
     With a REAL memory it stops 0.0043 K short.

  L3 FB_PI, PB 40 K, TI 3600 s, 1 ms, a steady error of 0.5 K, integral near 60 %: the output rises 0.021 % in
     60 s. A REAL integral stands still.
  L4 FB_DELAY (SUM_DLY 3600 s) at 1 ms: Q after 3600 s. A REAL sum gets there at 3671.5 s.

    python3 lagcheck.py [src folder]          exit 0 when all pass
Over 20 time constants (a transcription of the block in numpy.float32, 25 -> 15.5): a REAL memory stops 0.0043 K
short at 100 ms, 0.043 K at 10 ms, 0.86 K at 1 ms."""
import math, os, sys

os.environ["STSIM_F32"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")
fails = 0


def check(name, ok, info=""):
    global fails
    print("%s %s %s" % ("ok  " if ok else "FAIL", name, info))
    fails += 0 if ok else 1


def lag(x0, x1, ts, secs):
    f = stsim.load(SRC, "FB_LAG1")
    f.set(X=x0, TAU=900.0, TS=ts)
    f.run()
    f.set(X=x1)
    for _ in range(int(round(secs / ts))):
        f.run()
    return f.v("Y")


y = lag(16.3, 15.5, 0.001, 60.0)
want = 0.8 * (1.0 - math.exp(-60.0 / 900.0))
check("L1 TAU 900 s, TS 1 ms, 16.3 -> 15.5 degC: moves %.4f K in 60 s" % want, abs((16.3 - y) - want) < 0.05 * want,
      "moved %.4f, Y %.4f" % (16.3 - y, y))
y = lag(25.0, 15.5, 0.1, 18000.0)
check("L2 TAU 900 s, TS 100 ms, 25 -> 15.5 degC: within 0.001 K after 5 h", abs(y - 15.5) < 0.001, "Y %.5f" % y)

# ---- L3: FB_PI integral, PB 40 K, TI 3600 s, 1 ms, error 0.5 K ------------------------------------------------
p = stsim.load(SRC, "FB_PI")
p.set(PV=59.5, SP=60.0, ENABLE=True, PBAND=40.0, TI=3600.0, DZ=0.0, TS=0.001)
p.run()
p.ri = 60.0                                           # the integral where a running loop has it
p.run()
y0 = p.v("Y")
for _ in range(int(60.0 / 0.001)):
    p.run()
want = 100.0 / 40.0 * 0.5 * 60.0 / 3600.0
check("L3 FB_PI PB 40 K, TI 3600 s, TS 1 ms, error 0.5 K: output rises %.4f %% in 60 s" % want,
      abs((p.v("Y") - y0) - want) < 0.05 * want, "rose %.5f" % (p.v("Y") - y0))

# ---- L4: FB_DELAY 3600 s at 1 ms -----------------------------------------------------------------------------
d = stsim.load(SRC, "FB_DELAY")
d.set(X=True, DELAY=3600.0, TS=0.001)
n = 0
while not d.v("Q") and n < 4000000:
    d.run()
    n += 1
check("L4 FB_DELAY 3600 s, TS 1 ms: Q after 3600 s (+- 0.1 %)", abs(n * 0.001 - 3600.0) < 3.6, "Q after %.3f s" % (n * 0.001))
print("%d failed" % fails)
sys.exit(1 if fails else 0)
