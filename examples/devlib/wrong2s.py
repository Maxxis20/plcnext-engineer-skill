#!/usr/bin/env python3
"""A reading 30 % of the span too high for 2 s from the first good call after a 30 s fault, behind LibAnalog: the
level's largest distance from the plain law on clean readings, published 1.x, these sources and the plain law fed the same
wrong readings; offline, port commonport.py, the shipped form new:1s:raw.

    python3 wrong2s.py > results/wrong2s.txt  (results/wrong2s-2.0.0.txt: the same on the sources of 2.0.0)"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import commonport as C  # noqa: E402

print(C.made_from())
print("A reading 30 % of the span too high for 2 s from the first good call after a 30 s fault (Auto, load +5 % at 20 s), behind LibAnalog; level largest % off the plain law with the true time on CLEAN readings; offline, commonport.py; published TS = task, these sources TS 0 (form new:1s:raw)")
for st,ba in (("fault_held",0),("fault_safe",1)):
  for filt in (0.0,2.0):
    for dt in (0.1,0.5,1.0):
      m=int(round(2.0/dt)); out=[]
      for pl in ("self","int"):
        for tu in "AB":
          clean,_=C.scenario(st,dt,(),post=400.0)
          rows,i0=C.scenario(st,dt,tuple((30.0,j) for j in range(m)),post=400.0)
          i0=int(round(20.0/dt))
          ref=C.loop("plain",clean,dt,True,filt,pl,tu,0.0,5.0,20.0,ba,0.0)
          a=C.numbers(C.loop("pub",rows,dt,True,filt,pl,tu,0.0,5.0,20.0,ba,dt),ref,i0,dt)[3]
          b=C.numbers(C.loop("new:1s:raw",rows,dt,True,filt,pl,tu,0.0,5.0,20.0,ba,0.0),ref,i0,dt)[3]
          p=C.numbers(C.loop("plain",rows,dt,True,filt,pl,tu,0.0,5.0,20.0,ba,0.0),ref,i0,dt)[3]
          out.append((a,b,p))
      print("  %-10s FiltT %g task %.1f s: level largest off, published %.1f..%.1f | these sources %.1f..%.1f | plain law with the wrong readings %.1f..%.1f"%(st,filt,dt,min(o[0] for o in out),max(o[0] for o in out),min(o[1] for o in out),max(o[1] for o in out),min(o[2] for o in out),max(o[2] for o in out)))
