#!/usr/bin/env python3
"""Writes 'the step of this call' into every library block (src/Lib*/Code.st and Variables.var, between markers; run
again after a change of the form: the rest of the files is left as it is). Common form of 2026-12-31 (devlib 2.0.0).

    python3 steps.py [src folder ...]      default: src of devlib; the copies in pumpstn and pidtune are copied by
                                           as whole files (see the README), never written here

The section, after the number guards, every call:
- TS 0 (the default): the true time between two calls, from the block's own timer (ms). A call that comes after a
  pause (more than three and a half usual steps, the longest of the last three, compared in whole ms; a step of up to
  50 ms is never a pause; until 2026-12-31: more than 1 s and more than three steps, in REAL) counts the usual step
  if that is above 1 s, else 1 s, but never more than the true time (a delay may be late after a pause, never early;
  until the repair of 2026-12-31 evening it counted that whatever the true time was). Before three steps are
  measured the usual step is the longest measured so far; while none is measured (the second call after a start) no
  call is a pause and the true time counts, at most 1 s, as in the CODESYS, TwinCAT and TIA builds (until the same
  repair: the second call was a pause and counted 1 s; 2.0.0: the true time up to 30 s; 2.1.0: at most 1 s again).
  The first call counts 0. A step is never negative (both copies of the time of the last call written ahead count
  0). At most 30 s in any case (beyond it the loop-back of LibPid in Sim would run away).
- TS given (above 0.0005 s): the pin, as in 1.x, at most 30 s; above 30 s ParLim. A TS between 0 and 0.0005 counts the
  true time and shows ParLim.
- zCGap: this call comes after a pause (also with a given TS: the kept values of LibPid and LibAnalog are forgotten).
- zCLeast, for ParLim only: the shorter of this step and the step before, less 5 % (a given TS: the TS). A time
  parameter below it is shorter than the task; one late call says nothing about that.
Every other use of the cycle time in a block is zCyc (this script replaces zgTS outside the guards and this section,
and turns 'a time below one cycle' into one cycle with ParLim against zCLeast).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# THE EDGE OF A PAUSE, the one place it is set (decided for all builds 2026-12-31 11:05): true time up to three and a
# half usual steps, a later call is a pause: GAP_N x the step > GAP_D x the usual step, in whole ms; a step of up to
# GAP_FLOOR_MS is never a pause. The port (commonport.py) reads it here.
GAP_N, GAP_D, GAP_FLOOR_MS = 2, 7, 50
BEGIN, END = "(* ---- the step of this call: written by steps.py, do not edit by hand ---- *)", \
    "(* ---- end of the step of this call ---- *)"
VBEGIN, VEND = "(* the step of this call: written by steps.py *)", "(* end of the step of this call *)"
GEND = "(* ---- end of the number guards ---- *)"
BLOCKS = ["LibAnalog", "LibMotor", "LibMotorVsd", "LibPid", "LibTotal", "LibValve", "LibValvePos"]

CODE = """(* ---- the step of this call: written by steps.py, do not edit by hand ---- *)
(* TS 0: the true time since the last call, from the block's own timer; after a pause (more than three and a half usual
   steps, the longest of the last three, in whole ms; never at 50 ms or less; never before a step is measured) the
   usual step, at least 1 s, never more than the true time; 0 in the first call; at most 1 s in the second (no step
   measured yet); never negative; at most 30 s.
   TS given: the pin, at most 30 s *)
zCTon(IN := TRUE, PT := T#20D);
zCEt := zCTon.ET;
zCDtMs := MAX(MIN(TO_DINT(MAX(zCEt - zCEtOld, zCEt - zCEtOl2)), 100000000), 0);   (* the longer of the two copies, whole ms; both written ahead: 0 *)
zCDt := TO_REAL(zCDtMs) * 0.001;
zCGiven := zgTS > 0.0005;
zCTsLim := (zgTS > 30.0) OR ((zgTS > 0.0) AND NOT zCGiven);
zCPin := MIN(zgTS, 30.0);
zCUsu := MAX(zCIv1, MAX(zCIv2, zCIv3));
zCUsMs := MIN(MAX(zCMs1, MAX(zCMs2, zCMs3)), 100000000);   (* 27 h at most: GAP_D x it stays a DINT *)
IF zCGiven AND NOT ((zCIv1 > 0.0) AND (zCIv2 > 0.0) AND (zCIv3 > 0.0)) THEN
    zCUsu := zCPin;                  (* three steps not measured yet (after a start): a given TS stands in *)
    zCUsMs := TO_DINT(zCPin * 1000.0);
END_IF;
(* the pause test in whole ms (in REAL 3000 * 0.001 = 3.0000002): more than @GAP_D@/@GAP_N@ usual steps, never at @FLOOR@ ms or less,
   never while no step is measured (no usual step to compare with) *)
zCGap := zCRan AND (zCUsMs > 0) AND (zCDtMs > @FLOOR@) AND (@GAP_N@ * zCDtMs > @GAP_D@ * zCUsMs);
IF zCRan THEN
    zCIv3 := zCIv2;                  (* every step goes in, a pause too: a task that really got slower is no pause for good *)
    zCIv2 := zCIv1;
    zCIv1 := zCDt;
    zCMs3 := zCMs2;
    zCMs2 := zCMs1;
    zCMs1 := zCDtMs;
END_IF;
IF zCEt > T#10D THEN                 (* the timer starts again long before its end *)
    zCTon(IN := FALSE, PT := T#20D);
    zCTon(IN := TRUE, PT := T#20D);
    zCEt := zCTon.ET;
END_IF;
zCEtOld := zCEt;
zCEtOl2 := zCEt;
IF zCGiven THEN
    zCyc := zCPin;
ELSIF NOT zCRan THEN
    zCyc := 0.0;
ELSIF zCGap THEN
    zCyc := MIN(MIN(MAX(zCUsu, 1.0), zCDt), 30.0);   (* never more than the true time: a delay is never early *)
ELSIF zCUsMs <= 0 THEN
    zCyc := MIN(zCDt, 1.0);          (* no step measured yet (the second call after a start): 1 s at most *)
ELSE
    zCyc := MIN(zCDt, 30.0);
END_IF;
zCLeast := zCyc;
IF NOT zCGiven THEN
    IF zCycOld > 0.0 THEN
        zCLeast := MIN(zCyc, zCycOld);
    END_IF;
    zCLeast := zCLeast * 0.95;
END_IF;
zCycOld := zCyc;
zCRan := TRUE;
(* ---- end of the step of this call ---- *)"""

VARS = """    (* the step of this call: written by steps.py *)
    zCTon : TON;                    (* the real time between calls *)
    zCEt : TIME;
    zCEtOld : TIME;
    zCEtOl2 : TIME;                 (* its second copy: one written from outside cannot hide a pause *)
    zCDt : REAL;                    (* s of real time since the last call *)
    zCIv1 : REAL;                   (* s: the real time between the last calls, newest first *)
    zCIv2 : REAL;
    zCIv3 : REAL;
    zCUsu : REAL;                   (* the usual step: the longest of the three *)
    zCDtMs : DINT;                  (* the same in whole ms, for the pause test *)
    zCMs1 : DINT;
    zCMs2 : DINT;
    zCMs3 : DINT;
    zCUsMs : DINT;
    zCGap : BOOL;                   (* this call comes after a pause in the calls *)
    zCGiven : BOOL;                 (* TS is given: it counts as the pin *)
    zCTsLim : BOOL;                 (* TS above 30 s, or between 0 and 0.0005 s: ParLim *)
    zCPin : REAL;
    zCyc : REAL;                    (* s: the step this call counts, for every time of the block *)
    zCycOld : REAL;                 (* the step of the call before *)
    zCLeast : REAL;                 (* ParLim only: the shorter of this step and the one before, less 5 % *)
    zCRan : BOOL;                   (* the block was called before *)
    (* end of the step of this call *)"""


CLAMP = re.compile(r"IF (\w+) < zgTS THEN\n(\s+)\1 := zgTS;([^\n]*)\n(\s+)ParLim := TRUE;\nEND_IF;")


def one(src, block):
    cp = os.path.join(src, block, "Code.st")
    vp = os.path.join(src, block, "Variables.var")
    code, var = open(cp).read(), open(vp).read()
    # declarations: in the first plain VAR section, before its END_VAR
    if VBEGIN in var:
        a = var.index("    " + VBEGIN)
        b = var.index(VEND, a) + len(VEND)
        var = var[:a] + VARS + var[b:]
    else:
        m = re.search(r"^VAR\n(.*?)^END_VAR", var, re.M | re.S)
        if not m:
            raise SystemExit("%s: no VAR section" % block)
        var = var[:m.end(1)] + VARS + "\n" + var[m.end(1):]
    var = re.sub(r"^    TS : REAL := 0\.1;[^\n]*$",
                 "    TS : REAL;                      (* s per call: 0 (default) the true time, measured by the block; "
                 "given: that number, at most 30 s *)", var, flags=re.M)
    # the section, after the number guards
    if BEGIN in code:
        a = code.index(BEGIN)
        b = code.index(END, a) + len(END)
        code = code[:a] + CODE.replace("@GAP_N@", str(GAP_N)).replace("@GAP_D@", str(GAP_D)).replace("@FLOOR@", str(GAP_FLOOR_MS)) + code[b:]
    else:
        i = code.index(GEND) + len(GEND)
        code = code[:i] + "\n" + CODE.replace("@GAP_N@", str(GAP_N)).replace("@GAP_D@", str(GAP_D)).replace("@FLOOR@", str(GAP_FLOOR_MS)) + code[i:]
    # every use of the cycle time outside the guards and this section
    a = code.index(BEGIN)
    b = code.index(END, a) + len(END)
    head, sec, tail = code[:a], code[a:b], code[b:]
    tail = CLAMP.sub(lambda m: ("IF %s < zCLeast THEN               (* shorter than the task *)\n%sParLim := TRUE;\n"
                                "END_IF;\nIF %s < zCyc THEN\n%s%s := zCyc;%s\nEND_IF;")
                     % (m.group(1), m.group(4), m.group(1), m.group(2), m.group(1), m.group(3)), tail)
    tail = re.sub(r"\bzgTS\b", "zCyc", tail)
    pl = "IF zGd THEN ParLim := TRUE; END_IF;   (* guards.py: a parameter that was no number shows *)"
    tl = "IF zCTsLim THEN ParLim := TRUE; END_IF;   (* steps.py: TS above 30 s, or between 0 and 0.0005 s *)"
    if tail.count(pl) != 1:
        raise SystemExit("%s: the ParLim line of guards.py found %d times" % (block, tail.count(pl)))
    if tl not in tail:
        tail = tail.replace(pl, pl + "\n" + tl)
    code = head + sec + tail
    open(cp, "w").write(code)
    open(vp, "w").write(var)
    left = re.findall(r"\bzgTS\b", tail)
    return len(left)


def main():
    srcs = sys.argv[1:] or [os.path.join(HERE, "src")]
    for src in srcs:
        for b in BLOCKS:
            if os.path.isdir(os.path.join(src, b)):
                n = one(src, b)
                print("%s/%s: written%s" % (os.path.basename(os.path.dirname(src.rstrip("/"))), b,
                                            "" if n == 0 else " (%d uses of zgTS left)" % n))


if __name__ == "__main__":
    main()
