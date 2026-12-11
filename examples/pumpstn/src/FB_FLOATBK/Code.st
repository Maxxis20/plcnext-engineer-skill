(* FB_FLOATBK: float backup of one station. In a real station a relay circuit outside the PLC: it sees the two
   floats and nothing else, never the level transmitter. The high float engages it (one pump at 100 %), a second
   pump if the high float is still on T2 s later, everything stops when the low float drops. The low float wins
   over the high float (a stuck high float must not run the pumps dry). *)

(* ---- engage on the high float, release on the low float ---- *)
IF HiFloat AND NOT Act AND LoFloat THEN
    Act := TRUE;
    ActTime := 0.0;
    zSecond := FALSE;
ELSIF Act THEN
    ActTime := ActTime + TS;
END_IF;
IF NOT LoFloat THEN
    Act := FALSE;
    zSecond := FALSE;
    ActTime := 0.0;
END_IF;

(* ---- high float on without a break: counted from the call after it lifted ---- *)
IF HiFloat THEN
    IF NOT zHiOld THEN
        zHiT := 0.0;
    ELSIF zHiT < 1000000.0 THEN
        zHiT := zHiT + TS;
    END_IF;
ELSE
    zHiT := 0.0;
END_IF;
zHiOld := HiFloat;
IF Act AND HiFloat AND (zHiT >= T2 - 0.001) THEN
    zSecond := TRUE;
END_IF;

(* ---- pumps wanted ---- *)
IF NOT Act THEN
    Cnt := 0;
ELSIF zSecond THEN
    Cnt := 2;
ELSE
    Cnt := 1;
END_IF;
