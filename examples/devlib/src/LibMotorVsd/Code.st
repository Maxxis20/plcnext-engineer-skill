(* LibMotorVsd 2.1.0 (common form of 2026-12-31; TS 0 = the true time, see steps.py): motor on a variable speed drive, one direction. Everything of LibMotor 2.0.0 (modes Off / Man /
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

(* ---- number guards: written by guards.py, do not edit by hand ---- *)
(* parameters: a pin that is not a number gets its last good number back and sets ParLim (A4c) *)
zGd := FALSE;
IF (AutoSpd > -1.1E12) AND (AutoSpd < 1.1E12) THEN
    zgAutoSpd := AutoSpd;
ELSE
    zGd := TRUE;
    IF NOT ((zgAutoSpd > -1.1E12) AND (zgAutoSpd < 1.1E12)) THEN
        zgAutoSpd := 100.0;
    END_IF;
END_IF;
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
IF (SpdMin > -1.1E12) AND (SpdMin < 1.1E12) THEN
    zgSpdMin := SpdMin;
ELSE
    zGd := TRUE;
    IF NOT ((zgSpdMin > -1.1E12) AND (zgSpdMin < 1.1E12)) THEN
        zgSpdMin := 20.0;
    END_IF;
END_IF;
IF (SpdMax > -1.1E12) AND (SpdMax < 1.1E12) THEN
    zgSpdMax := SpdMax;
ELSE
    zGd := TRUE;
    IF NOT ((zgSpdMax > -1.1E12) AND (zgSpdMax < 1.1E12)) THEN
        zgSpdMax := 100.0;
    END_IF;
END_IF;
IF (RampUp > -1.1E12) AND (RampUp < 1.1E12) THEN
    zgRampUp := RampUp;
ELSE
    zGd := TRUE;
    IF NOT ((zgRampUp > -1.1E12) AND (zgRampUp < 1.1E12)) THEN
        zgRampUp := 10.0;
    END_IF;
END_IF;
IF (RampDn > -1.1E12) AND (RampDn < 1.1E12) THEN
    zgRampDn := RampDn;
ELSE
    zGd := TRUE;
    IF NOT ((zgRampDn > -1.1E12) AND (zgRampDn < 1.1E12)) THEN
        zgRampDn := 10.0;
    END_IF;
END_IF;
IF (SpdDevLim > -1.1E12) AND (SpdDevLim < 1.1E12) THEN
    zgSpdDevLim := SpdDevLim;
ELSE
    zGd := TRUE;
    IF NOT ((zgSpdDevLim > -1.1E12) AND (zgSpdDevLim < 1.1E12)) THEN
        zgSpdDevLim := 10.0;
    END_IF;
END_IF;
IF (SpdDevTime > -1.1E12) AND (SpdDevTime < 1.1E12) THEN
    zgSpdDevTime := SpdDevTime;
ELSE
    zGd := TRUE;
    IF NOT ((zgSpdDevTime > -1.1E12) AND (zgSpdDevTime < 1.1E12)) THEN
        zgSpdDevTime := 10.0;
    END_IF;
END_IF;
IF (AtSpdBand > -1.1E12) AND (AtSpdBand < 1.1E12) THEN
    zgAtSpdBand := AtSpdBand;
ELSE
    zGd := TRUE;
    IF NOT ((zgAtSpdBand > -1.1E12) AND (zgAtSpdBand < 1.1E12)) THEN
        zgAtSpdBand := 2.0;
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
IF (TS > -0.000001) AND (TS < 1.1E12) THEN
    zgTS := TS;
ELSE
    zGd := TRUE;
    IF NOT ((zgTS > -0.000001) AND (zgTS < 1.1E12)) THEN
        zgTS := 0.0;
    END_IF;
END_IF;
IF (OpSpd > -1.1E12) AND (OpSpd < 1.1E12) THEN
    zgOpSpd := OpSpd;
ELSE
    zGd := TRUE;
    IF NOT ((zgOpSpd > -1.1E12) AND (zgOpSpd < 1.1E12)) THEN
        zgOpSpd := 0.0;
    END_IF;
    OpSpd := zgOpSpd;
END_IF;
ziOpSpd := zgOpSpd;                (* the checked value: the block works on zgOpSpd from here on *)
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
IF NOT ((SpdSp > -1.1E12) AND (SpdSp < 1.1E12)) THEN
    SpdSp := 0.0;
END_IF;
IF NOT ((SpdRef > -1.0) AND (SpdRef < 101.0)) THEN
    SpdRef := 0.0;
    IF zCmd AND (Spd > -1.1E12) AND (Spd < 1.1E12) THEN
        SpdRef := LIMIT(0.0, Spd, LIMIT(0.0, zgSpdMax, 100.0));   (* running: from the speed *)
    ELSIF zCmd AND NOT Sim AND (SpdFb > -1.1E12) AND (SpdFb < 1.1E12) THEN
        SpdRef := LIMIT(0.0, SpdFb, LIMIT(0.0, zgSpdMax, 100.0));   (* Spd spoiled too: from the feedback *)
    END_IF;
END_IF;
IF NOT ((Spd > -1.1E12) AND (Spd < 1.1E12)) THEN
    Spd := 0.0;
END_IF;
IF NOT ((StartWait > -1.1E12) AND (StartWait < 1.1E12)) THEN
    StartWait := 0.0;
END_IF;
IF NOT ((RunHrs > -1.1E12) AND (RunHrs < 1.1E12)) THEN
    RunHrs := 0.0;
END_IF;
IF NOT ((RunHrsSvc > -1.1E12) AND (RunHrsSvc < 1.1E12)) THEN
    RunHrsSvc := 0.0;
END_IF;
IF NOT ((zSpF > -1.1E12) AND (zSpF < 1.1E12)) THEN
    zSpF := 0.0;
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
IF NOT ((zDevT > -0.000001) AND (zDevT < 1.1E12)) THEN
    zDevT := 0.0;
END_IF;
IF NOT ((zFbTm > -1.1E12) AND (zFbTm < 1.1E12)) THEN
    zFbTm := 0.0;
END_IF;
IF NOT ((zFbLs > -1.1E12) AND (zFbLs < 1.1E12)) THEN
    zFbLs := 0.0;
END_IF;
IF NOT ((zSpMn > -1.1E12) AND (zSpMn < 1.1E12)) THEN
    zSpMn := 0.0;
END_IF;
IF NOT ((zSpMx > -1.1E12) AND (zSpMx < 1.1E12)) THEN
    zSpMx := 0.0;
END_IF;
IF NOT ((zRUp > -1.1E12) AND (zRUp < 1.1E12)) THEN
    zRUp := 0.0;
END_IF;
IF NOT ((zRDn > -1.1E12) AND (zRDn < 1.1E12)) THEN
    zRDn := 0.0;
END_IF;
IF NOT ((zDevLm > -1.1E12) AND (zDevLm < 1.1E12)) THEN
    zDevLm := 0.0;
END_IF;
IF NOT ((zDevTm > -1.1E12) AND (zDevTm < 1.1E12)) THEN
    zDevTm := 0.0;
END_IF;
IF NOT ((zBand > -1.1E12) AND (zBand < 1.1E12)) THEN
    zBand := 0.0;
END_IF;
IF NOT ((zTgt > -1.1E12) AND (zTgt < 1.1E12)) THEN
    zTgt := 0.0;
END_IF;
IF NOT ((zGoal > -1.1E12) AND (zGoal < 1.1E12)) THEN
    zGoal := 0.0;
END_IF;
IF NOT ((zNth > -1.1E12) AND (zNth < 1.1E12)) THEN
    zNth := 0.0;
END_IF;
IF NOT ((zFrac > -0.000001) AND (zFrac < 2.0)) THEN
    zFrac := 0.0;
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
FOR iA := 1 TO 32 DO          (* a start age that is no number or below 0 counts as a start just now:
                                rather too few starts than too many *)
    IF NOT ((zA[iA] > -0.001) AND (zA[iA] < 1.1E12)) THEN
        zA[iA] := 0.0;
    END_IF;
END_FOR;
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
zRst := zgOpReset OR (ResetIn AND NOT zRstOld);
zRstOld := ResetIn;
zgOpReset := FALSE;
IF zgOpAck OR zRst THEN                (* a reset acknowledges too *)
    Unack := FALSE;
    zgOpAck := FALSE;
END_IF;

(* ---- parameters the block can work with: limited and shown (ParLim), never silently.
   MaxStarts above 32 (32) or below 0 (0); FbTime, FbLoss, SpdDevTime below one cycle (one cycle); SpdMax or SpdMin
   outside 0..100 (the nearer end); SpdMax below SpdMin (both act as SpdMin); RampUp or RampDn below 0 (0 = no
   ramp); SpdDevLim below 0 (0 = no supervision); AtSpdBand below 0 (0) ---- *)
zFbTm := zgFbTime;
zFbLs := zgFbLoss;
ParLim := (MaxStarts > 32) OR (MaxStarts < 0) OR (zgStartWin > 1000000.0) OR (zgStartWin < 0.0)   (* a negative window: no start limit *)
    OR (zgMaintHrs < 0.0);
IF zGd THEN ParLim := TRUE; END_IF;   (* guards.py: a parameter that was no number shows *)
IF zCTsLim THEN ParLim := TRUE; END_IF;   (* steps.py: TS above 30 s, or between 0 and 0.0005 s *)
IF zFbTm < zCLeast THEN               (* shorter than the task *)
    ParLim := TRUE;
END_IF;
IF zFbTm < zCyc THEN
    zFbTm := zCyc;                     (* a supervision time below one cycle: one cycle *)
END_IF;
IF zFbLs < zCLeast THEN               (* shorter than the task *)
    ParLim := TRUE;
END_IF;
IF zFbLs < zCyc THEN
    zFbLs := zCyc;
END_IF;
zDevTm := zgSpdDevTime;
IF zDevTm < zCLeast THEN               (* shorter than the task *)
    ParLim := TRUE;
END_IF;
IF zDevTm < zCyc THEN
    zDevTm := zCyc;
END_IF;
zSpMx := zgSpdMax;
IF zSpMx > 100.0 THEN
    zSpMx := 100.0;
    ParLim := TRUE;
END_IF;
IF zSpMx < 0.0 THEN
    zSpMx := 0.0;
    ParLim := TRUE;
END_IF;
zSpMn := zgSpdMin;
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
zRUp := zgRampUp;                      (* 0 = no ramp, the set value at once *)
IF zRUp < 0.0 THEN
    zRUp := 0.0;
    ParLim := TRUE;
END_IF;
zRDn := zgRampDn;
IF zRDn < 0.0 THEN
    zRDn := 0.0;
    ParLim := TRUE;
END_IF;
zDevLm := zgSpdDevLim;
IF zDevLm < 0.0 THEN
    zDevLm := 0.0;                   (* 0 = no speed supervision *)
    ParLim := TRUE;
END_IF;
zBand := zgAtSpdBand;
IF zBand < 0.0 THEN
    zBand := 0.0;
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

(* ---- field side: real, or simulated by the block (run feedback = command after 1 s, speed feedback = last
   cycle's SpdRef, motor protection healthy, drive ready, no drive fault) ---- *)
IF Sim THEN
    IF zCmd <> zSimCmd THEN
        zSimCmd := zCmd;
        zSimT := 0.0;
    END_IF;
    IF zSimT < 0.999 THEN
        zSimT := zSimT + zCyc;
    END_IF;
    IF zSimT >= 0.999 THEN
        zSimFb := zSimCmd;
    END_IF;
    zFb := zSimFb;
    zOvl := TRUE;
    zDrvR := TRUE;
    zDrvF := FALSE;
    zSpF := SpdRef;
    zSpNum := TRUE;
ELSE
    zSimCmd := FALSE;
    zSimFb := FALSE;
    zSimT := 0.0;
    zFb := RunFb;
    zOvl := OvlOk;
    zDrvR := DrvReady;
    zDrvF := NOT DrvOk;
    zSpNum := (SpdFb > -1.1E12) AND (SpdFb < 1.1E12);
    IF zSpNum THEN
        zSpF := SpdFb;
    ELSE
        zSpF := 0.0;                   (* a speed feedback that is no number: no speed, and a deviation (fault 6) *)
    END_IF;
END_IF;
Spd := zSpF;

(* ---- mode: Local overrides; Auto or Local -> Man keeps the run state (a ramp stop in progress is a stop) ---- *)
IF NOT LocRem THEN
    zMode := 3;
ELSE
    zMode := zgOpMode;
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
        zLossT := zLossT + zCyc;
        IF zLossT >= zFbLs + zCyc - 0.001 THEN   (* counted from the cycle after the edge: never early *)
            IF NOT Fault THEN
                FaultCode := 3;
            END_IF;
            Fault := TRUE;
        END_IF;
    ELSE
        zFbT := zFbT + zCyc;
        IF zFbT >= zFbTm + zCyc - 0.001 THEN
            IF NOT Fault THEN
                FaultCode := 1;
            END_IF;
            Fault := TRUE;
        END_IF;
    END_IF;
ELSIF zFb AND NOT zCmd THEN
    zFbT := 0.0;
    zLossT := 0.0;
    zOffT := zOffT + zCyc;
    IF zOffT >= zFbTm + zCyc - 0.001 THEN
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
IF zCmd AND (NOT zSpNum OR ((zDevLm > 0.0) AND (ABS(SpdRef - zSpF) > zDevLm))) THEN
    zDevT := zDevT + zCyc;
    IF zDevT >= zDevTm + zCyc - 0.001 THEN   (* counted from the cycle after the edge: never early *)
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
        zA[iA] := zA[iA] + TO_LREAL(zCyc);   (* LREAL: a REAL age stands still (1 ms: from 16 384 s on) *)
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
IF zgOpSpd > zSpMx THEN
    zgOpSpd := zSpMx;
END_IF;
IF zgOpSpd < zSpMn THEN
    zgOpSpd := zSpMn;
END_IF;
IF zMode = 2 THEN
    zTgt := zgAutoSpd;
    IF zTgt > zSpMx THEN
        zTgt := zSpMx;
    END_IF;
    IF zTgt < zSpMn THEN
        zTgt := zSpMn;
    END_IF;
    zgOpSpd := zTgt;                    (* Auto -> Man keeps the speed *)
ELSE
    zTgt := zgOpSpd;                    (* Man, Local (and Off, where it does not act) *)
END_IF;
IF zCmd THEN
    IF zStop THEN
        zGoal := 0.0;
    ELSE
        zGoal := zTgt;
    END_IF;
    IF (SpdRef < zGoal) AND (zRUp > 0.0) AND (SpdRef + zRUp * zCyc < zGoal) THEN
        SpdRef := SpdRef + zRUp * zCyc;
    ELSIF (SpdRef > zGoal) AND (zRDn > 0.0) AND (SpdRef - zRDn * zCyc > zGoal) THEN
        SpdRef := SpdRef - zRDn * zCyc;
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
AtSpeed := zCmd AND zFb AND NOT zStop AND (ABS(SpdRef - zTgt) < 0.001) AND (ABS(zSpF - SpdRef) <= zBand) AND zSpNum;
IlkAct := Tripped OR NOT zSaf OR (((zMode = 1) OR (zMode = 2)) AND NOT zPrc);

(* ---- counters: run seconds in whole seconds (DINT); frozen in Sim ---- *)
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
        zFrac := zFrac + zCyc;
        IF zFrac >= 1.0 THEN         (* whole seconds paid, as many as there are (a step may be up to 30 s): the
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
IF (zgOpSpd <> ziOpSpd) AND (OpSpd = ziOpSpd) THEN
    OpSpd := zgOpSpd;
END_IF;
(* ---- end of the in-out pins ---- *)
