(* FB_ENERGY: energy figures of the compressed air station (the task, leak and energy monitoring). Called several
   times per task cycle; TS is the model time of one call.
   - Pwr = compressors + dryers. PAvg = compressor power through a 60 s first-order filter.
   - SpecNow = Pwr / (Flow x 0.06) in kW per m3/min (1 l/s = 0.06 m3/min), filtered 60 s; 0 while Flow < 1 l/s or
     the flow signal is bad (the filter starts again from the raw value).
   - Day totals: kWh from Pwr, m3 from Flow / 1000 per second (not while the flow signal is bad), unloaded kWh from
     PwrUnl, unloaded hours while PwrUnl > 0.5 kW, recoverable heat kWh. At DayPulse today becomes the previous day.
   - SpecDay = 60 x KwhDay / M3Day (0 below 1 m3), SpecPrev likewise; SpecHigh = SpecDay > Target with M3Day > 10.
   - CostDay = KwhDay x Price; CostMon = the days closed this month + today, restarted at MonPulse (a month that
     ends at midnight: the day is closed first, then the month restarts).
   - HeatKw = HeatFrac x PwrComp, HeatKwhDay, HeatEur = HeatKwhDay x HeatPrice.
   - KwhTot, M3Tot, KwhUnlTot, SpecTot: the same since OpRst.
   Precision: a REAL has about 7 digits, too few to add one call's share (a few Wh) to a day of thousands of kWh.
   Each call adds to the running minute; the minute goes into the day and into the running hour, the hour into
   the totals since OpRst. *)

(* ==== first call ==== *)
IF NOT zFirst THEN
    PAvg := PwrComp;
    SpecNow := 0.0;
    zSpecOn := FALSE;
    FOR k := 1 TO 5 DO
        zMin[k] := 0.0;
        zDay[k] := 0.0;
        zHr[k] := 0.0;
        zTot[k] := 0.0;
    END_FOR;
    zMinT := 0.0;
    zHrT := 0.0;
    zCostMonC := 0.0;
    zFirst := TRUE;
END_IF;
zRst := OpRst;
OpRst := FALSE;

(* ==== power and specific power ==== *)
Pwr := PwrComp + PwrDry;
zA := TS / (60.0 + TS);
PAvg := PAvg + zA * (PwrComp - PAvg);
IF FlowBad OR (Flow < 1.0) THEN
    SpecNow := 0.0;
    zSpecOn := FALSE;
ELSE
    zRaw := Pwr / (Flow * 0.06);
    IF zSpecOn THEN
        SpecNow := SpecNow + zA * (zRaw - SpecNow);
    ELSE
        SpecNow := zRaw;
        zSpecOn := TRUE;
    END_IF;
END_IF;
HeatKw := HeatFrac * PwrComp;

(* ==== totals ==== *)
zScl[1] := 1.0 / 3600.0;             (* kWs -> kWh *)
zScl[2] := 1.0;                      (* m3 *)
zScl[3] := 1.0 / 3600.0;
zScl[4] := 1.0 / 3600.0;             (* s -> h *)
zScl[5] := 1.0 / 3600.0;
zRate[1] := Pwr;
IF FlowBad THEN
    zRate[2] := 0.0;
ELSE
    zRate[2] := MAX(0.0, Flow) / 1000.0;
END_IF;
zRate[3] := PwrUnl;
IF PwrUnl > 0.5 THEN
    zRate[4] := 1.0;
ELSE
    zRate[4] := 0.0;
END_IF;
zRate[5] := HeatKw;
FOR k := 1 TO 5 DO
    zMin[k] := zMin[k] + zRate[k] * TS;
END_FOR;
zMinT := zMinT + TS;
IF (zMinT >= 60.0 - 0.0001) OR DayPulse OR zRst THEN
    FOR k := 1 TO 5 DO
        zV := zMin[k] * zScl[k];
        zDay[k] := zDay[k] + zV;
        zHr[k] := zHr[k] + zV;
        zMin[k] := 0.0;
    END_FOR;
    zMinT := 0.0;
END_IF;
zHrT := zHrT + TS;
IF zRst THEN                         (* restart the totals since OpRst *)
    FOR k := 1 TO 5 DO
        zHr[k] := 0.0;
        zTot[k] := 0.0;
    END_FOR;
    zHrT := 0.0;
ELSIF zHrT >= 3600.0 - 0.0001 THEN
    FOR k := 1 TO 5 DO
        zTot[k] := zTot[k] + zHr[k];
        zHr[k] := 0.0;
    END_FOR;
    zHrT := 0.0;
END_IF;

(* ==== day and month ==== *)
IF DayPulse THEN
    KwhPrev := zDay[1];
    M3Prev := zDay[2];
    KwhUnlPrev := zDay[3];
    IF zDay[2] >= 1.0 THEN
        SpecPrev := 60.0 * zDay[1] / zDay[2];
    ELSE
        SpecPrev := 0.0;
    END_IF;
    zCostMonC := zCostMonC + zDay[1] * Price;
    FOR k := 1 TO 5 DO
        zDay[k] := 0.0;
    END_FOR;
END_IF;
IF MonPulse THEN
    zCostMonC := 0.0;
END_IF;

(* ==== outputs ==== *)
KwhDay := zDay[1] + zMin[1] * zScl[1];
M3Day := zDay[2] + zMin[2] * zScl[2];
KwhUnlDay := zDay[3] + zMin[3] * zScl[3];
HrsUnlDay := zDay[4] + zMin[4] * zScl[4];
HeatKwhDay := zDay[5] + zMin[5] * zScl[5];
IF M3Day >= 1.0 THEN
    SpecDay := 60.0 * KwhDay / M3Day;
ELSE
    SpecDay := 0.0;
END_IF;
SpecHigh := (SpecDay > Target) AND (M3Day > 10.0);
CostDay := KwhDay * Price;
CostMon := zCostMonC + CostDay;
HeatEur := HeatKwhDay * HeatPrice;
KwhTot := zTot[1] + zHr[1] + zMin[1] * zScl[1];
M3Tot := zTot[2] + zHr[2] + zMin[2] * zScl[2];
KwhUnlTot := zTot[3] + zHr[3] + zMin[3] * zScl[3];
IF M3Tot >= 1.0 THEN
    SpecTot := 60.0 * KwhTot / M3Tot;
ELSE
    SpecTot := 0.0;
END_IF;
