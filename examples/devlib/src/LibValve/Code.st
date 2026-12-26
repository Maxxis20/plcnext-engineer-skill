(* LibValve 1.0: on / off valve, single solenoid with spring return, two limit switches, Man / Auto.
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
IF (TS > 0.0005) AND (TS < 60.0) THEN
    zgTS := TS;
ELSE
    zGd := TRUE;
    IF NOT ((zgTS > 0.0005) AND (zgTS < 60.0)) THEN
        zgTS := 0.1;
    END_IF;
END_IF;
(* memory that is not a number (written from outside, or an overflow): thrown away (A4d) *)
IF NOT ((zSimT > -1.1E12) AND (zSimT < 1.1E12)) THEN
    zSimT := 0.0;
END_IF;
IF NOT ((zTravT > -1.1E12) AND (zTravT < 1.1E12)) THEN
    zTravT := 0.0;
END_IF;
IF NOT ((zLeftT > -1.1E12) AND (zLeftT < 1.1E12)) THEN
    zLeftT := 0.0;
END_IF;
IF NOT ((zBothT > -1.1E12) AND (zBothT < 1.1E12)) THEN
    zBothT := 0.0;
END_IF;
IF NOT ((zTrav > -1.1E12) AND (zTrav < 1.1E12)) THEN
    zTrav := 0.0;
END_IF;
(* ---- end of the number guards ---- *)


(* ---- operator pulses ---- *)
zRst := OpReset OR (ResetIn AND NOT zRstOld);
zRstOld := ResetIn;
OpReset := FALSE;
IF OpAck OR zRst THEN                (* a reset acknowledges too *)
    Unack := FALSE;
    OpAck := FALSE;
END_IF;
zTrav := zgTravTime;
ParLim := FALSE;
IF zGd THEN ParLim := TRUE; END_IF;   (* guards.py: a parameter that was no number shows *)
IF zTrav < zgTS THEN
    zTrav := zgTS;                     (* a travel time below one cycle: one cycle, and shown *)
    ParLim := TRUE;
END_IF;
zOpenCmd := OpOpen;
zCloseCmd := OpClose;
OpOpen := FALSE;
OpClose := FALSE;
IF (OpMode < 1) OR (OpMode > 2) THEN
    OpMode := 2;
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
        zSimT := zSimT + zgTS;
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
IF OpMode <> zModeOld THEN
    IF OpMode = 1 THEN
        zManOpen := zOpen;
    END_IF;
    zModeOld := OpMode;
END_IF;
Mode := OpMode;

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
    zTravT := zTravT + zgTS;
    IF zTravT >= zTrav + zgTS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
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
    zLeftT := zLeftT + zgTS;           (* the reached end position was lost without a command *)
    IF zLeftT >= 2.0 + zgTS - 0.001 THEN
        IF NOT Fault THEN
            FaultCode := 4;
        END_IF;
        Fault := TRUE;
    END_IF;
ELSE
    zLeftT := 0.0;
END_IF;
IF zO AND zC THEN
    zBothT := zBothT + zgTS;
    IF zBothT >= 1.0 + zgTS - 0.001 THEN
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
IF OpMode = 1 THEN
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
IF OpMode = 1 THEN Status := Status + 8; END_IF;
IF Sim THEN Status := Status + 32; END_IF;
IF Unack THEN Status := Status + 64; END_IF;
IF NOT zO AND NOT zC THEN Status := Status + 256; END_IF;   (* travelling: neither limit made *)
IF ParLim THEN Status := Status + 1024; END_IF;

(* ---- retained copies of the latched outputs ---- *)
zrFault := Fault;
zrCode := FaultCode;
zrFo := FirstOut;
