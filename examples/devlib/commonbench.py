#!/usr/bin/env python3
"""The controller step of the common form (2.0.0): published 1.x blocks beside 2.0.0 beside the plain law with the
true time, in ONE task, in tasks of 0.1, 0.5, 1 and 2 s. Test build only (`DEVLIB_COMMON=1 python3 gen.py`); never in
a plant build.

The build gets the published blocks (public commit 6180be2) renamed `Lib*Pub`, and one program
per task, `CMN<ms>`, instance `C<ms>`, in task `Cmn<ms>` (the 0.1 s one in `Cyclic100` beside MAIN). Each program
runs, per case, seven loops on seven copies of one plant (integrating, 0.02 %/s per % of output off 50, load +15 % at
20 s), Kp 2, Ti 60 s, Td 0 or 10 s, set value 50:
    CP / CN / CG / CR   behind LibAnalog (FiltT 2 s): published (TS unwired, 0.1), 2.0.0 (TS unwired, 0), 2.0.0 with
                        TS given (the task), the plain law with the true time (filter and PID in ST, below)
    AP / AN / AR        LibPid alone: published, 2.0.0, the plain law
A case is run by the program itself, in true time from GO (so REST latency does not matter): Man at 50 % until 10 s,
Auto from 10 s, load at 20 s, end at 300 s; numbers from 20 s: level against the plain law of the same kind (CR or
AR), added up (%*s) and largest (%), output the same; the largest output difference AP-AN (the proof row) and
CG-CN. The cases:
    1 on time     2 / 3 / 4  one / two / three calls left out behind the call at 20 s     5 a pause of 5 s at 55 s
    6 a fault of 30 s from 20 s (the raw signal 0 mA)    7 = 6 + one reading 30 % too high in the first good call
    8 = 5 + one reading 30 % too high in the first call after the pause
Beside the loops, in every program: the ParLim rows (PL1..PL9) and the delay rows (D1..D12 of the CODESYS round, as
far as these blocks have them), published (TS given = the task) and 2.0.0 (TS 0), each counted in true seconds from
the first call with the cause, with the calls left out as the pattern says (P1 0.1 s 2 out, P2 1 s 2 out, P3 1 s 3
out, P4 2 s none).

    python3 commonbench.py offline           every program in the ST runner on its task's step; writes the expected
                                             numbers, results/commonbench-expect.json and .txt
    PXC_URL=https://<controller> python3 commonbench.py run [cases]   on the test build; record results/commonbench-
                                             <build>.txt; every row against its expectation and limit (LIMITS)
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def pub_rev(public):
    """the commit of the blocks as published: REV if set, else the public commit id (in a clone of the public skill),
    else the tag devlib-pub-<id> (the same blocks in the source repository)"""
    import subprocess
    if os.environ.get("REV"):
        return os.environ["REV"]
    for r in (public, "devlib-pub-" + public):
        if subprocess.run(["git", "cat-file", "-e", r + "^{commit}"], cwd=HERE, capture_output=True).returncode == 0:
            return r
    return public

PUB_REV = pub_rev("6180be2")
TASKS = (100, 500, 1000, 2000)
CONTROLLER = os.environ.get("PXC_CONTROLLER", "Virtual PLCnext Control 2000, firmware 2026.6.0 (Arp 26.6.1.54), on another "
                            "host than the 1.x records (Virtual PLCnext Control 2000, firmware 2026.6.1)")
CASES = {1: "on time", 2: "one call out at 20 s", 3: "two calls out at 20 s", 4: "three calls out at 20 s",
         5: "pause 5 s at 55 s", 6: "fault 30 s from 20 s", 7: "fault + one wrong +30 % in the first good call",
         8: "pause + one wrong +30 % in the first call after it"}
TEND = 300.0
LOOPS = ("CP", "CN", "CG", "CR", "AP", "AN", "AR")
PUBS = ("LibPid", "LibAnalog", "LibMotor", "LibValve", "LibTotal")
# delay rows: (row, what, the pattern's task ms and calls left out behind the first call with the cause)
PATTERN = {100: ("P1", 2), 1000: ("P2", 2), 2000: ("P4", 0)}
PATTERN3 = ("P3", 3)
DROWS = ("D1", "D5", "D9", "D10", "D12", "TT")   # TT: LibTotal, 1 unit/s from the cause, read at the end of the case                                  # in the 1 s program, a second set of delay instances

# limits on the controller, each against the expectation of the ST runner for the same program (results/commonbench-
# expect.json). Why these sizes: the controller's task wanders by a few ms per call (DTMIN / DTMAX are recorded), the
# runner's does not; REAL is 32 bit there and double here
LIMITS = {
    "proof": 0.05,          # points: largest |Out AP - AN| at 0.1 s, case 1 (offline: 0, both count 0.1 s per call)
    "given": 0.05,          # points: largest |Out CG - CN| at 0.1 s, case 1
    "sum_rel": 0.10,        # level added up: within 10 % of the expectation ...
    "sum_abs": 2.0,         # ... or within 2 %*s
    "peak": 0.10,           # level largest: within 0.1 % of the expectation
    "delay": 1,             # delay rows: within one call of the task of the expectation (true seconds)
}


def published_blocks(dst):
    """the published blocks, renamed Lib*Pub, into dst"""
    top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=HERE, text=True).strip()
    tmp = tempfile.mkdtemp(prefix="cmnpub-")
    rels = [os.path.relpath(os.path.join(HERE, "src", b), top) for b in PUBS]
    tar = subprocess.run(["git", "archive", PUB_REV] + rels, cwd=top, capture_output=True)
    if tar.returncode:
        raise SystemExit("published blocks (%s) not in this repository: set REV" % PUB_REV)
    subprocess.run(["tar", "-x", "-C", tmp], input=tar.stdout, check=True)
    for b in PUBS:
        s = os.path.join(tmp, os.path.relpath(os.path.join(HERE, "src", b), top))
        d = os.path.join(dst, b + "Pub")
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(s, d)
    shutil.rmtree(tmp, ignore_errors=True)
    return [b + "Pub" for b in PUBS]


def program(ms):
    """the program CMN<ms>: Variables.var and Code.st"""
    T = ms / 1000.0
    V, C = [], []
    v, c = V.append, C.append
    v("VAR")
    v("    GO : BOOL { EHMI };          (* the test sets it: the case CASE_NO runs from here on, TD the D time *)")
    v("    CASE_NO : INT { EHMI };\n    TD : REAL { EHMI };\n    RUNNING : BOOL { EHMI };\n    DONE : DINT { EHMI };")
    v("    T : REAL { EHMI };           (* true seconds since GO *)")
    v("    DTMIN : REAL { EHMI };\n    DTMAX : REAL { EHMI };   (* the task's steps during the case, s *)")
    v("    J_RST : BOOL { EHMI };      (* the test sets it: the call-time record below starts again *)")
    v("    J_MIN : REAL { EHMI };\n    J_MAX : REAL { EHMI };\n    J_N : DINT { EHMI };   (* every call, idle or not: shortest and longest step, s, calls *)")
    v("    tm : TON;\n    et : TIME;\n    etOld : TIME;\n    dtT : REAL;\n    goOld : BOOL;")
    v("    callB : BOOL;\n    skip : INT;\n    did20 : BOOL;\n    bad : BOOL;\n    wrong : REAL;\n    wrongDone : BOOL;")
    v("    badOld : BOOL;\n    pauseOld : BOOL;\n    load : REAL;\n    mode : INT;")
    v("    READY : BOOL { EHMI };       (* five calls idle: every loop at 50, the filters off (FiltT 0), so a case starts\n"
      "                                    from the same state however long the idle time was *)\n    idleN : INT;\n    filt : REAL;")
    for k in LOOPS:
        v("    y%s : REAL := 50.0;\n    u%s : REAL := 50.0;\n    raw%s : REAL := 12.0;" % (k, k, k))
        if k in ("CR", "AR"):
            v("    rI%s : REAL;\n    rD%s : REAL;\n    rXo%s : REAL;\n    rOn%s : BOOL;\n    rF%s : REAL;\n    rT%s : REAL;\n"
              "    rRan%s : BOOL;\n    rFRan%s : BOOL;" % ((k,) * 8))
            continue
        pub = k[1] == "P"
        if k[0] == "C":
            v("    a%s : %s;" % (k, "LibAnalogPub" if pub else "LibAnalog"))
        v("    p%s : %s;" % (k, "LibPidPub" if pub else "LibPid"))
        v("    SUM_%s : REAL { EHMI };\n    MAX_%s : REAL { EHMI };\n    OSUM_%s : REAL { EHMI };\n    OMAX_%s : REAL { EHMI };"
          % ((k,) * 4))
    v("    DPN : REAL { EHMI };         (* largest |Out AP - AN| (alone: published beside 2.0.0) *)")
    v("    DGN : REAL { EHMI };         (* largest |Out CG - CN| (TS given beside TS 0) *)")
    v("    RM_CN : REAL { EHMI };\n    RM_CP : REAL { EHMI };   (* the analog Pv in the call of the wrong reading, minus the level *)")
    v("    BC_CN : INT { EHMI };\n    BC_CP : INT { EHMI };    (* calls from the first good raw value to Bad FALSE *)")
    v("    bcOn : BOOL;")
    # ParLim rows
    v("    fbPl1 : LibPid;\n    fbPl2 : LibPid;\n    fbPl3 : LibPid;\n    fbPl4 : LibAnalog;\n    fbPl5 : LibAnalog;\n"
      "    fbPl6 : LibMotor;\n    fbPl7 : LibMotor;\n    fbPl8 : LibValve;\n    fbPl9 : LibValve;")
    for i in range(1, 10):
        v("    PL%d : BOOL { EHMI };" % i)
    # delay rows
    sets = [("", PATTERN.get(ms))] + ([("3", PATTERN3)] if ms == 1000 else [])
    for sx, pat in sets:
        if not pat:
            continue
        for ver in ("P", "N"):
            q = sx + ver
            pub = "Pub" if ver == "P" else ""
            v("    fbDm%s : LibMotor%s;\n    fbDv%s : LibValve%s;\n    fbDa%s : LibAnalog%s;\n    fbDp%s : LibPid%s;\n    fbDt%s : LibTotal%s;"
              % (q, pub, q, pub, q, pub, q, pub, q, pub))
            for r in DROWS:
                v("    %s_%s : REAL { EHMI };" % (r, q))
        v("    dT%s : REAL;\n    dSkip%s : INT;\n    dCall%s : BOOL;\n    dPhase%s : INT;" % ((sx,) * 4))
        v("    fbPm%s : LibMotor;\n    PL10_X%s : BOOL { EHMI };   (* ParLim in any call of the pattern, FbLoss = the task *)" % (sx, sx))
    v("END_VAR")

    c("(* CMN%d: the common form beside the published blocks and the plain law, generated by commonbench.py *)" % ms)
    c("tm(IN := TRUE, PT := T#20D);\net := tm.ET;\ndtT := TO_REAL(TO_DINT(et - etOld)) * 0.001;\netOld := et;")
    c("IF J_RST THEN\n    J_RST := FALSE;\n    J_N := 0;\n    J_MIN := 1000.0;\n    J_MAX := 0.0;\nELSIF J_N < 2000000000 THEN\n"
      "    J_N := J_N + 1;\n    J_MIN := MIN(J_MIN, dtT);\n    J_MAX := MAX(J_MAX, dtT);\nEND_IF;")
    c("IF GO AND NOT goOld THEN\n    T := 0.0;\n    RUNNING := TRUE;\n    did20 := FALSE;\n    wrongDone := FALSE;\n"
      "    badOld := FALSE;\n    pauseOld := FALSE;\n    bcOn := FALSE;\n    DTMIN := 1000.0;\n    DTMAX := 0.0;\n"
      "    DPN := 0.0;\n    DGN := 0.0;\n    RM_CN := 0.0;\n    RM_CP := 0.0;\n    BC_CN := 0;\n    BC_CP := 0;")
    for k in LOOPS:
        c("    y%s := 50.0;\n    u%s := 50.0;" % (k, k))
        if k in ("CR", "AR"):
            c("    rOn%s := FALSE;\n    rRan%s := FALSE;\n    rFRan%s := FALSE;\n    rD%s := 0.0;" % ((k,) * 4))
        else:
            c("    SUM_%s := 0.0;\n    MAX_%s := 0.0;\n    OSUM_%s := 0.0;\n    OMAX_%s := 0.0;" % ((k,) * 4))
    c("ELSIF RUNNING THEN\n    T := T + dtT;\n    DTMIN := MIN(DTMIN, dtT);\n    DTMAX := MAX(DTMAX, dtT);\nEND_IF;\ngoOld := GO;")
    c("IF RUNNING AND (T >= %.1f) THEN\n    RUNNING := FALSE;\n    GO := FALSE;\n    goOld := FALSE;\n    DONE := DONE + 1;\nEND_IF;"
      % TEND)
    # the case: mode, load, calls, fault, wrong reading
    c("mode := 1;\nload := 0.0;\nbad := FALSE;\nwrong := 0.0;\ncallB := TRUE;\nfilt := 0.0;")
    c("IF RUNNING THEN\n    idleN := 0;\n    filt := 2.0;\nELSIF idleN < 1000 THEN\n    idleN := idleN + 1;\nEND_IF;\n"
      "READY := NOT RUNNING AND (idleN >= 5);")
    c("IF RUNNING THEN\n    IF T >= 10.0 THEN mode := 2; END_IF;\n    IF T >= 20.0 THEN load := 15.0; END_IF;")
    c("    IF (CASE_NO >= 2) AND (CASE_NO <= 4) THEN\n        IF skip > 0 THEN\n            callB := FALSE;\n"
      "            skip := skip - 1;\n        ELSIF (T >= 20.0) AND NOT did20 THEN\n            did20 := TRUE;\n"
      "            skip := CASE_NO - 1;    (* this call at 20 s is made; the next ones are left out *)\n        END_IF;\n    END_IF;")
    c("    IF ((CASE_NO = 5) OR (CASE_NO = 8)) AND (T >= 55.0) AND (T < 60.0) THEN\n        callB := FALSE;\n        pauseOld := TRUE;\n    END_IF;")
    c("    IF ((CASE_NO = 6) OR (CASE_NO = 7)) AND (T >= 20.0) AND (T < 50.0) THEN\n        bad := TRUE;\n        badOld := TRUE;\n    END_IF;")
    c("    IF (CASE_NO = 7) AND badOld AND NOT bad AND NOT wrongDone THEN\n        wrong := 30.0;\n        wrongDone := TRUE;\n    END_IF;")
    c("    IF (CASE_NO = 8) AND pauseOld AND callB AND (T >= 60.0) AND NOT wrongDone THEN\n        wrong := 30.0;\n        wrongDone := TRUE;\n    END_IF;")
    c("END_IF;")
    # the loops
    for k in LOOPS:
        chain = k[0] == "C"
        c("(* ---- loop %s ---- *)" % k)
        if k in ("CR", "AR"):                         # the plain law: clean readings (the fault, no wrong value)
            c("raw%s := 4.0 + 0.16 * y%s;\nIF bad THEN raw%s := 0.0; END_IF;" % (k, k, k))
        else:
            c("raw%s := 4.0 + 0.16 * (y%s + wrong);\nIF bad THEN raw%s := 0.0; END_IF;" % (k, k, k))
        c("IF callB THEN")
        if k in ("CR", "AR"):
            # the plain law with the true time (commonport.Plain), the filter the same law as LibAnalog's
            c("    IF rRan%s THEN\n        dtR := T - rT%s;\n    ELSE\n        dtR := 0.0;\n    END_IF;" % (k, k))
            if chain:
                c("    pvR := (raw%s - 4.0) / 0.16;\n    IF NOT bad THEN\n        IF rFRan%s AND (dtR > 0.0) AND (filt > 0.0) THEN\n"
                  "            rF%s := rF%s + (pvR - rF%s) * (1.0 - EXP(-dtR / filt));\n        ELSE\n            rF%s := pvR;\n"
                  "        END_IF;\n        rFRan%s := TRUE;\n    END_IF;\n    pvR := rF%s;" % ((k,) * 8))
            else:
                c("    pvR := (raw%s - 4.0) / 0.16;" % k)
            c("""    IF bad THEN
        rOn{k} := FALSE;              (* the plain law holds; its time goes on (commonport.Plain) *)
    ELSE
        rT{k} := T;
        rRan{k} := TRUE;
        eR := 50.0 - pvR;
        IF (TD > 0.0) AND (dtR > 0.0) THEN
            rD{k} := rD{k} + (2.0 * TD * (rXo{k} - pvR) / dtR - rD{k}) * dtR / (TD / 10.0 + dtR);
        END_IF;
        rXo{k} := pvR;
        IF mode < 2 THEN
            rOn{k} := FALSE;
        ELSIF NOT rOn{k} THEN
            rI{k} := u{k} - 2.0 * eR - rD{k};
            rOn{k} := TRUE;
        ELSIF NOT (((u{k} >= 100.0) AND (eR > 0.0)) OR ((u{k} <= 0.0) AND (eR < 0.0))) THEN
            rI{k} := rI{k} + 2.0 * dtR / 60.0 * eR;
        END_IF;
        IF rOn{k} THEN
            u{k} := MIN(100.0, MAX(0.0, 2.0 * eR + rI{k} + rD{k}));
        END_IF;
    END_IF;""".replace("{k}", k))
        else:
            ts = "" if k[1] != "G" else ", TS := %s" % repr(T)
            if chain:
                c("    a%s(Raw := raw%s, FiltT := filt%s);" % (k, k, ts))
                pv = "a%s.Pv, PvBad := a%s.Bad" % (k, k)
            else:
                pv = "(raw%s - 4.0) / 0.16, PvBad := bad" % k
            c("    p%s(Pv := %s, Kp := 2.0, Ti := 60.0, Td := TD, Dir := FALSE, PvLo := 0.0, PvHi := 100.0, SpLo := 0.0,\n"
              "        SpHi := 100.0, SpRate := 0.0, OutLo := 0.0, OutHi := 100.0, BadAct := 0, DevLim := 100.0, OpMode := mode,\n"
              "        OpSp := 50.0, OpOut := 50.0%s);\n    u%s := p%s.Out;" % (k, pv, ts, k, k))
        c("END_IF;")
        c("IF RUNNING THEN\n    y%s := MIN(100.0, MAX(0.0, y%s + 0.02 * (u%s + load - 50.0) * dtT));\nELSE\n    y%s := 50.0;   (* between cases the plant stands at 50 *)\nEND_IF;" % (k, k, k, k))
    c("(* ---- numbers from 20 s, against the plain law of the same kind ---- *)")
    c("IF RUNNING AND (T >= 20.0) THEN")
    for k in LOOPS:
        if k in ("CR", "AR"):
            continue
        r = "CR" if k[0] == "C" else "AR"
        c("    SUM_%s := SUM_%s + ABS(y%s - y%s) * dtT;\n    MAX_%s := MAX(MAX_%s, ABS(y%s - y%s));\n"
          "    OSUM_%s := OSUM_%s + ABS(u%s - u%s) * dtT;\n    OMAX_%s := MAX(OMAX_%s, ABS(u%s - u%s));"
          % (k, k, k, r, k, k, k, r, k, k, k, r, k, k, k, r))
    c("END_IF;")
    c("IF RUNNING THEN\n    DPN := MAX(DPN, ABS(uAP - uAN));\n    DGN := MAX(DGN, ABS(uCG - uCN));\nEND_IF;")
    c("IF wrong <> 0.0 THEN\n    RM_CN := aCN.Pv - yCN;\n    RM_CP := aCP.Pv - yCP;\nEND_IF;")
    c("IF RUNNING AND badOld AND NOT bad THEN\n    IF NOT bcOn THEN\n        bcOn := TRUE;\n    END_IF;\n"
      "    IF aCN.Bad THEN BC_CN := BC_CN + 1; END_IF;\n    IF aCP.Bad THEN BC_CP := BC_CP + 1; END_IF;\nEND_IF;")
    # ParLim rows: TS 31 / 1E-4 / 0.1 given; FiltT 61 / 60; Ti below / at the step less 5 % (TS 0); the same in the task
    c("(* ---- ParLim rows ---- *)")
    c("fbPl1(Pv := 50.0, Ti := 60.0, TS := 31.0, OpMode := 1);\nPL1 := fbPl1.ParLim;")
    c("fbPl2(Pv := 50.0, Ti := 60.0, TS := 0.0001, OpMode := 1);\nPL2 := fbPl2.ParLim;")
    c("fbPl3(Pv := 50.0, Ti := 60.0, TS := %s, OpMode := 1);\nPL3 := fbPl3.ParLim;" % repr(T))
    c("fbPl4(Raw := 12.0, FiltT := 61.0);\nPL4 := fbPl4.ParLim;")
    c("fbPl5(Raw := 12.0, FiltT := 60.0);\nPL5 := fbPl5.ParLim;")
    c("fbPl6(FbLoss := %s, OpMode := 1);\nPL6 := fbPl6.ParLim;" % repr(round(T * 0.9, 4)))
    c("fbPl7(FbLoss := %s, OpMode := 1);\nPL7 := fbPl7.ParLim;" % repr(T))
    c("fbPl8(TravTime := %s, OpMode := 1);\nPL8 := fbPl8.ParLim;" % repr(round(T * 0.9, 4)))
    c("fbPl9(TravTime := %s, OpMode := 1);\nPL9 := fbPl9.ParLim;" % repr(T))
    # delay rows
    for sx, pat in sets:
        if not pat:
            continue
        name, nout = pat
        c("(* ---- delay rows, pattern %s: %d calls left out behind the first call with the cause ---- *)" % (name, nout))
        c("dCall%s := TRUE;\nIF RUNNING AND (CASE_NO = 1) THEN" % sx)
        c("    IF dPhase%s = 0 AND (T >= 30.0) THEN\n        dPhase%s := 1;\n        dT%s := -dtT;   (* the first call with the cause counts 0 *)\n        dSkip%s := -1;\n        PL10_X%s := FALSE;\n%s    END_IF;"
          % ((sx,) * 5 + ("".join("        %s_%s%s := 0.0;\n" % (r, sx, ver) for ver in "PN" for r in DROWS),)))
        c("    IF dPhase%s = 1 THEN\n        IF dSkip%s > 0 THEN\n            dCall%s := FALSE;\n            dSkip%s := dSkip%s - 1;\n"
          "        ELSIF dSkip%s = -1 THEN\n            dSkip%s := %d;   (* this first call with the cause is made *)\n        END_IF;\n"
          "        dT%s := dT%s + dtT;\n    END_IF;" % ((sx,) * 7 + (nout,) + (sx, sx)))
        c("ELSIF NOT RUNNING THEN\n    dPhase%s := 0;\nEND_IF;" % sx)
        c("IF dCall%s THEN\n    fbPm%s(FbLoss := %s, OpMode := 1);\n    IF dPhase%s = 1 THEN\n        PL10_X%s := PL10_X%s OR fbPm%s.ParLim;\n"
          "    ELSIF GO AND NOT RUNNING THEN\n        PL10_X%s := FALSE;\n    END_IF;\nEND_IF;" % (sx, sx, repr(T), sx, sx, sx, sx, sx))
        for ver in ("P", "N"):
            q = sx + ver
            ts = ", TS := %s" % repr(T) if ver == "P" else ""
            cause = "(dPhase%s = 1)" % sx
            c("IF dCall%s THEN" % sx)
            c("    fbDm%s(AutoCmd := %s, RunFb := FALSE, OvlOk := TRUE, OpMode := 2, FbTime := 5.0, OpReset := NOT %s%s);"
              % (q, cause, cause, ts))
            c("    fbDv%s(AutoCmd := %s, ZSC := NOT %s, ZSO := FALSE, OpMode := 2, TravTime := 15.0, OpReset := NOT %s%s);"
              % (q, cause, cause, cause, ts))
            c("    fbDa%s(Raw := SEL(%s, 12.0, 20.0), FiltT := 0.0, LimHH := 95.0, LimH := 80.0, DlyHL := 5.0, DlyHHLL := 2.0%s);"
              % (q, cause, ts))
            c("    fbDp%s(Pv := SEL(%s, 50.0, 80.0), Kp := 0.01, Ti := 10000.0, OpMode := 2, OpOut := 50.0, OpSp := 50.0, SpRate := 0.0,\n"
              "        SpLo := 0.0, SpHi := 100.0, DevLim := 10.0, DevDly := 60.0%s);" % (q, cause, ts))
            c("    fbDt%s(Flow := 1.0, Run := %s, TimeBase := 1.0, OpReset := NOT %s%s);" % (q, cause, cause, ts))
            c("END_IF;")
            c("IF %s THEN" % cause)
            for r, cond in (("D1", "fbDm%s.Fault" % q), ("D5", "fbDv%s.Fault" % q), ("D9", "fbDa%s.HH" % q),
                            ("D10", "fbDa%s.H" % q), ("D12", "fbDp%s.AlmDev" % q)):
                c("    IF %s AND (%s_%s = 0.0) THEN %s_%s := dT%s; END_IF;" % (cond, r, q, r, q, sx))
            c("    TT_%s := fbDt%s.Total;" % (q, q))
            c("END_IF;")
    v_extra = "    dtR : REAL;\n    pvR : REAL;\n    eR : REAL;"
    V.insert(1, v_extra)
    return "\n".join(V) + "\n", "\n".join(C) + "\n"


INOUT = {"LibMotor": (("OpMode", "INT"), ("OpStart", "BOOL"), ("OpStop", "BOOL"), ("OpSvcDone", "BOOL"),
                      ("OpReset", "BOOL"), ("OpAck", "BOOL"), ("CntSet", "BOOL")),
         "LibValve": (("OpMode", "INT"), ("OpOpen", "BOOL"), ("OpClose", "BOOL"), ("OpReset", "BOOL"), ("OpAck", "BOOL")),
         "LibTotal": (("OpReset", "BOOL"), ("OpAck", "BOOL")),
         "LibAnalog": (("OpReset", "BOOL"), ("OpAck", "BOOL")),
         "LibPid": (("OpMode", "INT"), ("OpSp", "REAL"), ("OpOut", "REAL"), ("OpReset", "BOOL"), ("OpAck", "BOOL"))}


def _split(args):
    out, depth, cur = [], 0, ""
    for ch in args:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def wire(var, code):
    """every in-out of every block instance gets a variable <inst>_<pin>: PLCnext wants each in-out wired. A value
    given in the call is assigned to that variable just before the call, in every call"""
    import re
    types = dict(re.findall(r"^\s+(\w+) : (Lib\w+?)(?:Pub)?;", var, re.M))
    decl = []

    def rep(m):
        ind, inst, args = m.group(1), m.group(2), m.group(3)
        if inst not in types:
            return m.group(0)
        pins = INOUT[types[inst]]
        given = {}
        rest = []
        for a in _split(args):
            pin, val = [x.strip() for x in a.split(":=", 1)]
            if pin in dict(pins):
                given[pin] = val
            else:
                rest.append(a)
        pre = "".join("%s%s_%s := %s;\n" % (ind, inst, pin, given[pin]) for pin, _ in pins if pin in given)
        args2 = ", ".join(rest + ["%s := %s_%s" % (pin, inst, pin) for pin, _ in pins])
        return "%s%s%s(%s);" % (pre, ind, inst, args2)

    code = re.sub(r"^([ \t]*)(\w+)\(((?:(?!\);).)*)\);", rep, code, flags=re.M | re.S)
    for inst, typ in types.items():
        for pin, pt in INOUT[typ]:
            decl.append("    %s_%s : %s;" % (inst, pin, pt))
    var = var.replace("END_VAR", "\n".join(decl) + "\nEND_VAR", 1)
    return var, code


def write(dst):
    """the test POUs into dst (a src folder); returns the POU names"""
    names = published_blocks(dst)
    for ms in TASKS:
        d = os.path.join(dst, "CMN%d" % ms)
        os.makedirs(d, exist_ok=True)
        var, code = wire(*program(ms))
        open(os.path.join(d, "Variables.var"), "w").write(var)
        open(os.path.join(d, "Code.st"), "w").write(code)
    return names, ["CMN%d" % ms for ms in TASKS]


def clean(dst):
    for b in PUBS:
        shutil.rmtree(os.path.join(dst, b + "Pub"), ignore_errors=True)
    for ms in TASKS:
        shutil.rmtree(os.path.join(dst, "CMN%d" % ms), ignore_errors=True)


READ = ["DONE", "RUNNING", "T", "DTMIN", "DTMAX", "DPN", "DGN", "RM_CN", "RM_CP", "BC_CN", "BC_CP"] + \
    ["%s_%s" % (a, k) for k in LOOPS if k not in ("CR", "AR") for a in ("SUM", "MAX", "OSUM", "OMAX")] + \
    ["PL%d" % i for i in range(1, 10)]


def delay_names(ms):
    out = []
    for sx in ([""] + (["3"] if ms == 1000 else [])) if ms in PATTERN else []:
        for ver in "PN":
            out += ["%s_%s%s" % (r, sx, ver) for r in DROWS]
        out.append("PL10_X%s" % sx)
    return out


def offline():
    os.environ["STSIM_F32"] = "1"                      # the controller's float type (since bench miss 1, 2026-12-31)
    sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
    import stsim
    assert stsim.F32, "the expectation is made in the controller's float type"
    src = tempfile.mkdtemp(prefix="cmn-")
    for b in os.listdir(os.path.join(HERE, "src")):
        if b.startswith("Lib"):
            shutil.copytree(os.path.join(HERE, "src", b), os.path.join(src, b))
    write(src)
    res = {}
    for ms in TASKS:
        p = stsim.load(src, "CMN%d" % ms)
        stsim.NOW_MS = 0
        for _ in range(50):                            # the blocks run before the first case, as on the controller
            stsim.NOW_MS += ms
            p.run()
        for case in sorted(CASES):
            for td in (0.0, 10.0):
                p.set(CASE_NO=case, TD=td, GO=True)
                n0 = p.v("DONE")
                k = 0
                while p.v("DONE") == n0:
                    stsim.NOW_MS += ms
                    p.run()
                    k += 1
                    if k > int((TEND + 20.0) * 1000 / ms):
                        raise SystemExit("CMN%d case %d did not end" % (ms, case))
                row = {n: p.v(n) for n in READ + (delay_names(ms) if case == 1 else [])}
                # 9 significant digits: far inside every limit, and a 16-digit run reads as a device id to the publication check
                res["%d/%d/%g" % (ms, case, td)] = {n: (float("%.9g" % float(x)) if not isinstance(x, bool) else x)
                                                   for n, x in row.items()}
                for _ in range(7):                     # between cases: READY after five idle calls
                    stsim.NOW_MS += ms
                    p.run()
        print("CMN%d done" % ms, flush=True)
    shutil.rmtree(src, ignore_errors=True)
    json.dump(res, open(os.path.join(HERE, "results", "commonbench-expect.json"), "w"), indent=0, sort_keys=True)
    import commonport
    with open(os.path.join(HERE, "results", "commonbench-expect.txt"), "w") as f:
        f.write(commonport.made_from() + "\n" + table(res))
    print(table(res))


def table(res):
    L = ["Expected on the controller (ST runner, offline, the step of each task exact; level against the plain law of the "
         "same kind from 20 s: added up %*s / largest %):"]
    for key in sorted(res, key=lambda s: tuple(float(x) for x in s.split("/"))):
        ms, case, td = key.split("/")
        r = res[key]
        L.append("  %5s ms case %s (%s) Td %-2s: " % (ms, case, CASES[int(case)], td) +
                 " ".join("%s %.1f/%.2f" % (k, r["SUM_" + k], r["MAX_" + k]) for k in LOOPS if k not in ("CR", "AR")) +
                 " | DPN %.4f DGN %.4f" % (r["DPN"], r["DGN"]) +
                 (" | RM_CN %.2f RM_CP %.2f" % (r["RM_CN"], r["RM_CP"]) if case in ("7", "8") else "") +
                 (" | BC_CN %d BC_CP %d" % (r["BC_CN"], r["BC_CP"]) if case in ("6", "7") else ""))
        if case == "1" and td == "0":
            L.append("        ParLim " + " ".join("PL%d %s" % (i, r["PL%d" % i]) for i in range(1, 10)))
            dn = [n for n in r if (n[:1] in "DT" or n.startswith("PL10")) and "_" in n]
            if dn:
                L.append("        delays (true s from the first call with the cause): " +
                         " ".join("%s %s" % (n, r[n] if isinstance(r[n], bool) else "%.1f" % r[n]) for n in sorted(dn)))
    return "\n".join(L) + "\n"


def jitter(seconds):
    """the call times of the four tasks while idle: J_MIN / J_MAX / J_N over `seconds`; the largest deviation from the
    task, ms, sets the limits of the proof rows and the delay rows (rule in LIMITS_FROM)"""
    import time
    import px
    px.put({"C%d.J_RST" % ms: True for ms in TASKS})
    time.sleep(seconds)
    out = {}
    for ms in TASKS:
        v = px.read(*["C%d.%s" % (ms, n) for n in ("J_MIN", "J_MAX", "J_N")])
        lo, hi, n = (float(v["C%d.%s" % (ms, x)]) for x in ("J_MIN", "J_MAX", "J_N"))
        dev = max(abs(lo * 1000 - ms), abs(hi * 1000 - ms))
        out[ms] = {"min_s": lo, "max_s": hi, "calls": int(n), "dev_ms": dev}
        print("task %4d ms: %d calls in %d s, steps %.3f .. %.3f s, largest deviation %.1f ms"
              % (ms, n, seconds, lo, hi, dev))
    return out


def sig6(o):
    """measured numbers as the record writes them: 6 significant digits (a REAL read back prints 16 digits)"""
    if isinstance(o, float):
        return float("%.6g" % o)
    if isinstance(o, dict):
        return {k: sig6(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sig6(v) for v in o]
    return o


def LIMITS_FROM(jit):
    """the controller changed (not after a miss): the proof rows' 0.05 points were sized for a jitter of 1 ms at the
    0.1 s task; they scale with the measured largest deviation of that task, never below 0.05. A delay row may end one
    call of its task plus the largest measured deviation of that task off its expectation"""
    lim = dict(LIMITS)
    f = max(1.0, jit[100]["dev_ms"] / 1.0)
    lim["proof"] = LIMITS["proof"] * f
    lim["given"] = LIMITS["given"] * f
    lim["delay_dev_ms"] = {ms: jit[ms]["dev_ms"] for ms in jit}
    lim["jitter"] = jit
    return lim


def run(cases, lim=None):
    """on the controller: every case with Td 0 and 10, all four tasks at once; each row against its expectation"""
    import time
    import px
    exp = json.load(open(os.path.join(HERE, "results", "commonbench-expect.json")))
    lim = lim or dict(LIMITS)
    import tests
    b = tests.built()
    out = ["commonbench on the controller, build %s" % (b,),
           "controller: %s" % CONTROLLER]
    if lim is not None and "jitter" in lim:
        out.append("idle call times (120 s), measured before the cases: " + json.dumps(sig6(lim["jitter"])))
        out.append("limits from them (the controller changed, not after a miss): " +
                   json.dumps(sig6({k: v for k, v in lim.items() if k != "jitter"})))
    bad = 0

    def rdall(ms, names):
        p = "C%d." % ms
        v = px.read(*[p + n for n in names])
        return {n: v[p + n] for n in names}

    for case in cases:
        for td in (0.0, 10.0):
            t1 = time.time()
            while not all(str(rdall(ms, ["READY"])["READY"]).lower() == "true" for ms in TASKS):
                time.sleep(2.0)
                if time.time() - t1 > 120.0:
                    raise SystemExit("the programs are not READY after 120 s")
            n0 = {ms: int(float(rdall(ms, ["DONE"])["DONE"])) for ms in TASKS}
            for ms in TASKS:
                px.put({"C%d.CASE_NO" % ms: case, "C%d.TD" % ms: td})
            px.put({"C%d.GO" % ms: True for ms in TASKS})
            t0 = time.time()
            while time.time() - t0 < TEND + 60.0:
                time.sleep(5.0)
                if all(int(float(rdall(ms, ["DONE"])["DONE"])) > n0[ms] for ms in TASKS):
                    break
            else:
                out.append("case %d Td %g: did not end in %d s" % (case, td, TEND + 60))
                bad += 1
                continue
            for ms in TASKS:
                key = "%d/%d/%g" % (ms, case, td)
                e = exp[key]
                names = READ + (delay_names(ms) if case == 1 else [])
                r = rdall(ms, names)
                fails = []
                for k in LOOPS:
                    if k in ("CR", "AR"):
                        continue
                    s, se = float(r["SUM_" + k]), e["SUM_" + k]
                    if abs(s - se) > max(lim["sum_rel"] * abs(se), lim["sum_abs"]):
                        fails.append("SUM_%s %.2f (expected %.2f)" % (k, s, se))
                    m, me = float(r["MAX_" + k]), e["MAX_" + k]
                    if abs(m - me) > lim["peak"]:
                        fails.append("MAX_%s %.3f (expected %.3f)" % (k, m, me))
                if ms == 100 and case == 1:
                    if float(r["DPN"]) > lim["proof"]:
                        fails.append("DPN %.4f (limit %g)" % (float(r["DPN"]), lim["proof"]))
                    if float(r["DGN"]) > lim["given"]:
                        fails.append("DGN %.4f (limit %g)" % (float(r["DGN"]), lim["given"]))
                for n in ("BC_CN", "BC_CP"):
                    if case in (6, 7) and int(float(r[n])) != int(e[n]):
                        fails.append("%s %s (expected %d)" % (n, r[n], e[n]))
                for i in range(1, 10):
                    if str(r["PL%d" % i]).lower() != str(e["PL%d" % i]).lower():
                        fails.append("PL%d %s (expected %s)" % (i, r["PL%d" % i], e["PL%d" % i]))
                for n in (delay_names(ms) if case == 1 else []):
                    if n.startswith("PL10"):
                        if str(r[n]).lower() != str(e[n]).lower():
                            fails.append("%s %s (expected %s)" % (n, r[n], e[n]))
                    elif abs(float(r[n]) - e[n]) > lim["delay"] * ms / 1000.0 + lim.get("delay_dev_ms", {}).get(ms, 0.0) / 1000.0 + 1E-3:
                        fails.append("%s %.2f (expected %.2f)" % (n, float(r[n]), e[n]))
                line = "%s %5d ms case %d Td %-2g: DT %.3f..%.3f s; %s" % (
                    "FAIL" if fails else "ok  ", ms, case, td, float(r["DTMIN"]), float(r["DTMAX"]),
                    "; ".join(fails) if fails else " ".join("%s %.1f/%.2f" % (k, float(r["SUM_" + k]), float(r["MAX_" + k]))
                                                         for k in LOOPS if k not in ("CR", "AR")))
                bad += bool(fails)
                out.append(line)
                print(line, flush=True)
            time.sleep(5.0)
    out.append("commonbench: %d failed" % bad)
    name = os.path.join(HERE, "results", "commonbench-%s.txt" % str(b.get("sources", "build"))[:12].replace(" ", "-"))
    open(name, "w").write("\n".join(out) + "\n")
    print(out[-1], "record", os.path.relpath(name, HERE))
    return bad


def dryrun(cases):
    """the controller driver (run) against the ST runner: REST and the clock faked, the four programs stepped on their
    own tasks; every row must meet its expectation (it is the same program), which proves the driver, not the blocks"""
    import time
    import types
    os.environ["STSIM_F32"] = "1"                      # the controller's float type (since bench miss 1, 2026-12-31)
    sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
    import stsim
    assert stsim.F32, "the expectation is made in the controller's float type"
    src = tempfile.mkdtemp(prefix="cmn-")
    for b in os.listdir(os.path.join(HERE, "src")):
        if b.startswith("Lib"):
            shutil.copytree(os.path.join(HERE, "src", b), os.path.join(src, b))
    write(src)
    progs = {ms: stsim.load(src, "CMN%d" % ms) for ms in TASKS}
    clock = {"ms": 0}
    nxt = {ms: ms for ms in TASKS}

    def step(sec):
        end = clock["ms"] + int(sec * 1000)
        while clock["ms"] < end:
            clock["ms"] += 100
            stsim.NOW_MS = clock["ms"]
            for ms in TASKS:
                if clock["ms"] >= nxt[ms]:
                    nxt[ms] += ms
                    progs[ms].run()
    step(5.0)
    fake = types.ModuleType("px")

    def read(*names):
        return {n: progs[int(n.split(".")[0][1:])].v(n.split(".", 1)[1]) for n in names}

    def put(kv):
        for n, v in kv.items():
            progs[int(n.split(".")[0][1:])].set(**{n.split(".", 1)[1]: v})
    fake.read, fake.put = read, put
    sys.modules["px"] = fake
    tm = types.ModuleType("tests")
    tm.built = lambda: {"sources": "dryrun"}
    sys.modules["tests"] = tm
    time.sleep, time.time = step, (lambda: clock["ms"] / 1000.0)
    try:
        return run(cases)
    finally:
        shutil.rmtree(src, ignore_errors=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["offline"]:
        offline()
    elif sys.argv[1:2] == ["dryrun"]:
        sys.exit(1 if dryrun([int(x) for x in sys.argv[2:]] or sorted(CASES)) else 0)
    elif sys.argv[1:2] == ["jitter"]:
        jitter(float(sys.argv[2]) if sys.argv[2:] else 120.0)
    elif sys.argv[1:2] == ["run"]:
        # the controller changed (bench A -> the virtual PLCnext): idle call times first, the limits from them,
        # both into the record
        jit = jitter(120.0)
        lim = LIMITS_FROM(jit)
        print("limits from the call times:", json.dumps(sig6(lim)))
        sys.exit(1 if run([int(x) for x in sys.argv[2:]] or sorted(CASES), lim) else 0)
    else:
        print(__doc__)
