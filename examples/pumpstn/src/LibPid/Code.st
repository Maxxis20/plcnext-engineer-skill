(* LibPid 1.0: positional PID, error in % of the PV span, output 0..100 %.
   Out = Kp x e + I - D, per sample I += Kp x TS / Ti x e, D on the PV filtered with Td / 10.
   Priority: TrkOn (TrkVal) > Forced (bad PV in Auto / Cas, per BadAct) > Man (OpOut) > Cas (SpExt) > Auto (OpSp).
   Bumpless: the first cycle in control sets I = Out - Kp x e (+ D); entering Man starts from the output (OpOut
   follows Out in every other mode, so it holds; a manual output written in the same cycle as Man stands);
   leaving Cas copies Sp to OpSp. Anti-windup by conditional integration.
   Start from three good values: a call that starts the PID part (first call after a start,
   Man to Auto, end of tracking) takes its error from the middle one of the PV of this call and of the two calls
   before, all three good and in a row, and waits (output stands, Status bit 4) until there are three; a bad PV
   good again begins at once from that PV (no wait: LibAnalog in front covers it; LibPid alone has no cover against
   one wrong first reading after a fault, as published); an output held on a bad PV (BadAct 0) is the middle one of the last three outputs. After a pause in the
   calls (real time, not TS) the kept values are forgotten. *)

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
(* buttons and the mode (in-outs): read ONCE; the block works on zg<pin>, and a button is cleared at the end only if it was seen: a press written inside the call stays for the next one *)
zgOpMode := OpMode;
ziOpMode := zgOpMode;
zgOpReset := OpReset;
ziOpReset := zgOpReset;
zgOpAck := OpAck;
ziOpAck := zgOpAck;
(* memory that is not a number (written from outside, or an overflow): thrown away (A4d); a delay sum below 0 too: it would hold its alarm or trip back for years (guardcheck G23) *)
IF NOT ((Out > -1.1E12) AND (Out < 1.1E12)) THEN
    Out := 0.0;
    Out := OpOut;                (* the last output (OpOut follows it outside Man) *)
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
IF NOT ((zSpRLo > -1.1E12) AND (zSpRLo < 1.1E12)) THEN
    zSpRLo := 0.0;
END_IF;
IF NOT ((zSpRHi > -1.1E12) AND (zSpRHi < 1.1E12)) THEN
    zSpRHi := 0.0;
END_IF;
IF NOT ((zI3 > -1.1E12) AND (zI3 < 1.1E12)) THEN
    zI3 := 0.0;
    IF (zI > -1.1E12) AND (zI < 1.1E12) THEN
        zI3 := zI;
    ELSIF (zI2 > -1.1E12) AND (zI2 < 1.1E12) THEN
        zI3 := zI2;
    ELSE
        zPidOld := FALSE;
    END_IF;
END_IF;
IF NOT ((zIa > -1.1E12) AND (zIa < 1.1E12)) THEN
    zIa := 0.0;
END_IF;
IF NOT ((zIb > -1.1E12) AND (zIb < 1.1E12)) THEN
    zIb := 0.0;
END_IF;
IF NOT ((zIc > -1.1E12) AND (zIc < 1.1E12)) THEN
    zIc := 0.0;
END_IF;
IF NOT ((zI2 > -1.1E12) AND (zI2 < 1.1E12)) THEN
    zI2 := 0.0;
    IF (zI > -1.1E12) AND (zI < 1.1E12) THEN
        zI2 := zI;
    ELSIF (zI3 > -1.1E12) AND (zI3 < 1.1E12) THEN
        zI2 := zI3;
    ELSE
        zPidOld := FALSE;
    END_IF;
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
    IF (zI2 > -1.1E12) AND (zI2 < 1.1E12) THEN
        zI := zI2;
    ELSIF (zI3 > -1.1E12) AND (zI3 < 1.1E12) THEN
        zI := zI3;
    ELSE
        zPidOld := FALSE;
    END_IF;
END_IF;
IF NOT ((zU > -1.1E12) AND (zU < 1.1E12)) THEN
    zU := 0.0;
END_IF;
IF NOT ((zDevT > -0.000001) AND (zDevT < 1.1E12)) THEN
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
IF NOT ((zP1 > -1.1E12) AND (zP1 < 1.1E12)) THEN
    zP1 := 0.0;
    zPN := 0;
END_IF;
IF NOT ((zP2 > -1.1E12) AND (zP2 < 1.1E12)) THEN
    zP2 := 0.0;
    zPN := 0;
END_IF;
IF NOT ((zO1 > -1.1E12) AND (zO1 < 1.1E12)) THEN
    zO1 := 0.0;
    zON := 0;
END_IF;
IF NOT ((zO2 > -1.1E12) AND (zO2 < 1.1E12)) THEN
    zO2 := 0.0;
    zON := 0;
END_IF;
IF NOT ((zXe > -1.1E12) AND (zXe < 1.1E12)) THEN
    zXe := 0.0;
END_IF;
IF NOT ((zLast > -1.1E12) AND (zLast < 1.1E12)) THEN
    zLast := 0.0;
END_IF;
IF NOT ((zDtS > -1.1E12) AND (zDtS < 1.1E12)) THEN
    zDtS := 0.0;
END_IF;
IF NOT ((zIv1 > -1.1E12) AND (zIv1 < 1.1E12)) THEN
    zIv1 := 0.0;
END_IF;
IF NOT ((zIv2 > -1.1E12) AND (zIv2 < 1.1E12)) THEN
    zIv2 := 0.0;
END_IF;
IF NOT ((zIv3 > -1.1E12) AND (zIv3 < 1.1E12)) THEN
    zIv3 := 0.0;
END_IF;
IF NOT ((zUsu > -1.1E12) AND (zUsu < 1.1E12)) THEN
    zUsu := 0.0;
END_IF;
(* ---- end of the number guards ---- *)
(* the counts of the kept values: outside 0..2 (written) nothing is kept *)
IF (zPN < 0) OR (zPN > 2) THEN
    zPN := 0;
END_IF;
IF (zON < 0) OR (zON > 2) THEN
    zON := 0;
END_IF;

(* ---- a pause in the calls, from the real time (a TON, not TS): more than 1 s AND more than three times the usual
   step, the LONGEST of the last three intervals (TS until three are measured). Uneven calls are no pause (1.9 s /
   0.1 s in turn; a late call of up to 1 s); a task of any length is no pause in every call. A pause shortly after a
   pause (within three calls) is not seen: stated. Not while the block waits for three good values ---- *)
zTon(IN := TRUE, PT := T#20D);
zEt := zTon.ET;
zDtS := TO_REAL(TO_DINT(MAX(zEt - zEtOld, zEt - zEtOl2))) * 0.001;   (* the longer of the two copies *)
zUsu := MAX(zIv1, MAX(zIv2, zIv3));
IF NOT ((zIv1 > 0.0) AND (zIv2 > 0.0) AND (zIv3 > 0.0)) THEN
    zUsu := zgTS;                    (* three intervals not measured yet (after a start): TS stands in *)
END_IF;
zGap := zInit AND (zDtS > 1.0) AND (zDtS > 3.0 * zUsu);
IF zInit THEN
    zIv3 := zIv2;                    (* every interval goes in, a pause too: a task that really got slower is no pause for good *)
    zIv2 := zIv1;
    zIv1 := zDtS;
END_IF;
IF zEt > T#10D THEN                  (* the timer starts again long before its end *)
    zTon(IN := FALSE, PT := T#20D);
    zTon(IN := TRUE, PT := T#20D);
    zEt := zTon.ET;
END_IF;
zEtOld := zEt;
zEtOl2 := zEt;
IF zGap AND NOT (zWaitOld AND zWaitOl2) THEN
    zPN := 0;                        (* the values kept from before the pause *)
    zON := 0;
END_IF;


IF zgOpAck OR zgOpReset THEN             (* a reset only acknowledges here: nothing is latched *)
    Unack := FALSE;
    zgOpAck := FALSE;
    zgOpReset := FALSE;
END_IF;
IF (zgOpMode < 1) OR (zgOpMode > 3) THEN
    zgOpMode := 1;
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
IF zgOpMode <> zModeOld THEN
    IF (zModeOld = 3) THEN
        zgOpSp := Sp;                  (* leaving Cas: the internal set value takes over where the ramp is *)
    END_IF;
    zModeOld := zgOpMode;
END_IF;
Mode := zgOpMode;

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
IF Sim <> zSimOld THEN
    zPN := 0;                        (* the kept values are of the other source (Sim on or off) *)
END_IF;
zSimOld := Sim;
IF zGap THEN
    zXOld := zX;                     (* after a pause the D part does not see the whole way of the PV as one step *)
END_IF;

(* ---- set value: target, limits, ramp ---- *)
IF zgOpSp > zSpHi THEN
    zgOpSp := zSpHi;
END_IF;
IF zgOpSp < zSpLo THEN
    zgOpSp := zSpLo;
END_IF;
IF zgOpMode = 3 THEN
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
    zPN := 0;                        (* the first call: nothing kept from before *)
    zON := 0;
    (* first call after a start: the output goes on from the last one (OpOut follows Out outside Man and is
       retained by the caller), not from 0: Auto continues without a step (libcheck.py M7) *)
    Out := LIMIT(zOutLo, zgOpOut, zOutHi);
    zInit := TRUE;
END_IF;
(* the ramped set value has the range of its function: a finite 1E11 written into it ramped down for years. Its
   range is the measuring span (and SpLo..SpHi where they reach beyond it). Outside it Sp starts again as a
   thrown-away one: a ramp from the measurement, else the target; the integral bumplessly (guardcheck G21, G22).
   Inside the span but outside SpLo..SpHi (the operator tightened the limits below the running set value) the ramp
   below carries it to the new limit at SpRate: no jump to the measurement, no bump of the loop *)
zSpRLo := zgPvLo;
zSpRHi := zgPvLo + zSpan;
IF zSpLo < zSpRLo THEN zSpRLo := zSpLo; END_IF;
IF zSpHi > zSpRHi THEN zSpRHi := zSpHi; END_IF;
IF (Sp > zSpRHi) OR (Sp < zSpRLo) THEN
    IF (zgSpRate > 0.0) AND (PvUsed > -1.1E12) AND (PvUsed < 1.1E12) THEN
        Sp := LIMIT(zSpLo, PvUsed, zSpHi);
    ELSE
        Sp := zTgt;
    END_IF;
    zPidOld := FALSE;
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

(* ---- the start of the PID part: from the middle one of three good PVs in a row, or wait for them ---- *)
IF NOT zBad AND (zBadR AND zBadR2) THEN
    zP1 := zX;                       (* the first good PV after a fault: begin at once, no wait (LibAnalog already
                                        gave the middle value and the late Bad); waiting cost up to 10 % more
                                        deviation and up to 1 of peak after a fault in a 1 s task (startcheck.py V6) *)
    zP2 := zX;
    zPN := 2;
END_IF;
zBadR := zBad;
zBadR2 := zBad;
zBegin := (zgOpMode >= 2) AND NOT TrkOn AND NOT zBad AND NOT zPidOld;
zWait := zBegin AND (zPN < 2);
zXe := zX;
IF zBegin AND NOT zWait THEN
    zXe := MAX(MIN(zX, zP1), MIN(MAX(zX, zP1), zP2));
END_IF;
zWaitOld := zWait;
zWaitOl2 := zWait;
IF zBad THEN
    zPN := 0;                        (* a bad or replaced PV breaks the row *)
ELSE
    zP2 := zP1;
    zP1 := zX;
    IF zPN < 2 THEN
        zPN := zPN + 1;
    END_IF;
END_IF;

(* ---- error and derivative on the PV ---- *)
IF Dir THEN
    zE := (zXe - Sp) / zSpan * 100.0;
    zDx := (zXe - zXOld) / zSpan * 100.0;
ELSE
    zE := (Sp - zXe) / zSpan * 100.0;
    zDx := (zXOld - zXe) / zSpan * 100.0;
END_IF;
zXOld := zXe;
Err := zE;
IF (zgTd > 0.0) AND (zgTS > 0.0) AND NOT zBad THEN
    zDr := zgKp * zgTd * zDx / zgTS;
    zD := zD + (zDr - zD) * zgTS / (zgTd / 10.0 + zgTS);
ELSE
    zD := 0.0;
END_IF;

(* ---- output by priority ---- *)
Trk := TrkOn;
Forced := zBad AND (zgOpMode >= 2) AND NOT TrkOn;
zPid := FALSE;
zLast := Out;
IF TrkOn THEN
    zU := zgTrkVal;
    IF zU > 100.0 THEN zU := 100.0; END_IF;
    IF zU < 0.0 THEN zU := 0.0; END_IF;
ELSIF Forced THEN
    IF BadAct = 1 THEN
        zU := zgSafeOut;
        IF zU > 100.0 THEN zU := 100.0; END_IF;
        IF zU < 0.0 THEN zU := 0.0; END_IF;
    ELSIF zPidOld AND (zON = 2) THEN
        (* hold: the middle one of the last three outputs. The last PV before a sensor fails is often wild, and the
           output of that one call would stand for the whole fault *)
        zU := MAX(MIN(Out, zO1), MIN(MAX(Out, zO1), zO2));
    ELSE
        zU := Out;                (* hold *)
    END_IF;
ELSIF zgOpMode = 1 THEN
    IF zgOpOut > 100.0 THEN zgOpOut := 100.0; END_IF;
    IF zgOpOut < 0.0 THEN zgOpOut := 0.0; END_IF;
    zU := zgOpOut;
ELSIF zWait THEN
    zU := Out;                       (* two calls at most, unless the PV is bad again *)
ELSE
    zPid := TRUE;
    (* a written integral: the block keeps the integral three
       times and writes all three last in every call; here each copy is read ONCE and two that agree win: a write
       into one copy (a 1E11 held the output at a limit for years) is undone without a trace. Only when no two agree
       is the integral worked out again from the last output. NO limit worked out from P or P + D of one call (it
       pulled the integral in on one bad sample: libcheck M13, side by side with the plain law), and no working back
       from the output while one copy still holds: at an output limit Out - P - D is up to 100 % wrong (M15) *)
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
           below OutLo, e.g. a manual 0 with OutLo 20, sat at OutLo until the integral had climbed up: libcheck M8).
           Coming from an output that did not hold D (Man, tracking, a held output) D starts at 0 here and the integral
           takes Out - P: the filter runs in every mode, so a jump of the measurement shortly before held a
           kick in D; an integral worked out from Out - P - D cancelled it and kept it when D had died away: the output
           wrong by the kick (up to 100 %, Td 10) for the time of Ti (libcheck M14). After a written integral in Auto the
           last output holds D: there D runs on and the integral takes Out - P - D *)
        IF NOT zDin THEN
            zD := 0.0;
        END_IF;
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
zI2 := zI;                           (* the second and third copy, written last: the vote at the head of the next call *)
zI3 := zI;
zPidOld := zPid;
IF NOT ((zU > -1.1E12) AND (zU < 1.1E12)) THEN
    zU := Out;                       (* an overflow on the way (extreme but valid parameters): the output holds *)
    zPidOld := FALSE;                (* and the integral starts again from it *)
END_IF;
AtLim := zPid AND ((zU >= zOutHi - 0.0001) OR (zU <= zOutLo + 0.0001));
Out := zU;
zO2 := zO1;                          (* the outputs of the calls before: Out of this call is the third *)
zO1 := zLast;
IF zON < 2 THEN
    zON := zON + 1;
END_IF;
(* the manual output follows the output whenever Man does not set it (Auto, Cas, tracking also in Man, forced):
   entering Man, and leaving tracking while in Man, happen without a jump *)
IF (zgOpMode <> 1) OR TrkOn THEN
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
IF zWait THEN Status := Status + 16; END_IF;
IF zgOpMode = 1 THEN Status := Status + 8; END_IF;
IF Sim THEN Status := Status + 32; END_IF;
IF Unack THEN Status := Status + 64; END_IF;
IF TrkOn THEN Status := Status + 256; END_IF;
IF zgOpMode = 3 THEN Status := Status + 512; END_IF;
IF ParLim THEN Status := Status + 1024; END_IF;

(* ---- in-out pins back: written by guards.py ---- *)
IF (zgOpMode <> ziOpMode) AND (OpMode = ziOpMode) THEN
    OpMode := zgOpMode;
END_IF;
IF (zgOpSp <> ziOpSp) AND (OpSp = ziOpSp) THEN
    OpSp := zgOpSp;
END_IF;
IF (zgOpOut <> ziOpOut) AND (OpOut = ziOpOut) THEN
    OpOut := zgOpOut;
END_IF;
IF (zgOpReset <> ziOpReset) AND (OpReset = ziOpReset) THEN
    OpReset := zgOpReset;
END_IF;
IF (zgOpAck <> ziOpAck) AND (OpAck = ziOpAck) THEN
    OpAck := zgOpAck;
END_IF;
(* ---- end of the in-out pins ---- *)
