(* LAUNDRY and drying room (the task, SAUNA and LAUNDRY). Machines are enabled only after the slot's apartment
   has shown its tag in the slot; at the slot's end a running machine (above RunA, StopS debounce: a washer
   pauses between its steps) may finish up to FinishMin, the others are disabled at once. Energy per booking from
   the sub-meters, kept per apartment. Two step chains:
     laundry  0 IDLE -> 1 slot booked -> 2 right tag (-> 4 wrong tag, stays until the right one) -> 3 slot ended
              with a machine running -> 0 all machines off (booking closed)
     drying   0 IDLE -> 1 a booked slot is live -> 2 run-on (fan, RunOnMin after the slot) -> 3 drying (fan and
              heater while RH > RhOn until RH < RhOff, at most MaxH after the slot) -> 0 *)
IF NOT xInit THEN
    xTagN := TagN;
    l1 := Wh1;
    l2 := Wh2;
    l3 := Wh3;
    l4 := Wh4;
    xInit := TRUE;
END_IF;
Run1 := I1 > RunA OR (Run1 AND tS1 < StopS);
Run2 := I2 > RunA OR (Run2 AND tS2 < StopS);
Run3 := I3 > RunA OR (Run3 AND tS3 < StopS);
Run4 := I4 > RunA OR (Run4 AND tS4 < StopS);
IF I1 > RunA THEN tS1 := 0.0; ELSE tS1 := tS1 + TS; END_IF;
IF I2 > RunA THEN tS2 := 0.0; ELSE tS2 := tS2 + TS; END_IF;
IF I3 > RunA THEN tS3 := 0.0; ELSE tS3 := tS3 + TS; END_IF;
IF I4 > RunA THEN tS4 := 0.0; ELSE tS4 := tS4 + TS; END_IF;

(* the slot changed: the old one ended *)
ended := FALSE;
IF SlotIdx <> xSlot OR (SlotIdx >= 0 AND SlotApt <> xApt) THEN
    IF xSlot >= 0 AND xApt > 0 THEN
        ended := TRUE;
        bookedEnd := TRUE;
        TEnd := WallS;
        AfterS := 0.0;
    END_IF;
    xSlot := SlotIdx;
    xApt := SlotApt;
END_IF;

nxt := Step;
CASE Step OF
    0, 1, 4:
        IF SlotIdx >= 0 AND SlotApt > 0 THEN
            IF Step = 0 THEN
                nxt := 1;
            END_IF;
            IF TagN <> xTagN THEN
                IF Tag = SlotApt THEN
                    nxt := 2;
                    SesApt := Tag;
                    SesWh := 0;
                ELSE
                    nxt := 4;
                    NTagBad := NTagBad + 1;
                END_IF;
            END_IF;
        ELSE
            nxt := 0;
        END_IF;
    2:
        IF ended THEN
            IF Run1 OR Run2 OR Run3 OR Run4 THEN
                nxt := 3;
                tFin := 0.0;
                En1 := En1 AND Run1;
                En2 := En2 AND Run2;
                En3 := En3 AND Run3;
                En4 := En4 AND Run4;
            ELSE
                nxt := 0;
            END_IF;
        END_IF;
    3:
        tFin := tFin + TS;
        En1 := En1 AND Run1 AND tFin < FinishMin * 60.0;
        En2 := En2 AND Run2 AND tFin < FinishMin * 60.0;
        En3 := En3 AND Run3 AND tFin < FinishMin * 60.0;
        En4 := En4 AND Run4 AND tFin < FinishMin * 60.0;
        IF NOT (En1 OR En2 OR En3 OR En4) THEN
            nxt := 0;
        END_IF;
END_CASE;
xTagN := TagN;
IF nxt <> Step THEN
    IF nxt = 2 THEN
        En1 := TRUE;
        En2 := TRUE;
        En3 := TRUE;
        En4 := TRUE;
    END_IF;
    IF (Step = 2 OR Step = 3) AND nxt <> 3 THEN
        (* the booking closes *)
        En1 := FALSE;
        En2 := FALSE;
        En3 := FALSE;
        En4 := FALSE;
        TOffAll := WallS;
        LastApt := SesApt;
        LastWh := SesWh;
        NBook := NBook + 1;
        ai := (SesApt / 100 - 1) * 9 + SesApt MOD 100;
        IF ai >= 1 AND ai <= 27 THEN
            EApt[ai] := EApt[ai] + SesWh;
        END_IF;
    END_IF;
    Step := nxt;
    StepS := 0.0;
ELSE
    StepS := StepS + TS;
END_IF;
(* energy of the booking from the sub-meters *)
IF Step = 2 OR Step = 3 THEN
    SesWh := SesWh + (Wh1 - l1) + (Wh2 - l2) + (Wh3 - l3) + (Wh4 - l4);
END_IF;
l1 := Wh1;
l2 := Wh2;
l3 := Wh3;
l4 := Wh4;

(* drying room *)
IF RH > RhOn THEN
    Humid := TRUE;
ELSIF RH < RhOff THEN
    Humid := FALSE;
END_IF;
IF bookedEnd THEN
    AfterS := AfterS + TS;
END_IF;
dNext := DStep;
IF SlotIdx >= 0 AND SlotApt > 0 THEN
    dNext := 1;
ELSIF DStep = 1 THEN
    dNext := 2;
ELSIF DStep = 2 AND AfterS >= RunOnMin * 60.0 THEN
    dNext := 3;
ELSIF (DStep = 3 OR DStep = 4) AND (AfterS >= MaxH * 3600.0 OR NOT Humid) THEN
    dNext := 0;
END_IF;
IF (dNext = 1 OR dNext = 3 OR dNext = 4) AND Humid AND PriceExp AND tHold < HoldMin * 60.0 THEN
    IF dNext = 3 THEN
        dNext := 4;
    END_IF;
    tHold := tHold + TS;
ELSIF dNext = 4 THEN
    dNext := 3;
END_IF;
IF NOT Humid THEN
    tHold := 0.0;
END_IF;
IF dNext <> DStep THEN
    DStep := dNext;
    DStepS := 0.0;
ELSE
    DStepS := DStepS + TS;
END_IF;
Fan := DStep = 2 OR ((DStep = 1 OR DStep = 3 OR DStep = 4) AND Humid);
Heater := (DStep = 1 OR DStep = 3) AND Humid AND NOT ShedDry AND NOT (PriceExp AND tHold < HoldMin * 60.0);
IF DStep = 0 THEN
    bookedEnd := FALSE;
END_IF;
