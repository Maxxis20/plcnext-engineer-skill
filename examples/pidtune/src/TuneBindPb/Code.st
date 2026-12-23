(* TuneBindPb 1.0: the relay auto-tuner (TuneCore) bound to a PI with a proportional band and no tracking input
   (the PI block of the district heating example, unchanged). The binding:
   - sits as a selector between the PI and the actuator: while Drive is TRUE the actuator gets DriveVal; the PI is not
     held (it has no tracking pin) and integrates on during the test: at the hand-back its own output takes over;
   - units: the PI's gain is 100 / Pband % output per EU; normalised (% per % of span) KpN = span / Pband, so the
     proposal goes back as Pband = span / PKpN. Ti is seconds on both sides. The PI has no D: rule 3 is not offered;
   - Apply keeps the old values, Undo (one level) puts them back; all retained, put back after a restart. *)

IF zFirst THEN
    IF rSet THEN
        Pband := rPb;
        Ti := rTi;
        Rule := rRule;
    END_IF;
    zFirst := FALSE;
END_IF;
IF (Rule < 1) OR (Rule > 2) THEN
    Rule := 1;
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

zStart := Cmd = 1;
zAbort := Cmd = 2;
zClose := FALSE;
Event := 0;
IF (Cmd = 3) AND zCore.Valid AND (zCore.Step = 4) THEN       (* only in Result: never in Idle, after an abort or twice *)
    rOldPb := Pband;
    rOldTi := Ti;
    rHasOld := TRUE;
    Pband := PPband;
    Ti := PTi;
    Event := 5;
    zClose := TRUE;
ELSIF (Cmd = 4) AND rHasOld AND NOT zCore.Running THEN
    Pband := rOldPb;
    Ti := rOldTi;
    rHasOld := FALSE;
    Event := 6;
END_IF;
Cmd := 0;

zCore(Start := zStart, Cancel := zAbort OR zClose, E := zE, U := Out, OutLo := OutLo, OutHi := OutHi,
      Auto := Auto, PvBad := PvBad, Held := Ilk, GroupBusy := GroupBusy,
      D0 := D0, H0 := H0, TSet := TSet, Band := Band, TMax := TMax, Guard := Guard, Rule := Rule,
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
IF Pband > 0.0 THEN
    KpN := zSpan / Pband;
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
    IF Pband > 0.0 THEN ChPb := (PPband - Pband) / Pband * 100.0; END_IF;
    IF Ti > 0.0 THEN ChTi := (PTi - Ti) / Ti * 100.0; END_IF;
END_IF;
IF Valid AND (zCore.Dz > 0.0) THEN
    Swing := Amp * D0 / zCore.Dz;   (* the last test scaled to the present relay amplitude *)
ELSE
    Swing := Guard;                 (* unknown: at most the PV guard, where the test stops *)
END_IF;

rPb := Pband;
rTi := Ti;
rRule := Rule;
rSet := TRUE;
OldPb := rOldPb;
OldTi := rOldTi;
HasOld := rHasOld;
TDate := rDate;
TTime := rTime;
