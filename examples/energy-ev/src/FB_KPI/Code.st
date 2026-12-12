(* FB_KPI: the site's key figures from what the import, export and PV meters booked in this call (FB_METER.DeltaWh)
   and the chargers' power. Energy sums are DINT Wh; cost is DINT milli-cents (1 Wh x 1 c/kWh = 1 milli-cent) with
   the part below one milli-cent carried in a REAL (0 <= f < 1, floor made explicit), so nothing is lost at any
   size. Cost = import x CostNow - export x ExpNow, priced in the call the energy is booked. Self-consumption
   (PV - export) / PV, self-sufficiency (PV - export) / (import - export + PV), both 0..100 %. CO2 = import x Co2G.
   Month's peak: the highest complete clock-hour import with its hour's start; top three: the three highest clock
   hours on different days (a day gives only its highest: a higher hour of a day already listed replaces that
   day's entry). EV per charger: EvKW x TS integrated into whole Wh (hour, day, month, session); each whole Wh of a
   session is priced at SpotNow and CostNow of its call. A rising Plug starts a session (sums 0); its values stay
   after the end until the next session, for the session log. Order in a call: book, then close the hour, the day,
   the month (the energy of the call that ends an hour belongs to that hour). MonthP clears peak and top three. *)

IF NOT zFirst THEN
    zFirst := TRUE;
    zPkWh := -1;
    zPkS := -1;
    PrevPeakAtS := -1;
    FOR j := 1 TO 3 DO
        zTW[j] := -1;
        zTS[j] := -1;
        zTD[j] := -1;
    END_FOR;
END_IF;
zN := N;
IF zN < 0 THEN
    zN := 0;
END_IF;
IF zN > 16 THEN
    zN := 16;
END_IF;

(* ---- book the meters' steps of this call ---- *)
zImpH := zImpH + dImpWh;
zImpD := zImpD + dImpWh;
zImpM := zImpM + dImpWh;
zExpD := zExpD + dExpWh;
zExpM := zExpM + dExpWh;
zPvD := zPvD + dPvWh;
zPvM := zPvM + dPvWh;
zCostF := zCostF + TO_REAL(dImpWh) * CostNow - TO_REAL(dExpWh) * ExpNow;
IF (zCostF >= 1.0) OR (zCostF < 0.0) THEN
    zK := TO_DINT(zCostF);
    IF TO_REAL(zK) > zCostF THEN
        zK := zK - 1;
    END_IF;
    zCostH := zCostH + zK;
    zCostD := zCostD + zK;
    zCostM := zCostM + zK;
    zCostF := zCostF - TO_REAL(zK);
END_IF;

(* ---- EV per charger ---- *)
FOR i := 1 TO zN DO
    IF Plug[i] AND NOT zPlugOld[i] THEN
        zEvS[i] := 0;
        zSsW[i] := 0;
        zSsF[i] := 0.0;
        zScW[i] := 0;
        zScF[i] := 0.0;
    END_IF;
    zPlugOld[i] := Plug[i];
    IF EvKW[i] > 0.0 THEN
        zEvF[i] := zEvF[i] + EvKW[i] * TS / 3.6;
    END_IF;
    IF zEvF[i] >= 1.0 THEN
        zK := TO_DINT(zEvF[i]);
        IF TO_REAL(zK) > zEvF[i] THEN
            zK := zK - 1;
        END_IF;
        zEvF[i] := zEvF[i] - TO_REAL(zK);
        zEvH[i] := zEvH[i] + zK;
        zEvD[i] := zEvD[i] + zK;
        zEvM[i] := zEvM[i] + zK;
        IF Plug[i] THEN
            zEvS[i] := zEvS[i] + zK;
            zSsF[i] := zSsF[i] + TO_REAL(zK) * SpotNow;
            zScF[i] := zScF[i] + TO_REAL(zK) * CostNow;
        END_IF;
    END_IF;
    IF (zSsF[i] >= 1.0) OR (zSsF[i] < 0.0) THEN
        zK := TO_DINT(zSsF[i]);
        IF TO_REAL(zK) > zSsF[i] THEN
            zK := zK - 1;
        END_IF;
        zSsW[i] := zSsW[i] + zK;
        zSsF[i] := zSsF[i] - TO_REAL(zK);
    END_IF;
    IF (zScF[i] >= 1.0) OR (zScF[i] < 0.0) THEN
        zK := TO_DINT(zScF[i]);
        IF TO_REAL(zK) > zScF[i] THEN
            zK := zK - 1;
        END_IF;
        zScW[i] := zScW[i] + zK;
        zScF[i] := zScF[i] - TO_REAL(zK);
    END_IF;
END_FOR;

(* ---- an hour closes: peak, top three ---- *)
IF HourP THEN
    zW := zImpH;
    zHs := NowS - 3600;
    IF zHs < 0 THEN
        zHs := 0;
    END_IF;
    zDay := zHs / 86400;
    IF zW > zPkWh THEN
        zPkWh := zW;
        zPkS := zHs;
    END_IF;
    (* the day already listed? a higher hour replaces its entry, a lower one is dropped *)
    zF := 0;
    FOR j := 1 TO 3 DO
        IF (zTW[j] >= 0) AND (zTD[j] = zDay) THEN
            zF := j;
        END_IF;
    END_FOR;
    zIns := TRUE;
    IF zF > 0 THEN
        IF zW > zTW[zF] THEN
            FOR j := zF TO 2 DO
                zTW[j] := zTW[j + 1];
                zTS[j] := zTS[j + 1];
                zTD[j] := zTD[j + 1];
            END_FOR;
            zTW[3] := -1;
            zTS[3] := -1;
            zTD[3] := -1;
        ELSE
            zIns := FALSE;
        END_IF;
    END_IF;
    IF zIns THEN
        zP := 0;
        FOR j := 1 TO 3 DO
            IF (zP = 0) AND (zW > zTW[j]) THEN
                zP := j;
            END_IF;
        END_FOR;
        IF zP > 0 THEN
            IF zP <= 2 THEN
                zTW[3] := zTW[2];
                zTS[3] := zTS[2];
                zTD[3] := zTD[2];
            END_IF;
            IF zP = 1 THEN
                zTW[2] := zTW[1];
                zTS[2] := zTS[1];
                zTD[2] := zTD[1];
            END_IF;
            zTW[zP] := zW;
            zTS[zP] := zHs;
            zTD[zP] := zDay;
        END_IF;
    END_IF;
    zImpPH := zImpH;
    zImpH := 0;
    zCostPH := zCostH;
    zCostH := 0;
    FOR i := 1 TO 16 DO
        zEvH[i] := 0;
    END_FOR;
END_IF;

IF DayP THEN
    zImpD := 0;
    zExpD := 0;
    zPvD := 0;
    zCostPD := zCostD;
    zCostD := 0;
    FOR i := 1 TO 16 DO
        zEvD[i] := 0;
    END_FOR;
END_IF;

IF MonthP THEN
    zImpM := 0;
    zExpM := 0;
    zPvM := 0;
    zCostPM := zCostM;
    zCostM := 0;
    IF zPkWh >= 0 THEN
        PrevPeakKWh := TO_REAL(zPkWh) / 1000.0;
    ELSE
        PrevPeakKWh := 0.0;
    END_IF;
    PrevPeakAtS := zPkS;
    zPkWh := -1;
    zPkS := -1;
    FOR j := 1 TO 3 DO
        zTW[j] := -1;
        zTS[j] := -1;
        zTD[j] := -1;
    END_FOR;
    FOR i := 1 TO 16 DO
        zEvM[i] := 0;
    END_FOR;
END_IF;

(* ---- outputs ---- *)
ImpHourKWh := TO_REAL(zImpH) / 1000.0;
ImpPrevHourKWh := TO_REAL(zImpPH) / 1000.0;
ImpDayKWh := TO_REAL(zImpD) / 1000.0;
ImpMonthKWh := TO_REAL(zImpM) / 1000.0;
ExpDayKWh := TO_REAL(zExpD) / 1000.0;
PvDayKWh := TO_REAL(zPvD) / 1000.0;
ConsDayKWh := TO_REAL(zImpD - zExpD + zPvD) / 1000.0;
ConsMonthKWh := TO_REAL(zImpM - zExpM + zPvM) / 1000.0;
CostHourC := TO_REAL(zCostH) / 1000.0;
CostPrevHourC := TO_REAL(zCostPH) / 1000.0;
CostDayC := TO_REAL(zCostD) / 1000.0;
CostPrevDayC := TO_REAL(zCostPD) / 1000.0;
CostMonthC := TO_REAL(zCostM) / 1000.0;
CostPrevMonthC := TO_REAL(zCostPM) / 1000.0;

SelfConsDay := 0.0;
IF zPvD > 0 THEN
    SelfConsDay := MIN(100.0, MAX(0.0, 100.0 * TO_REAL(zPvD - zExpD) / TO_REAL(zPvD)));
END_IF;
SelfConsMonth := 0.0;
IF zPvM > 0 THEN
    SelfConsMonth := MIN(100.0, MAX(0.0, 100.0 * TO_REAL(zPvM - zExpM) / TO_REAL(zPvM)));
END_IF;
SelfSuffDay := 0.0;
zC := zImpD - zExpD + zPvD;
IF zC > 0 THEN
    SelfSuffDay := MIN(100.0, MAX(0.0, 100.0 * TO_REAL(zPvD - zExpD) / TO_REAL(zC)));
END_IF;
SelfSuffMonth := 0.0;
zC := zImpM - zExpM + zPvM;
IF zC > 0 THEN
    SelfSuffMonth := MIN(100.0, MAX(0.0, 100.0 * TO_REAL(zPvM - zExpM) / TO_REAL(zC)));
END_IF;
Co2DayKg := TO_REAL(zImpD) * Co2G / 1000000.0;
Co2MonthKg := TO_REAL(zImpM) * Co2G / 1000000.0;

IF zPkWh >= 0 THEN
    PeakKWh := TO_REAL(zPkWh) / 1000.0;
ELSE
    PeakKWh := 0.0;
END_IF;
PeakAtS := zPkS;
Top1KWh := 0.0;
Top2KWh := 0.0;
Top3KWh := 0.0;
IF zTW[1] >= 0 THEN
    Top1KWh := TO_REAL(zTW[1]) / 1000.0;
END_IF;
IF zTW[2] >= 0 THEN
    Top2KWh := TO_REAL(zTW[2]) / 1000.0;
END_IF;
IF zTW[3] >= 0 THEN
    Top3KWh := TO_REAL(zTW[3]) / 1000.0;
END_IF;
Top1S := zTS[1];
Top2S := zTS[2];
Top3S := zTS[3];

FOR i := 1 TO zN DO
    EvHourKWh[i] := TO_REAL(zEvH[i]) / 1000.0;
    EvDayKWh[i] := TO_REAL(zEvD[i]) / 1000.0;
    EvMonthKWh[i] := TO_REAL(zEvM[i]) / 1000.0;
    SessKWh[i] := TO_REAL(zEvS[i]) / 1000.0;
    SessSpotC[i] := (TO_REAL(zSsW[i]) + zSsF[i]) / 1000.0;
    SessCostC[i] := (TO_REAL(zScW[i]) + zScF[i]) / 1000.0;
END_FOR;
