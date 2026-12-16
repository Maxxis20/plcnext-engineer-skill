(* SAUNA (the task): a step chain in Structured Text (SFC needs its own licence).
     0 IDLE      -> 4 trip | -> 3 timed start (slot start - heat-up) with the door open: no start, note
                 | -> 1 / 2 timed start with the door closed
     1 PRE-HEAT  -> 4 trip | -> 5 on-time > MaxH | -> 2 slot start | -> 0 booking removed
     2 IN SLOT   -> 4 trip | -> 5 | -> 0 end of the last contiguous slot
     3 NO START  -> 4 trip | -> 0 end of the block
     4 TRIP      -> 0 Reset, temperature below TripC and the sensor good (latched alarm)
     5 MAX TIME  -> 4 trip | -> 0 end of the block
   The heater (9 kW) runs in 1 and 2 on a thermostat at the room sensor, unless the site budget sheds it. The
   heater's own thermal cut-out is hardware, outside this program. *)

(* the first block of contiguous booked slots whose end is still ahead *)
found := FALSE;
BlkS := -1;
BlkE := -1;
cs := -1;
ce := -1;
p2 := 1;
FOR k := 0 TO NSlots DO
    bk := FALSE;
    IF k < NSlots THEN
        bk := (Mask / p2) MOD 2 = 1;
        s0 := TO_DINT(FirstH + k) * 3600;
    END_IF;
    IF bk AND cs >= 0 AND s0 = ce THEN
        ce := ce + 3600;                       (* contiguous: the block goes on *)
    ELSE
        IF cs >= 0 AND NOT found AND ce > TodS THEN
            found := TRUE;
            BlkS := cs;
            BlkE := ce;
        END_IF;
        IF bk THEN
            cs := s0;
            ce := s0 + 3600;
        ELSE
            cs := -1;
        END_IF;
    END_IF;
    IF k < NSlots THEN
        p2 := p2 * 2;
    END_IF;
END_FOR;
IF found THEN
    StartAt := BlkS - TO_DINT(HeatupMin * 60.0);
ELSE
    StartAt := -1;
END_IF;

trip := Temp > TripC OR TempBad;
nxt := Step;
CASE Step OF
    0:
        IF trip THEN
            nxt := 4;
        ELSIF found AND TodS >= StartAt AND TodS < BlkE THEN
            SesE := BlkE;
            IF NOT DoorClosed THEN
                nxt := 3;
                NoteDoor := TRUE;
            ELSIF TodS >= BlkS THEN
                nxt := 2;
            ELSE
                nxt := 1;
            END_IF;
        END_IF;
    1, 2:
        IF found AND BlkS <= SesE THEN
            SesE := MAX(SesE, BlkE);           (* a contiguous slot booked meanwhile keeps it on *)
        END_IF;
        IF trip THEN
            nxt := 4;
        ELSIF OnS >= MaxH * 3600.0 THEN
            nxt := 5;
        ELSIF TodS >= SesE OR TodS < StartAt THEN
            nxt := 0;
        ELSIF Step = 1 AND NOT found THEN
            nxt := 0;
        ELSIF Step = 1 AND TodS >= BlkS THEN
            nxt := 2;
        END_IF;
    3, 5:
        IF trip THEN
            nxt := 4;
        ELSIF TodS >= SesE OR TodS < SesE - 25200 THEN          (* the clock went back past the day *)
            nxt := 0;
        END_IF;
    4:
        IF Reset AND NOT trip THEN
            nxt := 0;
        END_IF;
ELSE
    nxt := 0;
END_CASE;
Reset := FALSE;
IF nxt <> Step THEN
    IF (nxt = 1 OR nxt = 2) AND Step <> 1 THEN
        NStart := NStart + 1;
        TStart := WallS;
        OnS := 0.0;
        NoteDoor := FALSE;
        th := TRUE;
    END_IF;
    IF (Step = 1 OR Step = 2) AND nxt <> 2 THEN
        TEnd := WallS;
    END_IF;
    IF nxt = 4 THEN
        TTrip := WallS;
        Alm := TRUE;
        IF TempBad THEN
            Cause := 2;
        ELSE
            Cause := 1;
        END_IF;
    END_IF;
    IF Step = 4 THEN
        Alm := FALSE;
        Cause := 0;
    END_IF;
    Step := nxt;
    StepS := 0.0;
ELSE
    StepS := StepS + TS;
END_IF;
IF Step = 1 OR Step = 2 THEN
    OnS := OnS + TS;
    IF Temp < SetC - HystK THEN
        th := TRUE;
    ELSIF Temp > SetC + HystK THEN
        th := FALSE;
    END_IF;
    HeatOn := th AND NOT Shed;
ELSE
    HeatOn := FALSE;
END_IF;
IF HeatOn AND NOT xHeat THEN
    THeat := WallS;
END_IF;
IF xHeat AND NOT HeatOn THEN
    TOffH := WallS;
END_IF;
xHeat := HeatOn;
