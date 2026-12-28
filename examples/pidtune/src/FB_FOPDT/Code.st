(* First order plus dead time: Tau dY/dt = K u(t - L) + Load - Y, u around Uref scaled by GainF.
   Y in % of span, U in %. Starts in steady state at Uref. Exact discretisation of the lag. *)
IF NOT zInit THEN
    FOR i := 0 TO 599 DO
        zBuf[i] := Uref;
    END_FOR;
    YClean := K * Uref + Load;
    zSeed := Seed;
    zInit := TRUE;
END_IF;
IF Stuck AND NOT zStuckOld THEN
    zUs := zU;
END_IF;
zStuckOld := Stuck;
IF Stuck THEN
    zU := zUs;
ELSE
    zU := U;
END_IF;
zN := TO_INT(L / MAX(TS, 0.001));
IF zN > 599 THEN
    zN := 599;
END_IF;
IF zN < 0 THEN
    zN := 0;
END_IF;
zBuf[zW] := zU;
zR := zW - zN;
IF zR < 0 THEN
    zR := zR + 600;
END_IF;
zUe := Uref + GainF * (zBuf[zR] - Uref);
zW := zW + 1;
IF zW > 599 THEN
    zW := 0;
END_IF;
zYss := K * zUe + Load;
YClean := zYss + (YClean - zYss) * EXP(-TS / MAX(Tau, 0.1));
IF SeedSet > 0 THEN
    zSeed := SeedSet;
END_IF;
zSeed := (zSeed * 75 + 74) MOD 65537;
Y := YClean + NoiseA * (2.0 * TO_REAL(zSeed) / 65536.0 - 1.0);
