(* The yard's lux sensor: dark below DarkLx for DarkS, light above LightLx for LightS; below FltLx for FltS while
   the sun is above FltElev -> fault (snow on the sensor), latched until the sensor reads light again for LightS
   or a reset. *)
IF Lux < DarkLx THEN
    tD := tD + TS;
    tL := 0.0;
    IF tD >= DarkS THEN
        Dark := TRUE;
    END_IF;
ELSIF Lux > LightLx THEN
    tL := tL + TS;
    tD := 0.0;
    IF tL >= LightS THEN
        Dark := FALSE;
        Fault := FALSE;
    END_IF;
ELSE
    tD := 0.0;
    tL := 0.0;
END_IF;
IF Lux < FltLx AND Elev > FltElev THEN
    TFlt := TFlt + TS;
    IF TFlt >= FltS THEN
        Fault := TRUE;
    END_IF;
ELSE
    TFlt := 0.0;
END_IF;
IF Reset THEN
    Fault := FALSE;
    TFlt := 0.0;
    Reset := FALSE;
END_IF;
Ok := NOT Fault;
