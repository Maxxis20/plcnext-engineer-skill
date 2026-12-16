(* SITE (the task): the power budget as a shedding ladder (a step chain on L, the number of steps shed) and the
   price signal. Available for flexible loads = P_max - (P_site - flexible loads now). Shed from the bottom, one step
   per ShedS while P_site stays above P_max:
     1 EV 16 -> 6 A   2 EV paused   3 drying heater   4 sauna   5 outlets (their group limit to what is left)
     6 snow melting to 50 % (never off while melting, at most SnowMaxS, then back to 100 % and out of the ladder)
   A step without demand is passed at once. Garage fans and lighting are not on the ladder. Restore in reverse,
   one step per RestoreS, after MinOffS, when P_site + the step's kW at its shed stays below P_max - Margin.
   Price: 0 cheap, 1 normal, 2 expensive written from outside with a beat (the controller never fetches it);
   no write for StaleS -> normal. *)
IF NOT xInit THEN
    xBeat := PriceBeat;
    FOR j := 1 TO 6 DO
        TShed[j] := -1;
        TRest[j] := -1;
    END_FOR;
    xInit := TRUE;
END_IF;
(* price *)
IF PriceBeat <> xBeat THEN
    xBeat := PriceBeat;
    PriceAge := 0.0;
ELSE
    PriceAge := PriceAge + TS;
END_IF;
Stale := PriceAge >= StaleS;
IF Stale THEN
    PriceEff := 1;
ELSE
    PriceEff := LIMIT(0, Price, 2);
END_IF;

flex := PEv + PDry + PSauna + POut + PSnow;
Avail := PMax - (PSite - flex);
Over := PSite > PMax;
IF Over THEN
    OverS := OverS + TS;
ELSE
    OverS := 0.0;
END_IF;
StepS := StepS + TS;
IF BudReset THEN
    SnowLock := FALSE;
    BudReset := FALSE;
END_IF;

(* shed the next step *)
IF Over AND OverS >= ShedS AND L < 6 THEN
    dem := FALSE;
    WHILE NOT dem AND L < 6 DO
        L := L + 1;
        CASE L OF
            1:
                kW[1] := PEv * (1.0 - EvMin / EvMax);
                dem := DemEv AND PEv > 0.1;
            2:
                kW[2] := PEv;
                IF TShed[1] >= 0 AND kW[1] > 0.0 THEN
                    kW[2] := PEv;
                END_IF;
                dem := DemEv AND PEv > 0.1;
            3:
                kW[3] := PDry;
                dem := DemDry OR PDry > 0.1;
            4:
                kW[4] := PSauna;
                dem := DemSauna OR PSauna > 0.1;
            5:
                kW[5] := POut;
                dem := DemOut OR POut > 0.1;
            6:
                kW[6] := PSnow * 0.5;
                dem := (DemSnow OR PSnow > 0.1) AND NOT SnowLock;
        END_CASE;
        TShed[L] := NowS;
    END_WHILE;
    NShed := NShed + 1;
    OverS := 0.0;
    StepS := 0.0;
    FitS := 0.0;
    tSnow := 0.0;
    IF NOT dem THEN
        AlmBudget := TRUE;          (* nothing left that would give relief *)
    END_IF;
END_IF;
IF L > 0 THEN
    KwStep := kW[L];
ELSE
    KwStep := 0.0;
END_IF;

(* restore the top step *)
IF L > 0 THEN
    IF NOT Over AND PSite + kW[L] <= PMax - Margin AND NowS - TShed[L] >= TO_DINT(MinOffS) THEN
        FitS := FitS + TS;
    ELSE
        FitS := 0.0;
    END_IF;
    IF FitS >= RestoreS THEN
        TRest[L] := NowS;
        L := L - 1;
        NRest := NRest + 1;
        FitS := 0.0;
        StepS := 0.0;
        AlmBudget := FALSE;
    END_IF;
ELSE
    FitS := 0.0;
    AlmBudget := FALSE;
    SnowLock := FALSE;
END_IF;

(* snow at 50 % at most SnowMaxS *)
IF L >= 6 AND NOT SnowLock THEN
    tSnow := tSnow + TS;
    IF tSnow >= SnowMaxS THEN
        SnowLock := TRUE;
        IF Over THEN
            AlmBudget := TRUE;
        END_IF;
    END_IF;
END_IF;
IF SnowLock AND L >= 6 THEN
    TRest[6] := NowS;
    L := 5;                         (* the snow step leaves the ladder for this episode *)
END_IF;

(* outputs of the ladder and the price *)
EvA := EvMax;
IF PriceEff = 2 OR L >= 1 THEN
    EvA := EvMin;
END_IF;
IF L >= 2 THEN
    EvA := 0.0;
END_IF;
DryOff := L >= 3;
SaunaOff := L >= 4;
IF L >= 5 THEN
    OutCap := LIMIT(0.0, POut + (PMax - Margin - PSite), FeederKW);
ELSE
    OutCap := FeederKW;
END_IF;
IF L >= 6 THEN
    SnowPct := 50.0;
ELSE
    SnowPct := 100.0;
END_IF;
