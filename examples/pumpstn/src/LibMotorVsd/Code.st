(* LibMotorVsd 1.0: motor on a variable speed drive, one direction. Everything of LibMotor 1.0 (modes Off / Man /
   Auto from the operator, Local from the field, safety and process interlocks with first-out, permissives, reset
   rules, start limit with a history of 32, counters, retained latches, ParLim) plus the speed:
   - set value: Auto AutoSpd, Man and Local OpSpd (in-out, follows the Auto set value while in Auto), limited to
     SpdMin..SpdMax; ramped into SpdRef at RampUp / RampDn (%/s); SpdRef starts from 0 at every start;
   - DrvReady FALSE refuses a start in every mode (like the start limit); DrvOk FALSE latches fault 5 at once;
   - |SpdRef - SpdFb| above SpdDevLim for SpdDevTime while the run command is on latches fault 6;
   - stop: a normal stop (OpStop, AutoCmd off, LocStop, mode Off) ramps SpdRef down to 0 at RampDn and only then
     drops the run command when RampStop is TRUE; with RampStop FALSE the run command drops at once (the drive
     coasts). A trip, a fault or a process interlock (Man / Auto) always drops the run command at once.
   Priority, first match sets the command: (1) safety interlock, Tripped or Fault: off; (2) Local; (3) Man;
   (4) Auto; (5) Off. Not a safety function. *)

(* ---- restart: a trip or fault latched before the program stopped still needs its reset; the start history and
   the counters go on. Everything else (timers, edges, run requests, the ramp) starts fresh: stopped, SpdRef 0 ---- *)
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
zRst := OpReset OR (ResetIn AND NOT zRstOld);
zRstOld := ResetIn;
OpReset := FALSE;
IF OpAck OR zRst THEN                (* a reset acknowledges too *)
    Unack := FALSE;
    OpAck := FALSE;
END_IF;

(* ---- parameters the block can work with: limited and shown (ParLim), never silently.
   MaxStarts above 32 (32) or below 0 (0); FbTime, FbLoss, SpdDevTime below one cycle (one cycle); SpdMax or SpdMin
   outside 0..100 (the nearer end); SpdMax below SpdMin (both act as SpdMin); RampUp or RampDn below 0 (0 = no
   ramp); SpdDevLim below 0 (0 = no supervision); AtSpdBand below 0 (0) ---- *)
zFbTm := FbTime;
zFbLs := FbLoss;
ParLim := (MaxStarts > 32) OR (MaxStarts < 0) OR (StartWin > 1000000.0) OR (StartWin < 0.0)   (* a negative window: no start limit *)
    OR (MaintHrs < 0.0);
IF zFbTm < TS THEN
    zFbTm := TS;                     (* a supervision time below one cycle: one cycle *)
    ParLim := TRUE;
END_IF;
IF zFbLs < TS THEN
    zFbLs := TS;
    ParLim := TRUE;
END_IF;
zDevTm := SpdDevTime;
IF zDevTm < TS THEN
    zDevTm := TS;
    ParLim := TRUE;
END_IF;
zSpMx := SpdMax;
IF zSpMx > 100.0 THEN
    zSpMx := 100.0;
    ParLim := TRUE;
END_IF;
IF zSpMx < 0.0 THEN
    zSpMx := 0.0;
    ParLim := TRUE;
END_IF;
zSpMn := SpdMin;
IF zSpMn < 0.0 THEN
    zSpMn := 0.0;
    ParLim := TRUE;
END_IF;
IF zSpMn > 100.0 THEN
    zSpMn := 100.0;
    ParLim := TRUE;
END_IF;
IF zSpMn > zSpMx THEN
    zSpMx := zSpMn;                  (* limits out of order: both act as SpdMin (the minimum protects the pump) *)
    ParLim := TRUE;
END_IF;
zRUp := RampUp;                      (* 0 = no ramp, the set value at once *)
IF zRUp < 0.0 THEN
    zRUp := 0.0;
    ParLim := TRUE;
END_IF;
zRDn := RampDn;
IF zRDn < 0.0 THEN
    zRDn := 0.0;
    ParLim := TRUE;
END_IF;
zDevLm := SpdDevLim;
IF zDevLm < 0.0 THEN
    zDevLm := 0.0;                   (* 0 = no speed supervision *)
    ParLim := TRUE;
END_IF;
zBand := AtSpdBand;
IF zBand < 0.0 THEN
    zBand := 0.0;
    ParLim := TRUE;
END_IF;
zStartCmd := OpStart;
zStopCmd := OpStop;
OpStart := FALSE;
OpStop := FALSE;
IF (OpMode < 0) OR (OpMode > 2) THEN
    OpMode := 0;
END_IF;

(* ---- conditions, TRUE = healthy ---- *)
zSaf := SafIlk1 AND SafIlk2 AND SafIlk3 AND SafIlk4;
zPrc := PrcIlk1 AND PrcIlk2 AND PrcIlk3 AND PrcIlk4;
zPerm := Perm1 AND Perm2 AND Perm3 AND Perm4;

(* ---- field side: real, or simulated by the block (run feedback = command after 1 s, speed feedback = last
   cycle's SpdRef, motor protection healthy, drive ready, no drive fault) ---- *)
IF Sim THEN
    IF zCmd <> zSimCmd THEN
        zSimCmd := zCmd;
        zSimT := 0.0;
    END_IF;
    IF zSimT < 0.999 THEN
        zSimT := zSimT + TS;
    END_IF;
    IF zSimT >= 0.999 THEN
        zSimFb := zSimCmd;
    END_IF;
    zFb := zSimFb;
    zOvl := TRUE;
    zDrvR := TRUE;
    zDrvF := FALSE;
    zSpF := SpdRef;
ELSE
    zSimCmd := FALSE;
    zSimFb := FALSE;
    zSimT := 0.0;
    zFb := RunFb;
    zOvl := OvlOk;
    zDrvR := DrvReady;
    zDrvF := NOT DrvOk;
    zSpF := SpdFb;
END_IF;
Spd := zSpF;

(* ---- mode: Local overrides; Auto or Local -> Man keeps the run state (a ramp stop in progress is a stop) ---- *)
IF NOT LocRem THEN
    zMode := 3;
ELSE
    zMode := OpMode;
END_IF;
IF zMode <> zModeOld THEN
    IF zMode = 1 THEN
        zManRun := zCmd AND NOT zStop;
    END_IF;
    IF zMode = 3 THEN
        zLocRun := zCmd AND NOT zStop;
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
IF zDrvF THEN
    IF NOT Fault THEN
        FaultCode := 5;
    END_IF;
    Fault := TRUE;
END_IF;
(* run feedback supervision on last cycle's command *)
IF zCmd AND zFb THEN
    zSeen := TRUE;
END_IF;
IF NOT zCmd THEN
    zSeen := FALSE;
END_IF;
IF zCmd AND NOT zFb THEN
    zOffT := 0.0;
    IF zSeen THEN
        zLossT := zLossT + TS;
        IF zLossT >= zFbLs + TS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
            IF NOT Fault THEN
                FaultCode := 3;
            END_IF;
            Fault := TRUE;
        END_IF;
    ELSE
        zFbT := zFbT + TS;
        IF zFbT >= zFbTm + TS - 0.001 THEN
            IF NOT Fault THEN
                FaultCode := 1;
            END_IF;
            Fault := TRUE;
        END_IF;
    END_IF;
ELSIF zFb AND NOT zCmd THEN
    zFbT := 0.0;
    zLossT := 0.0;
    zOffT := zOffT + TS;
    IF zOffT >= zFbTm + TS - 0.001 THEN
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
(* speed supervision on last cycle's command and SpdRef, also during the ramps *)
IF zCmd AND (zDevLm > 0.0) AND (ABS(SpdRef - zSpF) > zDevLm) THEN
    zDevT := zDevT + TS;
    IF zDevT >= zDevTm + TS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
        IF NOT Fault THEN
            FaultCode := 6;
        END_IF;
        Fault := TRUE;
    END_IF;
ELSE
    zDevT := 0.0;
END_IF;

(* ---- reset: clears only what has no cause left (code 4 while the motor protection is open, code 2 while the
   feedback is there, code 5 while the drive reports its fault); never starts in Man or Local, in Auto the motor
   follows AutoCmd again ---- *)
IF zRst THEN
    IF zSaf THEN
        Tripped := FALSE;
    END_IF;
    zKeep := ((FaultCode = 4) AND NOT zOvl) OR ((FaultCode = 2) AND zFb) OR ((FaultCode = 5) AND zDrvF);
    IF Fault AND NOT zKeep THEN
        Fault := FALSE;
        FaultCode := 0;
        zFbT := 0.0;
        zLossT := 0.0;
        zOffT := 0.0;
        zDevT := 0.0;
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
    zMax := 32;
END_IF;
IF zMax < 0 THEN
    zMax := 0;
END_IF;
FOR iA := 1 TO 32 DO
    IF zA[iA] < 1000000.0 THEN
        zA[iA] := zA[iA] + TS;
    END_IF;
END_FOR;
IF zMax >= 1 THEN
    zNth := zA[zMax];
ELSE
    zNth := 1000000.0;
END_IF;
StartInh := (zNth < 1000000.0) AND (zNth < StartWin);   (* 1E6 = no start yet: never inside a window, however long
                                                         (a window above 1E6 s works as 1E6 s, ParLim) *)
IF StartInh THEN
    StartWait := StartWin - zNth;
ELSE
    StartWait := 0.0;
END_IF;

(* ---- requests of the modes ---- *)
IF zMode = 3 THEN
    IF LocStart AND NOT zLocStOld THEN   (* the button's rising edge: a held start never starts again *)
        zLocRun := TRUE;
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
(* a start: refused by the start limit or a drive that is not ready (every mode) or a missing permissive (Man,
   Auto). A request during a ramp stop is no start: the drive still turns, the ramp turns round *)
(* leaving Sim with the run command on closes the real contactor: that is a start. It passes the same gate as any
   start (start limit, permissives; interlocks act as always) and is counted; refused: the motor stops *)
IF zSimPrev AND NOT Sim AND zCmd THEN
    zCmd := FALSE;
END_IF;
zSimPrev := Sim;
IF zWant AND NOT zCmd THEN
    IF StartInh OR (NOT zDrvR) OR ((zMode <> 3) AND NOT zPerm) THEN
        zWant := FALSE;
        zManRun := FALSE;
        zLocRun := FALSE;
    END_IF;
END_IF;
(* a stop that cannot wait for a ramp *)
zHard := Tripped OR Fault OR (((zMode = 1) OR (zMode = 2)) AND NOT zPrc);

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

(* ---- command: start, run, ramp stop or stop at once ---- *)
IF zWant AND NOT zCmd THEN
    FirstOut := 0;                   (* the next start clears the first-out *)
    IF NOT Sim THEN                  (* a start in simulation drives nothing (Out held 0): not in the start history *)
        FOR iA := 1 TO 31 DO
            zA[33 - iA] := zA[32 - iA];
        END_FOR;
        zA[1] := 0.0;
    END_IF;
END_IF;
IF zWant THEN
    zCmd := TRUE;
    zStop := FALSE;
ELSIF zCmd AND RampStop AND NOT zHard AND (SpdRef > 0.001) THEN
    zStop := TRUE;                   (* ramp stop: the run command stays on until SpdRef is down *)
ELSE
    zCmd := FALSE;
    zStop := FALSE;
END_IF;

(* ---- speed: set value of the mode, limited; the ramp ---- *)
IF OpSpd > zSpMx THEN
    OpSpd := zSpMx;
END_IF;
IF OpSpd < zSpMn THEN
    OpSpd := zSpMn;
END_IF;
IF zMode = 2 THEN
    zTgt := AutoSpd;
    IF zTgt > zSpMx THEN
        zTgt := zSpMx;
    END_IF;
    IF zTgt < zSpMn THEN
        zTgt := zSpMn;
    END_IF;
    OpSpd := zTgt;                    (* Auto -> Man keeps the speed *)
ELSE
    zTgt := OpSpd;                    (* Man, Local (and Off, where it does not act) *)
END_IF;
IF zCmd THEN
    IF zStop THEN
        zGoal := 0.0;
    ELSE
        zGoal := zTgt;
    END_IF;
    IF (SpdRef < zGoal) AND (zRUp > 0.0) AND (SpdRef + zRUp * TS < zGoal) THEN
        SpdRef := SpdRef + zRUp * TS;
    ELSIF (SpdRef > zGoal) AND (zRDn > 0.0) AND (SpdRef - zRDn * TS > zGoal) THEN
        SpdRef := SpdRef - zRDn * TS;
    ELSE
        SpdRef := zGoal;             (* arrived, or no ramp *)
    END_IF;
ELSE
    SpdRef := 0.0;                    (* stopped or coasting: the next start ramps from 0 *)
END_IF;

SpdSp := zTgt;
RunCmd := zCmd;
Out := zCmd AND NOT Sim;
Running := zFb;
Stopping := zStop;
AtSpeed := zCmd AND zFb AND NOT zStop AND (ABS(SpdRef - zTgt) < 0.001) AND (ABS(zSpF - SpdRef) <= zBand);
IlkAct := Tripped OR NOT zSaf OR (((zMode = 1) OR (zMode = 2)) AND NOT zPrc);

(* ---- counters: run seconds in whole seconds (DINT); frozen in Sim ---- *)
IF CntSet THEN
    zSec := TO_DINT(SetHrs * 3600.0);
    zSecSvc := TO_DINT(SetHrsSvc * 3600.0);
    Starts := SetStarts;
    StartsSvc := SetStartSvc;
    zFrac := 0.0;
    CntSet := FALSE;
END_IF;
IF NOT Sim THEN
    IF zFb AND NOT zFbOld THEN
        Starts := Starts + 1;
        StartsSvc := StartsSvc + 1;
    END_IF;
    IF NOT ((zFrac > -0.000001) AND (zFrac < 2.0)) THEN   (* the library's guard band: a remainder is below 1 s *)
        zFrac := 0.0;
    END_IF;
    IF zFb THEN
        zFrac := zFrac + MIN(MAX(TS, 0.0), 30.0);   (* the step, at most 30 s as in the library *)
        IF zFrac >= 1.0 THEN         (* whole seconds paid, as many as there are (the library's repair of 2.0.0): the
                                        remainder stays below 1 s, inside the guard band 0..2 *)
            zSecK := TO_DINT(zFrac); (* rounds or truncates, whichever this tool does: made the floor below *)
            IF TO_REAL(zSecK) > zFrac THEN
                zSecK := zSecK - 1;
            END_IF;
            zFrac := zFrac - TO_REAL(zSecK);
            zSec := zSec + zSecK;
            zSecSvc := zSecSvc + zSecK;
        END_IF;
    END_IF;
END_IF;
zFbOld := zFb;
IF OpSvcDone THEN
    zSecSvc := 0;
    StartsSvc := 0;
    OpSvcDone := FALSE;
END_IF;
RunHrs := TO_REAL(zSec) / 3600.0;
RunHrsSvc := TO_REAL(zSecSvc) / 3600.0;
MaintDue := (RunHrsSvc >= MaintHrs) OR (StartsSvc >= MaintStarts);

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
