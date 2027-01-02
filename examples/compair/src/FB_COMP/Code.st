(* FB_COMP: one compressor of the station, the same block for a fixed load / unload machine and for a variable
   speed one (Vsd). It stands between the master control and the machine's own controller: the master asks
   (ReqRun, ReqLoad, SpdReq), the block decides when the machine may start, load, unload and stop.

   1. Modes (operator): 0 out of service (stopped, not available), 1 local (the faceplate's start / stop / load /
      unload / speed), 2 auto (the master). Avail = auto, remote, ready, no fault, mains present.
   2. Start: request, minimum stop MinStop over, fewer than MaxStarts starts in the last 60 min. A request that
      meets a spent start budget is refused: AlmRefused, NRefused counts it.
   3. Star-delta start TStar, then the machine may load. Fixed machine: minimum loaded MinLoad, minimum unloaded
      MinUnl between two loaded periods. Variable machine: it delivers from the end of the start and stops instead
      of unloading.
   4. Stop: with the run request off, an unloaded machine runs on for RunOn (RunOnMax while at most one start is
      left in the hour: every run-on minute is a bet on demand against a start), and never stops before MinRun.
   5. Fault (package fault, outlet temperature at TAlm, no running feedback): stop at once, latched; the operator's
      reset clears it when the cause is gone, and is passed to the machine as a pulse.
   6. Counters: hours running / loaded / unloaded, starts (hour, total), load cycles (hour, total), energy and
      unloaded energy (total, today, yesterday), service countdown. Kept over a stop / warm start.
   7. Every time counts TS (model seconds per call), so the block runs right under a time-warp.

   Chain (Step, StepTime, StepCond; the page shows the text):
     step 0 stopped        cond 1  waiting for a run request
                           cond 2  minimum stop not over
                           cond 3  start budget spent (refused)
                           cond 9  not permitted: out of service, not ready, not remote, no mains
     step 1 star-delta     cond 4  start time TStar and the running feedback
     step 2 unloaded       cond 5  a load request (and minimum unloaded over)
                           cond 6  run-on, then stop (and minimum run over)
     step 3 loaded         cond 7  the load request going (and minimum loaded over)
     step 4 fault          cond 8  operator reset with the cause gone *)

(* ==== first call after a program start ==== *)
IF NOT zFirst THEN
    IF NOT zrInit THEN
        FOR zI := 1 TO 12 DO
            zrSA[zI] := 1000000.0;
        END_FOR;
        zrLoadSec := TO_DINT(SetHrs * 3600.0);
        zrRunSec := zrLoadSec;
        zrInit := TRUE;
    END_IF;
    FOR zI := 1 TO 48 DO
        zLA[zI] := 1000000.0;
    END_FOR;
    zStopT := MinStop;               (* comes up rested *)
    zStep := 0;
    zFirst := TRUE;
END_IF;

(* ==== operator ==== *)
IF (OpMode < 0) OR (OpMode > 2) THEN
    OpMode := 0;
END_IF;
zMode := OpMode;
IF zMode <> zModeOld THEN            (* a mode change drops the local requests *)
    zLocRun := FALSE;
    zLocLoad := FALSE;
    zModeOld := zMode;
END_IF;
IF zMode = 1 THEN
    IF OpStart THEN
        zLocRun := TRUE;
    END_IF;
    IF OpLoad THEN
        zLocRun := TRUE;
        zLocLoad := TRUE;
    END_IF;
    IF OpUnl THEN
        zLocLoad := FALSE;
    END_IF;
    IF OpStop THEN
        zLocRun := FALSE;
        zLocLoad := FALSE;
    END_IF;
END_IF;
OpStart := FALSE;
OpStop := FALSE;
OpLoad := FALSE;
OpUnl := FALSE;
zRst := OpReset;
OpReset := FALSE;
IF OpSpd < 0.0 THEN
    OpSpd := 0.0;
END_IF;
IF OpSpd > 100.0 THEN
    OpSpd := 100.0;
END_IF;
IF EvRst THEN
    EvRst := FALSE;
    MinLoadSeen := 9999.0;
    MinUnlSeen := 9999.0;
END_IF;
IF OpHrsSet THEN
    OpHrsSet := FALSE;
    zrLoadSec := TO_DINT(SetHrs * 3600.0);
    zrRunSec := zrLoadSec + zrUnlSec;
END_IF;
IF OpSvcRst THEN
    OpSvcRst := FALSE;
    zrSvcSec := 0;
END_IF;

(* ==== start and load history: ages ==== *)
zMax := MaxStarts;
IF zMax < 1 THEN
    zMax := 1;
END_IF;
IF zMax > 12 THEN
    zMax := 12;
END_IF;
zN := 0;
FOR zI := 1 TO 12 DO
    IF zrSA[zI] < 900000.0 THEN
        zrSA[zI] := zrSA[zI] + TS;
    END_IF;
    IF zrSA[zI] < 3600.0 THEN
        zN := zN + 1;
    END_IF;
END_FOR;
StartsHr := zN;
BudgetLow := StartsHr >= (zMax - 1);
zN := 0;
FOR zI := 1 TO 48 DO
    IF zLA[zI] < 900000.0 THEN
        zLA[zI] := zLA[zI] + TS;
    END_IF;
    IF zLA[zI] < 3600.0 THEN
        zN := zN + 1;
    END_IF;
END_FOR;
CycHr := zN;

(* ==== fault latch ==== *)
RstOut := zRst;
IF zRst THEN
    zRstT := 3.0;                    (* the machine needs a moment to drop its own fault after the reset pulse *)
ELSIF zRstT > 0.0 THEN
    zRstT := zRstT - TS;
END_IF;
IF zrFault AND (zRstT > 0.0) AND NOT FltIn AND (TOut < TAlm) THEN
    zrFault := FALSE;
    zrCode := 0;
    zRstT := 0.0;
END_IF;
IF NOT zrFault THEN
    IF FltIn AND (zRstT <= 0.0) THEN
        zrFault := TRUE;
        zrCode := 1;
    ELSIF TOut >= TAlm THEN
        zrFault := TRUE;
        zrCode := 2;
    END_IF;
END_IF;

(* ==== requests ==== *)
zWantRun := FALSE;
zWantLoad := FALSE;
IF zMode = 2 THEN
    zWantRun := ReqRun OR ReqLoad;
    zWantLoad := ReqLoad;
ELSIF zMode = 1 THEN
    zWantRun := zLocRun;
    zWantLoad := zLocLoad;
END_IF;
IF Vsd THEN                          (* a variable machine delivers whenever it runs *)
    zWantLoad := zWantRun;
END_IF;
zPermit := Ready AND Supply AND NOT zrFault AND (zMode <> 0) AND (Remote OR (zMode = 1));
Avail := (zMode = 2) AND Remote AND Ready AND Supply AND NOT zrFault;

(* ==== the chain ==== *)
zRef := FALSE;
IF zrFault THEN
    IF zStep <> 4 THEN
        zStep := 4;
        zStopT := 0.0;
    END_IF;
ELSIF (zStep >= 1) AND (zStep <= 3) AND NOT zPermit THEN
    zStep := 0;                      (* out of service, not ready, taken to local at the machine, no mains: stop at once *)
    zStopT := 0.0;
END_IF;
IF zStep <> zStepOld THEN
    zStepT := 0.0;
    zStepOld := zStep;
END_IF;
zStepT := zStepT + TS;

CASE zStep OF
    0:  (* stopped *)
        zStopT := zStopT + TS;
        IF NOT zPermit THEN
            StepCond := 9;
        ELSIF NOT zWantRun THEN
            StepCond := 1;
        ELSIF zStopT < MinStop THEN
            StepCond := 2;
        ELSIF StartsHr >= zMax THEN
            StepCond := 3;
            zRef := TRUE;
        ELSE
            FOR zI := 0 TO 10 DO      (* a start: its age goes to the front of the history *)
                zrSA[12 - zI] := zrSA[11 - zI];
            END_FOR;
            zrSA[1] := 0.0;
            zrStarts := zrStarts + 1;
            zRunT := 0.0;
            zWasLd := FALSE;
            zStep := 1;
        END_IF;
    1:  (* star-delta start *)
        StepCond := 4;
        IF (zStepT >= TStar) AND RunFb THEN
            IF Vsd THEN
                zStep := 3;
                zLoadT := 0.0;
            ELSE
                zStep := 2;
                zUnlT := MinUnl;     (* the first loading needs no minimum unloaded time *)
                zOffT := 0.0;
            END_IF;
        ELSIF zStepT >= (TStar + 5.0) THEN
            zrFault := TRUE;
            zrCode := 3;
        END_IF;
    2:  (* running unloaded *)
        zUnlT := zUnlT + TS;
        IF zWantRun THEN
            zOffT := 0.0;
        ELSE
            zOffT := zOffT + TS;
        END_IF;
        zLim := RunOn;
        IF BudgetLow THEN
            zLim := RunOnMax;
        END_IF;
        IF zWantLoad THEN
            StepCond := 5;
            IF zUnlT >= MinUnl THEN
                IF zWasLd AND (zUnlT < MinUnlSeen) THEN
                    MinUnlSeen := zUnlT;
                END_IF;
                FOR zI := 0 TO 46 DO
                    zLA[48 - zI] := zLA[47 - zI];
                END_FOR;
                zLA[1] := 0.0;
                zrLoads := zrLoads + 1;
                zLoadT := 0.0;
                zStep := 3;
            END_IF;
        ELSIF NOT zWantRun THEN
            StepCond := 6;
            IF (zOffT >= zLim) AND (zRunT >= MinRun) THEN
                EvRunOn := zOffT;
                zStep := 0;
                zStopT := 0.0;
            END_IF;
        ELSE
            StepCond := 5;
        END_IF;
    3:  (* loaded *)
        zLoadT := zLoadT + TS;
        StepCond := 7;
        IF NOT zWantLoad AND (zLoadT >= MinLoad) THEN
            IF NOT Vsd THEN
                IF zLoadT < MinLoadSeen THEN
                    MinLoadSeen := zLoadT;
                END_IF;
                zWasLd := TRUE;
                zUnlT := 0.0;
                zOffT := 0.0;
                zStep := 2;
            ELSIF zRunT >= MinRun THEN
                zStep := 0;
                zStopT := 0.0;
            END_IF;
        END_IF;
    4:  (* fault *)
        zStopT := zStopT + TS;
        StepCond := 8;
        IF NOT zrFault THEN
            zStep := 0;
        END_IF;
END_CASE;
IF (zStep >= 1) AND (zStep <= 3) THEN
    zRunT := zRunT + TS;
END_IF;
IF zRef AND NOT zRefOld THEN
    NRefused := NRefused + 1;
END_IF;
zRefOld := zRef;

(* ==== outputs to the machine ==== *)
StartCmd := (zStep >= 1) AND (zStep <= 3);
LoadCmd := zStep = 3;
IF zMode = 1 THEN
    SpdOut := OpSpd;
ELSE
    SpdOut := SpdReq;
END_IF;

(* ==== state for the master and the page ==== *)
Running := RunFb;
Loaded := LoadFb;
Fault := zrFault;
FaultCode := zrCode;
Mode := zMode;
Step := zStep;
StepTime := zStepT;
IF zrFault THEN
    State := 4;
ELSIF zMode = 0 THEN
    State := 5;
ELSE
    State := zStep;
END_IF;
StartWait := 0.0;
IF (zStep = 0) OR (zStep = 4) THEN
    IF zStopT < MinStop THEN
        StartWait := MinStop - zStopT;
    END_IF;
    IF StartsHr >= zMax THEN
        zOld := 3600.0 - zrSA[zMax];  (* the oldest start that still counts leaves the hour then *)
        IF zOld > StartWait THEN
            StartWait := zOld;
        END_IF;
    END_IF;
END_IF;
StartOk := (zStep >= 1) AND (zStep <= 3);
IF (zStep = 0) AND zPermit AND (StartWait <= 0.0) THEN
    StartOk := TRUE;
END_IF;
RunOnLeft := 0.0;
IF (zStep = 2) AND NOT zWantRun THEN
    RunOnLeft := zLim - zOffT;
    IF (MinRun - zRunT) > RunOnLeft THEN
        RunOnLeft := MinRun - zRunT;
    END_IF;
    IF RunOnLeft < 0.0 THEN
        RunOnLeft := 0.0;
    END_IF;
END_IF;

(* ==== counters: whole seconds in a DINT, the fraction beside it ==== *)
IF RunFb THEN
    zrFr1 := zrFr1 + TS;
    WHILE zrFr1 >= 1.0 DO
        zrFr1 := zrFr1 - 1.0;
        zrRunSec := zrRunSec + 1;
        zrSvcSec := zrSvcSec + 1;
    END_WHILE;
    IF LoadFb THEN
        zrFr2 := zrFr2 + TS;
        WHILE zrFr2 >= 1.0 DO
            zrFr2 := zrFr2 - 1.0;
            zrLoadSec := zrLoadSec + 1;
        END_WHILE;
    ELSE
        zrFr3 := zrFr3 + TS;
        WHILE zrFr3 >= 1.0 DO
            zrFr3 := zrFr3 - 1.0;
            zrUnlSec := zrUnlSec + 1;
        END_WHILE;
    END_IF;
END_IF;
HrsRun := TO_REAL(zrRunSec) / 3600.0;
HrsLoad := TO_REAL(zrLoadSec) / 3600.0;
HrsUnl := TO_REAL(zrUnlSec) / 3600.0;
StartsTot := zrStarts;
NLoad := zrLoads;
SvcLeft := SvcInt - TO_REAL(zrSvcSec) / 3600.0;
SvcDue := SvcIn OR (SvcLeft <= 0.0);

zTR1 := FALSE;
zTA1 := FALSE;
zTR2 := FALSE;
zTA2 := FALSE;
zKwh(Flow := Pwr, Run := TRUE, ResetIn := DayPulse, TimeBase := 3600.0,
     PulseQty := 0.0, TS := TS, OpReset := zTR1, OpAck := zTA1,
     FlowBad := FALSE, Sim := FALSE, SimFlow := 0.0, Cutoff := 0.0, BadMode := 0, SubstVal := 0.0, Preset := 0.0,
     RollOver := 1000000, Unit := 'kWh');   (* every pin in every call *)
zKwhU(Flow := Pwr, Run := RunFb AND NOT LoadFb, ResetIn := DayPulse, TimeBase := 3600.0,
      PulseQty := 0.0, TS := TS, OpReset := zTR2, OpAck := zTA2,
     FlowBad := FALSE, Sim := FALSE, SimFlow := 0.0, Cutoff := 0.0, BadMode := 0, SubstVal := 0.0, Preset := 0.0,
     RollOver := 1000000, Unit := 'kWh');   (* every pin in every call *)
Kwh := zKwh.Total;
KwhDay := zKwh.TotalDay;
KwhPrev := zKwh.TotalPrev;
KwhUnl := zKwhU.Total;
KwhUnlDay := zKwhU.TotalDay;
KwhUnlPrev := zKwhU.TotalPrev;

(* ==== alarms ==== *)
AlmFault := zrFault AND (zrCode <> 2);
AlmTempA := zrFault AND (zrCode = 2);
IF TOut >= TWarn THEN
    zTw := TRUE;
ELSIF TOut < (TWarn - 2.0) THEN
    zTw := FALSE;
END_IF;
AlmTempW := zTw AND NOT AlmTempA;
AlmWarn := WarnIn;
AlmRefused := zRef;
AlmCycling := CycHr > CycMax;
AlmSvc := SvcLeft <= (0.0 - SvcOver);
