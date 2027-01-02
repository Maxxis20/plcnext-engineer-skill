(* LibPid 2.1.0 (common form of 2026-12-31; TS 0 = the true time, see steps.py): positional PID, error in % of the PV span, output 0..100 %.
   Out = Kp x e + I - D, per sample I += Kp x TS / Ti x e, D on the PV filtered with Td / 10.
   Priority: TrkOn (TrkVal) > Forced (bad PV in Auto / Cas, per BadAct) > Man (OpOut) > Cas (SpExt) > Auto (OpSp).
   Bumpless: the first cycle in control sets I = Out - Kp x e (+ D); entering Man starts from the output (OpOut
   follows Out in every other mode, so it holds; a manual output written in the same cycle as Man stands);
   leaving Cas copies Sp to OpSp. Anti-windup by conditional integration.
   Start from three good values: a call that starts the PID part (first call after a start,
   Man to Auto, end of tracking) takes its error from the middle one of the PV of this call and of the two calls
   before, all three good and in a row, and waits (output stands, Status bit 4) until there are three; after a
   sensor fault it begins at once from the first good PV (a; LibAnalog's raw middle in front covers one wrong
   reading, LibPid alone has no cover). An output held on a bad PV (BadAct 0) is the middle one of the last three
   outputs. After a pause in the calls (steps.py: zCGap) the kept values are forgotten. After a pause and after a
   fault D stands still for two good calls; the third starts from the middle one of the three (e).
   Behind a sensor fault (2.1.0, L5): the output begins where it stands, without a jump, and the MISSED P action,
   Kp x (error now - error when the fault came) cut to between 0 and Kp x error now, comes in with tau = Ti / 10
   (5..10 s); over a pause in the calls too. Not after Manual or tracking in the fault, a start into a fault or Sim
   switched. *)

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
IF (TS > -0.000001) AND (TS < 1.1E12) THEN
    zgTS := TS;
ELSE
    zGd := TRUE;
    IF NOT ((zgTS > -0.000001) AND (zgTS < 1.1E12)) THEN
        zgTS := 0.0;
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
IF NOT ((zP3 > -1.1E12) AND (zP3 < 1.1E12)) THEN
    zP3 := 0.0;
END_IF;
IF NOT ((zEf > -1.1E12) AND (zEf < 1.1E12)) THEN
    zEf := 0.0;
END_IF;
IF NOT ((zEf2 > -1.1E12) AND (zEf2 < 1.1E12)) THEN
    zEf2 := 0.0;
END_IF;
IF NOT ((zEf3 > -1.1E12) AND (zEf3 < 1.1E12)) THEN
    zEf3 := 0.0;
END_IF;
IF NOT ((zEfK > -1.1E12) AND (zEfK < 1.1E12)) THEN
    zEfK := 0.0;
END_IF;
IF NOT ((zMiss > -1.1E12) AND (zMiss < 1.1E12)) THEN
    zMiss := 0.0;
END_IF;
IF NOT ((zMiss2 > -1.1E12) AND (zMiss2 < 1.1E12)) THEN
    zMiss2 := 0.0;
END_IF;
IF NOT ((zMiss3 > -1.1E12) AND (zMiss3 < 1.1E12)) THEN
    zMiss3 := 0.0;
END_IF;
IF NOT ((zMissK > -1.1E12) AND (zMissK < 1.1E12)) THEN
    zMissK := 0.0;
END_IF;
IF NOT ((zTau > -1.1E12) AND (zTau < 1.1E12)) THEN
    zTau := 0.0;
END_IF;
IF NOT ((zEg > -1.1E12) AND (zEg < 1.1E12)) THEN
    zEg := 0.0;
END_IF;
IF NOT ((zPm > -1.1E12) AND (zPm < 1.1E12)) THEN
    zPm := 0.0;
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
IF NOT ((zN1 > -1.1E12) AND (zN1 < 1.1E12)) THEN
    zN1 := 0.0;
    zNw := 0;
END_IF;
IF NOT ((zN2 > -1.1E12) AND (zN2 < 1.1E12)) THEN
    zN2 := 0.0;
    zNw := 0;
END_IF;
IF NOT ((zCDt > -1.1E12) AND (zCDt < 1.1E12)) THEN
    zCDt := 0.0;
END_IF;
IF NOT ((zCIv1 > -1.1E12) AND (zCIv1 < 1.1E12)) THEN
    zCIv1 := 0.0;
END_IF;
IF NOT ((zCIv2 > -1.1E12) AND (zCIv2 < 1.1E12)) THEN
    zCIv2 := 0.0;
END_IF;
IF NOT ((zCIv3 > -1.1E12) AND (zCIv3 < 1.1E12)) THEN
    zCIv3 := 0.0;
END_IF;
IF NOT ((zCUsu > -1.1E12) AND (zCUsu < 1.1E12)) THEN
    zCUsu := 0.0;
END_IF;
IF NOT ((zCPin > -1.1E12) AND (zCPin < 1.1E12)) THEN
    zCPin := 0.0;
END_IF;
IF NOT ((zCyc > -1.1E12) AND (zCyc < 1.1E12)) THEN
    zCyc := 0.0;
END_IF;
IF NOT ((zCycOld > -1.1E12) AND (zCycOld < 1.1E12)) THEN
    zCycOld := 0.0;
END_IF;
IF NOT ((zCLeast > -1.1E12) AND (zCLeast < 1.1E12)) THEN
    zCLeast := 0.0;
END_IF;
(* ---- end of the number guards ---- *)
(* ---- the step of this call: written by steps.py, do not edit by hand ---- *)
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
(* the pause test in whole ms (in REAL 3000 * 0.001 = 3.0000002): more than 7/2 usual steps, never at 50 ms or less,
   never while no step is measured (no usual step to compare with) *)
zCGap := zCRan AND (zCUsMs > 0) AND (zCDtMs > 50) AND (2 * zCDtMs > 7 * zCUsMs);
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
(* ---- end of the step of this call ---- *)
(* the counts of the kept values: outside 0..2 (written) nothing is kept *)
IF (zPN < 0) OR (zPN > 3) THEN
    zPN := 0;
END_IF;
IF (zON < 0) OR (zON > 2) THEN
    zON := 0;
END_IF;

(* ---- a pause in the calls (steps.py: zCGap): the values kept from before it are forgotten. Not while the block
   waits for three good values: a block that is always called late would never begin. A pause shortly after a pause
   (within three calls) is not seen: stated ---- *)
IF zCGap AND NOT (zWaitOld AND zWaitOl2) THEN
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
IF zCTsLim THEN ParLim := TRUE; END_IF;   (* steps.py: TS above 30 s, or between 0 and 0.0005 s *)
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
    zSimX := zSimX + (Out - zSimX) * zCyc / 30.0;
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
zSimCh := Sim <> zSimOld;
IF zSimCh THEN
    zPN := 0;                        (* the kept values are of the other source (Sim on or off) *)
END_IF;
zSimOld := Sim;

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
    zStep := zgSpRate / 60.0 * zCyc;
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
(* after a fault of the PV it begins at once, with the PV of that call, or the middle one when three good values are
   there. What came last counts: a bad PV sets the flag, a pause clears it, control clears it (zSoon, twice) *)
zSoonN := zSoon AND zSoon2;
IF zCGap THEN
    zSoonN := FALSE;
END_IF;
IF zBad OR (zBadR AND zBadR2) THEN
    zSoonN := TRUE;
END_IF;
(* the first call behind a pause or behind a healed PV: the way since the last good value is no movement for D *)
zBehind := (zCGap AND NOT (zGapOld AND zGapOl2)) OR (NOT zBad AND zBadR AND zBadR2);
(* ---- L5 (2.1.0): the memories of the missed P action, three copies each: two that agree win. A value no two agree
   on: no right to it (zCan), nothing still to come (zMiss) ---- *)
IF (zMiss = zMiss2) OR (zMiss = zMiss3) THEN
    zMissK := zMiss;
ELSIF zMiss2 = zMiss3 THEN
    zMissK := zMiss2;
ELSE
    zMissK := 0.0;
END_IF;
IF NOT ((zMissK > -1000.0) AND (zMissK < 1000.0)) THEN
    zMissK := 0.0;
END_IF;
zCanK := (zCan AND zCan2) OR (zCan AND zCan3) OR (zCan2 AND zCan3);
IF (zEf = zEf2) OR (zEf = zEf3) THEN
    zEfK := zEf;
ELSIF zEf2 = zEf3 THEN
    zEfK := zEf2;
ELSE
    zCanK := FALSE;
END_IF;
IF NOT ((zEfK > -1000.0) AND (zEfK < 1000.0)) THEN
    zCanK := FALSE;
END_IF;
(* the fault comes: the error then, by the middle one of the last three good PVs and the set value of then; the part
   that had not come in yet stays missing (a second fault while it comes in) *)
IF zBad AND NOT (zBadR AND zBadR2) THEN
    zCanK := zPidOld AND (zPN >= 1);
    IF zCanK THEN
        IF zPN >= 3 THEN
            zPm := MAX(MIN(zP1, zP2), MIN(MAX(zP1, zP2), zP3));
        ELSIF zPN = 2 THEN
            zPm := zP2;
        ELSE
            zPm := zP1;
        END_IF;
        IF Dir THEN
            zEfK := (zPm - Sp) / zSpan * 100.0;
        ELSE
            zEfK := (Sp - zPm) / zSpan * 100.0;
        END_IF;
        IF ABS(zgKp) > 0.000001 THEN
            zEfK := zEfK + zMissK / zgKp;
        END_IF;
    END_IF;
    zMissK := 0.0;
END_IF;
IF zSimCh THEN
    zCanK := FALSE;                  (* a change of the PV's source (Sim): the error then is of the other source, nothing
                                        comes in. A pause in the calls keeps it (the lead's decision): the error of
                                        when the fault came stays, the wait for three good values goes on as before *)
    zMissK := 0.0;
END_IF;
zGapOld := zCGap;
zGapOl2 := zCGap;
zBadR := zBad;
zBadR2 := zBad;
zBegin := (zgOpMode >= 2) AND NOT TrkOn AND NOT zBad AND NOT zPidOld;
zWait := zBegin AND (zPN < 2) AND NOT zSoonN;
zXe := zX;
IF zBegin AND NOT zWait AND (zPN >= 2) THEN
    zXe := MAX(MIN(zX, zP1), MIN(MAX(zX, zP1), zP2));
END_IF;
zWaitOld := zWait;
zWaitOl2 := zWait;
IF zBad THEN
    zPN := 0;                        (* a bad or replaced PV breaks the row *)
ELSE
    zP3 := zP2;
    zP2 := zP1;
    zP1 := zX;
    IF zPN < 3 THEN
        zPN := zPN + 1;
    END_IF;
END_IF;

(* ---- D behind a pause or a healed PV: it stands still for two good calls, and the third starts from the middle one
   of the three (one wrong value must not become the start of the derivative) ---- *)
zDer := TRUE;
IF (zNw < 0) OR (zNw > 3) THEN
    zNw := 0;
END_IF;
IF zBehind THEN
    zNw := 3;
END_IF;
IF (zNw > 0) AND NOT zBad THEN
    zNw := zNw - 1;
    IF zNw > 0 THEN
        zDer := FALSE;
    ELSE
        zXOld := MAX(MIN(zX, zN1), MIN(MAX(zX, zN1), zN2));
    END_IF;
    zN2 := zN1;
    zN1 := zX;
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
IF (zgTd > 0.0) AND NOT zBad THEN
    IF (zCyc > 0.0) AND zDer THEN    (* the first call knows no step, D stands *)
        zDr := zgKp * zgTd * zDx / zCyc;
        zD := zD + (zDr - zD) * zCyc / (zgTd / 10.0 + zCyc);
    END_IF;
ELSE
    zD := 0.0;
END_IF;

(* ---- output by priority ---- *)
Trk := TrkOn;
Forced := zBad AND (zgOpMode >= 2) AND NOT TrkOn;
zPid := FALSE;
zLast := Out;
IF TrkOn OR Forced OR (zgOpMode = 1) OR zWait THEN
    zMissK := 0.0;                   (* L5: nothing comes in while the output is not the controller's *)
END_IF;
IF TrkOn OR (zgOpMode = 1) THEN
    zCanK := FALSE;                  (* L5: an operator's or a tracked output is not corrected *)
END_IF;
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
        zMissK := 0.0;
        IF zCanK THEN
            (* L5: the release behind a fault. The output begins where it stands; the MISSED P action, Kp x (error now -
               error then) cut to between 0 and Kp x error now, comes in with tau = Ti / 10 (5..10 s) *)
            zEg := zE - zEfK;
            IF zE >= 0.0 THEN
                zEg := LIMIT(0.0, zEg, zE);
            ELSE
                zEg := LIMIT(zE, zEg, 0.0);
            END_IF;
            zI := zI + TO_LREAL(zgKp * zEg);
            zMissK := -zgKp * zEg;
        END_IF;
        zCanK := FALSE;
    ELSIF zgTi > 0.0 THEN
        (* anti-windup by the sign of the step Kp * e, not of e: with a negative Kp the step of e > 0 goes down *)
        IF NOT (((Out >= zOutHi - 0.0001) AND (zgKp * zE > 0.0)) OR ((Out <= zOutLo + 0.0001) AND (zgKp * zE < 0.0))) THEN
            (* the integral is an LREAL: in a REAL a small step falls below half a unit of its last place and the
               integral stops short (Kp 1, Ti 900 s, 1 ms cycle, integral near 60: for errors below about 1.7 %) *)
            zI := zI + TO_LREAL(zgKp) * TO_LREAL(zCyc) / TO_LREAL(zgTi) * TO_LREAL(zE);
        END_IF;
    END_IF;
    IF zDin AND (zMissK <> 0.0) THEN
        zTau := zgTi / 10.0;
        IF zTau < 5.0 THEN zTau := 5.0; END_IF;
        IF zTau > 10.0 THEN zTau := 10.0; END_IF;
        zMissK := zMissK * EXP(-zCyc / zTau);
        IF ABS(zMissK) < 0.000001 THEN
            zMissK := 0.0;
        END_IF;
    END_IF;
    zU := TO_REAL(TO_LREAL(zgKp * zE) + zI + TO_LREAL(zMissK) + TO_LREAL(zD));
    IF zU > zOutHi THEN zU := zOutHi; END_IF;
    IF zU < zOutLo THEN zU := zOutLo; END_IF;
END_IF;
zI2 := zI;                           (* the second and third copy, written last: the vote at the head of the next call *)
zI3 := zI;
zMiss := zMissK;
zMiss2 := zMissK;
zMiss3 := zMissK;
zEf := zEfK;
zEf2 := zEfK;
zEf3 := zEfK;
zCan := zCanK;
zCan2 := zCanK;
zCan3 := zCanK;
zPidOld := zPid;
IF zPid THEN
    zSoonN := FALSE;                 (* control clears it *)
END_IF;
zSoon := zSoonN;
zSoon2 := zSoonN;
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
    zDevT := zDevT + zCyc;
    IF zDevT >= zgDevDly + zCyc - 0.001 THEN   (* counted from the cycle after the edge: never early *)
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
