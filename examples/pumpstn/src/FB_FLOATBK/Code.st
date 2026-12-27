(* FB_FLOATBK: float backup of one station. In a real station a relay circuit outside the PLC: it sees the two
   floats and nothing else, never the level transmitter. The high float engages it (one pump at 100 %), a second
   pump if the high float is still on T2 s later, everything stops when the low float drops. The low float wins
   over the high float (a stuck high float must not run the pumps dry). Release from the station ends it as the low
   float would: the level at the snore level, or a pump that ran dry (a low float that never drops, found in another
   build: every pump ran dry in turn and locked). *)

(* ---- engage on the high float, release on the low float. A high float that has not dropped since the last
   release (it hangs) engages again only T3 s after that release: else every rise of the low float is a start
   (found in another build: 206 starts in an hour) ---- *)
IF NOT Act THEN
    IF zRelT < 1000000.0 THEN
        zRelT := zRelT + TS;
    END_IF;
    IF NOT HiFloat THEN
        zFresh := TRUE;
    END_IF;
END_IF;
IF HiFloat AND NOT Act AND LoFloat AND (zFresh OR (zRelT >= T3 - 0.001)) THEN
    Act := TRUE;
    ActTime := 0.0;
    zSecond := FALSE;
ELSIF Act AND (ActTime < 1000000.0) THEN   (* an upper stop, as every age here *)
    ActTime := ActTime + TS;
END_IF;
IF (NOT LoFloat) OR Release THEN
    IF Act THEN
        zRelT := 0.0;
        zFresh := FALSE;
    END_IF;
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
IF Act AND HiFloat AND (zHiT >= T2 - 0.001) AND (ActTime >= T2 - 0.001) THEN   (* T2 after this engage, too *)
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
