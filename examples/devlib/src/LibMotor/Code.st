(* LibMotor 1.0: direct-on-line motor, one direction. Off / Man / Auto from the operator, Local from the field.
   Priority, first match sets the command: (1) safety interlock, Tripped or Fault: off; (2) Local: local buttons,
   process interlocks and permissives ignored; (3) Man: OpStart / OpStop; (4) Auto: on while AutoCmd; (5) Off.
   The start limit blocks every start, never stops a running motor. Not a safety function. *)

(* ---- number guards: written by guards.py, do not edit by hand ---- *)
(* parameters: a pin that is not a number gets its last good number back and sets ParLim (A4c) *)
zGd := FALSE;
IF (FbTime > -1.1E12) AND (FbTime < 1.1E12) THEN
    zgFbTime := FbTime;
ELSE
    zGd := TRUE;
    IF NOT ((zgFbTime > -1.1E12) AND (zgFbTime < 1.1E12)) THEN
        zgFbTime := 5.0;
    END_IF;
END_IF;
IF (FbLoss > -1.1E12) AND (FbLoss < 1.1E12) THEN
    zgFbLoss := FbLoss;
ELSE
    zGd := TRUE;
    IF NOT ((zgFbLoss > -1.1E12) AND (zgFbLoss < 1.1E12)) THEN
        zgFbLoss := 1.0;
    END_IF;
END_IF;
IF (StartWin > -1.1E12) AND (StartWin < 1.1E12) THEN
    zgStartWin := StartWin;
ELSE
    zGd := TRUE;
    IF NOT ((zgStartWin > -1.1E12) AND (zgStartWin < 1.1E12)) THEN
        zgStartWin := 3600.0;
    END_IF;
END_IF;
IF (MaintHrs > -1.1E12) AND (MaintHrs < 1.1E12) THEN
    zgMaintHrs := MaintHrs;
ELSE
    zGd := TRUE;
    IF NOT ((zgMaintHrs > -1.1E12) AND (zgMaintHrs < 1.1E12)) THEN
        zgMaintHrs := 4000.0;
    END_IF;
END_IF;
IF (SetHrs > -1.1E12) AND (SetHrs < 1.1E12) THEN
    zgSetHrs := SetHrs;
ELSE
    zGd := TRUE;
    IF NOT ((zgSetHrs > -1.1E12) AND (zgSetHrs < 1.1E12)) THEN
        zgSetHrs := 0.0;
    END_IF;
END_IF;
IF (SetHrsSvc > -1.1E12) AND (SetHrsSvc < 1.1E12) THEN
    zgSetHrsSvc := SetHrsSvc;
ELSE
    zGd := TRUE;
    IF NOT ((zgSetHrsSvc > -1.1E12) AND (zgSetHrsSvc < 1.1E12)) THEN
        zgSetHrsSvc := 0.0;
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
(* buttons and the mode (in-outs): read ONCE; the block works on zg<pin>, and a button is cleared at the end only if it was seen: a press written inside the call stays for the next one *)
zgOpMode := OpMode;
ziOpMode := zgOpMode;
zgOpStart := OpStart;
ziOpStart := zgOpStart;
zgOpStop := OpStop;
ziOpStop := zgOpStop;
zgOpSvcDone := OpSvcDone;
ziOpSvcDone := zgOpSvcDone;
zgOpReset := OpReset;
ziOpReset := zgOpReset;
zgOpAck := OpAck;
ziOpAck := zgOpAck;
zgCntSet := CntSet;
ziCntSet := zgCntSet;
(* memory that is not a number (written from outside, or an overflow): thrown away (A4d); a delay sum below 0 too: it would hold its alarm or trip back for years (guardcheck G23) *)
IF NOT ((StartWait > -1.1E12) AND (StartWait < 1.1E12)) THEN
    StartWait := 0.0;
END_IF;
IF NOT ((RunHrs > -1.1E12) AND (RunHrs < 1.1E12)) THEN
    RunHrs := 0.0;
END_IF;
IF NOT ((RunHrsSvc > -1.1E12) AND (RunHrsSvc < 1.1E12)) THEN
    RunHrsSvc := 0.0;
END_IF;
IF NOT ((zSimT > -0.000001) AND (zSimT < 1.1E12)) THEN
    zSimT := 0.0;
END_IF;
IF NOT ((zFbT > -0.000001) AND (zFbT < 1.1E12)) THEN
    zFbT := 0.0;
END_IF;
IF NOT ((zLossT > -0.000001) AND (zLossT < 1.1E12)) THEN
    zLossT := 0.0;
END_IF;
IF NOT ((zOffT > -0.000001) AND (zOffT < 1.1E12)) THEN
    zOffT := 0.0;
END_IF;
IF NOT ((zFbTm > -1.1E12) AND (zFbTm < 1.1E12)) THEN
    zFbTm := 0.0;
END_IF;
IF NOT ((zFbLs > -1.1E12) AND (zFbLs < 1.1E12)) THEN
    zFbLs := 0.0;
END_IF;
IF NOT ((zNth > -1.1E12) AND (zNth < 1.1E12)) THEN
    zNth := 0.0;
END_IF;
IF NOT ((zFrac > -0.000001) AND (zFrac < 2.0)) THEN
    zFrac := 0.0;
END_IF;
FOR iA := 1 TO 32 DO          (* a start age that is no number or below 0 counts as a start just now:
                                rather too few starts than too many *)
    IF NOT ((zA[iA] > -0.001) AND (zA[iA] < 1.1E12)) THEN
        zA[iA] := 0.0;
    END_IF;
END_FOR;
(* ---- end of the number guards ---- *)


(* ---- restart: a trip or fault latched before the program stopped still needs its reset; the start history and
   the counters go on. Everything else (timers, edges, run requests) starts fresh: the motor comes up stopped ---- *)
IF NOT zFirst THEN
    IF NOT zrInit THEN
        FOR iA := 1 TO 32 DO
            zA[iA] := 1000000.0;
        END_FOR;
        zrInit := TRUE;
    ELSE
        Tripped := zrTrip;
        Fault := zrFault;
        FaultCode := zrCode;
        FirstOut := zrFo;
        Starts := zrStarts;
        StartsSvc := zrStartsSvc;
    END_IF;
    zFirst := TRUE;
END_IF;

(* ---- operator pulses of this cycle ---- *)
zRst := zgOpReset OR (ResetIn AND NOT zRstOld);
zRstOld := ResetIn;
zgOpReset := FALSE;
IF zgOpAck OR zRst THEN                (* a reset acknowledges too *)
    Unack := FALSE;
    zgOpAck := FALSE;
END_IF;

(* ---- parameters the block can work with: limited and shown (ParLim), never silently ---- *)
zFbTm := zgFbTime;
zFbLs := zgFbLoss;
ParLim := (MaxStarts > 32) OR (MaxStarts < 0) OR (zgStartWin > 1000000.0) OR (zgStartWin < 0.0)   (* a negative window: no start limit *)
    OR (zgMaintHrs < 0.0);
IF zGd THEN ParLim := TRUE; END_IF;   (* guards.py: a parameter that was no number shows *)
IF zFbTm < zgTS THEN
    zFbTm := zgTS;                     (* a supervision time below one cycle: one cycle *)
    ParLim := TRUE;
END_IF;
IF zFbLs < zgTS THEN
    zFbLs := zgTS;
    ParLim := TRUE;
END_IF;
zStartCmd := zgOpStart;
zStopCmd := zgOpStop;
zgOpStart := FALSE;
zgOpStop := FALSE;
IF (zgOpMode < 0) OR (zgOpMode > 2) THEN
    zgOpMode := 0;
END_IF;

(* ---- conditions, TRUE = healthy ---- *)
zSaf := SafIlk1 AND SafIlk2 AND SafIlk3 AND SafIlk4;
zPrc := PrcIlk1 AND PrcIlk2 AND PrcIlk3 AND PrcIlk4;
zPerm := Perm1 AND Perm2 AND Perm3 AND Perm4;

(* ---- field side: real, or simulated by the block (feedback = command after 1 s, overload healthy) ---- *)
IF Sim THEN
    IF zCmd <> zSimCmd THEN
        zSimCmd := zCmd;
        zSimT := 0.0;
    END_IF;
    IF zSimT < 0.999 THEN
        zSimT := zSimT + zgTS;
    END_IF;
    IF zSimT >= 0.999 THEN
        zSimFb := zSimCmd;
    END_IF;
    zFb := zSimFb;
    zOvl := TRUE;
ELSE
    zSimCmd := FALSE;
    zSimFb := FALSE;
    zSimT := 0.0;
    zFb := RunFb;
    zOvl := OvlOk;
END_IF;

(* ---- mode: Local overrides; Auto or Local -> Man keeps the run state ---- *)
IF NOT LocRem THEN
    zMode := 3;
ELSE
    zMode := zgOpMode;
END_IF;
IF zMode <> zModeOld THEN
    IF zMode = 1 THEN
        zManRun := zCmd;
    END_IF;
    IF zMode = 3 THEN
        zLocRun := zCmd;
    END_IF;
    zModeOld := zMode;
END_IF;
Mode := zMode;

(* ---- trips and faults latch ---- *)
zTripNew := FALSE;
IF NOT zSaf THEN
    IF NOT Tripped THEN
        zTripNew := TRUE;
    END_IF;
    Tripped := TRUE;
END_IF;
IF NOT zOvl THEN
    IF NOT Fault THEN
        FaultCode := 4;
    END_IF;
    Fault := TRUE;
END_IF;
(* feedback supervision on last cycle's command *)
IF zCmd AND zFb THEN
    zSeen := TRUE;
END_IF;
IF NOT zCmd THEN
    zSeen := FALSE;
END_IF;
IF zCmd AND NOT zFb THEN
    zOffT := 0.0;
    IF zSeen THEN
        zLossT := zLossT + zgTS;
        IF zLossT >= zFbLs + zgTS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
            IF NOT Fault THEN
                FaultCode := 3;
            END_IF;
            Fault := TRUE;
        END_IF;
    ELSE
        zFbT := zFbT + zgTS;
        IF zFbT >= zFbTm + zgTS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
            IF NOT Fault THEN
                FaultCode := 1;
            END_IF;
            Fault := TRUE;
        END_IF;
    END_IF;
ELSIF zFb AND NOT zCmd THEN
    zFbT := 0.0;
    zLossT := 0.0;
    zOffT := zOffT + zgTS;
    IF zOffT >= zFbTm + zgTS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
        IF NOT Fault THEN
            FaultCode := 2;
        END_IF;
        Fault := TRUE;
    END_IF;
ELSE
    zFbT := 0.0;
    zLossT := 0.0;
    zOffT := 0.0;
END_IF;

(* ---- reset: clears only what has no cause left; never starts in Man or Local (their run requests were
   dropped by the trip / fault), in Auto the motor follows AutoCmd again ---- *)
IF zRst THEN
    IF zSaf THEN
        Tripped := FALSE;
    END_IF;
    zKeep := ((FaultCode = 4) AND NOT zOvl) OR ((FaultCode = 2) AND zFb);
    IF Fault AND NOT zKeep THEN
        Fault := FALSE;
        FaultCode := 0;
        zFbT := 0.0;
        zLossT := 0.0;
        zOffT := 0.0;
    END_IF;
    IF zSaf AND zPrc THEN
        FirstOut := 0;
    END_IF;
END_IF;

(* ---- start limit: ages of the last 32 starts; inhibited while the MaxStarts-th newest is inside StartWin ---- *)
IF NOT zAInit THEN
    zFbOld := zFb;                   (* a feedback already there in the first cycle is not a start *)
    zAInit := TRUE;
END_IF;
zMax := MaxStarts;                   (* 0 = no limit *)
IF zMax > 32 THEN
    zMax := 32;                      (* the history holds 32 starts *)
END_IF;
IF zMax < 0 THEN
    zMax := 0;
END_IF;
FOR iA := 1 TO 32 DO
    IF zA[iA] < 1000000.0 THEN
        zA[iA] := zA[iA] + TO_LREAL(zgTS);   (* LREAL: a REAL age stands still (1 ms: from 16 384 s on) *)
    END_IF;
END_FOR;
IF zMax >= 1 THEN
    zNth := zA[zMax];
ELSE
    zNth := 1000000.0;
END_IF;
StartInh := (zNth < 1000000.0) AND (zNth < TO_LREAL(zgStartWin));   (* 1E6 = no start yet: never inside a window, however
                                                                        long (a window above 1E6 s works as 1E6 s, ParLim) *)
IF StartInh THEN
    StartWait := TO_REAL(TO_LREAL(zgStartWin) - zNth);
ELSE
    StartWait := 0.0;
END_IF;

(* ---- requests of the modes ---- *)
IF zMode = 3 THEN
    IF LocStart AND NOT zLocStOld THEN   (* the button's rising edge: a held or stuck start never starts again *)
        zLocRun := TRUE;                 (* after a stop, a trip, a reset or on entering Local *)
    END_IF;
    IF NOT LocStop THEN
        zLocRun := FALSE;
    END_IF;
END_IF;
zLocStOld := LocStart;
IF zMode = 1 THEN
    IF zStartCmd THEN
        zManRun := TRUE;
    END_IF;
    IF zStopCmd THEN
        zManRun := FALSE;
    END_IF;
END_IF;

(* ---- priority ---- *)
IF Tripped OR Fault THEN
    zWant := FALSE;
    zManRun := FALSE;
    zLocRun := FALSE;
ELSIF zMode = 3 THEN
    zWant := zLocRun;
ELSIF zMode = 1 THEN
    IF NOT zPrc THEN
        zManRun := FALSE;            (* Man drops its run command at a process interlock *)
    END_IF;
    zWant := zManRun;
ELSIF zMode = 2 THEN
    zWant := AutoCmd AND zPrc;       (* Auto runs again when the interlock clears *)
ELSE
    zWant := FALSE;
    zManRun := FALSE;
END_IF;
(* a start: refused by the start limit (every mode) or a missing permissive (Man, Auto) *)
(* leaving Sim with the run command on closes the real contactor: that is a start. It passes the same gate as any
   start (start limit, permissives; interlocks act as always) and is counted; refused: the motor stops *)
IF zSimPrev AND NOT Sim AND zCmd THEN
    zCmd := FALSE;
END_IF;
zSimPrev := Sim;
IF zWant AND NOT zCmd THEN
    IF StartInh OR ((zMode <> 3) AND NOT zPerm) THEN
        zWant := FALSE;
        zManRun := FALSE;
        zLocRun := FALSE;
    END_IF;
END_IF;

(* ---- first-out: the first condition that stopped the motor (same cycle: lowest number) ---- *)
zFo := 0;
IF NOT SafIlk1 THEN
    zFo := 1;
ELSIF NOT SafIlk2 THEN
    zFo := 2;
ELSIF NOT SafIlk3 THEN
    zFo := 3;
ELSIF NOT SafIlk4 THEN
    zFo := 4;
ELSIF zMode <> 3 THEN
    IF NOT PrcIlk1 THEN
        zFo := 5;
    ELSIF NOT PrcIlk2 THEN
        zFo := 6;
    ELSIF NOT PrcIlk3 THEN
        zFo := 7;
    ELSIF NOT PrcIlk4 THEN
        zFo := 8;
    END_IF;
END_IF;
IF (FirstOut = 0) AND (zFo > 0) AND ((zCmd AND NOT zWant) OR zTripNew) THEN
    FirstOut := zFo;
END_IF;

(* ---- command ---- *)
IF zWant AND NOT zCmd THEN
    FirstOut := 0;                   (* the next start clears the first-out *)
    IF NOT Sim THEN                  (* a start in simulation drives nothing (Out held 0): not in the start history *)
        FOR iA := 1 TO 31 DO
            zA[33 - iA] := zA[32 - iA];
        END_FOR;
        zA[1] := 0.0;
    END_IF;
END_IF;
zCmd := zWant;
RunCmd := zCmd;
Out := zCmd AND NOT Sim;
Running := zFb;
IlkAct := Tripped OR NOT zSaf OR (((zMode = 1) OR (zMode = 2)) AND NOT zPrc);

(* ---- counters: run seconds in whole seconds (DINT) so 4000 h keep 1 s resolution; frozen in Sim ---- *)
IF zgCntSet THEN
    zSec := TO_DINT(LIMIT(0.0, zgSetHrs, 500000.0) * 3600.0);         (* within a DINT of seconds *)
    zSecSvc := TO_DINT(LIMIT(0.0, zgSetHrsSvc, 500000.0) * 3600.0);
    Starts := SetStarts;
    StartsSvc := SetStartSvc;
    zFrac := 0.0;
    zgCntSet := FALSE;
END_IF;
IF NOT Sim THEN
    IF zFb AND NOT zFbOld THEN
        Starts := Starts + 1;
        StartsSvc := StartsSvc + 1;
    END_IF;
    IF zFb THEN
        zFrac := zFrac + zgTS;
        IF zFrac >= 1.0 THEN
            zFrac := zFrac - 1.0;
            zSec := zSec + 1;
            zSecSvc := zSecSvc + 1;
        END_IF;
    END_IF;
END_IF;
zFbOld := zFb;
IF zgOpSvcDone THEN
    zSecSvc := 0;
    StartsSvc := 0;
    zgOpSvcDone := FALSE;
END_IF;
RunHrs := TO_REAL(zSec) / 3600.0;
RunHrsSvc := TO_REAL(zSecSvc) / 3600.0;
MaintDue := (RunHrsSvc >= zgMaintHrs) OR (StartsSvc >= MaintStarts);

(* ---- unacknowledged: a new trip, fault or maintenance message ---- *)
zAlm := Tripped OR Fault;
IF (zAlm AND NOT zAlmOld) OR (MaintDue AND NOT zMntOld) THEN
    Unack := TRUE;
END_IF;
zAlmOld := zAlm;
zMntOld := MaintDue;

Status := 0;
IF zFb THEN Status := Status + 1; END_IF;
IF Fault OR Tripped THEN Status := Status + 2; END_IF;
IF IlkAct THEN Status := Status + 4; END_IF;
IF zMode = 1 THEN Status := Status + 8; END_IF;
IF zMode = 3 THEN Status := Status + 16; END_IF;
IF Sim THEN Status := Status + 32; END_IF;
IF Unack THEN Status := Status + 64; END_IF;
IF MaintDue THEN Status := Status + 128; END_IF;
IF StartInh THEN Status := Status + 256; END_IF;
IF ParLim THEN Status := Status + 1024; END_IF;

(* ---- retained copies of the latched outputs and counters ---- *)
zrTrip := Tripped;
zrFault := Fault;
zrCode := FaultCode;
zrFo := FirstOut;
zrStarts := Starts;
zrStartsSvc := StartsSvc;

(* ---- in-out pins back: written by guards.py ---- *)
IF (zgOpMode <> ziOpMode) AND (OpMode = ziOpMode) THEN
    OpMode := zgOpMode;
END_IF;
IF (zgOpStart <> ziOpStart) AND (OpStart = ziOpStart) THEN
    OpStart := zgOpStart;
END_IF;
IF (zgOpStop <> ziOpStop) AND (OpStop = ziOpStop) THEN
    OpStop := zgOpStop;
END_IF;
IF (zgOpSvcDone <> ziOpSvcDone) AND (OpSvcDone = ziOpSvcDone) THEN
    OpSvcDone := zgOpSvcDone;
END_IF;
IF (zgOpReset <> ziOpReset) AND (OpReset = ziOpReset) THEN
    OpReset := zgOpReset;
END_IF;
IF (zgOpAck <> ziOpAck) AND (OpAck = ziOpAck) THEN
    OpAck := zgOpAck;
END_IF;
IF (zgCntSet <> ziCntSet) AND (CntSet = ziCntSet) THEN
    CntSet := zgCntSet;
END_IF;
(* ---- end of the in-out pins ---- *)
