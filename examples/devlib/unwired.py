#!/usr/bin/env python3
"""The README rows of an unwired TS: published 1.x (0.1 per call) beside 2.0.0 (TS 0, the true time), LibPid alone
and behind LibAnalog (FiltT 2 s), set value 50, load +15 % at 20 s, level against the plain law with the true time;
offline, port commonport.py, the shipped form new:1s:raw.

    python3 unwired.py > results/unwired-2.0.0.txt"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import commonport as C  # noqa: E402

print(C.made_from())
print("README rows: TS unwired (published 0.1 default, 2.0.0 0 = true time), LibPid alone and behind LibAnalog (FiltT 2), set value 50, load +15 % at 20 s; level against the plain law with the true time, added up %*s / largest %; offline, commonport.py, 2.0.0 = the decided form new:1s:raw")
for chain in (False, True):
    for pl in ("self","int"):
        for tu in "AB":
            for dt in (0.1, 0.5, 1.0):
                rows,_=C.scenario("none",dt,(),post=400.0); i0=int(round(20.0/dt))
                ref=C.loop("plain",rows,dt,chain,2.0,pl,tu,0.0,15.0,20.0,0,0.0)
                a=C.numbers(C.loop("pub",rows,dt,chain,2.0,pl,tu,0.0,15.0,20.0,0,0.1),ref,i0,dt)
                b=C.numbers(C.loop("new:1s:raw",rows,dt,chain,2.0,pl,tu,0.0,15.0,20.0,0,0.0),ref,i0,dt)
                print("  %-16s %-4s %s task %.1f s: published %8.1f %6.2f | 2.0.0 %8.2f %6.3f"%("behind LibAnalog" if chain else "alone",pl,tu,dt,a[2],a[3],b[2],b[3]))
