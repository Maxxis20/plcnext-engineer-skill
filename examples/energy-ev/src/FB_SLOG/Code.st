(* FB_SLOG: the session log, a ring of 200 lines (charger, start, end, kWh, spot cost, total cost, pauses, departure
   met / missed / none, at risk). Ev stores one line in the slot after the newest; the 201st line overwrites the
   oldest. Page 0..19 shows ten lines newest first as scalar outputs L1.. to L10.. (an operator page cannot index, and
   scalars avoid binding to an array element of a block's output). A line beyond what is stored shows No 0 and
   zeros. Session number of a line = Count - offset from the newest; the ring slot = NewestIdx - offset, wrapped.
   Generated with the ten line blocks by offline/kpi_slog_gen.py: change it there. Not retained: a Write and Start empties it. *)

IF Ev THEN
    zI := NewestIdx + 1;
    IF (zI < 1) OR (zI > 200) THEN
        zI := 1;
    END_IF;
    rCh[zI] := Ch;
    rSt[zI] := StartS;
    rEn[zI] := EndS;
    rKWh[zI] := KWh;
    rSp[zI] := SpotC;
    rCo[zI] := CostC;
    rPa[zI] := Pauses;
    rDe[zI] := DepMet;
    rRi[zI] := RiskFlag;
    NewestIdx := zI;
    Count := Count + 1;
    IF Stored < 200 THEN
        Stored := Stored + 1;
    END_IF;
END_IF;

PageAct := Page;
IF PageAct < 0 THEN
    PageAct := 0;
END_IF;
IF PageAct > 19 THEN
    PageAct := 19;
END_IF;
zO := PageAct * 10;
zNo := Count;
FOR i := 1 TO PageAct DO
    zNo := zNo - 10;
END_FOR;

(* line 1 *)
zOk := zO < Stored;
zI := NewestIdx - zO;
IF zI < 1 THEN
    zI := zI + 200;
END_IF;
IF zOk THEN
    L1No := zNo;
    L1Ch := rCh[zI];
    L1StartS := rSt[zI];
    L1EndS := rEn[zI];
    L1KWh := rKWh[zI];
    L1SpotC := rSp[zI];
    L1CostC := rCo[zI];
    L1Pauses := rPa[zI];
    L1Dep := rDe[zI];
    L1Risk := rRi[zI];
ELSE
    L1No := 0;
    L1Ch := 0;
    L1StartS := 0;
    L1EndS := 0;
    L1KWh := 0.0;
    L1SpotC := 0.0;
    L1CostC := 0.0;
    L1Pauses := 0;
    L1Dep := 0;
    L1Risk := FALSE;
END_IF;
zO := zO + 1;
zNo := zNo - 1;

(* line 2 *)
zOk := zO < Stored;
zI := NewestIdx - zO;
IF zI < 1 THEN
    zI := zI + 200;
END_IF;
IF zOk THEN
    L2No := zNo;
    L2Ch := rCh[zI];
    L2StartS := rSt[zI];
    L2EndS := rEn[zI];
    L2KWh := rKWh[zI];
    L2SpotC := rSp[zI];
    L2CostC := rCo[zI];
    L2Pauses := rPa[zI];
    L2Dep := rDe[zI];
    L2Risk := rRi[zI];
ELSE
    L2No := 0;
    L2Ch := 0;
    L2StartS := 0;
    L2EndS := 0;
    L2KWh := 0.0;
    L2SpotC := 0.0;
    L2CostC := 0.0;
    L2Pauses := 0;
    L2Dep := 0;
    L2Risk := FALSE;
END_IF;
zO := zO + 1;
zNo := zNo - 1;

(* line 3 *)
zOk := zO < Stored;
zI := NewestIdx - zO;
IF zI < 1 THEN
    zI := zI + 200;
END_IF;
IF zOk THEN
    L3No := zNo;
    L3Ch := rCh[zI];
    L3StartS := rSt[zI];
    L3EndS := rEn[zI];
    L3KWh := rKWh[zI];
    L3SpotC := rSp[zI];
    L3CostC := rCo[zI];
    L3Pauses := rPa[zI];
    L3Dep := rDe[zI];
    L3Risk := rRi[zI];
ELSE
    L3No := 0;
    L3Ch := 0;
    L3StartS := 0;
    L3EndS := 0;
    L3KWh := 0.0;
    L3SpotC := 0.0;
    L3CostC := 0.0;
    L3Pauses := 0;
    L3Dep := 0;
    L3Risk := FALSE;
END_IF;
zO := zO + 1;
zNo := zNo - 1;

(* line 4 *)
zOk := zO < Stored;
zI := NewestIdx - zO;
IF zI < 1 THEN
    zI := zI + 200;
END_IF;
IF zOk THEN
    L4No := zNo;
    L4Ch := rCh[zI];
    L4StartS := rSt[zI];
    L4EndS := rEn[zI];
    L4KWh := rKWh[zI];
    L4SpotC := rSp[zI];
    L4CostC := rCo[zI];
    L4Pauses := rPa[zI];
    L4Dep := rDe[zI];
    L4Risk := rRi[zI];
ELSE
    L4No := 0;
    L4Ch := 0;
    L4StartS := 0;
    L4EndS := 0;
    L4KWh := 0.0;
    L4SpotC := 0.0;
    L4CostC := 0.0;
    L4Pauses := 0;
    L4Dep := 0;
    L4Risk := FALSE;
END_IF;
zO := zO + 1;
zNo := zNo - 1;

(* line 5 *)
zOk := zO < Stored;
zI := NewestIdx - zO;
IF zI < 1 THEN
    zI := zI + 200;
END_IF;
IF zOk THEN
    L5No := zNo;
    L5Ch := rCh[zI];
    L5StartS := rSt[zI];
    L5EndS := rEn[zI];
    L5KWh := rKWh[zI];
    L5SpotC := rSp[zI];
    L5CostC := rCo[zI];
    L5Pauses := rPa[zI];
    L5Dep := rDe[zI];
    L5Risk := rRi[zI];
ELSE
    L5No := 0;
    L5Ch := 0;
    L5StartS := 0;
    L5EndS := 0;
    L5KWh := 0.0;
    L5SpotC := 0.0;
    L5CostC := 0.0;
    L5Pauses := 0;
    L5Dep := 0;
    L5Risk := FALSE;
END_IF;
zO := zO + 1;
zNo := zNo - 1;

(* line 6 *)
zOk := zO < Stored;
zI := NewestIdx - zO;
IF zI < 1 THEN
    zI := zI + 200;
END_IF;
IF zOk THEN
    L6No := zNo;
    L6Ch := rCh[zI];
    L6StartS := rSt[zI];
    L6EndS := rEn[zI];
    L6KWh := rKWh[zI];
    L6SpotC := rSp[zI];
    L6CostC := rCo[zI];
    L6Pauses := rPa[zI];
    L6Dep := rDe[zI];
    L6Risk := rRi[zI];
ELSE
    L6No := 0;
    L6Ch := 0;
    L6StartS := 0;
    L6EndS := 0;
    L6KWh := 0.0;
    L6SpotC := 0.0;
    L6CostC := 0.0;
    L6Pauses := 0;
    L6Dep := 0;
    L6Risk := FALSE;
END_IF;
zO := zO + 1;
zNo := zNo - 1;

(* line 7 *)
zOk := zO < Stored;
zI := NewestIdx - zO;
IF zI < 1 THEN
    zI := zI + 200;
END_IF;
IF zOk THEN
    L7No := zNo;
    L7Ch := rCh[zI];
    L7StartS := rSt[zI];
    L7EndS := rEn[zI];
    L7KWh := rKWh[zI];
    L7SpotC := rSp[zI];
    L7CostC := rCo[zI];
    L7Pauses := rPa[zI];
    L7Dep := rDe[zI];
    L7Risk := rRi[zI];
ELSE
    L7No := 0;
    L7Ch := 0;
    L7StartS := 0;
    L7EndS := 0;
    L7KWh := 0.0;
    L7SpotC := 0.0;
    L7CostC := 0.0;
    L7Pauses := 0;
    L7Dep := 0;
    L7Risk := FALSE;
END_IF;
zO := zO + 1;
zNo := zNo - 1;

(* line 8 *)
zOk := zO < Stored;
zI := NewestIdx - zO;
IF zI < 1 THEN
    zI := zI + 200;
END_IF;
IF zOk THEN
    L8No := zNo;
    L8Ch := rCh[zI];
    L8StartS := rSt[zI];
    L8EndS := rEn[zI];
    L8KWh := rKWh[zI];
    L8SpotC := rSp[zI];
    L8CostC := rCo[zI];
    L8Pauses := rPa[zI];
    L8Dep := rDe[zI];
    L8Risk := rRi[zI];
ELSE
    L8No := 0;
    L8Ch := 0;
    L8StartS := 0;
    L8EndS := 0;
    L8KWh := 0.0;
    L8SpotC := 0.0;
    L8CostC := 0.0;
    L8Pauses := 0;
    L8Dep := 0;
    L8Risk := FALSE;
END_IF;
zO := zO + 1;
zNo := zNo - 1;

(* line 9 *)
zOk := zO < Stored;
zI := NewestIdx - zO;
IF zI < 1 THEN
    zI := zI + 200;
END_IF;
IF zOk THEN
    L9No := zNo;
    L9Ch := rCh[zI];
    L9StartS := rSt[zI];
    L9EndS := rEn[zI];
    L9KWh := rKWh[zI];
    L9SpotC := rSp[zI];
    L9CostC := rCo[zI];
    L9Pauses := rPa[zI];
    L9Dep := rDe[zI];
    L9Risk := rRi[zI];
ELSE
    L9No := 0;
    L9Ch := 0;
    L9StartS := 0;
    L9EndS := 0;
    L9KWh := 0.0;
    L9SpotC := 0.0;
    L9CostC := 0.0;
    L9Pauses := 0;
    L9Dep := 0;
    L9Risk := FALSE;
END_IF;
zO := zO + 1;
zNo := zNo - 1;

(* line 10 *)
zOk := zO < Stored;
zI := NewestIdx - zO;
IF zI < 1 THEN
    zI := zI + 200;
END_IF;
IF zOk THEN
    L10No := zNo;
    L10Ch := rCh[zI];
    L10StartS := rSt[zI];
    L10EndS := rEn[zI];
    L10KWh := rKWh[zI];
    L10SpotC := rSp[zI];
    L10CostC := rCo[zI];
    L10Pauses := rPa[zI];
    L10Dep := rDe[zI];
    L10Risk := rRi[zI];
ELSE
    L10No := 0;
    L10Ch := 0;
    L10StartS := 0;
    L10EndS := 0;
    L10KWh := 0.0;
    L10SpotC := 0.0;
    L10CostC := 0.0;
    L10Pauses := 0;
    L10Dep := 0;
    L10Risk := FALSE;
END_IF;
