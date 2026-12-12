(* FB_SPOT: the spot price of the site, everything on Tick. Pr / Kn hold 48 hours from today 00:00 of the model day
   ([24] = tomorrow 00:00). Src 1 (profile): rebuilt every Tick from ProfToday / ProfTom by the parity of
   DayNow - ProfDay (even: today, tomorrow; odd: swapped); tomorrow unknown while TomMissing. Src 0 (live, from the
   MQTT bridge): Pr[LiveHour + i] := LiveP[i] for i < LiveKnown while LiveOK, earlier hours of today kept; at the
   model's midnight the array shifts ([0..23] := [24..47], tomorrow unknown until it arrives); a clock jump other than
   +1 day or a change of the source drops every hour. Valid = (profile or LiveOK) AND the running hour known AND
   every known hour inside -50..+400 c/kWh AND NOT ForceInvalid. Rank of the running hour among the known hours of
   the next 24 h (1 = cheapest, equal prices share the rank); with fewer than 24 known the expensive ranks move down
   by the hours missing. Signal (hysteresis): price <= 0 cheap; spread < MinSpread normal; normal -> cheap at
   rank <= CheapRank, back above CheapLeave; normal -> expensive at rank >= ExpRank, back below ExpLeave. Not valid,
   or tomorrow missing at or after AlmTomH: alarm, normal. Version counts every change of Pr, Kn or Valid. *)

IF Tick OR NOT zInit THEN
    DayNow := NowS / 86400;
    HourNow := TO_INT((NowS MOD 86400) / 3600);
    zChg := FALSE;

    (* ---- the day: shift at midnight, drop after a jump or a source change ---- *)
    IF (NOT zInit) OR (Src <> zSrc) OR ((DayNow <> zDay) AND (DayNow <> zDay + 1)) THEN
        IF zInit THEN
            Drops := Drops + 1;
        END_IF;
        IF Src <> 1 THEN
            FOR i := 0 TO 47 DO
                IF Kn[i] THEN
                    Kn[i] := FALSE;
                    zChg := TRUE;
                END_IF;
                Pr[i] := 0.0;
            END_FOR;
        END_IF;
    ELSIF (DayNow = zDay + 1) AND (Src <> 1) THEN
        FOR i := 0 TO 23 DO
            Pr[i] := Pr[i + 24];
            Kn[i] := Kn[i + 24];
            Pr[i + 24] := 0.0;
            Kn[i + 24] := FALSE;
        END_FOR;
        zChg := TRUE;
        Shifts := Shifts + 1;
    END_IF;
    zDay := DayNow;
    zSrc := Src;
    zInit := TRUE;

    (* ---- fill ---- *)
    IF Src = 1 THEN
        zK := DayNow - ProfDay;
        zEven := (((zK MOD 2) + 2) MOD 2) = 0;
        FOR i := 0 TO 23 DO
            IF zEven THEN
                zP := ProfToday[i];
            ELSE
                zP := ProfTom[i];
            END_IF;
            IF (Pr[i] <> zP) OR (NOT Kn[i]) THEN
                Pr[i] := zP;
                Kn[i] := TRUE;
                zChg := TRUE;
            END_IF;
            IF TomMissing THEN
                zP := 0.0;
            ELSIF zEven THEN
                zP := ProfTom[i];
            ELSE
                zP := ProfToday[i];
            END_IF;
            zB := NOT TomMissing;
            IF (Pr[i + 24] <> zP) OR (Kn[i + 24] <> zB) THEN
                Pr[i + 24] := zP;
                Kn[i + 24] := zB;
                zChg := TRUE;
            END_IF;
        END_FOR;
    ELSIF LiveOK THEN
        FOR i := 0 TO MIN(LiveKnown, 48) - 1 DO
            j := LiveHour + i;
            IF (j >= 0) AND (j <= 47) THEN
                IF (Pr[j] <> LiveP[i]) OR (NOT Kn[j]) THEN
                    Pr[j] := LiveP[i];
                    Kn[j] := TRUE;
                    zChg := TRUE;
                END_IF;
            END_IF;
        END_FOR;
    END_IF;

    (* ---- plausibility, counts, validity ---- *)
    Plaus := TRUE;
    TomKnown := TRUE;
    NKnown := 0;
    FOR i := 0 TO 47 DO
        IF Kn[i] THEN
            NKnown := NKnown + 1;
            IF (Pr[i] < -50.0) OR (Pr[i] > 400.0) THEN
                Plaus := FALSE;
            END_IF;
        ELSIF i >= 24 THEN
            TomKnown := FALSE;
        END_IF;
    END_FOR;
    Valid := ((Src = 1) OR LiveOK) AND Kn[HourNow] AND (NOT ForceInvalid) AND Plaus;
    IF Valid <> zValid THEN
        zValid := Valid;
        zChg := TRUE;
    END_IF;
    IF zChg THEN
        Version := Version + 1;
    END_IF;

    (* ---- the running hour ---- *)
    IF Kn[HourNow] THEN
        PNow := Pr[HourNow];
    ELSE
        PNow := 0.0;
    END_IF;
    CostNow := PNow + MarginC + NetC + TaxC;
    ExpNow := PNow - ExpFeeC;

    (* ---- rank and spread in the next 24 h ---- *)
    NWin := 0;
    nLess := 0;
    PMin := 0.0;
    PMax := 0.0;
    FOR i := HourNow TO HourNow + 23 DO
        IF Kn[i] THEN
            IF NWin = 0 THEN
                PMin := Pr[i];
                PMax := Pr[i];
            ELSE
                PMin := MIN(PMin, Pr[i]);
                PMax := MAX(PMax, Pr[i]);
            END_IF;
            NWin := NWin + 1;
            IF Pr[i] < PNow THEN
                nLess := nLess + 1;
            END_IF;
        END_IF;
    END_FOR;
    IF Kn[HourNow] THEN
        Rank := nLess + 1;
    ELSE
        Rank := 0;
    END_IF;
    Spread := PMax - PMin;
    zErk := ExpRank - (24 - NWin);
    zElv := ExpLeave - (24 - NWin);

    (* ---- alarms and the signal ---- *)
    AlmInvalid := NOT Valid;
    AlmTomMissing := (HourNow >= AlmTomH) AND (NOT TomKnown);
    IF (NOT Valid) OR AlmTomMissing THEN
        zSig := 0;
    ELSIF PNow <= 0.0 THEN
        zSig := 1;
    ELSIF Spread < MinSpread THEN
        zSig := 0;
    ELSE
        IF (zSig = 1) AND (Rank > CheapLeave) THEN
            zSig := 0;
        ELSIF (zSig = 2) AND (Rank < zElv) THEN
            zSig := 0;
        END_IF;
        IF zSig = 0 THEN
            IF Rank <= CheapRank THEN
                zSig := 1;
            ELSIF Rank >= zErk THEN
                zSig := 2;
            END_IF;
        END_IF;
    END_IF;
    Signal := zSig;

    CASE Signal OF
        1:  HwSet := HwCheap;
            PreCool := 0.0 - PreCoolK;
        2:  HwSet := HwExp;
            PreCool := PreCoolK;
    ELSE
        HwSet := HwNormal;
        PreCool := 0.0;
    END_CASE;
END_IF;
