(* Astronomical clock, the task's formulas (LIGHTGROUP): declination, equation of time, solar noon, half day arc
   at -0.833 deg (refraction and the sun's radius), clamped for polar day / night; the elevation now from the
   hour angle. The day's values are worked out when the day or the zone changes. *)
IF Doy <> xDoy OR ZoneH <> xZone THEN
    xDoy := Doy;
    xZone := ZoneH;
    Decl := -23.44 * COS(rad * 360.0 / 365.0 * (TO_REAL(Doy) + 10.0));
    b := rad * 360.0 / 365.0 * (TO_REAL(Doy) - 81.0);
    EoT := 9.87 * SIN(2.0 * b) - 7.53 * COS(b) - 1.5 * SIN(b);
    Noon := 12.0 + ZoneH - Lon / 15.0 - EoT / 60.0;
    cw := (SIN(-0.833 * rad) - SIN(rad * Lat) * SIN(rad * Decl)) / (COS(rad * Lat) * COS(rad * Decl));
    IF cw < -1.0 THEN
        Polar := 1;
        cw := -1.0;
    ELSIF cw > 1.0 THEN
        Polar := 2;
        cw := 1.0;
    ELSE
        Polar := 0;
    END_IF;
    w0 := ACOS(cw) / rad;
    Rise := Noon - w0 / 15.0;
    SunSet := Noon + w0 / 15.0;
END_IF;
hw := 15.0 * (TodH - Noon);           (* hour angle, deg *)
sh := SIN(rad * Lat) * SIN(rad * Decl) + COS(rad * Lat) * COS(rad * Decl) * COS(rad * hw);
Elev := ASIN(LIMIT(-1.0, sh, 1.0)) / rad;
