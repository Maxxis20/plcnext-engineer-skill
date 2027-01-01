#!/usr/bin/env python3
"""The row of the literal (2026-12-31, after the miss of results/commonbench-511fb2867067.txt): on the controller
TO_REAL(3000) * 0.001 is 3.0000002, since the literal 0.001 is a REAL there, and 3.0000002 > 3.0 * 1.0. The ST runner
(STSIM_F32=1) and the port (F32=1) must give the same; before their repair both gave 3.0.

    python3 litrow.py [stsim folder] [port folder]    default: the present ones; exit 1 if a row fails
"""
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["STSIM_F32"] = "1"
os.environ["F32"] = "1"
sys.path.insert(0, sys.argv[2] if len(sys.argv) > 2 else HERE)
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402
import commonport  # noqa: E402


def f(x):
    return struct.unpack("f", struct.pack("f", x))[0]


CTRL = {ms: f(f(float(ms)) * f(0.001)) for ms in (1000, 2000, 3000, 6000)}   # the controller: REAL x REAL literal
d = tempfile.mkdtemp()
os.makedirs(os.path.join(d, "LIT"))
open(os.path.join(d, "LIT", "Variables.var"), "w").write(
    "VAR\n    ms : DINT;\n    us : DINT;\n    x : REAL;\n    u : REAL;\n    g : BOOL;\nEND_VAR\n")
open(os.path.join(d, "LIT", "Code.st"), "w").write(
    "x := TO_REAL(ms) * 0.001;\nu := TO_REAL(us) * 0.001;\ng := x > 3.0 * u;\n")
p = stsim.load(d, "LIT")
bad = 0
for ms, us in ((3000, 1000), (6000, 2000)):
    gc = CTRL[ms] > f(3.0 * CTRL[us])
    p.set(ms=ms, us=us)
    p.run()
    x, g = p.v("x"), p.v("g")
    c = commonport.Clock(False, 0.0)            # the published 1.x form: its pause test is in REAL
    c.ran, c.t0, c.old, c.iv = True, 0, 0, [CTRL[us]] * 3
    _, gp = c.tick(ms)
    ok = x == CTRL[ms] and g == gc and c.iv[0] == CTRL[ms] and gp == gc
    bad += not ok
    print("%s  a gap of %d ms after usual steps of %d ms: controller %.9g pause %s | ST runner %.9g pause %s | "
          "port %.9g pause %s" % ("ok  " if ok else "FAIL", ms, us, CTRL[ms], gc, x, g, c.iv[0], gp))
sys.exit(1 if bad else 0)
