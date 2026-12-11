(* LibValvePos 1.0: control / positioning valve, a positioner with a position command (PosRef) and a position
   feedback (PosFb), Man / Auto. Priority: interlock or Fault -> FailPos; Man (OpPos); Auto (AutoPos). Interlocks
   do not latch: Auto follows AutoPos again, Man waits for the operator (OpPos is set to FailPos). Faults latch:
   1 the feedback stays more than DevLim away from PosRef for DevTime; 2 the feedback out of range (below -5 % or
   above 105 %: a broken or shorted transmitter) for 1 s. Opened / Closed from the feedback by OpenLim / CloseLim,
   Travel when neither. PosRate limits how fast PosRef moves in Man and Auto (0 = no limit); the fail position is
   taken at once. A reset clears fault 1 only when the valve has reached its fail position (within DevLim), fault 2
   only with the feedback in range. In Sim the feedback is a lag of SimLag on PosRef and Out stays at FailPos (the
   real valve does not move). Track tells the controller in front that the valve does not follow it. First-out as
   LibValve. Not a safety function. *)

(* ---- operator pulses ---- *)
zRst := OpReset OR (ResetIn AND NOT zRstOld);
zRstOld := ResetIn;
OpReset := FALSE;
IF OpAck OR zRst THEN                (* a reset acknowledges too *)
    Unack := FALSE;
    OpAck := FALSE;
END_IF;

(* ---- parameters the block can work with: limited and shown (ParLim), never silently.
   FailPos outside 0..100 (the nearer end); DevTime below one cycle (one cycle); DevLim below 0 (0 = no
   supervision); CloseLim at or above OpenLim (both act as the defaults 5 / 95); PosRate, SimLag below 0 (0) ---- *)
ParLim := FALSE;
zFail := FailPos;
IF zFail < 0.0 THEN
    zFail := 0.0;
    ParLim := TRUE;
END_IF;
IF zFail > 100.0 THEN
    zFail := 100.0;
    ParLim := TRUE;
END_IF;
zDevTm := DevTime;
IF zDevTm < TS THEN
    zDevTm := TS;
    ParLim := TRUE;
END_IF;
zDevLm := DevLim;
IF zDevLm < 0.0 THEN
    zDevLm := 0.0;
    ParLim := TRUE;
END_IF;
zRate := PosRate;
IF zRate < 0.0 THEN
    zRate := 0.0;
    ParLim := TRUE;
END_IF;
zLag := SimLag;
IF zLag < 0.0 THEN
    zLag := 0.0;
    ParLim := TRUE;
END_IF;
zOpL := OpenLim;
zClL := CloseLim;
IF zClL >= zOpL THEN
    zOpL := 95.0;
    zClL := 5.0;
    ParLim := TRUE;
END_IF;
IF (OpMode < 1) OR (OpMode > 2) THEN
    OpMode := 2;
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
    zSimPos := zSimPos + (PosRef - zSimPos) * TS / (zLag + TS);
    zFbv := zSimPos;
ELSE
    zSimPos := PosFb;                (* Sim starts from where the valve is *)
    zFbv := PosFb;
END_IF;
Pos := zFbv;
zRng := (zFbv >= -5.0) AND (zFbv <= 105.0);
Mode := OpMode;

(* ---- supervision of last cycle's command ---- *)
PosDev := PosRef - zFbv;
IF NOT zRng THEN
    zDevT := 0.0;                    (* no deviation supervision on a feedback out of range *)
    zRngT := zRngT + TS;
    IF zRngT >= 1.0 + TS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
        IF NOT Fault THEN
            FaultCode := 2;
        END_IF;
        Fault := TRUE;
    END_IF;
ELSE
    zRngT := 0.0;
    IF (zDevLm > 0.0) AND (ABS(PosDev) > zDevLm) THEN
        zDevT := zDevT + TS;
        IF zDevT >= zDevTm + TS - 0.001 THEN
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
IF OpPos > 100.0 THEN
    OpPos := 100.0;
END_IF;
IF OpPos < 0.0 THEN
    OpPos := 0.0;
END_IF;
IF OpMode = 1 THEN
    zReq := OpPos;
ELSE
    zReq := AutoPos;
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
    OpPos := zFail;                  (* Man waits for the operator afterwards *)
    PosRef := zFail;
ELSE
    IF (ABS(zReq - PosRef) > 0.001) AND (ABS(zReq - zFail) > 0.001) THEN
        FirstOut := 0;               (* the next command away from the fail position clears the first-out *)
    END_IF;
    zStep := zRate * TS;             (* rate limit in Man and Auto; 0 = none *)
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
Track := (NOT zIlk) OR Fault OR (OpMode = 1);
IF OpMode <> 1 THEN
    OpPos := PosRef;                 (* Auto -> Man without a jump *)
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
IF OpMode = 1 THEN Status := Status + 8; END_IF;
IF Sim THEN Status := Status + 32; END_IF;
IF Unack THEN Status := Status + 64; END_IF;
IF ABS(zFbv - PosRef) > 1.0 THEN Status := Status + 256; END_IF;   (* travelling *)
IF ParLim THEN Status := Status + 1024; END_IF;

(* ---- retained copies of the latched outputs ---- *)
zrFault := Fault;
zrCode := FaultCode;
zrFo := FirstOut;
