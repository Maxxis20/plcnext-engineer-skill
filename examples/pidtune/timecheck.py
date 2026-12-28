#!/usr/bin/env python3
"""timecheck.py - offline: TuneCore's time sums in single precision (REAL is 32 bit on the controller).

TuneCore counts the time since Start (RunT, against TMax, and the switch times that give Tu) and the time in a step
in LREAL. The test runs TuneCore alone at a 1 ms cycle (TS 0.001), every REAL operation rounded to 32 bit (the
pump station's runner with STSIM_F32=1):

  C1 E held at 0 (no oscillation): the test ends with reason 4 (no oscillation) when RunT reaches TMax 1800 s, i.e.
     1800 s after Start (+- 0.1 %). A REAL sum of 0.001 s gets to 1800 at 1828.3 s.

    python3 timecheck.py [src folder]          exit 0 when it passes"""
import os, shutil, sys, tempfile

os.environ["STSIM_F32"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")
tmp = tempfile.mkdtemp()
shutil.copytree(os.path.join(SRC, "TuneCore"), os.path.join(tmp, "TuneCore"))   # the block alone
fails = 0
c = stsim.load(tmp, "TuneCore")
c.set(TS=0.001, E=0.0, U=50.0, Auto=True, TMax=1800.0, Start=True)
c.run()
c.set(Start=False)
n = 1
while c.v("Step") in (1, 2, 3) and n < 2500000:
    c.run()
    n += 1
t = n * 0.001
ok = c.v("Step") == 9 and c.v("Reason") == 4 and abs(t - 1800.0) < 1.8
print("%s C1 TuneCore TMax 1800 s at TS 1 ms: aborted (4) after 1800 s +- 0.1 %% step %d reason %d after %.3f s"
      % ("ok  " if ok else "FAIL", c.v("Step"), c.v("Reason"), t))
shutil.rmtree(tmp)
sys.exit(0 if ok else 1)
