(* Plant model of the laundry: four machines with the current profile of one program (high current for its first
   minutes, then low), 230 V single phase, a sub-meter register each; the drying room's humidity from the wetness
   of the laundry hung after a washer program (evaporating faster with the fan and the heater). *)
IF NOT xInit THEN
    RH := 40.0;
    xInit := TRUE;
END_IF;
(* Washer 1: 60 min, 9.0 A for 20 min, then 1.5 A *)
IF Start1 AND En1 AND t1 <= 0.0 THEN
    t1 := 3600.0;
END_IF;
Start1 := FALSE;
IF NOT En1 THEN
    t1 := 0.0;
END_IF;
IF t1 > 0.0 THEN
    IF t1 > 2400.0 THEN
        I1 := 9.0;
    ELSE
        I1 := 1.5;
    END_IF;
    t1 := t1 - TS;
    IF t1 <= 0.0 THEN
        Wetness := 1.0;            (* a wash done: laundry hung to dry *)
    END_IF;
ELSE
    I1 := 0.0;
    t1 := 0.0;
END_IF;
Left1 := t1 / 60.0;
r1 := r1 + I1 * Volt * TS / 3600.0;
IF r1 >= 1.0 THEN
    k := TO_DINT(r1);
    IF TO_REAL(k) > r1 THEN
        k := k - 1;
    END_IF;
    Wh1 := Wh1 + k;
    r1 := r1 - TO_REAL(k);
END_IF;
(* Washer 2: 60 min, 9.0 A for 20 min, then 1.5 A *)
IF Start2 AND En2 AND t2 <= 0.0 THEN
    t2 := 3600.0;
END_IF;
Start2 := FALSE;
IF NOT En2 THEN
    t2 := 0.0;
END_IF;
IF t2 > 0.0 THEN
    IF t2 > 2400.0 THEN
        I2 := 9.0;
    ELSE
        I2 := 1.5;
    END_IF;
    t2 := t2 - TS;
    IF t2 <= 0.0 THEN
        Wetness := 1.0;            (* a wash done: laundry hung to dry *)
    END_IF;
ELSE
    I2 := 0.0;
    t2 := 0.0;
END_IF;
Left2 := t2 / 60.0;
r2 := r2 + I2 * Volt * TS / 3600.0;
IF r2 >= 1.0 THEN
    k := TO_DINT(r2);
    IF TO_REAL(k) > r2 THEN
        k := k - 1;
    END_IF;
    Wh2 := Wh2 + k;
    r2 := r2 - TO_REAL(k);
END_IF;
(* Tumble dryer: 50 min, 11.0 A for 50 min, then 11.0 A *)
IF Start3 AND En3 AND t3 <= 0.0 THEN
    t3 := 3000.0;
END_IF;
Start3 := FALSE;
IF NOT En3 THEN
    t3 := 0.0;
END_IF;
IF t3 > 0.0 THEN
    IF t3 > 0.0 THEN
        I3 := 11.0;
    ELSE
        I3 := 11.0;
    END_IF;
    t3 := t3 - TS;
ELSE
    I3 := 0.0;
    t3 := 0.0;
END_IF;
Left3 := t3 / 60.0;
r3 := r3 + I3 * Volt * TS / 3600.0;
IF r3 >= 1.0 THEN
    k := TO_DINT(r3);
    IF TO_REAL(k) > r3 THEN
        k := k - 1;
    END_IF;
    Wh3 := Wh3 + k;
    r3 := r3 - TO_REAL(k);
END_IF;
(* Drying cabinet: 90 min, 9.0 A for 90 min, then 9.0 A *)
IF Start4 AND En4 AND t4 <= 0.0 THEN
    t4 := 5400.0;
END_IF;
Start4 := FALSE;
IF NOT En4 THEN
    t4 := 0.0;
END_IF;
IF t4 > 0.0 THEN
    IF t4 > 0.0 THEN
        I4 := 9.0;
    ELSE
        I4 := 9.0;
    END_IF;
    t4 := t4 - TS;
ELSE
    I4 := 0.0;
    t4 := 0.0;
END_IF;
Left4 := t4 / 60.0;
r4 := r4 + I4 * Volt * TS / 3600.0;
IF r4 >= 1.0 THEN
    k := TO_DINT(r4);
    IF TO_REAL(k) > r4 THEN
        k := k - 1;
    END_IF;
    Wh4 := Wh4 + k;
    r4 := r4 - TO_REAL(k);
END_IF;
PkW := (I1 + I2 + I3 + I4) * Volt / 1000.0;
TrueWh := TO_REAL(Wh1 + Wh2 + Wh3 + Wh4) + r1 + r2 + r3 + r4;
(* humidity: 40 + 35 x wetness; the wetness evaporates with a time constant of 3 h, 1.5 h with the fan, 0.75 h
   with fan and heater *)
tau := 10800.0;
IF Fan THEN
    tau := 5400.0;
    IF Heater THEN
        tau := 2700.0;
    END_IF;
END_IF;
Wetness := Wetness - Wetness * TS / tau;
RH := 40.0 + 35.0 * Wetness;
IF RhHold >= 0.0 THEN
    RH := RhHold;
END_IF;
