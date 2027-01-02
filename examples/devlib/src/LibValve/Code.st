(* LibValve 2.1.0 (common form of 2026-12-31; TS 0 = the true time, see steps.py): on / off valve, single solenoid with spring return, two limit switches, Man / Auto.
   Priority: interlock or Fault -> fail position; Man; Auto. Interlocks do not latch: Auto follows AutoCmd again,
   Man waits for the operator. Faults latch. Not a safety function. *)

(* ---- number guards: written by guards.py, do not edit by hand ---- *)
(* parameters: a pin that is not a number gets its last good number back and sets ParLim (A4c) *)
zGd := FALSE;
IF (TravTime > -1.1E12) AND (TravTime < 1.1E12) THEN
    zgTravTime := TravTime;
ELSE
    zGd := TRUE;
    IF NOT ((zgTravTime > -1.1E12) AND (zgTravTime < 1.1E12)) THEN
        zgTravTime := 15.0;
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
(* buttons and the mode (in-outs): read ONCE; the block works on zg<pin>, and a button is cleared at the end only if it was seen: a press written inside the call stays for the next one *)
zgOpMode := OpMode;
ziOpMode := zgOpMode;
zgOpOpen := OpOpen;
ziOpOpen := zgOpOpen;
zgOpClose := OpClose;
ziOpClose := zgOpClose;
zgOpReset := OpReset;
ziOpReset := zgOpReset;
zgOpAck := OpAck;
ziOpAck := zgOpAck;
(* memory that is not a number (written from outside, or an overflow): thrown away (A4d); a delay sum below 0 too: it would hold its alarm or trip back for years (guardcheck G23) *)
IF NOT ((zSimT > -0.000001) AND (zSimT < 1.1E12)) THEN
    zSimT := 0.0;
END_IF;
IF NOT ((zTravT > -0.000001) AND (zTravT < 1.1E12)) THEN
    zTravT := 0.0;
END_IF;
IF NOT ((zLeftT > -0.000001) AND (zLeftT < 1.1E12)) THEN
    zLeftT := 0.0;
END_IF;
IF NOT ((zBothT > -0.000001) AND (zBothT < 1.1E12)) THEN
    zBothT := 0.0;
END_IF;
IF NOT ((zTrav > -1.1E12) AND (zTrav < 1.1E12)) THEN
    zTrav := 0.0;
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
zTrav := zgTravTime;
ParLim := FALSE;
IF zGd THEN ParLim := TRUE; END_IF;   (* guards.py: a parameter that was no number shows *)
IF zCTsLim THEN ParLim := TRUE; END_IF;   (* steps.py: TS above 30 s, or between 0 and 0.0005 s *)
IF zTrav < zCLeast THEN               (* shorter than the task *)
    ParLim := TRUE;
END_IF;
IF zTrav < zCyc THEN
    zTrav := zCyc;                     (* a travel time below one cycle: one cycle, and shown *)
END_IF;
zOpenCmd := zgOpOpen;
zCloseCmd := zgOpClose;
zgOpOpen := FALSE;
zgOpClose := FALSE;
IF (zgOpMode < 1) OR (zgOpMode > 2) THEN
    zgOpMode := 2;
END_IF;
IF NOT zInit THEN
    IF zrInit THEN                   (* a fault latched before the program stopped still needs its reset *)
        Fault := zrFault;
        FaultCode := zrCode;
        FirstOut := zrFo;
    END_IF;
    zrInit := TRUE;
    zOpen := FailPos;                (* start at the fail position *)
    zManOpen := FailPos;
    zTravCmd := FailPos;
    zInit := TRUE;
END_IF;
zIlk := Ilk1 AND Ilk2 AND Ilk3 AND Ilk4;

(* ---- limit switches: real, or simulated (they follow the command after 5 s) ---- *)
IF Sim THEN
    IF zOpen <> zSimCmd THEN
        zSimCmd := zOpen;
        zSimT := 0.0;
    END_IF;
    IF zSimT < 4.999 THEN
        zSimT := zSimT + zCyc;
    END_IF;
    zO := zSimCmd AND (zSimT >= 4.999);
    zC := (NOT zSimCmd) AND (zSimT >= 4.999);
ELSE
    zSimCmd := zOpen;
    zSimT := 0.0;
    zO := ZSO;
    zC := ZSC;
END_IF;

(* ---- Auto -> Man keeps the position ---- *)
IF zgOpMode <> zModeOld THEN
    IF zgOpMode = 1 THEN
        zManOpen := zOpen;
    END_IF;
    zModeOld := zgOpMode;
END_IF;
Mode := zgOpMode;

(* ---- supervision of last cycle's command ---- *)
IF zOpen <> zTravCmd THEN
    zTravCmd := zOpen;
    zTravT := 0.0;
    zLeftT := 0.0;
    zReached := FALSE;
END_IF;
IF zOpen THEN
    zAt := zO;
ELSE
    zAt := zC;
END_IF;
IF zAt THEN
    zReached := TRUE;
END_IF;
IF NOT zReached THEN
    zTravT := zTravT + zCyc;
    IF zTravT >= zTrav + zCyc - 0.001 THEN   (* counted from the cycle after the edge: never early *)
        IF NOT Fault THEN
            IF zOpen THEN
                FaultCode := 1;
            ELSE
                FaultCode := 2;
            END_IF;
        END_IF;
        Fault := TRUE;
    END_IF;
ELSIF NOT zAt THEN
    zLeftT := zLeftT + zCyc;           (* the reached end position was lost without a command *)
    IF zLeftT >= 2.0 + zCyc - 0.001 THEN
        IF NOT Fault THEN
            FaultCode := 4;
        END_IF;
        Fault := TRUE;
    END_IF;
ELSE
    zLeftT := 0.0;
END_IF;
IF zO AND zC THEN
    zBothT := zBothT + zCyc;
    IF zBothT >= 1.0 + zCyc - 0.001 THEN
        IF NOT Fault THEN
            FaultCode := 3;
        END_IF;
        Fault := TRUE;
    END_IF;
ELSE
    zBothT := 0.0;
END_IF;

(* ---- reset: clears what has no cause left ---- *)
IF zRst THEN
    zKeep := (FaultCode = 3) AND zO AND zC;
    IF Fault AND NOT zKeep THEN
        Fault := FALSE;
        FaultCode := 0;
        zTravT := 0.0;
        zLeftT := 0.0;
        zBothT := 0.0;
    END_IF;
    IF zIlk THEN
        FirstOut := 0;
    END_IF;
END_IF;

(* ---- request of the mode ---- *)
IF zgOpMode = 1 THEN
    IF zOpenCmd THEN
        zManOpen := TRUE;
    END_IF;
    IF zCloseCmd THEN
        zManOpen := FALSE;
    END_IF;
    zReq := zManOpen;
ELSE
    zReq := AutoCmd;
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
    IF (FirstOut = 0) AND (zFo > 0) AND ((zReq <> FailPos) OR (zOpen <> FailPos)) THEN
        FirstOut := zFo;
    END_IF;
    zManOpen := FailPos;             (* Man waits for the operator afterwards *)
    zOpen := FailPos;
ELSE
    IF (zReq <> zOpen) AND (zReq <> FailPos) THEN
        FirstOut := 0;               (* the next command away from the fail position clears the first-out *)
    END_IF;
    zOpen := zReq;
END_IF;

OpenCmd := zOpen;
Out := (zOpen <> FailPos) AND NOT Sim;
Opened := zO AND NOT zC;
Closed := zC AND NOT zO;
Travel := NOT zAt;
IlkAct := NOT zIlk;
IF Fault AND NOT zFltOld THEN
    Unack := TRUE;
END_IF;
zFltOld := Fault;

Status := 0;
IF Opened THEN Status := Status + 1; END_IF;
IF Fault THEN Status := Status + 2; END_IF;
IF IlkAct THEN Status := Status + 4; END_IF;
IF zgOpMode = 1 THEN Status := Status + 8; END_IF;
IF Sim THEN Status := Status + 32; END_IF;
IF Unack THEN Status := Status + 64; END_IF;
IF NOT zO AND NOT zC THEN Status := Status + 256; END_IF;   (* travelling: neither limit made *)
IF ParLim THEN Status := Status + 1024; END_IF;

(* ---- retained copies of the latched outputs ---- *)
zrFault := Fault;
zrCode := FaultCode;
zrFo := FirstOut;

(* ---- in-out pins back: written by guards.py ---- *)
IF (zgOpMode <> ziOpMode) AND (OpMode = ziOpMode) THEN
    OpMode := zgOpMode;
END_IF;
IF (zgOpOpen <> ziOpOpen) AND (OpOpen = ziOpOpen) THEN
    OpOpen := zgOpOpen;
END_IF;
IF (zgOpClose <> ziOpClose) AND (OpClose = ziOpClose) THEN
    OpClose := zgOpClose;
END_IF;
IF (zgOpReset <> ziOpReset) AND (OpReset = ziOpReset) THEN
    OpReset := zgOpReset;
END_IF;
IF (zgOpAck <> ziOpAck) AND (OpAck = ziOpAck) THEN
    OpAck := zgOpAck;
END_IF;
(* ---- end of the in-out pins ---- *)
