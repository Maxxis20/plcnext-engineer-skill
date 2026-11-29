(* Modulating valve module: Off / Manual / Auto, interlock position over everything, bumpless Auto -> Manual
   (the controller follows the manual position, so Manual -> Auto is bumpless too), feedback supervision. *)
IF MODE <> iPrev THEN
    IF MODE = 1 AND iPrev >= 0 THEN
        MAN_POS := POS;
    END_IF;
    iPrev := MODE;
END_IF;
IF MAN_POS < 0.0 THEN MAN_POS := 0.0; END_IF;
IF MAN_POS > 100.0 THEN MAN_POS := 100.0; END_IF;
IF RESET THEN
    FAULT := FALSE;
    SUP := 0.0;
END_IF;
IF ILK THEN
    rP := ILK_POS;
ELSIF MODE = 2 THEN
    rP := AUTO_POS;
ELSIF MODE = 1 THEN
    rP := MAN_POS;
ELSE
    rP := 0.0;
END_IF;
IF rP < 0.0 THEN rP := 0.0; END_IF;
IF rP > 100.0 THEN rP := 100.0; END_IF;
POS := rP;
ILK_ON := ILK;
DEV := POS - FDB_POS;
IF ABS(DEV) > TOL THEN
    SUP := SUP + TS;
    IF SUP >= SUP_T THEN
        FAULT := TRUE;
    END_IF;
ELSE
    SUP := 0.0;
END_IF;
IF POS > 1.0 AND NOT xOpen THEN
    STARTS := STARTS + 1;
END_IF;
xOpen := POS > 1.0;
IF FDB_POS > 1.0 THEN
    HOURS := HOURS + TS / 3600.0;
END_IF;
IF FAULT THEN
    STATE := 2;
ELSIF ABS(DEV) > 2.0 THEN
    STATE := 3;
ELSIF FDB_POS > 1.0 THEN
    STATE := 1;
ELSE
    STATE := 0;
END_IF;
