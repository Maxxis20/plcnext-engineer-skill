(* FB_PEAK: peak power limit on the clock period and the shedding ladder. The ladder is a step chain: Step = the
   number of stages shed; a transition down (shed the next stage) needs the forecast above limit - ShedMarg % for
   ShedDly, a transition up (restore the last shed stage) needs its minimum off over and forecast + its kW x
   t_rem / T below limit - RestMarg % for RestDly. No transition in the last FreezeS of the period.
   Forecast Fc = (E + P1m x t_rem) / T, E the import energy of the running period (fixed on the clock, the way
   the network operator bills it), P1m the mean import of the last 60 s.
   A stage at its maximum off comes back (and stays on for the rest of the period) and the next one is shed at
   once; a restored stage is not shed again before its minimum on; a stage with nothing to shed is skipped.
   Nothing left and still over for ShedDly: AlmNotReach. Loads that must never be shed (lifts, emergency
   lighting, fire and smoke, server room, kitchen) are not in the ladder at all. *)

IF ResetMax THEN
    ResetMax := FALSE;
    MaxPeriodKWh := 0.0;
    EvN := 0;
    FOR i := 1 TO 16 DO
        EvLog[i] := 0;
        EvT[i] := 0;
    END_FOR;
END_IF;

IF Tick THEN
    pS := TO_DINT(PeriodMin) * 60;
    IF pS < 60 THEN
        pS := 3600;
    END_IF;
    pos := NowS MOD pS;
    (* a new period, or a clock jump: start the period's energy again *)
    IF NOT first OR NowS - lastS <> 1 OR pos = 0 THEN
        IF first AND pos = 0 AND NowS - lastS = 1 THEN
            LastPeriodKWh := EKWh;
            MaxPeriodKWh := MAX(MaxPeriodKWh, EKWh);
        END_IF;
        EKWh := 0.0;
        FOR k := 1 TO 8 DO
            back[k] := FALSE;
        END_FOR;
        IF NOT first THEN
            FOR k := 1 TO 8 DO
                onS[k] := 1000000.0;        (* after a start nothing waits for a minimum on *)
            END_FOR;
        END_IF;
        IF NOT first OR NowS - lastS <> 1 THEN
            FOR i := 0 TO 59 DO
                ring[i] := MAX(ImpKW, 0.0);
            END_FOR;
            ShedT := 0.0;
            RestT := 0.0;
        END_IF;
        first := TRUE;
    END_IF;
    lastS := NowS;
    EKWh := EKWh + MAX(ImpKW, 0.0) / 3600.0;
    ri := (ri + 1) MOD 60;
    ring[ri] := MAX(ImpKW, 0.0);
    rsum := 0.0;
    FOR i := 0 TO 59 DO
        rsum := rsum + ring[i];
    END_FOR;
    P1m := rsum / 60.0;
    TRem := TO_REAL(pS - pos);
    Fc := (EKWh + P1m * TRem / 3600.0) / (TO_REAL(pS) / 3600.0);
    zLim := LimitKW;
    IF RaiseToPeak AND MonthPeakKW > zLim THEN
        zLim := MonthPeakKW;
    END_IF;
    Lim := zLim;
    Frozen := TRem <= FreezeS;

    (* times of the stages *)
    FOR k := 1 TO NSt DO
        IF Shed[k] THEN
            offS[k] := offS[k] + 1.0;
        ELSE
            onS[k] := onS[k] + 1.0;
        END_IF;
    END_FOR;

    (* a stage at its maximum off comes back, the next one is shed at once *)
    want := FALSE;
    FOR k := 1 TO NSt DO
        IF Shed[k] AND StMaxOff[k] > 0.0 AND offS[k] >= StMaxOff[k] THEN
            Shed[k] := FALSE;
            back[k] := TRUE;
            onS[k] := 0.0;
            want := TRUE;
            IF EvN < 16 THEN
                EvN := EvN + 1;
                EvLog[EvN] := 100 + k;
                EvT[EvN] := NowS;
            END_IF;
        END_IF;
    END_FOR;

    (* shed: the first stage that is on, may be shed and has something to shed *)
    IF Fc > zLim * (1.0 - ShedMarg / 100.0) AND NOT Frozen THEN
        ShedT := ShedT + 1.0;
    ELSE
        ShedT := 0.0;
    END_IF;
    IF (ShedT >= ShedDly OR want) AND NOT Frozen THEN
        j := 0;
        FOR k := 1 TO NSt DO
            IF j = 0 AND NOT Shed[k] AND NOT back[k] AND StAvail[k] AND onS[k] >= StMinOn[k] THEN
                j := k;
            END_IF;
        END_FOR;
        IF j > 0 THEN
            Shed[j] := TRUE;
            offS[j] := 0.0;
            kwL[j] := StKW[j];
            Sheds := Sheds + 1;
            ShedT := 0.0;
            RestT := 0.0;
            IF EvN < 16 THEN
                EvN := EvN + 1;
                EvLog[EvN] := j;
                EvT[EvN] := NowS;
            END_IF;
            AlmNotReach := FALSE;
        ELSIF ShedT >= ShedDly THEN
            AlmNotReach := TRUE;
        END_IF;
    END_IF;
    IF Fc <= zLim THEN
        AlmNotReach := FALSE;
    END_IF;

    (* restore: the last shed stage, its minimum off over, the forecast with it back below the restore line *)
    j := 0;
    FOR k := 1 TO NSt DO
        IF Shed[k] THEN
            j := k;
        END_IF;
    END_FOR;
    want := FALSE;                                  (* no short-circuit AND here: index only inside the IF *)
    IF j > 0 THEN
        want := NOT Frozen AND offS[j] >= StMinOff[j] AND Fc + kwL[j] * TRem / TO_REAL(pS) < zLim * (1.0 - RestMarg / 100.0);
    END_IF;
    IF want THEN
        RestT := RestT + 1.0;
    ELSE
        RestT := 0.0;
    END_IF;
    IF RestT >= RestDly AND j > 0 THEN
        Shed[j] := FALSE;
        onS[j] := 0.0;
        Restores := Restores + 1;
        RestT := 0.0;
        IF EvN < 16 THEN
            EvN := EvN + 1;
            EvLog[EvN] := -j;
            EvT[EvN] := NowS;
        END_IF;
    END_IF;

    (* step and the stages' states for the page *)
    Step := 0;
    FOR k := 1 TO NSt DO
        IF Shed[k] THEN
            Step := Step + 1;
            IF offS[k] < StMinOff[k] THEN
                StState[k] := 1;
                StT[k] := StMinOff[k] - offS[k];
            ELSE
                StState[k] := 2;
                IF StMaxOff[k] > 0.0 THEN
                    StT[k] := StMaxOff[k] - offS[k];
                ELSE
                    StT[k] := 0.0;
                END_IF;
            END_IF;
        ELSIF back[k] THEN
            StState[k] := 3;
            StT[k] := TRem;
        ELSIF onS[k] < StMinOn[k] THEN
            StState[k] := 4;
            StT[k] := StMinOn[k] - onS[k];
        ELSIF NOT StAvail[k] THEN
            StState[k] := 5;
            StT[k] := 0.0;
        ELSE
            StState[k] := 0;
            StT[k] := 0.0;
        END_IF;
    END_FOR;
END_IF;
