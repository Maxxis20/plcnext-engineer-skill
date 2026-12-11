(* FB_TREAT: air treatment of the compressed air station: two refrigerant dryers duty / standby, wet air
   isolation of the halls, the dryer bypass, drain alarms and the filter cost note (the task, dryers and air
   quality). Called several times per task cycle; TS is the model time of one call, every timer counts TS.
   - Normal: the duty dryer runs with its valves open, the standby is stopped with its valves closed. Duty = 1 at
     the first call.
   - Changeover chain ChStep, only when the standby is available. Causes (ChCause): 1 dew point above DewChg for
     DewChgDly (valid signal), 2 duty not available, 3 operator OpSwap. EvChgT = s from the cause to the standby's
     run request (0 when the standby is free at once). After a changeover the dew point timer starts again from 0.
   - No dryer available: AlmNoDry, the requests follow availability, the duty's valves stay open (air path).
   - AlmDew: above DewAlm for DewAlmDly (not while DewBad), clears below DewAlm - 1.
   - Halls with isolate-on-wet and the operator enable: a new dew point alarm or an open bypass sets HallOk FALSE
     (the zone valve closes); only the operator reopens it, and only with no alarm and the bypass closed.
   - Bypass: allowed only while neither dryer is available (BypOk). Ask (OpByp) arms it for 10 s, confirm
     (OpBypCfm) opens it; closed only by the operator (OpBypClose). Asked while not allowed: refused, NBypRef + 1.
   - Drains: AlmDrain after DrainDly s of contact, clears with the contact.
   - Filter cost: DpClean = DpFil x (Flow / DryQ)^2; Cost = PAvg x 0.00065 x (dp - DpClean) x HYear x Price.

   ChStep  ChCond  waits for                                         next
   0       0       a cause and the standby available                 1
   1       1       standby running (30 s at most)                    2; time-out or standby lost -> 0, duty kept
   2       2       cool-down CoolT s, air still through the old duty 3; standby stopped or lost -> 0, duty kept
   3       3       new duty's valves open (60 s at most)             4; time-out or new duty lost -> 0, duty kept
   4       4       old dryer stopped, its valves closed (10 s at most)  0, Duty swapped, NChg + 1 *)

(* ==== first call ==== *)
IF NOT zFirst THEN
    Duty := 1;
    ChStep := 0;
    zChOld := 0;
    ChTime := 0.0;
    zFrom := 1;
    zTo := 2;
    zDewChgT := 0.0;
    zDewAlmT := 0.0;
    zCauseT := 0.0;
    zPendOld := FALSE;
    zDewOld := FALSE;
    zArmT := 0.0;
    DewPeak := -100.0;
    FOR i := 1 TO 4 DO
        zHallOk[i] := TRUE;
    END_FOR;
    FOR i := 1 TO 5 DO
        zDrT[i] := 0.0;
        zAlmDr[i] := FALSE;
    END_FOR;
    zFirst := TRUE;
END_IF;
IF (Duty < 1) OR (Duty > 2) THEN
    Duty := 1;
END_IF;

(* ==== inputs to arrays ==== *)
zAv[1] := Av1;
zAv[2] := Av2;
zRun[1] := Run1;
zRun[2] := Run2;
zDvOp[1] := DvOpened1;
zDvOp[2] := DvOpened2;
zDrain[1] := Drain1;
zDrain[2] := Drain2;
zDrain[3] := Drain3;
zDrain[4] := Drain4;
zDrain[5] := Drain5;
zIsoWet[1] := IsoWet1;
zIsoWet[2] := IsoWet2;
zIsoWet[3] := IsoWet3;
zIsoWet[4] := IsoWet4;
zIsoEn[1] := IsoEn1;
zIsoEn[2] := IsoEn2;
zIsoEn[3] := IsoEn3;
zIsoEn[4] := IsoEn4;
zIsoRst[1] := OpIsoRst1;
zIsoRst[2] := OpIsoRst2;
zIsoRst[3] := OpIsoRst3;
zIsoRst[4] := OpIsoRst4;

(* operator pulses: taken over and cleared in the same call *)
zSwap := OpSwap;
OpSwap := FALSE;
zBypAsk := OpByp;
OpByp := FALSE;
zBypCfm := OpBypCfm;
OpBypCfm := FALSE;
zBypCls := OpBypClose;
OpBypClose := FALSE;
zStatRst := StatRst;
StatRst := FALSE;
OpIsoRst1 := FALSE;
OpIsoRst2 := FALSE;
OpIsoRst3 := FALSE;
OpIsoRst4 := FALSE;

(* ==== dew point ==== *)
IF (NOT DewBad) AND (Dew > DewChg) THEN
    IF zDewChgT < 1000000.0 THEN
        zDewChgT := zDewChgT + TS;
    END_IF;
ELSE
    zDewChgT := 0.0;
END_IF;
IF (NOT DewBad) AND (Dew > DewAlm) THEN
    IF zDewAlmT < 1000000.0 THEN
        zDewAlmT := zDewAlmT + TS;
    END_IF;
ELSE
    zDewAlmT := 0.0;
END_IF;
IF zDewAlmT >= DewAlmDly - 0.001 THEN
    AlmDew := TRUE;
END_IF;
IF AlmDew AND (NOT DewBad) AND (Dew < DewAlm - 1.0) THEN
    AlmDew := FALSE;
END_IF;
IF zStatRst THEN
    DewPeak := -100.0;
END_IF;
IF (NOT DewBad) AND (Dew > DewPeak) THEN
    DewPeak := Dew;
END_IF;

(* ==== changeover chain ==== *)
zSb := 3 - Duty;
zCause := 0;
IF NOT zAv[Duty] THEN
    zCause := 2;
ELSIF zDewChgT >= DewChgDly - 0.001 THEN
    zCause := 1;
ELSIF zSwap THEN
    zCause := 3;
END_IF;
(* time from the cause being recognised (a cause may wait for the standby) *)
zPend := (ChStep = 0) AND (zCause > 0);
IF zPend AND zPendOld THEN
    IF zCauseT < 1000000.0 THEN
        zCauseT := zCauseT + TS;
    END_IF;
ELSIF zPend THEN
    zCauseT := 0.0;
END_IF;
zPendOld := zPend;

IF ChStep <> zChOld THEN             (* step entry *)
    ChTime := 0.0;
    zChOld := ChStep;
ELSE
    ChTime := ChTime + TS;
END_IF;
zChNext := ChStep;
CASE ChStep OF
0:  ChCond := 0;
    zFrom := Duty;
    zTo := zSb;
    IF (zCause > 0) AND zAv[zSb] THEN
        ChCause := zCause;
        EvChgT := zCauseT;
        zChNext := 1;                (* the standby is requested in this same call *)
    END_IF;
1:  ChCond := 1;
    IF NOT zAv[zTo] THEN
        zChNext := 0;
        zDewChgT := 0.0;
    ELSIF zRun[zTo] THEN
        zChNext := 2;
    ELSIF ChTime >= 30.0 - 0.001 THEN
        zChNext := 0;                (* no run feedback: the duty is kept *)
        zDewChgT := 0.0;
    END_IF;
2:  ChCond := 2;
    IF (NOT zAv[zTo]) OR (NOT zRun[zTo]) THEN
        zChNext := 0;
        zDewChgT := 0.0;
    ELSIF ChTime >= CoolT - 0.001 THEN
        zChNext := 3;
    END_IF;
3:  ChCond := 3;
    IF NOT zAv[zTo] THEN
        zChNext := 0;
        zDewChgT := 0.0;
    ELSIF zDvOp[zTo] THEN
        zChNext := 4;                (* the old duty's valves close from here *)
    ELSIF ChTime >= 60.0 - 0.001 THEN
        zChNext := 0;
        zDewChgT := 0.0;
    END_IF;
4:  ChCond := 4;
    IF (NOT zRun[zFrom]) OR (ChTime >= 10.0 - 0.001) THEN
        Duty := zTo;
        NChg := NChg + 1;
        zDewChgT := 0.0;             (* no ping-pong: the dew point delay starts again *)
        zChNext := 0;
    END_IF;
ELSE
    zChNext := 0;
END_CASE;
ChStep := zChNext;
zSb := 3 - Duty;

(* ==== dryer requests from the step ==== *)
AlmNoDry := (NOT zAv[1]) AND (NOT zAv[2]);
IF (ChStep = 1) OR (ChStep = 2) THEN
    zReq[zFrom] := TRUE;
    zReq[zTo] := TRUE;
    zDv[zFrom] := TRUE;
    zDv[zTo] := FALSE;               (* air still through the old duty *)
ELSIF ChStep = 3 THEN
    zReq[zFrom] := TRUE;
    zReq[zTo] := TRUE;
    zDv[zFrom] := TRUE;
    zDv[zTo] := TRUE;
ELSIF ChStep = 4 THEN
    zReq[zFrom] := FALSE;
    zReq[zTo] := TRUE;
    zDv[zFrom] := FALSE;
    zDv[zTo] := TRUE;
ELSIF NOT zAv[Duty] THEN
    zReq[1] := zAv[1];               (* no dryer to change to: run whatever is available *)
    zReq[2] := zAv[2];
    zDv[Duty] := TRUE;               (* the air keeps a path *)
    zDv[zSb] := FALSE;
ELSE
    zReq[Duty] := TRUE;
    zReq[zSb] := FALSE;
    zDv[Duty] := TRUE;
    zDv[zSb] := FALSE;
END_IF;

(* ==== bypass: manual, armed, confirmed, never automatic ==== *)
BypOk := AlmNoDry;
IF zBypAsk THEN
    IF BypOk THEN
        BypArm := TRUE;
        zArmT := 0.0;
    ELSE
        NBypRef := NBypRef + 1;
    END_IF;
ELSIF BypArm THEN
    zArmT := zArmT + TS;
END_IF;
IF BypArm AND ((zArmT >= 10.0 - 0.001) OR (NOT BypOk)) THEN
    BypArm := FALSE;
END_IF;
IF zBypCfm AND BypArm THEN
    BvReq := TRUE;
    BypArm := FALSE;
END_IF;
IF zBypCls THEN
    BvReq := FALSE;
    BypArm := FALSE;
END_IF;
AlmByp := BvOpened;
zBypOpen := BvOpened OR BvReq;

(* ==== hall isolation on wet air ==== *)
FOR i := 1 TO 4 DO
    IF zIsoWet[i] AND zIsoEn[i] THEN
        IF (AlmDew AND (NOT zDewOld)) OR zBypOpen THEN
            zHallOk[i] := FALSE;
        ELSIF zIsoRst[i] AND (NOT AlmDew) AND (NOT zBypOpen) THEN
            zHallOk[i] := TRUE;
        END_IF;
    ELSE
        zHallOk[i] := TRUE;
    END_IF;
END_FOR;
zDewOld := AlmDew;

(* ==== drains ==== *)
FOR i := 1 TO 5 DO
    IF zDrain[i] THEN
        IF zDrT[i] < 1000000.0 THEN
            zDrT[i] := zDrT[i] + TS;
        END_IF;
    ELSE
        zDrT[i] := 0.0;
    END_IF;
    zAlmDr[i] := zDrain[i] AND (zDrT[i] >= DrainDly - 0.001);
END_FOR;

(* ==== filter cost note ==== *)
IF DryQ > 0.0 THEN
    zRatio := Flow / DryQ;
ELSE
    zRatio := 0.0;
END_IF;
DpClean := DpFil * zRatio * zRatio;
Cost1 := PAvg * 0.00065 * MAX(0.0, Dpf1 - DpClean) * HYear * Price;
Cost2 := PAvg * 0.00065 * MAX(0.0, Dpf2 - DpClean) * HYear * Price;

(* ==== arrays to outputs ==== *)
Req1 := zReq[1];
Req2 := zReq[2];
DvReq1 := zDv[1];
DvReq2 := zDv[2];
HallOk1 := zHallOk[1];
HallOk2 := zHallOk[2];
HallOk3 := zHallOk[3];
HallOk4 := zHallOk[4];
AlmDrain1 := zAlmDr[1];
AlmDrain2 := zAlmDr[2];
AlmDrain3 := zAlmDr[3];
AlmDrain4 := zAlmDr[4];
AlmDrain5 := zAlmDr[5];
