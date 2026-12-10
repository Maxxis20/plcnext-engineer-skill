(* Open / closed damper module with end switch feedback: Off / Manual / Auto, interlock closes, end position
   supervision with a latched fault, hours open and openings. *)
IF MODE <> iPrev THEN
    IF MODE = 1 AND iPrev >= 0 THEN
        MAN_CMD := CMD;
    END_IF;
    iPrev := MODE;
END_IF;
IF RESET THEN
    FAULT := FALSE;
    SUP := 0.0;
END_IF;
IF ILK THEN
    CMD := FALSE;
ELSIF MODE = 2 THEN
    CMD := AUTO_CMD;
ELSIF MODE = 1 THEN
    CMD := MAN_CMD;
ELSE
    CMD := FALSE;
END_IF;
ILK_ON := ILK;
IF (CMD AND NOT FB_OPEN) OR (NOT CMD AND NOT FB_CLOSED) THEN
    SUP := SUP + TS;
    IF SUP >= SUP_T THEN
        FAULT := TRUE;
    END_IF;
ELSE
    SUP := 0.0;
END_IF;
OPENED := CMD AND FB_OPEN AND NOT FB_CLOSED;
CLOSED := FB_CLOSED AND NOT FB_OPEN;
IF CMD AND NOT xPrevCmd THEN
    STARTS := STARTS + 1;
END_IF;
xPrevCmd := CMD;
IF NOT FB_CLOSED THEN
    HOURS := HOURS + TS / 3600.0;
END_IF;
IF FAULT THEN
    STATE := 2;
ELSIF CMD AND FB_OPEN THEN
    STATE := 1;
ELSIF CMD THEN
    STATE := 3;
ELSIF NOT FB_CLOSED THEN
    STATE := 4;
ELSE
    STATE := 0;
END_IF;
