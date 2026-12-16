(* Plant model of the sauna (the task, PLANT MODEL): C dT/dt = P - UA (T - 20), UA = 75 W/K, C = 290 kJ/K
   (20 -> 80 degC in about 45 min at 9 kW); an open door adds UADoor. *)
IF NOT xInit THEN
    Temp := Amb;
    xInit := TRUE;
END_IF;
PkW := 0.0;
IF HeatOn THEN
    PkW := KW;
END_IF;
uaE := UA;
IF DoorOpen THEN
    uaE := UA + UADoor;
END_IF;
Temp := Temp + (PkW * 1000.0 - uaE * (Temp - Amb)) * TS / C;
IF ForceC > -99.0 THEN
    Temp := ForceC;
END_IF;
Bad := BadInj;
DoorClosed := NOT DoorOpen;
