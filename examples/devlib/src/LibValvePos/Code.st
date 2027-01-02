(* LibValvePos 2.1.0 (common form of 2026-12-31; TS 0 = the true time, see steps.py): control / positioning valve, a positioner with a position command (PosRef) and a position
   feedback (PosFb), Man / Auto. Priority: interlock or Fault -> FailPos; Man (OpPos); Auto (AutoPos). Interlocks
   do not latch: Auto follows AutoPos again, Man waits for the operator (OpPos is set to FailPos). Faults latch:
   1 the feedback stays more than DevLim away from PosRef for DevTime; 2 the feedback out of range (below -5 % or
   above 105 %: a broken or shorted transmitter) for 1 s. Opened / Closed from the feedback by OpenLim / CloseLim,
   Travel when neither. PosRate limits how fast PosRef moves in Man and Auto (0 = no limit); the fail position is
   taken at once. A reset clears fault 1 only when the valve has reached its fail position (within DevLim), fault 2
   only with the feedback in range. In Sim the feedback is a lag of SimLag on PosRef and Out stays at FailPos (the
   real valve does not move). Track tells the controller in front that the valve does not follow it. First-out as
   LibValve. Not a safety function. *)

(* ---- number guards: written by guards.py, do not edit by hand ---- *)
(* parameters: a pin that is not a number gets its last good number back and sets ParLim (A4c) *)
zGd := FALSE;
IF (AutoPos > -1.1E12) AND (AutoPos < 1.1E12) THEN
    zgAutoPos := AutoPos;
ELSE
    zGd := TRUE;
    IF NOT ((zgAutoPos > -1.1E12) AND (zgAutoPos < 1.1E12)) THEN
        zgAutoPos := 0.0;
    END_IF;
END_IF;
IF (FailPos > -1.1E12) AND (FailPos < 1.1E12) THEN
    zgFailPos := FailPos;
ELSE
    zGd := TRUE;
    IF NOT ((zgFailPos > -1.1E12) AND (zgFailPos < 1.1E12)) THEN
        zgFailPos := 0.0;
    END_IF;
END_IF;
IF (PosRate > -1.1E12) AND (PosRate < 1.1E12) THEN
    zgPosRate := PosRate;
ELSE
    zGd := TRUE;
    IF NOT ((zgPosRate > -1.1E12) AND (zgPosRate < 1.1E12)) THEN
        zgPosRate := 0.0;
    END_IF;
END_IF;
IF (DevLim > -1.1E12) AND (DevLim < 1.1E12) THEN
    zgDevLim := DevLim;
ELSE
    zGd := TRUE;
    IF NOT ((zgDevLim > -1.1E12) AND (zgDevLim < 1.1E12)) THEN
        zgDevLim := 10.0;
    END_IF;
END_IF;
IF (DevTime > -1.1E12) AND (DevTime < 1.1E12) THEN
    zgDevTime := DevTime;
ELSE
    zGd := TRUE;
    IF NOT ((zgDevTime > -1.1E12) AND (zgDevTime < 1.1E12)) THEN
        zgDevTime := 15.0;
    END_IF;
END_IF;
IF (SimLag > -1.1E12) AND (SimLag < 1.1E12) THEN
    zgSimLag := SimLag;
ELSE
    zGd := TRUE;
    IF NOT ((zgSimLag > -1.1E12) AND (zgSimLag < 1.1E12)) THEN
        zgSimLag := 2.0;
    END_IF;
END_IF;
IF (OpenLim > -1.1E12) AND (OpenLim < 1.1E12) THEN
    zgOpenLim := OpenLim;
ELSE
    zGd := TRUE;
    IF NOT ((zgOpenLim > -1.1E12) AND (zgOpenLim < 1.1E12)) THEN
        zgOpenLim := 95.0;
    END_IF;
END_IF;
IF (CloseLim > -1.1E12) AND (CloseLim < 1.1E12) THEN
    zgCloseLim := CloseLim;
ELSE
    zGd := TRUE;
    IF NOT ((zgCloseLim > -1.1E12) AND (zgCloseLim < 1.1E12)) THEN
        zgCloseLim := 5.0;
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
IF (OpPos > -1.1E12) AND (OpPos < 1.1E12) THEN
    zgOpPos := OpPos;
ELSE
    zGd := TRUE;
    IF NOT ((zgOpPos > -1.1E12) AND (zgOpPos < 1.1E12)) THEN
        zgOpPos := 0.0;
    END_IF;
    OpPos := zgOpPos;
END_IF;
ziOpPos := zgOpPos;                (* the checked value: the block works on zgOpPos from here on *)
(* buttons and the mode (in-outs): read ONCE; the block works on zg<pin>, and a button is cleared at the end only if it was seen: a press written inside the call stays for the next one *)
zgOpMode := OpMode;
ziOpMode := zgOpMode;
zgOpReset := OpReset;
ziOpReset := zgOpReset;
zgOpAck := OpAck;
ziOpAck := zgOpAck;
(* memory that is not a number (written from outside, or an overflow): thrown away (A4d); a delay sum below 0 too: it would hold its alarm or trip back for years (guardcheck G23) *)
IF NOT ((PosRef > -5.0) AND (PosRef < 105.0)) THEN
    PosRef := 0.0;
    IF (Pos > -5.0) AND (Pos < 105.0) THEN
        PosRef := Pos;               (* from where the valve is *)
    ELSIF NOT Sim AND (PosFb > -5.0) AND (PosFb < 105.0) THEN
        PosRef := PosFb;             (* Pos spoiled too: from the feedback *)
    ELSE
        PosRef := LIMIT(0.0, zgFailPos, 100.0);
    END_IF;
END_IF;
IF NOT ((Out > -1.1E12) AND (Out < 1.1E12)) THEN
    Out := 0.0;
END_IF;
IF NOT ((Pos > -1.1E12) AND (Pos < 1.1E12)) THEN
    Pos := 0.0;
END_IF;
IF NOT ((PosDev > -1.1E12) AND (PosDev < 1.1E12)) THEN
    PosDev := 0.0;
END_IF;
IF NOT ((zFail > -1.1E12) AND (zFail < 1.1E12)) THEN
    zFail := 0.0;
END_IF;
IF NOT ((zDevLm > -1.1E12) AND (zDevLm < 1.1E12)) THEN
    zDevLm := 0.0;
END_IF;
IF NOT ((zDevTm > -1.1E12) AND (zDevTm < 1.1E12)) THEN
    zDevTm := 0.0;
END_IF;
IF NOT ((zRate > -1.1E12) AND (zRate < 1.1E12)) THEN
    zRate := 0.0;
END_IF;
IF NOT ((zLag > -1.1E12) AND (zLag < 1.1E12)) THEN
    zLag := 0.0;
END_IF;
IF NOT ((zRstLm > -1.1E12) AND (zRstLm < 1.1E12)) THEN
    zRstLm := 0.0;
END_IF;
IF NOT ((zOpL > -1.1E12) AND (zOpL < 1.1E12)) THEN
    zOpL := 0.0;
END_IF;
IF NOT ((zClL > -1.1E12) AND (zClL < 1.1E12)) THEN
    zClL := 0.0;
END_IF;
IF NOT ((zFbv > -1.1E12) AND (zFbv < 1.1E12)) THEN
    zFbv := 0.0;
END_IF;
IF NOT ((zSimPos > -5.0) AND (zSimPos < 105.0)) THEN
    zSimPos := 0.0;
    IF (Pos > -1.1E12) AND (Pos < 1.1E12) THEN
        zSimPos := Pos;
    END_IF;
END_IF;
IF NOT ((zStep > -1.1E12) AND (zStep < 1.1E12)) THEN
    zStep := 0.0;
END_IF;
IF NOT ((zReq > -1.1E12) AND (zReq < 1.1E12)) THEN
    zReq := 0.0;
END_IF;
IF NOT ((zDevT > -0.000001) AND (zDevT < 1.1E12)) THEN
    zDevT := 0.0;
END_IF;
IF NOT ((zRngT > -0.000001) AND (zRngT < 1.1E12)) THEN
    zRngT := 0.0;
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


(* ---- operator pulses ---- *)
zRst := zgOpReset OR (ResetIn AND NOT zRstOld);
zRstOld := ResetIn;
zgOpReset := FALSE;
IF zgOpAck OR zRst THEN                (* a reset acknowledges too *)
    Unack := FALSE;
    zgOpAck := FALSE;
END_IF;

(* ---- parameters the block can work with: limited and shown (ParLim), never silently.
   FailPos outside 0..100 (the nearer end); DevTime below one cycle (one cycle); DevLim below 0 (0 = no
   supervision); CloseLim at or above OpenLim (both act as the defaults 5 / 95); PosRate, SimLag below 0 (0) ---- *)
ParLim := FALSE;
IF zGd THEN ParLim := TRUE; END_IF;   (* guards.py: a parameter that was no number shows *)
IF zCTsLim THEN ParLim := TRUE; END_IF;   (* steps.py: TS above 30 s, or between 0 and 0.0005 s *)
zFail := zgFailPos;
IF zFail < 0.0 THEN
    zFail := 0.0;
    ParLim := TRUE;
END_IF;
IF zFail > 100.0 THEN
    zFail := 100.0;
    ParLim := TRUE;
END_IF;
zDevTm := zgDevTime;
IF zDevTm < zCLeast THEN               (* shorter than the task *)
    ParLim := TRUE;
END_IF;
IF zDevTm < zCyc THEN
    zDevTm := zCyc;
END_IF;
zDevLm := zgDevLim;
IF zDevLm < 0.0 THEN
    zDevLm := 0.0;
    ParLim := TRUE;
END_IF;
zRate := zgPosRate;
IF zRate < 0.0 THEN
    zRate := 0.0;
    ParLim := TRUE;
END_IF;
zLag := zgSimLag;
IF zLag < 0.0 THEN
    zLag := 0.0;
    ParLim := TRUE;
END_IF;
zOpL := zgOpenLim;
zClL := zgCloseLim;
IF zClL >= zOpL THEN
    zOpL := 95.0;
    zClL := 5.0;
    ParLim := TRUE;
END_IF;
IF (zgOpMode < 1) OR (zgOpMode > 2) THEN
    zgOpMode := 2;
END_IF;

(* ---- restart: a fault latched before the program stopped still needs its reset; the valve starts from its fail
   position and goes where its mode asks in the same cycle (Man: the retained OpPos of the caller) ---- *)
IF NOT zInit THEN
    IF zrInit THEN
        Fault := zrFault;
        FaultCode := zrCode;
        FirstOut := zrFo;
    END_IF;
    zrInit := TRUE;
    PosRef := zFail;
    zSimPos := zFail;
    zInit := TRUE;
END_IF;
zIlk := Ilk1 AND Ilk2 AND Ilk3 AND Ilk4;

(* ---- feedback: real, or simulated (a first-order lag of SimLag on last cycle's PosRef) ---- *)
IF Sim THEN
    zSimPos := zSimPos + (PosRef - zSimPos) * zCyc / (zLag + zCyc);
    zFbv := zSimPos;
    zFbNum := TRUE;
ELSE
    zFbNum := (PosFb > -1.1E12) AND (PosFb < 1.1E12);
    IF zFbNum THEN
        zSimPos := PosFb;            (* Sim starts from where the valve is *)
        zFbv := PosFb;
    ELSE
        zFbv := 0.0;                 (* a feedback that is no number: out of range (fault 2), never opened or closed *)
    END_IF;
END_IF;
Pos := zFbv;
zRng := zFbNum AND (zFbv >= -5.0) AND (zFbv <= 105.0);
Mode := zgOpMode;

(* ---- supervision of last cycle's command ---- *)
PosDev := PosRef - zFbv;
IF NOT zRng THEN
    zDevT := 0.0;                    (* no deviation supervision on a feedback out of range *)
    zRngT := zRngT + zCyc;
    IF zRngT >= 1.0 + zCyc - 0.001 THEN   (* counted from the cycle after the edge: never early *)
        IF NOT Fault THEN
            FaultCode := 2;
        END_IF;
        Fault := TRUE;
    END_IF;
ELSE
    zRngT := 0.0;
    IF (zDevLm > 0.0) AND (ABS(PosDev) > zDevLm) THEN
        zDevT := zDevT + zCyc;
        IF zDevT >= zDevTm + zCyc - 0.001 THEN
            IF NOT Fault THEN
                FaultCode := 1;
            END_IF;
            Fault := TRUE;
        END_IF;
    ELSE
        zDevT := 0.0;
    END_IF;
END_IF;

(* ---- reset: clears what has no cause left (code 2 stays while the feedback is out of range) ---- *)
IF zRst THEN
    zRstLm := zDevLm;                (* fault 1 is given up only at the fail position: the valve can move again *)
    IF zRstLm < 0.5 THEN
        zRstLm := 0.5;
    END_IF;
    zKeep := ((FaultCode = 2) AND NOT zRng) OR ((FaultCode = 1) AND (ABS(zFbv - zFail) > zRstLm));
    IF Fault AND NOT zKeep THEN
        Fault := FALSE;
        FaultCode := 0;
        zDevT := 0.0;
        zRngT := 0.0;
    END_IF;
    IF zIlk THEN
        FirstOut := 0;
    END_IF;
END_IF;

(* ---- request of the mode, 0..100 % ---- *)
IF zgOpPos > 100.0 THEN
    zgOpPos := 100.0;
END_IF;
IF zgOpPos < 0.0 THEN
    zgOpPos := 0.0;
END_IF;
IF zgOpMode = 1 THEN
    zReq := zgOpPos;
ELSE
    zReq := zgAutoPos;
    IF zReq > 100.0 THEN
        zReq := 100.0;
    END_IF;
    IF zReq < 0.0 THEN
        zReq := 0.0;
    END_IF;
END_IF;

(* ---- priority: interlock and fault send the valve to its fail position ---- *)
zFo := 0;
IF NOT Ilk1 THEN
    zFo := 1;
ELSIF NOT Ilk2 THEN
    zFo := 2;
ELSIF NOT Ilk3 THEN
    zFo := 3;
ELSIF NOT Ilk4 THEN
    zFo := 4;
END_IF;
IF (NOT zIlk) OR Fault THEN
    IF (FirstOut = 0) AND (zFo > 0) AND ((ABS(zReq - zFail) > 0.001) OR (ABS(PosRef - zFail) > 0.001)) THEN
        FirstOut := zFo;
    END_IF;
    zgOpPos := zFail;                  (* Man waits for the operator afterwards *)
    PosRef := zFail;
ELSE
    IF (ABS(zReq - PosRef) > 0.001) AND (ABS(zReq - zFail) > 0.001) THEN
        FirstOut := 0;               (* the next command away from the fail position clears the first-out *)
    END_IF;
    zStep := zRate * zCyc;             (* rate limit in Man and Auto; 0 = none *)
    IF (zRate > 0.0) AND (PosRef + zStep < zReq) THEN
        PosRef := PosRef + zStep;
    ELSIF (zRate > 0.0) AND (PosRef - zStep > zReq) THEN
        PosRef := PosRef - zStep;
    ELSE
        PosRef := zReq;
    END_IF;
END_IF;
IF Sim THEN
    Out := zFail;                    (* the real valve stays at its fail position while simulated *)
ELSE
    Out := PosRef;
END_IF;
Track := (NOT zIlk) OR Fault OR (zgOpMode = 1);
IF zgOpMode <> 1 THEN
    zgOpPos := PosRef;                 (* Auto -> Man without a jump *)
END_IF;

Opened := zRng AND (zFbv >= zOpL);
Closed := zRng AND (zFbv <= zClL);
Travel := NOT Opened AND NOT Closed;
IlkAct := NOT zIlk;
IF Fault AND NOT zFltOld THEN
    Unack := TRUE;
END_IF;
zFltOld := Fault;

Status := 0;
IF zFbv > 1.0 THEN Status := Status + 1; END_IF;
IF Fault THEN Status := Status + 2; END_IF;
IF IlkAct THEN Status := Status + 4; END_IF;
IF zgOpMode = 1 THEN Status := Status + 8; END_IF;
IF Sim THEN Status := Status + 32; END_IF;
IF Unack THEN Status := Status + 64; END_IF;
IF ABS(zFbv - PosRef) > 1.0 THEN Status := Status + 256; END_IF;   (* travelling *)
IF ParLim THEN Status := Status + 1024; END_IF;

(* ---- retained copies of the latched outputs ---- *)
zrFault := Fault;
zrCode := FaultCode;
zrFo := FirstOut;

(* ---- in-out pins back: written by guards.py ---- *)
IF (zgOpMode <> ziOpMode) AND (OpMode = ziOpMode) THEN
    OpMode := zgOpMode;
END_IF;
IF (zgOpPos <> ziOpPos) AND (OpPos = ziOpPos) THEN
    OpPos := zgOpPos;
END_IF;
IF (zgOpReset <> ziOpReset) AND (OpReset = ziOpReset) THEN
    OpReset := zgOpReset;
END_IF;
IF (zgOpAck <> ziOpAck) AND (OpAck = ziOpAck) THEN
    OpAck := zgOpAck;
END_IF;
(* ---- end of the in-out pins ---- *)
