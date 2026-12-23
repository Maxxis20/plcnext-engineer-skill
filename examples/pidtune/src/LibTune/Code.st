(* LibTune 1.0: one relay auto-tuner bound to one LibPid. The maths is TuneCore's; this block is the binding:
   - reads the loop (PV, set value, output, mode, limits, direction, span) and gives TuneCore the error in % of
     the span with the sign "positive = the output must rise", so a direct and a reverse loop tune alike;
   - drives the output only through the PID's tracking pins (TrkOn / TrkVal): the PID follows and takes over
     without a jump, its tuning is never touched until Apply;
   - units: LibPid's Kp is already % output per % of span and Ti, Td are seconds, so the proposal goes over as
     it is (a binding to a PID with a proportional band or repeats per minute converts here, see the README);
   - Apply keeps the old values, Undo (one level) puts them back; the tuning, the old values, the rule and the
     time of the last result are retained, and put back into the PID's variables after a restart. *)

IF zFirst THEN
    IF rSet THEN
        Kp := rKp;
        Ti := rTi;
        Td := rTd;
        Rule := rRule;
    END_IF;
    zFirst := FALSE;
END_IF;
IF (Rule < 1) OR (Rule > 3) THEN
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
    rOldKp := Kp;
    rOldTi := Ti;
    rOldTd := Td;
    rHasOld := TRUE;
    Kp := PKp;
    Ti := PTi;
    Td := PTd;
    Event := 5;
    zClose := TRUE;
ELSIF (Cmd = 4) AND rHasOld AND NOT zCore.Running THEN
    Kp := rOldKp;
    Ti := rOldTi;
    Td := rOldTd;
    rHasOld := FALSE;
    Event := 6;
END_IF;
Cmd := 0;

zCore(Start := zStart, Cancel := zAbort OR zClose, E := zE, U := Out, OutLo := OutLo, OutHi := OutHi,
      Auto := Mode = 2, PvBad := PvBad, Held := Ilk, GroupBusy := GroupBusy,
      D0 := D0, H0 := H0, TSet := TSet, Band := Band, TMax := TMax, Guard := Guard, Rule := Rule,
      KpMin := KpMin, KpMax := KpMax, TiMin := TiMin, TiMax := TiMax, TS := TS);

IF zCore.Event = 2 THEN
    rDate := DateNow;
    rTime := TimeNow;
END_IF;
IF zCore.Event > 0 THEN
    Event := zCore.Event;
END_IF;

TrkOn := zCore.TrkOn;
TrkVal := zCore.TrkVal;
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

(* units: LibPid takes the normalised values as they are *)
PKp := zCore.PKp;
PTi := zCore.PTi;
PTd := zCore.PTd;
ChKp := 0.0;
ChTi := 0.0;
ChTd := 0.0;
IF Valid THEN
    IF Kp > 0.0 THEN ChKp := (PKp - Kp) / Kp * 100.0; END_IF;
    IF Ti > 0.0 THEN ChTi := (PTi - Ti) / Ti * 100.0; END_IF;
    IF Td > 0.0 THEN ChTd := (PTd - Td) / Td * 100.0; END_IF;
END_IF;
IF Valid AND (zCore.Dz > 0.0) THEN
    Swing := Amp * D0 / zCore.Dz;   (* the last test scaled to the present relay amplitude *)
ELSE
    Swing := Guard;                 (* unknown: at most the PV guard, where the test stops *)
END_IF;

rKp := Kp;
rTi := Ti;
rTd := Td;
rRule := Rule;
rSet := TRUE;
OldKp := rOldKp;
OldTi := rOldTi;
OldTd := rOldTd;
HasOld := rHasOld;
TDate := rDate;
TTime := rTime;
