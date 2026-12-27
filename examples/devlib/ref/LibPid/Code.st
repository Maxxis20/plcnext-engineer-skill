(* LibPid 1.0: positional PID, error in % of the PV span, output 0..100 %.
   Out = Kp x e + I - D, per sample I += Kp x TS / Ti x e, D on the PV filtered with Td / 10.
   Priority: TrkOn (TrkVal) > Forced (bad PV in Auto / Cas, per BadAct) > Man (OpOut) > Cas (SpExt) > Auto (OpSp).
   Bumpless: the first cycle in control sets I = Out - Kp x e (+ D); entering Man starts from the output (OpOut
   follows Out in every other mode, so it holds; a manual output written in the same cycle as Man stands);
   leaving Cas copies Sp to OpSp. Anti-windup by conditional integration. *)

(* ---- number guards: written by guards.py, do not edit by hand ---- *)
(* parameters: a pin that is not a number gets its last good number back and sets ParLim (A4c) *)
zGd := FALSE;
IF (SpExt > -1.1E12) AND (SpExt < 1.1E12) THEN
    zgSpExt := SpExt;
ELSE
    zGd := TRUE;
    IF NOT ((zgSpExt > -1.1E12) AND (zgSpExt < 1.1E12)) THEN
        zgSpExt := 0.0;
    END_IF;
END_IF;
IF (TrkVal > -1.1E12) AND (TrkVal < 1.1E12) THEN
    zgTrkVal := TrkVal;
ELSE
    zGd := TRUE;
    IF NOT ((zgTrkVal > -1.1E12) AND (zgTrkVal < 1.1E12)) THEN
        zgTrkVal := 0.0;
    END_IF;
END_IF;
IF (Kp > -1.1E12) AND (Kp < 1.1E12) THEN
    zgKp := Kp;
ELSE
    zGd := TRUE;
    IF NOT ((zgKp > -1.1E12) AND (zgKp < 1.1E12)) THEN
        zgKp := 2.0;
    END_IF;
END_IF;
IF (Ti > -1.1E12) AND (Ti < 1.1E12) THEN
    zgTi := Ti;
ELSE
    zGd := TRUE;
    IF NOT ((zgTi > -1.1E12) AND (zgTi < 1.1E12)) THEN
        zgTi := 120.0;
    END_IF;
END_IF;
IF (Td > -1.1E12) AND (Td < 1.1E12) THEN
    zgTd := Td;
ELSE
    zGd := TRUE;
    IF NOT ((zgTd > -1.1E12) AND (zgTd < 1.1E12)) THEN
        zgTd := 0.0;
    END_IF;
END_IF;
IF (PvLo > -1.1E12) AND (PvLo < 1.1E12) THEN
    zgPvLo := PvLo;
ELSE
    zGd := TRUE;
    IF NOT ((zgPvLo > -1.1E12) AND (zgPvLo < 1.1E12)) THEN
        zgPvLo := 0.0;
    END_IF;
END_IF;
IF (PvHi > -1.1E12) AND (PvHi < 1.1E12) THEN
    zgPvHi := PvHi;
ELSE
    zGd := TRUE;
    IF NOT ((zgPvHi > -1.1E12) AND (zgPvHi < 1.1E12)) THEN
        zgPvHi := 100.0;
    END_IF;
END_IF;
IF (SpLo > -1.1E12) AND (SpLo < 1.1E12) THEN
    zgSpLo := SpLo;
ELSE
    zGd := TRUE;
    IF NOT ((zgSpLo > -1.1E12) AND (zgSpLo < 1.1E12)) THEN
        zgSpLo := 10.0;
    END_IF;
END_IF;
IF (SpHi > -1.1E12) AND (SpHi < 1.1E12) THEN
    zgSpHi := SpHi;
ELSE
    zGd := TRUE;
    IF NOT ((zgSpHi > -1.1E12) AND (zgSpHi < 1.1E12)) THEN
        zgSpHi := 90.0;
    END_IF;
END_IF;
IF (SpRate > -1.1E12) AND (SpRate < 1.1E12) THEN
    zgSpRate := SpRate;
ELSE
    zGd := TRUE;
    IF NOT ((zgSpRate > -1.1E12) AND (zgSpRate < 1.1E12)) THEN
        zgSpRate := 10.0;
    END_IF;
END_IF;
IF (OutLo > -1.1E12) AND (OutLo < 1.1E12) THEN
    zgOutLo := OutLo;
ELSE
    zGd := TRUE;
    IF NOT ((zgOutLo > -1.1E12) AND (zgOutLo < 1.1E12)) THEN
        zgOutLo := 0.0;
    END_IF;
END_IF;
IF (OutHi > -1.1E12) AND (OutHi < 1.1E12) THEN
    zgOutHi := OutHi;
ELSE
    zGd := TRUE;
    IF NOT ((zgOutHi > -1.1E12) AND (zgOutHi < 1.1E12)) THEN
        zgOutHi := 100.0;
    END_IF;
END_IF;
IF (SafeOut > -1.1E12) AND (SafeOut < 1.1E12) THEN
    zgSafeOut := SafeOut;
ELSE
    zGd := TRUE;
    IF NOT ((zgSafeOut > -1.1E12) AND (zgSafeOut < 1.1E12)) THEN
        zgSafeOut := 0.0;
    END_IF;
END_IF;
IF (DevLim > -3.0E38) AND (DevLim < 3.0E38) THEN
    zgDevLim := DevLim;
ELSE
    zGd := TRUE;
    IF NOT ((zgDevLim > -3.0E38) AND (zgDevLim < 3.0E38)) THEN
        zgDevLim := 10.0;
    END_IF;
END_IF;
IF (DevDly > -1.1E12) AND (DevDly < 1.1E12) THEN
    zgDevDly := DevDly;
ELSE
    zGd := TRUE;
    IF NOT ((zgDevDly > -1.1E12) AND (zgDevDly < 1.1E12)) THEN
        zgDevDly := 60.0;
    END_IF;
END_IF;
IF (TS > 0.0005) AND (TS < 60.0) THEN
    zgTS := TS;
ELSE
    zGd := TRUE;
    IF NOT ((zgTS > 0.0005) AND (zgTS < 60.0)) THEN
        zgTS := 0.1;
    END_IF;
END_IF;
IF (OpSp > -1.1E12) AND (OpSp < 1.1E12) THEN
    zgOpSp := OpSp;
ELSE
    zGd := TRUE;
    IF NOT ((zgOpSp > -1.1E12) AND (zgOpSp < 1.1E12)) THEN
        zgOpSp := 0.0;
    END_IF;
    OpSp := zgOpSp;
END_IF;
ziOpSp := zgOpSp;                (* the checked value: the block works on zgOpSp from here on *)
IF (OpOut > -1.1E12) AND (OpOut < 1.1E12) THEN
    zgOpOut := OpOut;
ELSE
    zGd := TRUE;
    IF NOT ((zgOpOut > -1.1E12) AND (zgOpOut < 1.1E12)) THEN
        zgOpOut := 0.0;
    END_IF;
    OpOut := zgOpOut;
END_IF;
ziOpOut := zgOpOut;                (* the checked value: the block works on zgOpOut from here on *)
(* memory that is not a number (written from outside, or an overflow): thrown away (A4d) *)
IF NOT ((Out > -1.1E12) AND (Out < 1.1E12)) THEN
    Out := 0.0;
    Out := OpOut;                (* the last output (OpOut follows it outside Man) *)
    zPidOld := FALSE;
END_IF;
IF NOT ((Sp > -1.1E12) AND (Sp < 1.1E12)) THEN
    Sp := 0.0;
    IF (zgSpRate > 0.0) AND (PvUsed > -1.1E12) AND (PvUsed < 1.1E12) THEN
        Sp := PvUsed;                (* a ramp goes on from the measurement *)
    ELSIF (zTgt > -1.1E12) AND (zTgt < 1.1E12) THEN
        Sp := zTgt;
    ELSE
        zInit := FALSE;
    END_IF;
    zPidOld := FALSE;
END_IF;
IF NOT ((Err > -1.1E12) AND (Err < 1.1E12)) THEN
    Err := 0.0;
END_IF;
IF NOT ((PvUsed > -1.1E12) AND (PvUsed < 1.1E12)) THEN
    PvUsed := 0.0;
END_IF;
IF NOT ((zSpan > -1.1E12) AND (zSpan < 1.1E12)) THEN
    zSpan := 0.0;
END_IF;
IF NOT ((zTgt > -1.1E12) AND (zTgt < 1.1E12)) THEN
    zTgt := 0.0;
END_IF;
IF NOT ((zStep > -1.1E12) AND (zStep < 1.1E12)) THEN
    zStep := 0.0;
END_IF;
IF NOT ((zX > -1.1E12) AND (zX < 1.1E12)) THEN
    zX := 0.0;
END_IF;
IF NOT ((zXOld > -1.1E12) AND (zXOld < 1.1E12)) THEN
    zXOld := 0.0;
    IF (PvUsed > -1.1E12) AND (PvUsed < 1.1E12) THEN
        zXOld := PvUsed;
    ELSIF (zX > -1.1E12) AND (zX < 1.1E12) THEN
        zXOld := zX;
    ELSE
        zInit := FALSE;
    END_IF;
END_IF;
IF NOT ((zE > -1.1E12) AND (zE < 1.1E12)) THEN
    zE := 0.0;
END_IF;
IF NOT ((zDx > -1.1E12) AND (zDx < 1.1E12)) THEN
    zDx := 0.0;
END_IF;
IF NOT ((zDr > -1.1E12) AND (zDr < 1.1E12)) THEN
    zDr := 0.0;
END_IF;
IF NOT ((zD > -1.1E12) AND (zD < 1.1E12)) THEN
    zD := 0.0;
END_IF;
IF NOT ((zI > -1.1E12) AND (zI < 1.1E12)) THEN
    zI := 0.0;
    zPidOld := FALSE;
END_IF;
IF NOT ((zU > -1.1E12) AND (zU < 1.1E12)) THEN
    zU := 0.0;
END_IF;
IF NOT ((zDevT > -1.1E12) AND (zDevT < 1.1E12)) THEN
    zDevT := 0.0;
END_IF;
IF NOT ((zSimX > -1.1E12) AND (zSimX < 1.1E12)) THEN
    zSimX := 0.0;
END_IF;
IF NOT ((zSpLo > -1.1E12) AND (zSpLo < 1.1E12)) THEN
    zSpLo := 0.0;
END_IF;
IF NOT ((zSpHi > -1.1E12) AND (zSpHi < 1.1E12)) THEN
    zSpHi := 0.0;
END_IF;
IF NOT ((zOutLo > -1.1E12) AND (zOutLo < 1.1E12)) THEN
    zOutLo := 0.0;
END_IF;
IF NOT ((zOutHi > -1.1E12) AND (zOutHi < 1.1E12)) THEN
    zOutHi := 0.0;
END_IF;
(* ---- end of the number guards ---- *)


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
IF zGd THEN ParLim := TRUE; END_IF;   (* guards.py: a parameter that was no number shows *)
zSpan := zgPvHi - zgPvLo;
IF zSpan < 0.001 THEN                (* no span, or upside down: 100 *)
    zSpan := 100.0;
    ParLim := TRUE;
END_IF;
zSpLo := zgSpLo;
zSpHi := zgSpHi;
IF zSpLo > zSpHi THEN                (* set value limits out of order: the PV span *)
    zSpLo := zgPvLo;
    zSpHi := zgPvLo + zSpan;
    ParLim := TRUE;
END_IF;
IF (zgSpRate < 0.0) OR (zgDevLim < 0.0) THEN   (* a negative ramp works as none, a negative deviation limit is always exceeded *)
    ParLim := TRUE;
END_IF;
IF zgKp < 0.0 THEN                   (* a negative gain works, but the direction belongs to Dir: shown *)
    ParLim := TRUE;
END_IF;
zOutLo := zgOutLo;
zOutHi := zgOutHi;
IF zOutLo > zOutHi THEN              (* output limits out of order: 0..100 *)
    zOutLo := 0.0;
    zOutHi := 100.0;
    ParLim := TRUE;
END_IF;

(* ---- mode changes ---- *)
IF OpMode <> zModeOld THEN
    IF (zModeOld = 3) THEN
        zgOpSp := Sp;                  (* leaving Cas: the internal set value takes over where the ramp is *)
    END_IF;
    zModeOld := OpMode;
END_IF;
Mode := OpMode;

(* ---- PV: measured, or in Sim a first-order loop-back of the output (30 s, gain 1, sign so the loop is stable) ---- *)
IF Sim THEN
    zSimX := zSimX + (Out - zSimX) * zgTS / 30.0;
    IF Dir THEN
        zX := zgPvLo + (100.0 - zSimX) * zSpan / 100.0;
    ELSE
        zX := zgPvLo + zSimX * zSpan / 100.0;
    END_IF;
    zBad := FALSE;
ELSE
    zSimX := Out;
    IF (Pv > -1.1E12) AND (Pv < 1.1E12) THEN
        zX := Pv;
        zBad := PvBad;
    ELSE
        zX := zXOld;                 (* a PV that is no number is a bad PV: the last one, and BadAct acts *)
        zBad := TRUE;
    END_IF;
END_IF;
PvUsed := zX;

(* ---- set value: target, limits, ramp ---- *)
IF zgOpSp > zSpHi THEN
    zgOpSp := zSpHi;
END_IF;
IF zgOpSp < zSpLo THEN
    zgOpSp := zSpLo;
END_IF;
IF OpMode = 3 THEN
    zTgt := zgSpExt;
ELSE
    zTgt := zgOpSp;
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
       retained by the caller), not from 0: Auto continues without a step (libcheck.py M7) *)
    Out := LIMIT(zOutLo, zgOpOut, zOutHi);
    zInit := TRUE;
END_IF;
IF zgSpRate > 0.0 THEN
    zStep := zgSpRate / 60.0 * zgTS;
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
IF (zgTd > 0.0) AND (zgTS > 0.0) AND NOT zBad THEN
    zDr := zgKp * zgTd * zDx / zgTS;
    zD := zD + (zDr - zD) * zgTS / (zgTd / 10.0 + zgTS);
ELSE
    zD := 0.0;
END_IF;

(* ---- output by priority ---- *)
Trk := TrkOn;
Forced := zBad AND (OpMode >= 2) AND NOT TrkOn;
zPid := FALSE;
IF TrkOn THEN
    zU := zgTrkVal;
    IF zU > 100.0 THEN zU := 100.0; END_IF;
    IF zU < 0.0 THEN zU := 0.0; END_IF;
ELSIF Forced THEN
    IF BadAct = 1 THEN
        zU := zgSafeOut;
        IF zU > 100.0 THEN zU := 100.0; END_IF;
        IF zU < 0.0 THEN zU := 0.0; END_IF;
    ELSE
        zU := Out;                (* hold *)
    END_IF;
ELSIF OpMode = 1 THEN
    IF zgOpOut > 100.0 THEN zgOpOut := 100.0; END_IF;
    IF zgOpOut < 0.0 THEN zgOpOut := 0.0; END_IF;
    zU := zgOpOut;
ELSE
    zPid := TRUE;
    IF NOT zPidOld THEN
        (* bumpless: entering Auto / Cas, end of tracking, healed PV; from the output as the limits allow it (an output
           below OutLo, e.g. a manual 0 with OutLo 20, sat at OutLo until the integral had climbed up: libcheck M8) *)
        zI := TO_LREAL(LIMIT(zOutLo, Out, zOutHi) - zgKp * zE - zD);
    ELSIF zgTi > 0.0 THEN
        (* anti-windup by the sign of the step Kp * e, not of e: with a negative Kp the step of e > 0 goes down *)
        IF NOT (((Out >= zOutHi - 0.0001) AND (zgKp * zE > 0.0)) OR ((Out <= zOutLo + 0.0001) AND (zgKp * zE < 0.0))) THEN
            (* the integral is an LREAL: in a REAL a small step falls below half a unit of its last place and the
               integral stops short (Kp 1, Ti 900 s, 1 ms cycle, integral near 60: for errors below about 1.7 %) *)
            zI := zI + TO_LREAL(zgKp) * TO_LREAL(zgTS) / TO_LREAL(zgTi) * TO_LREAL(zE);
        END_IF;
    END_IF;
    zU := TO_REAL(TO_LREAL(zgKp * zE) + zI + TO_LREAL(zD));
    IF zU > zOutHi THEN zU := zOutHi; END_IF;
    IF zU < zOutLo THEN zU := zOutLo; END_IF;
END_IF;
zPidOld := zPid;
IF NOT ((zU > -1.1E12) AND (zU < 1.1E12)) THEN
    zU := Out;                       (* an overflow on the way (extreme but valid parameters): the output holds *)
    zPidOld := FALSE;                (* and the integral starts again from it *)
END_IF;
AtLim := zPid AND ((zU >= zOutHi - 0.0001) OR (zU <= zOutLo + 0.0001));
Out := zU;
(* the manual output follows the output whenever Man does not set it (Auto, Cas, tracking also in Man, forced):
   entering Man, and leaving tracking while in Man, happen without a jump *)
IF (OpMode <> 1) OR TrkOn THEN
    zgOpOut := zU;
END_IF;

(* ---- deviation alarm (in control only) ---- *)
IF zPid AND (ABS(zE) > zgDevLim) THEN
    zDevT := zDevT + zgTS;
    IF zDevT >= zgDevDly + zgTS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
        AlmDev := TRUE;
        zDevT := zgDevDly;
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

(* ---- in-out pins back: written by guards.py ---- *)
IF (zgOpSp <> ziOpSp) AND (OpSp = ziOpSp) THEN
    OpSp := zgOpSp;
END_IF;
IF (zgOpOut <> ziOpOut) AND (OpOut = ziOpOut) THEN
    OpOut := zgOpOut;
END_IF;
(* ---- end of the in-out pins ---- *)
