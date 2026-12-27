(* LibPid 1.0: positional PID, error in % of the PV span, output 0..100 %.
   Out = Kp x e + I - D, per sample I += Kp x TS / Ti x e, D on the PV filtered with Td / 10.
   Priority: TrkOn (TrkVal) > Forced (bad PV in Auto / Cas, per BadAct) > Man (OpOut) > Cas (SpExt) > Auto (OpSp).
   Bumpless: the first cycle in control sets I = Out - Kp x e (+ D); entering Man copies Out to OpOut;
   leaving Cas copies Sp to OpSp. Anti-windup by conditional integration. *)

IF OpAck OR OpReset THEN             (* a reset only acknowledges here: nothing is latched *)
    Unack := FALSE;
    OpAck := FALSE;
    OpReset := FALSE;
END_IF;
IF (OpMode < 1) OR (OpMode > 3) THEN
    OpMode := 1;
END_IF;
(* ---- parameters the block can work with: limited and shown (ParLim) ---- *)
ParLim := FALSE;
zSpan := PvHi - PvLo;
IF zSpan < 0.001 THEN                (* no span, or upside down: 100 *)
    zSpan := 100.0;
    ParLim := TRUE;
END_IF;
zSpLo := SpLo;
zSpHi := SpHi;
IF zSpLo > zSpHi THEN                (* set value limits out of order: the PV span *)
    zSpLo := PvLo;
    zSpHi := PvLo + zSpan;
    ParLim := TRUE;
END_IF;
IF (SpRate < 0.0) OR (DevLim < 0.0) THEN   (* a negative ramp works as none, a negative deviation limit is always exceeded *)
    ParLim := TRUE;
END_IF;
IF Kp < 0.0 THEN                     (* a negative gain works, but the direction belongs to Dir: shown *)
    ParLim := TRUE;
END_IF;
zOutLo := OutLo;
zOutHi := OutHi;
IF zOutLo > zOutHi THEN              (* output limits out of order: 0..100 *)
    zOutLo := 0.0;
    zOutHi := 100.0;
    ParLim := TRUE;
END_IF;

(* the last output, if it is no number (only a client that reaches block memory can write it; this example
   publishes none): the last good one, which OpOut holds outside Man. The integral stays as it is: the anti-windup reads Out, and a NaN makes >= TRUE on PLCnext *)
IF NOT ((Out > -1.1E12) AND (Out < 1.1E12)) THEN
    Out := OpOut;
END_IF;
(* a copy of the integral that is no number, infinite or beyond the band has no vote:
   it takes a copy that is a number, so two good copies still win and one good copy alone is kept; two equal
   infinities would otherwise agree and win. Only when none is left does the integral start again from the output.
   In the order zI3, zI2, zI: when all three are spoiled the first sets zPidOld FALSE before the others take its 0 *)
IF NOT ((zI3 > -1.1E12) AND (zI3 < 1.1E12)) THEN
    IF (zI > -1.1E12) AND (zI < 1.1E12) THEN
        zI3 := zI;
    ELSIF (zI2 > -1.1E12) AND (zI2 < 1.1E12) THEN
        zI3 := zI2;
    ELSE
        zI3 := 0.0;
        zPidOld := FALSE;
    END_IF;
END_IF;
IF NOT ((zI2 > -1.1E12) AND (zI2 < 1.1E12)) THEN
    IF (zI > -1.1E12) AND (zI < 1.1E12) THEN
        zI2 := zI;
    ELSIF (zI3 > -1.1E12) AND (zI3 < 1.1E12) THEN
        zI2 := zI3;
    ELSE
        zI2 := 0.0;
        zPidOld := FALSE;
    END_IF;
END_IF;
IF NOT ((zI > -1.1E12) AND (zI < 1.1E12)) THEN
    IF (zI2 > -1.1E12) AND (zI2 < 1.1E12) THEN
        zI := zI2;
    ELSIF (zI3 > -1.1E12) AND (zI3 < 1.1E12) THEN
        zI := zI3;
    ELSE
        zI := 0.0;
        zPidOld := FALSE;
    END_IF;
END_IF;

(* ---- mode changes ---- *)
IF OpMode <> zModeOld THEN
    IF (zModeOld = 3) THEN
        OpSp := Sp;                  (* leaving Cas: the internal set value takes over where the ramp is *)
    END_IF;
    IF (OpMode = 1) AND (zModeOld >= 0) THEN
        OpOut := Out;             (* entering Man: hold the output *)
    END_IF;
    zModeOld := OpMode;
END_IF;
Mode := OpMode;

(* ---- PV: measured, or in Sim a first-order loop-back of the output (30 s, gain 1, sign so the loop is stable) ---- *)
IF Sim THEN
    zSimX := zSimX + (Out - zSimX) * TS / 30.0;
    IF Dir THEN
        zX := PvLo + (100.0 - zSimX) * zSpan / 100.0;
    ELSE
        zX := PvLo + zSimX * zSpan / 100.0;
    END_IF;
    zBad := FALSE;
ELSE
    zSimX := Out;
    zX := Pv;
    zBad := PvBad;
END_IF;
PvUsed := zX;

(* ---- set value: target, limits, ramp ---- *)
IF OpSp > zSpHi THEN
    OpSp := zSpHi;
END_IF;
IF OpSp < zSpLo THEN
    OpSp := zSpLo;
END_IF;
IF OpMode = 3 THEN
    zTgt := SpExt;
ELSE
    zTgt := OpSp;
END_IF;
IF zTgt > zSpHi THEN
    zTgt := zSpHi;
END_IF;
IF zTgt < zSpLo THEN
    zTgt := zSpLo;
END_IF;
IF NOT zInit THEN
    Sp := zTgt;
    zXOld := zX;
    (* first call after a start: the output goes on from the last one (OpOut follows Out outside Man and is
       retained by the caller), not from 0: Auto continues without a step (../devlib/libcheck.py M7) *)
    Out := LIMIT(zOutLo, OpOut, zOutHi);
    zInit := TRUE;
END_IF;
(* the ramped set value has the range of its function (a finite 1E11 ramped down for years): the measuring span,
   SpLo..SpHi included. Outside it Sp starts again from the measurement (ramp), else the target; the integral
   bumplessly (../devlib/guardcheck.py G21, G22). Inside the span but outside SpLo..SpHi (limits tightened below the
   running set value) the ramp carries it to the new limit: no jump to the measurement *)
zSpRLo := PvLo;
zSpRHi := PvLo + zSpan;
IF zSpLo < zSpRLo THEN zSpRLo := zSpLo; END_IF;
IF zSpHi > zSpRHi THEN zSpRHi := zSpHi; END_IF;
IF (Sp > zSpRHi) OR (Sp < zSpRLo) THEN
    IF SpRate > 0.0 THEN
        Sp := LIMIT(zSpLo, PvUsed, zSpHi);
    ELSE
        Sp := zTgt;
    END_IF;
    zPidOld := FALSE;
END_IF;
IF SpRate > 0.0 THEN
    zStep := SpRate / 60.0 * TS;
    IF Sp < zTgt - zStep THEN
        Sp := Sp + zStep;
    ELSIF Sp > zTgt + zStep THEN
        Sp := Sp - zStep;
    ELSE
        Sp := zTgt;
    END_IF;
ELSE
    Sp := zTgt;
END_IF;

(* ---- error and derivative on the PV ---- *)
IF Dir THEN
    zE := (zX - Sp) / zSpan * 100.0;
    zDx := (zX - zXOld) / zSpan * 100.0;
ELSE
    zE := (Sp - zX) / zSpan * 100.0;
    zDx := (zXOld - zX) / zSpan * 100.0;
END_IF;
zXOld := zX;
Err := zE;
IF (Td > 0.0) AND (TS > 0.0) AND NOT zBad THEN
    zDr := Kp * Td * zDx / TS;
    zD := zD + (zDr - zD) * TS / (Td / 10.0 + TS);
ELSE
    zD := 0.0;
END_IF;

(* ---- output by priority ---- *)
Trk := TrkOn;
Forced := zBad AND (OpMode >= 2) AND NOT TrkOn;
zPid := FALSE;
IF TrkOn THEN
    zU := TrkVal;
    IF zU > 100.0 THEN zU := 100.0; END_IF;
    IF zU < 0.0 THEN zU := 0.0; END_IF;
ELSIF Forced THEN
    IF BadAct = 1 THEN
        zU := SafeOut;
        IF zU > 100.0 THEN zU := 100.0; END_IF;
        IF zU < 0.0 THEN zU := 0.0; END_IF;
    ELSE
        zU := Out;                (* hold *)
    END_IF;
ELSIF OpMode = 1 THEN
    IF OpOut > 100.0 THEN OpOut := 100.0; END_IF;
    IF OpOut < 0.0 THEN OpOut := 0.0; END_IF;
    zU := OpOut;
ELSE
    zPid := TRUE;
    (* a written integral: three copies, each read once here, two that agree win; only when no
       two agree is it worked out again from the last output. NO limit worked out from P or P + D of one call, no
       working back from the output while a copy holds (at a limit up to 100 % wrong): ../devlib/libcheck.py M13, M15 *)
    zDin := zPidOld;                 (* the last output came from P + I + D *)
    zIa := zI;
    zIb := zI2;
    zIc := zI3;
    IF (zIa = zIb) OR (zIa = zIc) THEN
        zI := zIa;
    ELSIF zIb = zIc THEN
        zI := zIb;
    ELSE
        zPidOld := FALSE;
    END_IF;
    IF NOT zPidOld THEN
        (* bumpless: entering Auto / Cas, end of tracking, healed PV; from the output as the limits allow it (an output
           below OutLo sat at OutLo until the integral had climbed up: ../devlib/libcheck.py M8). From an output that
           held no D (Man, tracking, held) D starts at 0 and the integral takes Out - P (a jump shortly
           before left a kick in D that the integral kept: ../devlib/libcheck.py M14) *)
        IF NOT zDin THEN
            zD := 0.0;
        END_IF;
        zI := LIMIT(zOutLo, Out, zOutHi) - Kp * zE - zD;
    ELSIF Ti > 0.0 THEN
        (* anti-windup by the sign of the step Kp * e, not of e: with a negative Kp the step of e > 0 goes down *)
        IF NOT (((Out >= zOutHi - 0.0001) AND (Kp * zE > 0.0)) OR ((Out <= zOutLo + 0.0001) AND (Kp * zE < 0.0))) THEN
            zI := zI + Kp * TS / Ti * zE;
        END_IF;
    END_IF;
    zU := Kp * zE + zI + zD;
    IF zU > zOutHi THEN zU := zOutHi; END_IF;
    IF zU < zOutLo THEN zU := zOutLo; END_IF;
END_IF;
zI2 := zI;                           (* the second and third copy, written last: the vote *)
zI3 := zI;
zPidOld := zPid;
AtLim := zPid AND ((zU >= zOutHi - 0.0001) OR (zU <= zOutLo + 0.0001));
Out := zU;
(* the manual output follows the output whenever Man does not set it (Auto, Cas, tracking also in Man, forced):
   entering Man, and leaving tracking while in Man, happen without a jump *)
IF (OpMode <> 1) OR TrkOn THEN
    OpOut := zU;
END_IF;

(* ---- deviation alarm (in control only) ---- *)
IF zPid AND (ABS(zE) > DevLim) THEN
    zDevT := zDevT + TS;
    IF zDevT >= DevDly + TS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
        AlmDev := TRUE;
        zDevT := DevDly;
    END_IF;
ELSE
    zDevT := 0.0;
    AlmDev := FALSE;
END_IF;
IF AlmDev AND NOT zDevOld THEN
    Unack := TRUE;
END_IF;
zDevOld := AlmDev;

Status := 0;
IF zBad THEN Status := Status + 2; END_IF;
IF Forced THEN Status := Status + 4; END_IF;
IF OpMode = 1 THEN Status := Status + 8; END_IF;
IF Sim THEN Status := Status + 32; END_IF;
IF Unack THEN Status := Status + 64; END_IF;
IF TrkOn THEN Status := Status + 256; END_IF;
IF OpMode = 3 THEN Status := Status + 512; END_IF;
IF ParLim THEN Status := Status + 1024; END_IF;
