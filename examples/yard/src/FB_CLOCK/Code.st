(* Model clock of the yard: a date and a time that every timer of the bench uses. The program calls it NSUB
   times per task cycle with TS model seconds each (time-warp by sub-stepping). Kept in standard time (StdS, never
   jumps); the wall clock adds the European summer time hour. All calendar arithmetic is on days since
   1970-01-01 (DINT). *)
Jumped := FALSE;
xDo := xFirst;
IF SetReq THEN
    (* wall date -> days since 1970 *)
    dY := TO_DINT(SetY);
    dM := TO_DINT(SetMo);
    IF dM <= 2 THEN
        dY := dY - 1;
        dMp := dM + 9;
    ELSE
        dMp := dM - 3;
    END_IF;
    dEra := dY / 400;
    dYoe := dY - dEra * 400;
    dDoy := (153 * dMp + 2) / 5 + TO_DINT(SetD) - 1;
    dDoe := dYoe * 365 + dYoe / 4 - dYoe / 100 + dDoy;
    dDays := dEra * 146097 + dDoe - 719468;
    dWall := dDays * 86400 + TO_DINT(SetH) * 3600 + TO_DINT(SetMi) * 60;
    (* summer time of that year, in standard time seconds: last Sunday of March / October, 01:00 UTC *)
    dY := TO_DINT(SetY);
    dEra := dY / 400;
    dYoe := dY - dEra * 400;
    dBase := dEra * 146097 + dYoe * 365 + dYoe / 4 - dYoe / 100 - 719468;
    dOn := dBase + 30;
    dOn := (dOn - ((dOn + 4) MOD 7)) * 86400 + 3600 + TO_DINT(Zone) * 3600;
    dOff := dBase + 244;
    dOff := (dOff - ((dOff + 4) MOD 7)) * 86400 + 3600 + TO_DINT(Zone) * 3600;
    IF DstEU AND (dWall - 3600 >= dOn) AND (dWall - 3600 < dOff) THEN
        StdS := dWall - 3600;
    ELSE
        StdS := dWall;
    END_IF;
    xFrac := 0.0;
    SetReq := FALSE;
    Jumped := TRUE;
    xDo := TRUE;
END_IF;

Tick := FALSE;
xFrac := xFrac + TS;
IF xFrac >= 1.0 THEN
    xFrac := xFrac - 1.0;
    StdS := StdS + 1;
    Tick := TRUE;
    xDo := TRUE;
END_IF;

NewDay := FALSE;
NewMonth := FALSE;
IF xDo THEN
    (* the year of the standard time, then its summer time bounds *)
    dZ := StdS / 86400 + 719468;
    dEra := dZ / 146097;
    dDoe := dZ - dEra * 146097;
    dYoe := (dDoe - dDoe / 1460 + dDoe / 36524 - dDoe / 146096) / 365;
    dY := dYoe + dEra * 400;
    dDoy := dDoe - (365 * dYoe + dYoe / 4 - dYoe / 100);
    IF dDoy >= 306 THEN
        dY := dY + 1;              (* January and February belong to the next year *)
    END_IF;
    dEra := dY / 400;
    dYoe := dY - dEra * 400;
    dBase := dEra * 146097 + dYoe * 365 + dYoe / 4 - dYoe / 100 - 719468;      (* 1 March *)
    dOn := dBase + 30;
    dOn := (dOn - ((dOn + 4) MOD 7)) * 86400 + 3600 + TO_DINT(Zone) * 3600;
    dOff := dBase + 244;
    dOff := (dOff - ((dOff + 4) MOD 7)) * 86400 + 3600 + TO_DINT(Zone) * 3600;
    Dst := DstEU AND (StdS >= dOn) AND (StdS < dOff);
    IF Dst THEN
        WallS := StdS + 3600;
    ELSE
        WallS := StdS;
    END_IF;
    (* the wall clock: date, time, weekday *)
    WallDays := WallS / 86400;
    TodS := WallS - WallDays * 86400;
    TodH := TO_REAL(TodS) / 3600.0 + xFrac / 3600.0;
    Hour := TO_INT(TodS / 3600);
    Minute := TO_INT((TodS MOD 3600) / 60);
    Dow := TO_INT((WallDays + 3) MOD 7);
    dZ := WallDays + 719468;
    dEra := dZ / 146097;
    dDoe := dZ - dEra * 146097;
    dYoe := (dDoe - dDoe / 1460 + dDoe / 36524 - dDoe / 146096) / 365;
    dY := dYoe + dEra * 400;
    dDoy := dDoe - (365 * dYoe + dYoe / 4 - dYoe / 100);
    dMp := (5 * dDoy + 2) / 153;
    MDay := TO_INT(dDoy - (153 * dMp + 2) / 5 + 1);
    IF dMp < 10 THEN
        Month := TO_INT(dMp + 3);
    ELSE
        Month := TO_INT(dMp - 9);
        dY := dY + 1;
    END_IF;
    Year := TO_INT(dY);
    (* day of year: days since 1 January of that year *)
    dY := dY - 1;
    dEra := dY / 400;
    dYoe := dY - dEra * 400;
    dJan1 := dEra * 146097 + dYoe * 365 + dYoe / 4 - dYoe / 100 + 306 - 719468;
    Doy := TO_INT(WallDays - dJan1 + 1);
    IF NOT xFirst THEN
        NewDay := WallDays <> xLastDay;
        NewMonth := Month <> xLastMon;
    END_IF;
    xLastDay := WallDays;
    xLastMon := Month;
    xFirst := FALSE;
END_IF;
TodH := TO_REAL(TodS) / 3600.0 + xFrac / 3600.0;
