(* Plant model of one parking place: engine heater 0.55 kW and cabin heater 1.5 kW, resistive (power factor 1),
   I = P / 230 V; test injections for no load and overload; an energy register in whole Wh. *)
PkW := 0.0;
IF HeatOn AND Plug AND NOT NoLoadInj THEN
    PkW := HeaterKW;
END_IF;
IF CabOn AND CabPlug AND Plug AND NOT NoLoadInj THEN
    PkW := PkW + CabKW;
END_IF;
I := PkW * 1000.0 / Volt;
IF OvlInj AND (HeatOn OR CabOn) THEN
    I := OvlA;
    PkW := OvlA * Volt / 1000.0;
END_IF;
r := r + PkW * TS / 3.6;
TrueRem := TrueRem + PkW * TS / 3.6;
IF r >= 1.0 THEN
    k := TO_DINT(r);
    IF TO_REAL(k) > r THEN
        k := k - 1;
    END_IF;
    RegWh := RegWh + k;
    r := r - TO_REAL(k);
END_IF;
IF TrueRem >= 1.0 THEN
    k := TO_DINT(TrueRem);
    IF TO_REAL(k) > TrueRem THEN
        k := k - 1;
    END_IF;
    TrueWh := TrueWh + k;
    TrueRem := TrueRem - TO_REAL(k);
END_IF;
