(* Motor control module: Off / Manual / Auto, interlock over everything, feedback supervision with a latched
   fault, run hours and starts. *)
IF MODE <> iPrev THEN
    IF MODE = 1 AND iPrev >= 0 THEN        (* Auto -> Manual: manual takes over what runs now (bumpless) *)
        MAN_CMD := CMD;
        MAN_SPD := SPD;
    END_IF;
    iPrev := MODE;
END_IF;
IF MAN_SPD < 0.0 THEN MAN_SPD := 0.0; END_IF;
IF MAN_SPD > 100.0 THEN MAN_SPD := 100.0; END_IF;
IF RESET THEN
    FAULT := FALSE;
    SUP := 0.0;
END_IF;
IF NOT DRV_OK THEN
    FAULT := TRUE;
END_IF;
IF ILK THEN
    xRc := ILK_CMD;
    rRs := ILK_SPD;
ELSIF FAULT THEN
    xRc := FALSE;
    rRs := 0.0;
ELSIF MODE = 2 THEN
    xRc := AUTO_CMD;
    rRs := AUTO_SPD;
ELSIF MODE = 1 THEN
    xRc := MAN_CMD;
    rRs := MAN_SPD;
ELSE
    xRc := FALSE;
    rRs := 0.0;
END_IF;
CMD := xRc;
ILK_ON := ILK;
IF CMD THEN
    IF rRs < MIN_SPD THEN rRs := MIN_SPD; END_IF;
    IF rRs > MAX_SPD THEN rRs := MAX_SPD; END_IF;
    SPD := rRs;
ELSE
    SPD := 0.0;
END_IF;
(* supervision: feedback must follow the command, both ways *)
IF CMD <> FDB THEN
    SUP := SUP + TS;
    IF SUP >= SUP_T THEN
        FAULT := TRUE;
    END_IF;
ELSE
    SUP := 0.0;
END_IF;
IF CMD AND NOT xPrevCmd THEN
    STARTS := STARTS + 1;
END_IF;
xPrevCmd := CMD;
IF FDB THEN
    HOURS := HOURS + TS / 3600.0;
END_IF;
IF FAULT THEN
    STATE := 2;
ELSIF CMD AND FDB THEN
    STATE := 1;
ELSIF CMD THEN
    STATE := 3;
ELSIF FDB THEN
    STATE := 4;
ELSE
    STATE := 0;
END_IF;
