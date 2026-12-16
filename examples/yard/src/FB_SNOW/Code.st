(* SNOWZONE (the task): a step chain in Structured Text (SFC needs its own licence). Melt when the slab is below
   OnC and the moisture sensor says wet; heat off above OffC; when the sensor goes dry the after-run keeps the
   heat AfterMin to dry the surface (wet at -2 degC is black ice); blocked below CutLo outdoor (back above CutHi);
   optional idle hold at HoldC; a ground or moisture sensor fault runs on the outdoor temperature and the
   precipitation input alone. NSteps and transitions:
     0 IDLE      -> 4 outdoor < CutLo | -> 5 sensor fault | -> 2 slab < OnC AND wet | -> 1 hold enabled, not expensive, outdoor CutLo..HoldMax
     1 HOLD      -> 4 | -> 5 | -> 2 slab < OnC AND wet | -> 0 hold off, expensive or outdoor > HoldMax
     2 MELTING   -> 4 | -> 5 | -> 3 sensor dry
     3 AFTER-RUN -> 4 | -> 5 | -> 2 wet again | -> 0 after-run done
     4 BLOCKED   -> 0 outdoor > CutHi
     5 FALLBACK  -> 0 sensors good again | -> 4 *)
flt := FltTs OR FltWet;
Alm := flt;
IF Tout < CutLo THEN
    cut := TRUE;
ELSIF Tout > CutHi THEN
    cut := FALSE;
END_IF;
nxt := Step;
CASE Step OF
    0:
        IF cut THEN
            nxt := 4;
        ELSIF flt THEN
            nxt := 5;
        ELSIF TSlab < OnC AND Wet THEN
            nxt := 2;
        ELSIF HoldEn AND NOT PriceExp AND Tout <= HoldMax THEN
            nxt := 1;
        END_IF;
    1:
        IF cut THEN
            nxt := 4;
        ELSIF flt THEN
            nxt := 5;
        ELSIF TSlab < OnC AND Wet THEN
            nxt := 2;
        ELSIF NOT HoldEn OR PriceExp OR Tout > HoldMax THEN
            nxt := 0;
        END_IF;
    2:
        IF cut THEN
            nxt := 4;
        ELSIF flt THEN
            nxt := 5;
        ELSIF NOT Wet THEN
            nxt := 3;
        END_IF;
    3:
        IF cut THEN
            nxt := 4;
        ELSIF flt THEN
            nxt := 5;
        ELSIF Wet THEN
            nxt := 2;
        ELSIF tAfter >= AfterMin * 60.0 THEN
            nxt := 0;
        END_IF;
    4:
        IF NOT cut THEN
            nxt := 0;
        END_IF;
    5:
        IF cut THEN
            nxt := 4;
        ELSIF NOT flt THEN
            nxt := 0;
        END_IF;
ELSE
    nxt := 0;
END_CASE;
IF nxt <> Step THEN
    IF nxt = 2 AND Step <> 3 THEN
        TStart := TStart + 1;
        th := TRUE;
    END_IF;
    IF nxt = 1 THEN
        th := TSlab < HoldC;
    END_IF;
    Step := nxt;
    StepS := 0.0;
    tAfter := 0.0;
ELSE
    StepS := StepS + TS;
END_IF;

(* heat in the step: thermostat OnC / OffC while melting and in the after-run, HoldC +- 0.5 K in the hold *)
CASE Step OF
    1:
        IF TSlab < HoldC - 0.5 THEN
            th := TRUE;
        ELSIF TSlab > HoldC + 0.5 THEN
            th := FALSE;
        END_IF;
        Heat := th;
    2, 3:
        IF TSlab > OffC THEN
            th := FALSE;
        ELSIF TSlab < OnC THEN
            th := TRUE;
        END_IF;
        Heat := th;
        IF Step = 3 THEN
            tAfter := tAfter + TS;
        END_IF;
    5:
        Heat := Tout < FbC AND Snowing;
ELSE
    Heat := FALSE;
END_CASE;
Melting := Step = 2 OR Step = 3 OR Step = 5;
IF Step = 3 THEN
    AfterLeft := AfterMin - tAfter / 60.0;
ELSE
    AfterLeft := 0.0;
END_IF;

(* output: the budget may hold it at 50 % (never off while melting) *)
p := 0.0;
IF Heat THEN
    p := LIMIT(50.0, MaxPct, 100.0);
    IF NOT Melting THEN
        p := LIMIT(0.0, MaxPct, 100.0);
    END_IF;
END_IF;
IF Kind = 0 AND NSteps > 0 THEN
    k := TO_INT(p * TO_REAL(NSteps) / 100.0 + 0.001);
    IF TO_REAL(k) > p * TO_REAL(NSteps) / 100.0 + 0.001 THEN
        k := k - 1;
    END_IF;
    IF Heat AND k < 1 THEN
        k := 1;
    END_IF;
    StepsOn := k;
    Pct := TO_REAL(k) * 100.0 / TO_REAL(NSteps);
ELSE
    StepsOn := 0;
    Pct := p;
END_IF;
PowKW := KW * Pct / 100.0;
(* energy and on-hours: whole Wh and s in DINTs plus the remainders *)
remE := remE + PowKW * TS / 3.6;
IF PowKW > 0.0 THEN
    remS := remS + TS;
END_IF;
IF remE >= 1.0 THEN
    kk := TO_DINT(remE);
    IF TO_REAL(kk) > remE THEN
        kk := kk - 1;
    END_IF;
    eWh := eWh + kk;
    remE := remE - TO_REAL(kk);
END_IF;
IF remS >= 1.0 THEN
    kk := TO_DINT(remS);
    IF TO_REAL(kk) > remS THEN
        kk := kk - 1;
    END_IF;
    onS := onS + kk;
    remS := remS - TO_REAL(kk);
END_IF;
KWh := TO_REAL(eWh) / 1000.0;
OnH := TO_REAL(onS) / 3600.0;
