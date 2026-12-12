(* FB_MCHK: main meter supervision. Lost = no new reading for StaleS (the update counter stands still; a steady
   value with a moving counter is a quiet meter, not a fault), bad status, or a value outside Lo..Hi. While lost
   the load management uses its static budget; the dynamic one returns after GoodS of good readings, and the
   offers then go up only by the slow-up ramp. *)

IF NOT zFirst THEN
    zFirst := TRUE;
    zUpdOld := Upd;
    TBadS := -1;
    TOkS := -1;
END_IF;
IF Upd <> zUpdOld THEN
    zUpdOld := Upd;
    StaleT := 0.0;
ELSE
    StaleT := StaleT + TS;
END_IF;
IF StaleT >= StaleS THEN
    Cause := 1;
ELSIF BadSt THEN
    Cause := 2;
ELSIF M1 < Lo OR M1 > Hi OR M2 < Lo OR M2 > Hi OR M3 < Lo OR M3 > Hi THEN
    Cause := 3;
ELSE
    Cause := 0;
END_IF;
IsBad := Cause > 0;
IF IsBad THEN
    GoodT := 0.0;
    OK := FALSE;
ELSE
    GoodT := GoodT + TS;
    IF GoodT >= GoodS THEN
        OK := TRUE;
    END_IF;
END_IF;
IF IsBad AND NOT zBadOld THEN
    TBadS := NowS;
END_IF;
IF OK AND NOT zOkOld THEN
    TOkS := NowS;
END_IF;
zBadOld := IsBad;
zOkOld := OK;
Alm := NOT OK;
