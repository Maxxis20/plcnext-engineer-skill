#!/usr/bin/env python3
"""T16 on the DevLib 2.1.0 run of the controller failed: the dp read 30.1 kPa 3 s after a row change of the master
(results/2.1.0/T16-run1-fail.json). These rows, offline on the ST runner (offline/suite.py), T15 then T16 as the
suite drives them, with the same master and test code on two sets of library blocks:

  row 1  T15 T16 on the blocks of src/ (2.1.0), one line per call (PT01, SUM_Q, the row, the master's output, FT01)
  row 2  the same with src/Lib* replaced by the published 2.0.0 blocks (DIR: examples/devlib/src of the public
         commit f804de9, or the same blocks): both logs must be equal call for call (the library out of the path)
  row 3  T16 with its reset of the fouling after a row change (tests.py as it is) must pass on row 1's path
  row 4  the same with the dp warning limit DPF1_LimH at 45 kPa (no warning at 40): T16 must fail

    python3 offline/t16rows.py DIR      ->  results/2.1.0/offline/t16rows.txt (+ the two call logs, the records)"""
import filecmp
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.abspath(sys.argv[1])
OUT = os.path.join(HERE, "results", "2.1.0", "offline")
os.makedirs(OUT, exist_ok=True)
tmp = tempfile.mkdtemp()
src200 = os.path.join(tmp, "src")
shutil.copytree(os.path.join(HERE, "src"), src200)
for lib in ("LibAnalog", "LibMotor", "LibPid", "LibTotal", "LibValve"):
    shutil.rmtree(os.path.join(src200, lib))
    shutil.copytree(os.path.join(PUB, lib), os.path.join(src200, lib))


def suite(tag, *extra):
    env = dict(os.environ, COMPAIR_RES=os.path.join(OUT, tag))
    r = subprocess.run([sys.executable, os.path.join(HERE, "offline", "suite.py")] + list(extra) + ["T15", "T16"],
                       cwd=HERE, env=env, capture_output=True, text=True)
    return {ln.split()[0]: ln.split()[1].rstrip(":") for ln in r.stdout.splitlines() if ln[:1] == "T" and len(ln.split()) > 1}


sys.path.insert(0, os.path.join(HERE, "..", "devlib"))
from tests import srcid  # noqa: E402

lines = ["made from: sources %s, blocks %s (offline, offline/suite.py; row 2: the same with the blocks %s)"
         % (srcid(os.path.join(HERE, "src")), srcid(os.path.join(HERE, "src"), "Lib"), srcid(src200, "Lib")),
         "T15 then T16 as the suite drives them, the program started fresh (as after a download)"]
bad = 0
log1, log2 = os.path.join(OUT, "calls-2.1.0.log"), os.path.join(OUT, "calls-2.0.0.log")
a = suite("lib-2.1.0", "--log", log1)
b = suite("lib-2.0.0", "--src", src200, "--log", log2)
same = filecmp.cmp(log1, log2, shallow=False)
n = sum(1 for _ in open(log1)) - 1
ok = same
bad += 0 if ok else 1
lines.append("%s  rows 1, 2: %d calls, the two logs %s; T15 %s / %s, T16 %s / %s (2.1.0 / 2.0.0 blocks)"
             % ("ok " if ok else "BAD", n, "EQUAL call for call" if same else "DIFFER", a.get("T15"), b.get("T15"),
                a.get("T16"), b.get("T16")))
rows = [ln.split() for ln in open(log1).read().splitlines()[1:]]
ups = [(int(r[0]), r[5], r[6]) for i, r in enumerate(rows) if i and r[5] != rows[i - 1][5]]
lines.append("     row changes on that path (call, M_Comb, M_Base): %s" % ups)
c = suite("repaired")
ok = c.get("T16") == "PASS"
bad += 0 if ok else 1
lines.append("%s  row 3: T16 with its reset after a row change: %s (expected PASS)" % ("ok " if ok else "BAD",
                                                                                       c.get("T16")))
d = suite("bite", "--set", "DPF1_LimH=45")
ok = d.get("T16") == "FAIL"
bad += 0 if ok else 1
lines.append("%s  row 4: DPF1_LimH 45 kPa, no warning at 40: T16 %s (expected FAIL)" % ("ok " if ok else "BAD",
                                                                                        d.get("T16")))
lines.append("%d failed" % bad)
text = "\n".join(lines) + "\n"
open(os.path.join(OUT, "t16rows.txt"), "w").write(text)
shutil.rmtree(tmp)
print(text)
sys.exit(1 if bad else 0)
