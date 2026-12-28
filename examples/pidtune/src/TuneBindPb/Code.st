(* TuneBindPb 1.0: the relay auto-tuner (TuneCore) bound to a PI with a proportional band and no tracking input
   (the PI block of the district heating example, unchanged). The binding:
   - sits as a selector between the PI and the actuator: while Drive is TRUE the actuator gets DriveVal; the PI is not
     held (it has no tracking pin) and integrates on during the test: at the hand-back its own output takes over;
   - units: the PI's gain is 100 / Pband % output per EU; normalised (% per % of span) KpN = span / Pband, so the
     proposal goes back as Pband = span / PKpN. Ti is seconds on both sides. The PI has no D: rule 3 is not offered;
   - Apply keeps the old values, Undo (one level) puts them back; all retained, put back after a restart. *)

(* the in-out pins are read once, here: a client's write in the middle of the call cannot reach the logic;
   at the end a pin the block changed is written back, unless a client wrote it meanwhile (then the next call
   takes that value) *)
ioPband := Pband;
ioTi := Ti;
ioCmd := Cmd;
ioRule := Rule;
inPband := ioPband;
inTi := ioTi;
inCmd := ioCmd;
inRule := ioRule;


IF zFirst THEN
    IF rSet THEN
        ioPband := rPb;
        ioTi := rTi;
        ioRule := rRule;
    END_IF;
    zFirst := FALSE;
END_IF;
IF (ioRule < 1) OR (ioRule > 2) THEN
    ioRule := 1;
END_IF;

zSpan := PvHi - PvLo;
IF zSpan < 0.001 THEN
    zSpan := 100.0;
END_IF;
IF Dir THEN
    zE := (Pv - Sp) / zSpan * 100.0;
ELSE
    zE := (Sp - Pv) / zSpan * 100.0;
END_IF;

zStart := ioCmd = 1;
zAbort := ioCmd = 2;
zClose := FALSE;
Event := 0;
IF (ioCmd = 3) AND zCore.Valid AND (zCore.Step = 4) THEN       (* only in Result: never in Idle, after an abort or twice *)
    rOldPb := ioPband;
    rOldTi := ioTi;
    rHasOld := TRUE;
    ioPband := PPband;
    ioTi := PTi;
    Event := 5;
    zClose := TRUE;
ELSIF (ioCmd = 4) AND rHasOld AND NOT zCore.Running THEN
    ioPband := rOldPb;
    ioTi := rOldTi;
    rHasOld := FALSE;
    Event := 6;
END_IF;
ioCmd := 0;

zCore(Start := zStart, Cancel := zAbort OR zClose, E := zE, U := Out, OutLo := OutLo, OutHi := OutHi,
      Auto := Auto, PvBad := PvBad, Held := Ilk, GroupBusy := GroupBusy,
      D0 := D0, H0 := H0, TSet := TSet, Band := Band, TMax := TMax, Guard := Guard, Rule := ioRule,
      KpMin := KpMin, KpMax := KpMax, TiMin := TiMin, TiMax := TiMax, TS := TS);

IF zCore.Event = 2 THEN
    rDate := DateNow;
    rTime := TimeNow;
END_IF;
IF zCore.Event > 0 THEN
    Event := zCore.Event;
END_IF;

Drive := zCore.TrkOn;
DriveVal := zCore.TrkVal;
Step := zCore.Step;
StepT := zCore.StepT;
RunT := zCore.RunT;
Running := zCore.Running;
Cycle := zCore.Cycle;
Good := zCore.Good;
Progress := zCore.Progress;
SetT := zCore.SetT;
Out0 := zCore.Out0;
Dz := zCore.Dz;
Hz := zCore.Hz;
Noise := zCore.Noise;
HalfMin := zCore.HalfMin;
Ku := zCore.Ku;
Tu := zCore.Tu;
Amp := zCore.Amp;
Clamp := zCore.Clamp;
Valid := zCore.Valid;
Reason := zCore.Reason;
Refused := zCore.Refused;

(* units: normalised gain -> proportional band of the PI *)
PKpN := zCore.PKp;
PTi := zCore.PTi;
IF ioPband > 0.0 THEN
    KpN := zSpan / ioPband;
ELSE
    KpN := 0.0;
END_IF;
IF PKpN > 0.0 THEN
    PPband := zSpan / PKpN;
ELSE
    PPband := 0.0;
END_IF;
ChPb := 0.0;
ChTi := 0.0;
IF Valid THEN
    IF ioPband > 0.0 THEN ChPb := (PPband - ioPband) / ioPband * 100.0; END_IF;
    IF ioTi > 0.0 THEN ChTi := (PTi - ioTi) / ioTi * 100.0; END_IF;
END_IF;
IF Valid AND (zCore.Dz > 0.0) THEN
    Swing := Amp * D0 / zCore.Dz;   (* the last test scaled to the present relay amplitude *)
ELSE
    Swing := Guard;                 (* unknown: at most the PV guard, where the test stops *)
END_IF;

rPb := ioPband;
rTi := ioTi;
rRule := ioRule;
rSet := TRUE;
OldPb := rOldPb;
OldTi := rOldTi;
HasOld := rHasOld;
TDate := rDate;
TTime := rTime;

(* ---- in-out pins back ---- *)
IF (ioPband <> inPband) AND (Pband = inPband) THEN
    Pband := ioPband;
END_IF;
IF (ioTi <> inTi) AND (Ti = inTi) THEN
    Ti := ioTi;
END_IF;
IF (ioCmd <> inCmd) AND (Cmd = inCmd) THEN
    Cmd := ioCmd;
END_IF;
IF (ioRule <> inRule) AND (Rule = inRule) THEN
    Rule := ioRule;
END_IF;
