(* FB_SCHED: the EV scheduler over all chargers. Plans on Tick when something changed: a plug-in or unplug, a changed
   departure or kWh, a new price Version, Valid changing, every clock hour, the car's phases learnt. Hour index h is
   counted from 00:00 of the plan's day (PlanBase), the same base as FB_SPOT's Pr / Kn (call FB_SPOT first).
   Cars with a departure and kWh, in departure order (equal: lower charger first), against the hourly EV capacity
   cap[h] = LimitKW x (1 - CapMargin) - BldFc[h] (the running hour: its remaining fraction) less what earlier cars
   took. Each car gets the cheapest known hours (by spot, equal: earlier) from now to its departure, at P3 (P1 once
   PhK and Single), the running and the departure hour by their fractions, the last chosen hour partial; unknown
   hours only after every known one (earliest first); hours beyond index 47 count as unknown capacity.
   Not enough: Risk, mode 3, at once (its at-once energy taken from the capacity). No departure or no kWh: class 1 / 2
   at once, class 3 while Signal = 1 only. Execution every call: a planned car may charge while what it took in the
   running hour (since the hour's start or the plan) is below that hour's plan - LeadKWh; done (mode 5) at
   SessKWh >= ReqKWh - LeadKWh. Valid FALSE: every car at once (a done car stays done). *)

(* ---- replan triggers, on Tick ---- *)
zRe := FALSE;
IF Tick THEN
    zRe := (NOT zInit) OR (Version <> zVer) OR (Valid <> zValid) OR ((NowS / 3600) <> zHrAbs);
    FOR i := 1 TO N DO
        IF (Plug[i] <> zPlug[i]) OR (Dep[i] <> zDep[i]) OR (ReqKWh[i] <> zReq[i]) THEN
            zRe := TRUE;
        END_IF;
        IF PhK[i] AND NOT zPhK[i] THEN
            zRe := TRUE;
        END_IF;
        zPlug[i] := Plug[i];
        zDep[i] := Dep[i];
        zReq[i] := ReqKWh[i];
        zPhK[i] := PhK[i];
    END_FOR;
    zVer := Version;
    zValid := Valid;
    zHrAbs := NowS / 3600;
    zInit := TRUE;
END_IF;

(* ---- plan ---- *)
IF zRe THEN
    Replans := Replans + 1;
    LastS := NowS;
    PlanBase := (NowS / 86400) * 86400;
    nowRel := NowS - PlanBase;
    hNow := TO_INT(nowRel / 3600);
    frac0 := TO_REAL(3600 - (nowRel MOD 3600)) / 3600.0;
    FOR h := 0 TO 47 DO
        IF h < hNow THEN
            zCap[h] := 0.0;
        ELSE
            zCap[h] := MAX(0.0, LimitKW * (1.0 - CapMargin) - BldFc[h]);
            IF h = hNow THEN
                zCap[h] := zCap[h] * frac0;
            END_IF;
        END_IF;
    END_FOR;
    FOR k := 1 TO 768 DO
        PlanKWh[k] := 0.0;
    END_FOR;
    FOR i := 1 TO 16 DO
        zUsed[i] := FALSE;
        PlanCost[i] := 0.0;
        Risk[i] := FALSE;
        Mode[i] := 0;
    END_FOR;

    (* modes; mode 2 marks the cars still to plan *)
    FOR i := 1 TO N DO
        zHrKWh[i] := SessKWh[i];
        zHrIdx[i] := hNow;
        IF NOT Plug[i] THEN
            Mode[i] := 0;
        ELSIF (ReqKWh[i] > 0.0) AND (SessKWh[i] >= ReqKWh[i] - LeadKWh) THEN
            Mode[i] := 5;
        ELSIF NOT Valid THEN
            Mode[i] := 1;
        ELSIF (Dep[i] < 0) OR (ReqKWh[i] <= 0.0) THEN
            IF Cls[i] = 3 THEN
                Mode[i] := 4;
            ELSE
                Mode[i] := 1;
            END_IF;
        ELSE
            Mode[i] := 2;
        END_IF;
    END_FOR;

    (* the cars with a departure and kWh, earliest departure first *)
    FOR it := 1 TO N DO
        b := 0;
        FOR i := 1 TO N DO
            IF (Mode[i] = 2) AND (NOT zUsed[i]) THEN
                IF b = 0 THEN
                    b := i;
                ELSIF Dep[i] < Dep[b] THEN
                    b := i;
                END_IF;
            END_IF;
        END_FOR;
        IF b > 0 THEN
            zUsed[b] := TRUE;
            k := (b - 1) * 48;
            rem := ReqKWh[b] - SessKWh[b];
            IF PhK[b] AND Single[b] THEN
                pw := P1;
            ELSE
                pw := P3;
            END_IF;
            dRel := Dep[b] - PlanBase;
            need := rem;
            IF dRel <= nowRel THEN
                zRisk := TRUE;                      (* departure passed, car still here *)
            ELSE
                IF dRel > 172800 THEN
                    hEnd := 47;
                    beyond := pw * TO_REAL(dRel - 172800) / 3600.0;
                ELSE
                    hEnd := TO_INT((dRel - 1) / 3600);
                    beyond := 0.0;
                END_IF;
                FOR h := 0 TO 47 DO
                    zE[h] := 0.0;
                    zCh[h] := FALSE;
                END_FOR;
                FOR h := hNow TO hEnd DO
                    s0 := TO_DINT(h) * 3600;
                    IF s0 < nowRel THEN
                        s0 := nowRel;
                    END_IF;
                    s1 := TO_DINT(h + 1) * 3600;
                    IF s1 > dRel THEN
                        s1 := dRel;
                    END_IF;
                    fr := TO_REAL(s1 - s0) / 3600.0;
                    zE[h] := MIN(pw * fr, zCap[h]);
                END_FOR;
                (* cheapest known hour first, then the unknown ones from the earliest, until the kWh are there *)
                FOR it2 := 0 TO 47 DO
                    IF need > 0.000001 THEN
                        best := -1;
                        FOR h := hNow TO hEnd DO
                            IF (NOT zCh[h]) AND Kn[h] AND (zE[h] > 0.0001) THEN
                                IF best < 0 THEN
                                    best := h;
                                ELSIF Pr[h] < Pr[best] THEN
                                    best := h;
                                END_IF;
                            END_IF;
                        END_FOR;
                        IF best < 0 THEN
                            FOR h := hNow TO hEnd DO
                                IF (best < 0) AND (NOT zCh[h]) AND (NOT Kn[h]) AND (zE[h] > 0.0001) THEN
                                    best := h;
                                END_IF;
                            END_FOR;
                        END_IF;
                        IF best >= 0 THEN
                            zCh[best] := TRUE;
                            take := MIN(zE[best], need);
                            PlanKWh[k + best + 1] := take;
                            IF Kn[best] THEN
                                PlanCost[b] := PlanCost[b] + take * Pr[best];
                            END_IF;
                            need := need - take;
                        END_IF;
                    END_IF;
                END_FOR;
                zRisk := need > beyond + 0.001;
            END_IF;

            IF zRisk THEN
                (* at risk: at once from now; its energy leaves the capacity for the cars after it *)
                Mode[b] := 3;
                Risk[b] := TRUE;
                PlanCost[b] := 0.0;
                need := rem;
                FOR h := 0 TO 47 DO
                    PlanKWh[k + h + 1] := 0.0;
                    IF (h >= hNow) AND (need > 0.000001) THEN
                        IF h = hNow THEN
                            fr := frac0;
                        ELSE
                            fr := 1.0;
                        END_IF;
                        take := MIN(pw * fr, need);
                        PlanKWh[k + h + 1] := take;
                        zCap[h] := MAX(0.0, zCap[h] - take);
                        need := need - take;
                    END_IF;
                END_FOR;
            ELSE
                FOR h := hNow TO 47 DO
                    zCap[h] := MAX(0.0, zCap[h] - PlanKWh[k + h + 1]);
                END_FOR;
            END_IF;
        END_IF;
    END_FOR;
END_IF;

(* ---- execution, every call ---- *)
IF (NowS >= PlanBase) AND (NowS - PlanBase < 172800) THEN
    hc := TO_INT((NowS - PlanBase) / 3600);
ELSE
    hc := -1;
END_IF;
HourIdx := hc;
NPlanned := 0;
NRisk := 0;
NAtOnce := 0;
NDone := 0;
FOR i := 1 TO N DO
    IF NOT Plug[i] THEN
        Mode[i] := 0;
        Risk[i] := FALSE;
    ELSIF (ReqKWh[i] > 0.0) AND (SessKWh[i] >= ReqKWh[i] - LeadKWh) THEN
        Mode[i] := 5;
        Risk[i] := FALSE;
    END_IF;
    CapS[i] := 0.0;
    IF Mode[i] = 5 THEN
        NDone := NDone + 1;
    ELSIF Plug[i] AND (NOT Valid) THEN
        CapS[i] := CapA;
        NAtOnce := NAtOnce + 1;
    ELSIF (Mode[i] = 1) OR (Mode[i] = 3) THEN
        CapS[i] := CapA;
        NAtOnce := NAtOnce + 1;
    ELSIF Mode[i] = 4 THEN
        IF Signal = 1 THEN
            CapS[i] := CapA;
        END_IF;
    ELSIF Mode[i] = 2 THEN
        NPlanned := NPlanned + 1;
        IF hc <> zHrIdx[i] THEN
            zHrIdx[i] := hc;
            zHrKWh[i] := SessKWh[i];
        END_IF;
        IF hc >= 0 THEN
            IF SessKWh[i] - zHrKWh[i] < PlanKWh[(i - 1) * 48 + hc + 1] - LeadKWh THEN
                CapS[i] := CapA;
            END_IF;
        END_IF;
    END_IF;
    IF Risk[i] THEN
        NRisk := NRisk + 1;
    END_IF;
END_FOR;
FOR i := N + 1 TO 16 DO
    CapS[i] := 0.0;
    Mode[i] := 0;
    Risk[i] := FALSE;
END_FOR;
