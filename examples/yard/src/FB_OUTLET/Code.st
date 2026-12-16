(* OUTLET: one parking place with a car heating outlet (the task, OUTLET). One instance per entry of outlets.json.
   The session: the next departure (yesterday, today or tomorrow; a one-off replaces that day's weekday time once)
   whose off time is still ahead; heating from departure - lead to departure + AfterMin; lead from the outdoor
   temperature by the editable curve. The contactors close only with the group limit's grant. *)
(* the shared parameters into locals: 1..5 curve points degC, 6..10 lead h, 11 none at or above degC,
   12 hysteresis K, 13 off after departure min, 14 cabin min, 15 cabin below degC, 16 cabin kW, 17 max on-time h,
   18 no load A, 19 no load s, 20 overload A, 21 overload s, 22 estimated kW, 23 start grace s *)
CT1 := Par[1];
CT2 := Par[2];
CT3 := Par[3];
CT4 := Par[4];
CT5 := Par[5];
CH1 := Par[6];
CH2 := Par[7];
CH3 := Par[8];
CH4 := Par[9];
CH5 := Par[10];
NoneC := Par[11];
HystK := Par[12];
AfterMin := Par[13];
CabMin := Par[14];
CabBelow := Par[15];
CabKW := Par[16];
MaxOnH := Par[17];
NoLoadA := Par[18];
NoLoadS := Par[19];
OvlA := Par[20];
OvlS := Par[21];
EstKW := Par[22];
GraceS := Par[23];

today := WallS / 86400;
tod := WallS - today * 86400;
m := LIMIT(1, Month, 12);

(* ---- cold enough, lead time by the curve ---- *)
IF Tout < NoneC - HystK THEN
    Cold := TRUE;
ELSIF Tout >= NoneC THEN
    Cold := FALSE;
END_IF;
IF NOT Cold THEN
    Lead := 0.0;
ELSIF Tout >= CT1 THEN
    Lead := CH1;
ELSIF Tout >= CT2 THEN
    Lead := CH2 + (CH1 - CH2) * (Tout - CT2) / (CT1 - CT2);
ELSIF Tout >= CT3 THEN
    Lead := CH3 + (CH2 - CH3) * (Tout - CT3) / (CT2 - CT3);
ELSIF Tout >= CT4 THEN
    Lead := CH4 + (CH3 - CH4) * (Tout - CT4) / (CT3 - CT4);
ELSIF Tout >= CT5 THEN
    Lead := CH5 + (CH4 - CH5) * (Tout - CT5) / (CT4 - CT5);
ELSE
    Lead := CH5;
END_IF;

IF Jumped THEN
    ooUsed := -1;                          (* a set clock starts the days afresh *)
END_IF;

(* ---- one-off "leaving at": for today if still ahead, else tomorrow; cleared once its off time has passed ---- *)
IF OneOff <> xOO THEN
    IF OneOff >= 0 THEN
        OneOff := LIMIT(0, OneOff, 1439);
        IF TO_DINT(OneOff) * 60 > tod THEN
            OneOffDay := today;
        ELSE
            OneOffDay := today + 1;
        END_IF;
    ELSE
        OneOffDay := -1;
    END_IF;
    xOO := OneOff;
END_IF;
IF OneOff >= 0 THEN
    IF OneOffDay < today THEN
        OneOff := -1;
    ELSIF OneOffDay = today AND tod >= TO_DINT(OneOff) * 60 + TO_DINT(AfterMin * 60.0) THEN
        OneOff := -1;
    END_IF;
    IF OneOff < 0 THEN
        ooUsed := OneOffDay;               (* that day's weekday time stays replaced *)
        xOO := -1;
        OneOffDay := -1;
    END_IF;
END_IF;

(* ---- the session's departure ---- *)
DepS := -1;
FOR k := -1 TO 1 DO
    IF DepS < 0 THEN
        dm := -1;
        IF OneOff >= 0 AND OneOffDay = today + TO_DINT(k) THEN
            dm := OneOff;
        ELSIF ooUsed = today + TO_DINT(k) THEN
            dm := -1;
        ELSE
            CASE (Dow + k + 7) MOD 7 OF
                0: dm := DepMo;
                1: dm := DepTu;
                2: dm := DepWe;
                3: dm := DepTh;
                4: dm := DepFr;
                5: dm := DepSa;
                6: dm := DepSu;
            END_CASE;
        END_IF;
        IF dm >= 0 THEN
            cand := (today + TO_DINT(k)) * 86400 + TO_DINT(dm) * 60;
            IF WallS < cand + TO_DINT(AfterMin * 60.0) THEN
                DepS := cand;
            END_IF;
        END_IF;
    END_IF;
END_FOR;
IF DepS >= 0 THEN
    OnS := DepS - TO_DINT(Lead * 3600.0);
    ToDep := TO_REAL(DepS - WallS) / 60.0;
ELSE
    OnS := -1;
    ToDep := -1.0;
END_IF;
Window := DepS >= 0 AND Lead > 0.0 AND WallS >= OnS AND WallS < DepS + TO_DINT(AfterMin * 60.0);
cabWin := HasCab AND Window AND Tout < CabBelow AND WallS >= DepS - TO_DINT(CabMin * 60.0) AND WallS < DepS;

(* ---- session, maximum on-time ---- *)
sess := Window OR ManOn;
IF DepS <> xDep THEN
    xDep := DepS;
    IF NOT ManOn THEN                      (* a new departure (also after a clock jump): a new session *)
        SessS := 0.0;
        Waited := 0.0;
        done := FALSE;
    END_IF;
END_IF;
IF sess AND NOT xSess THEN
    SessS := 0.0;
    Waited := 0.0;
    done := FALSE;
    MaxNote := FALSE;
END_IF;
xSess := sess;
IF sess AND HeatOut THEN
    SessS := SessS + TS;
END_IF;
IF sess AND NOT done AND SessS >= MaxOnH * 3600.0 THEN
    done := TRUE;
    MaxNote := TRUE;
    ManOn := FALSE;
END_IF;

(* ---- load supervision (current meter only): overload trip (interlock), no load note ---- *)
IF Reset THEN
    Ovl := FALSE;
    tmOvl := 0.0;
    Reset := FALSE;
END_IF;
IF Meter = 1 AND HeatOut THEN
    tOnFor := tOnFor + TS;
ELSE
    tOnFor := 0.0;
END_IF;
IF Meter = 1 AND (HeatOut OR CabOut) AND I > OvlA THEN
    tmOvl := tmOvl + TS;
    IF tmOvl >= OvlS AND NOT Ovl THEN
        Ovl := TRUE;
        TOvl := WallS;
    END_IF;
ELSE
    tmOvl := 0.0;
END_IF;
IF Meter = 1 AND HeatOut AND tOnFor >= GraceS THEN
    IF I < NoLoadA THEN
        tmNl := tmNl + TS;
        IF tmNl >= NoLoadS AND NOT NoLoad THEN
            NoLoad := TRUE;
            TNl := WallS;
        END_IF;
    ELSE
        tmNl := 0.0;
        NoLoad := FALSE;
    END_IF;
ELSIF NOT sess THEN
    tmNl := 0.0;
    NoLoad := FALSE;
END_IF;

(* ---- requests and contactors ---- *)
Rq := sess AND NOT done AND NOT Ovl AND Enabled;
CabRq := Rq AND cabWin;
HeatOut := Rq AND Grant;
CabOut := CabRq AND CabGrant;
IF Rq AND NOT HeatOut THEN
    Waited := Waited + TS;
END_IF;
IF HeatOut AND NOT xHeat THEN
    TOnS := WallS;
    NOn := NOn + 1;
END_IF;
IF xHeat AND NOT HeatOut THEN
    TOffS := WallS;
END_IF;
xHeat := HeatOut;
IF NoLoad THEN
    PlanKW := 0.0;                         (* the place frees its share *)
ELSE
    PlanKW := EstKW;
END_IF;

(* ---- energy per month: metered current, energy register, or on-time x EstKW (estimated) ----
   Kept as whole Wh (DINT) plus the remainder below one Wh: a REAL sum would lose small steps. *)
IF NewMonth THEN
    eWh[m] := 0;                           (* last year's bucket of the new month *)
    eRem := 0.0;
END_IF;
dE := 0.0;                                 (* Wh in this call *)
IF Meter = 1 THEN
    PkW := 0.23 * I;
    dE := PkW * TS / 3.6;
    Est := FALSE;
ELSE
    PkW := 0.0;
    IF HeatOut THEN
        PkW := EstKW;
    END_IF;
    IF CabOut THEN
        PkW := PkW + CabKW;
    END_IF;
    IF Meter = 2 THEN
        IF NOT eInit THEN
            lastE := ERegWh;
            eInit := TRUE;
        END_IF;
        kWh := ERegWh - lastE;
        lastE := ERegWh;
        IF kWh > 0 AND kWh <= 20 THEN      (* plausible: at most 20 Wh between two calls *)
            eWh[m] := eWh[m] + kWh;
        END_IF;
        Est := FALSE;
    ELSE
        dE := PkW * TS / 3.6;
        Est := TRUE;
    END_IF;
END_IF;
eRem := eRem + dE;
IF eRem >= 1.0 THEN
    kWh := TO_DINT(eRem);
    IF TO_REAL(kWh) > eRem THEN
        kWh := kWh - 1;
    END_IF;
    eWh[m] := eWh[m] + kWh;
    eRem := eRem - TO_REAL(kWh);
END_IF;
EThis := TO_REAL(eWh[m]) / 1000.0 + eRem / 1000.0;
pm := m - 1;
IF pm < 1 THEN
    pm := 12;
END_IF;
ELast := TO_REAL(eWh[pm]) / 1000.0;

(* ---- state for the page ---- *)
IF NOT Enabled THEN
    State := 8;
ELSIF Ovl THEN
    State := 6;
ELSIF done THEN
    State := 7;
ELSIF Rq AND NOT HeatOut THEN
    State := 3;
ELSIF HeatOut AND NoLoad THEN
    State := 5;
ELSIF HeatOut AND ManOn AND NOT Window THEN
    State := 4;
ELSIF HeatOut THEN
    State := 2;
ELSIF DepS < 0 THEN
    State := 0;
ELSIF NOT Cold THEN
    State := 9;
ELSE
    State := 1;
END_IF;
