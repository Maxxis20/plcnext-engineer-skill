(* LIGHTGROUP (the task): on by the astronomical clock (sunset + OnMin .. sunrise - OffMin) OR the lux sensor
   (the darker wins; a faulty sensor leaves the clock alone). Yard groups dimmed NightFrom..NightTo; stair groups
   100 % for HoldS on presence or a push button, else StairPct at night, off by day. Burn hours; the nominal
   current learned as the mean over the first LearnH lit hours; lit and below FltRatio of it for FltS -> lamp
   fault. *)
ClockDark := TodH >= SunSet + OnMin / 60.0 OR TodH < Rise - OffMin / 60.0;
Dark := ClockDark OR (LuxOk AND LuxDark);
IF NightFrom > NightTo THEN
    night := TodH >= NightFrom OR TodH < NightTo;
ELSE
    night := TodH >= NightFrom AND TodH < NightTo;
END_IF;
IF Pir THEN
    tHold := HoldS;
    Pir := FALSE;
END_IF;
IF tHold > 0.0 THEN
    tHold := MAX(0.0, tHold - TS);
END_IF;
HoldLeft := tHold;
CASE Kind OF
    1:
        IF NOT Dark THEN
            Level := 0.0;
            Mode := 0;
        ELSIF night THEN
            Level := NightPct;
            Mode := 2;
        ELSE
            Level := 100.0;
            Mode := 1;
        END_IF;
    2:
        IF tHold > 0.0 THEN
            Level := 100.0;
            Mode := 3;
        ELSIF Dark THEN
            Level := StairPct;
            Mode := 2;
        ELSE
            Level := 0.0;
            Mode := 0;
        END_IF;
ELSE
    IF Dark THEN
        Level := 100.0;
        Mode := 1;
    ELSE
        Level := 0.0;
        Mode := 0;
    END_IF;
END_CASE;
Lit := Level > 0.0;

(* burn hours, learning: whole seconds in a DINT plus the remainder (a REAL sum loses small steps); the nominal
   current as a running mean *)
IF Lit THEN
    rem := rem + TS;
    IF learnS < TO_DINT(LearnH * 3600.0) THEN
        InomR := InomR + (I * 100.0 / Level - InomR) * TS / (TO_REAL(learnS) + rem);
    END_IF;
    IF rem >= 1.0 THEN
        k := TO_DINT(rem);
        IF TO_REAL(k) > rem THEN
            k := k - 1;
        END_IF;
        burnS := burnS + k;
        IF learnS < TO_DINT(LearnH * 3600.0) THEN
            learnS := learnS + k;
        END_IF;
        rem := rem - TO_REAL(k);
    END_IF;
END_IF;
BurnH := TO_REAL(burnS) / 3600.0;
Learned := learnS >= TO_DINT(LearnH * 3600.0);
Inom := InomR;
IF Lit AND Learned AND I < FltRatio * Inom * Level / 100.0 THEN
    tF := tF + TS;
    IF tF >= FltS THEN
        Alm := TRUE;
    END_IF;
ELSE
    tF := 0.0;
END_IF;
IF Reset THEN
    Alm := FALSE;
    tF := 0.0;
    Reset := FALSE;
END_IF;
