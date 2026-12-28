(* LibTune 1.0: one relay auto-tuner bound to one LibPid. The maths is TuneCore's; this block is the binding:
   - reads the loop (PV, set value, output, mode, limits, direction, span) and gives TuneCore the error in % of
     the span with the sign "positive = the output must rise", so a direct and a reverse loop tune alike;
   - drives the output only through the PID's tracking pins (TrkOn / TrkVal): the PID follows and takes over
     without a jump, its tuning is never touched until Apply;
   - units: LibPid's Kp is already % output per % of span and Ti, Td are seconds, so the proposal goes over as
     it is (a binding to a PID with a proportional band or repeats per minute converts here, see the README);
   - Apply keeps the old values, Undo (one level) puts them back; the tuning, the old values, the rule and the
     time of the last result are retained, and put back into the PID's variables after a restart;
   - Apply and Undo write only values that fit (numbers, Kp above 0 up to 1E4, Ti 0 or 0.1 s up to 1E6 s, Td 0 up
     to 1E6 s), else refused 22; Apply is refused 21 when the span or the direction differ from the test's. Kept
     old values that do not fit are dropped (no Undo), a retained tuning that does not fit is not put back. *)

(* the in-out pins are read once, here: a client's write in the middle of the call cannot reach the logic;
   at the end a pin the block changed is written back, unless a client wrote it meanwhile (then the next call
   takes that value) *)
ioKp := Kp;
ioTi := Ti;
ioTd := Td;
ioCmd := Cmd;
ioRule := Rule;
inKp := ioKp;
inTi := ioTi;
inTd := ioTd;
inCmd := ioCmd;
inRule := ioRule;


(* the retained copies: what does not fit is dropped *)
(* a kept tuning is taken only as LibPid can use it: Ti exactly 0 (no I) or 0.1 s and more; 1E-30 is no "0" (G14) *)
zFitK := (rKp > -1.0E12) AND (rKp < 1.0E12) AND (rTi > -1.0E12) AND (rTi < 1.0E12) AND (rTd > -1.0E12) AND (rTd < 1.0E12) AND (rKp > 0.0) AND (rKp < 10000.001)
    AND ((rTi = 0.0) OR (rTi > 0.099999) AND (rTi < 1000000.001))
    AND (rTd > -0.000001) AND (rTd < 1000000.001);
IF NOT zFitK THEN
    rSet := FALSE;
END_IF;
zFitO := (rOldKp > -1.0E12) AND (rOldKp < 1.0E12) AND (rOldTi > -1.0E12) AND (rOldTi < 1.0E12) AND (rOldTd > -1.0E12) AND (rOldTd < 1.0E12) AND (rOldKp > 0.0) AND (rOldKp < 10000.001)
    AND ((rOldTi = 0.0) OR (rOldTi > 0.099999) AND (rOldTi < 1000000.001))
    AND (rOldTd > -0.000001) AND (rOldTd < 1000000.001);
IF rHasOld AND NOT zFitO THEN
    rHasOld := FALSE;
    rOldKp := 0.0;
    rOldTi := 0.0;
    rOldTd := 0.0;
END_IF;
IF NOT ((rPvLo > -1.0E12) AND (rPvLo < 1.0E12) AND (rPvHi > -1.0E12) AND (rPvHi < 1.0E12)) THEN
    rPvLo := 0.0;
    rPvHi := 0.0;                       (* the span of the result unknown: Apply refused *)
END_IF;

IF zFirst THEN
    IF rSet THEN
        ioKp := rKp;
        ioTi := rTi;
        ioTd := rTd;
        ioRule := rRule;
    END_IF;
    zFirst := FALSE;
END_IF;
IF (ioRule < 1) OR (ioRule > 3) THEN
    ioRule := 1;
END_IF;

zSpan := PvHi - PvLo;
IF NOT ((zSpan > 0.001) AND (zSpan < 1.0E12)) THEN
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
IF (ioCmd >= 1) AND (ioCmd <= 4) THEN
    zRefT := 0;                         (* a refusal of Apply / Undo is shown until the next command *)
END_IF;
zFitP := (PKp > -1.0E12) AND (PKp < 1.0E12) AND (PTi > -1.0E12) AND (PTi < 1.0E12) AND (PTd > -1.0E12) AND (PTd < 1.0E12) AND (PKp > 0.0) AND (PKp < 10000.001)
    AND (PTi > 0.099999) AND (PTi < 1000000.001) AND (PTd > -0.000001) AND (PTd < 1000000.001);
IF (ioCmd = 3) AND zCore.Valid AND (zCore.Step = 4) AND ((PvLo <> rPvLo) OR (PvHi <> rPvHi) OR (Dir <> rDir)) THEN
    zRefT := 21;                        (* the span or the direction changed since the test: the gain no longer fits *)
    Event := 4;
ELSIF (ioCmd = 3) AND zCore.Valid AND (zCore.Step = 4) AND NOT zFitP THEN
    zRefT := 22;
    Event := 4;
ELSIF (ioCmd = 3) AND zCore.Valid AND (zCore.Step = 4) THEN       (* only in Result: never in Idle, after an abort or twice *)
    rOldKp := ioKp;
    rOldTi := ioTi;
    rOldTd := ioTd;
    rHasOld := TRUE;
    ioKp := PKp;
    ioTi := PTi;
    ioTd := PTd;
    Event := 5;
    zClose := TRUE;
ELSIF (ioCmd = 4) AND rHasOld AND NOT zCore.Running AND NOT zFitO THEN
    zRefT := 22;
    Event := 4;
ELSIF (ioCmd = 4) AND rHasOld AND NOT zCore.Running THEN
    ioKp := rOldKp;
    ioTi := rOldTi;
    ioTd := rOldTd;
    rHasOld := FALSE;
    Event := 6;
END_IF;
ioCmd := 0;

zCore(Start := zStart, Cancel := zAbort OR zClose, E := zE, U := Out, OutLo := OutLo, OutHi := OutHi,
      Auto := Mode = 2, PvBad := PvBad, Held := Ilk, GroupBusy := GroupBusy,
      D0 := D0, H0 := H0, TSet := TSet, Band := Band, TMax := TMax, Guard := Guard, Rule := ioRule,
      KpMin := KpMin, KpMax := KpMax, TiMin := TiMin, TiMax := TiMax, TS := TS);

IF zCore.Event = 2 THEN
    rDate := DateNow;
    rTime := TimeNow;
    rPvLo := PvLo;                      (* the span and direction the result was measured with *)
    rPvHi := PvHi;
    rDir := Dir;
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
Dead := zCore.Dead;
NoTd := zCore.NoTd;
Valid := zCore.Valid;
Reason := zCore.Reason;
Refused := zCore.Refused;
IF zRefT > 0 THEN
    Refused := zRefT;
END_IF;

(* units: LibPid takes the normalised values as they are *)
PKp := zCore.PKp;
PTi := zCore.PTi;
PTd := zCore.PTd;
ChKp := 0.0;
ChTi := 0.0;
ChTd := 0.0;
IF Valid AND zFitP AND ((ioKp > -1.0E12) AND (ioKp < 1.0E12)) AND ((ioTi > -1.0E12) AND (ioTi < 1.0E12)) AND ((ioTd > -1.0E12) AND (ioTd < 1.0E12)) THEN
    IF ioKp > 0.0 THEN ChKp := (PKp - ioKp) / ioKp * 100.0; END_IF;
    IF ioTi > 0.0 THEN ChTi := (PTi - ioTi) / ioTi * 100.0; END_IF;
    IF ioTd > 0.0 THEN ChTd := (PTd - ioTd) / ioTd * 100.0; END_IF;
END_IF;
IF Valid AND (zCore.Dz > 0.0) AND ((Amp > -1.0E12) AND (Amp < 1.0E12)) AND (D0 > 0.0) AND (D0 < 1.0E6) THEN
    Swing := Amp * D0 / zCore.Dz;   (* the last test scaled to the present relay amplitude *)
ELSE
    Swing := Guard;                 (* unknown: at most the PV guard, where the test stops *)
END_IF;

IF (ioKp > -1.0E12) AND (ioKp < 1.0E12) AND (ioTi > -1.0E12) AND (ioTi < 1.0E12) AND (ioTd > -1.0E12) AND (ioTd < 1.0E12) AND (ioKp > 0.0) AND (ioKp < 10000.001)
    AND ((ioTi > -0.000001) AND (ioTi < 0.000001) OR (ioTi > 0.099999) AND (ioTi < 1000000.001))
    AND (ioTd > -0.000001) AND (ioTd < 1000000.001) THEN
    rKp := ioKp;                          (* only a tuning that fits is kept for a restart *)
    rTi := ioTi;
    rTd := ioTd;
    rSet := TRUE;
END_IF;
rRule := ioRule;
OldKp := rOldKp;
OldTi := rOldTi;
OldTd := rOldTd;
HasOld := rHasOld;
TDate := rDate;
TTime := rTime;

(* ---- in-out pins back ---- *)
IF (ioKp <> inKp) AND (Kp = inKp) THEN
    Kp := ioKp;
END_IF;
IF (ioTi <> inTi) AND (Ti = inTi) THEN
    Ti := ioTi;
END_IF;
IF (ioTd <> inTd) AND (Td = inTd) THEN
    Td := ioTd;
END_IF;
IF (ioCmd <> inCmd) AND (Cmd = inCmd) THEN
    Cmd := ioCmd;
END_IF;
IF (ioRule <> inRule) AND (Rule = inRule) THEN
    Rule := ioRule;
END_IF;
