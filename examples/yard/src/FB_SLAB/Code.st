(* Plant model of a heated slab (the task, PLANT MODEL): c dTs/dt = P/A - U (TSlab - Tout) - q_melt. Snow grows with
   the snowfall; with snow on it the slab stops at 0 degC and the surplus melts the snow (334 kJ/kg); rain and melt
   water form a film of at most FilmMax (the rest drains) that dries at DryMmH above DryAbove. *)
IF Init OR NOT xInit THEN
    TSlab := Tout;
    SnowMm := 0.0;
    WaterMm := 0.0;
    xInit := TRUE;
END_IF;
IF Rain THEN
    WaterMm := WaterMm + FallMmH * TS / 3600.0;
ELSE
    SnowMm := SnowMm + FallMmH * TS / 3600.0;
END_IF;
q := PkW * 1000.0 / Area;
TSlab := TSlab + (q - U * (TSlab - Tout)) * TS / C;
IF SnowMm > 0.0 AND TSlab > 0.0 THEN
    ex := TSlab * C;                            (* J/m2 above 0 degC *)
    melt := ex / Latent;                     (* mm *)
    IF melt >= SnowMm THEN
        melt := SnowMm;
        TSlab := (ex - melt * Latent) / C;
    ELSE
        TSlab := 0.0;
    END_IF;
    SnowMm := SnowMm - melt;
    WaterMm := WaterMm + melt;
END_IF;
IF TSlab > DryAbove AND WaterMm > 0.0 THEN
    WaterMm := MAX(0.0, WaterMm - DryMmH * TS / 3600.0);
END_IF;
IF WaterMm > FilmMax THEN
    WaterMm := FilmMax;
END_IF;
IF SnowMm < 0.0001 THEN
    SnowMm := 0.0;
END_IF;
IF WaterMm < 0.0001 THEN
    WaterMm := 0.0;
END_IF;
Wet := SnowMm + WaterMm > 0.0;
