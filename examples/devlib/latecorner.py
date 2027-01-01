#!/usr/bin/env python3
"""A corner not covered (found by another build of the same form): a task in which every 4th call comes 1 s late, so
every late call is a pause and D stands still for two calls behind it, and the first TWO readings behind one gap are
wrong (+-30 % of the span). In a held call the old D value stands frozen in the output, so the kick of the wrong
readings fades only in the calls that are not held. Offline, the ST runner on src/ (LibPid alone, TS 0, Kp 2, Ti 60,
a self-regulating plant of 60 s, steady at 50 %), the gap at 300 s: the largest distance of the process from the
same run with clean readings, with the hold as built and with the hold cut out.

    python3 latecorner.py > results/latecorner.txt"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402
def cut():
    d = tempfile.mkdtemp()
    shutil.copytree(os.path.join(HERE, 'src', 'LibPid'), d + '/LibPid')
    p = d + '/LibPid/Code.st'; s = open(p).read()
    o = "IF zBehind THEN\n    zNw := 3;"; assert s.count(o) == 1
    open(p, 'w').write(s.replace(o, "IF FALSE THEN\n    zNw := 3;")); return d
def run(src, task, Td, wrong, gap=1.0, T=600.0, Kp=2.0, Ti=60.0):
    stsim.NOW_MS = 0
    p = stsim.load(src, "LibPid")
    p.set(TS=0.0, Kp=Kp, Ti=Ti, Td=Td, Dir=False, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0, SpRate=0.0,
          OutLo=0.0, OutHi=100.0, BadAct=0, OpMode=2, OpOut=50.0, OpSp=50.0)
    x, t, k, xs, hit, n_after = 50.0, 0.0, 0, [], None, None
    while t < T:
        dt = gap if k % 4 == 3 else task; k += 1; t += dt
        stsim.NOW_MS += int(round(dt * 1000))
        if n_after is None and t > 300.0 and dt == gap:
            n_after = 0                      # this call is the first behind the gap
        meas = x
        if wrong and n_after is not None and n_after < 2:
            meas = x + wrong
        if n_after is not None: n_after += 1
        p.set(Pv=meas); p.run(); u = p.v("Out")
        x += (u - x) * dt / 60.0
        xs.append((t, x))
    return xs

if __name__ == "__main__":
    import commonport
    print(commonport.made_from())
    cs = cut()
    for task in (0.1, 0.02):
        for Td in (10.0, 30.0):
            for w in (30.0, -30.0):
                c = run(os.path.join(HERE, 'src'), task, Td, 0.0); a = run(os.path.join(HERE, 'src'), task, Td, w); b = run(cs, task, Td, w)
                da = max(abs(p[1] - q[1]) for p, q in zip(a, c)); db = max(abs(p[1] - q[1]) for p, q in zip(b, c))
                print("task %.2f s, every 4th call 1 s late, Td %g, two wrong readings %+g behind one gap: process off the clean run %.2f %% (hold) / %.2f %% (hold cut)" % (task, Td, w, da, db), flush=True)
