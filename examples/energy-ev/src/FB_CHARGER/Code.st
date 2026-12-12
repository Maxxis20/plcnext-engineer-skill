(* FB_CHARGER: one EV charger, the CHARGER type of the task. One instance per entry of chargers.json.
   It turns what the charger reports into a state (IEC 61851-1 pilot states), maps the currents to the grid phases
   through the charger's phase rotation, learns the car's phases, supervises the comms, and turns the load
   management's allocation into the offer: down at once, up only while the headroom allows (UpOK) in steps of
   RampA every RampS, a (re)start at 6 A. The offer can never exceed the allocation: the allocation is the lowest
   of all budgets, the fuse budget among them, so nothing here can restore current the fuse does not allow. *)

IF NOT zFirst THEN
    zFirst := TRUE;
    TChgS := -1;
    TMaxS := -1;
    TLostS := -1;
    MinPauseS := 999999.0;
    zBeatOld := Beat;
END_IF;

(* comms: a heartbeat that does not move for CommsT *)
IF Beat <> zBeatOld THEN
    zBeatOld := Beat;
    zBeatT := 0.0;
ELSE
    zBeatT := zBeatT + TS;
END_IF;
Lost := zBeatT >= CommsT;
IF Lost AND NOT zLostOld THEN
    TLostS := NowS;
END_IF;
zLostOld := Lost;

(* session start and end *)
IF Plugged AND NOT zPlugOld AND NOT Lost THEN
    ArrS := NowS;
    TPlugS := NowS;
    TChgS := -1;
    TMaxS := -1;
    ChgS := 0.0;
    RunS := 0.0;
    PauseS := 0.0;
    NPause := 0;
    MinPauseS := 999999.0;
    ChMin := 0.0;                               (* a new arrival has charged nothing in this episode *)
    EstKWh := 0.0;
    zHad := FALSE;
    zLearnT := 0.0;
    PhKnown := FALSE;
    Single := FALSE;
END_IF;
IF NOT Plugged AND zPlugOld AND NOT Lost THEN
    LogCnt := LogCnt + 1;
    LastKWh := SessKWh;
    LastEstKWh := EstKWh;
    LastStart := ArrS;
    LastEnd := NowS;
    LastPauses := NPause;
END_IF;
IF NOT Lost THEN
    zPlugOld := Plugged;
END_IF;

(* currents on the grid phases through the rotation *)
IF Lost THEN
    G1 := 0.0;
    G2 := 0.0;
    G3 := 0.0;
ELSIF Rot = 2 THEN
    G2 := I1;
    G3 := I2;
    G1 := I3;
ELSIF Rot = 3 THEN
    G3 := I1;
    G1 := I2;
    G2 := I3;
ELSE
    G1 := I1;
    G2 := I2;
    G3 := I3;
END_IF;
NPh := 0;
IF G1 > 1.0 THEN
    NPh := NPh + 1;
END_IF;
IF G2 > 1.0 THEN
    NPh := NPh + 1;
END_IF;
IF G3 > 1.0 THEN
    NPh := NPh + 1;
END_IF;

(* candidate: plugged, enabled, requesting, no fault, comms ok *)
Cand := Plugged AND Enabled AND ReqA > 0.5 AND NOT FaultIn AND NOT Lost;

(* the offer: allocation rounded down to whole A, 0 below 6 A *)
zTgt := 0.0;
IF Cand AND NOT LmPause THEN
    zTgt := MIN(Alloc, MaxA);
    zK := TO_DINT(zTgt);
    IF TO_REAL(zK) > zTgt THEN
        zK := zK - 1;
    END_IF;
    zTgt := TO_REAL(zK);
    IF zTgt < 6.0 THEN
        zTgt := 0.0;
    END_IF;
END_IF;
IF zTgt < Offer THEN
    Offer := zTgt;                              (* fast down *)
    zUpT := 0.0;
ELSIF zTgt > Offer THEN
    IF Offer < 6.0 THEN
        Offer := 6.0;                           (* a (re)start gets 6 A first *)
        zUpT := 0.0;
    ELSIF UpOK THEN
        zUpT := zUpT + TS;                      (* slow up *)
        IF zUpT >= RampS THEN
            Offer := MIN(zTgt, Offer + RampA);
            zUpT := 0.0;
        END_IF;
    ELSE
        zUpT := 0.0;
    END_IF;
ELSE
    zUpT := 0.0;
END_IF;
IF Offer > Alloc OR Offer > MaxA THEN
    Offer := 0.0;                               (* interlock: never above the allocation; cannot happen above *)
END_IF;

(* state *)
IF Lost THEN
    State := 6;
ELSIF FaultIn THEN
    State := 5;
ELSIF NOT Plugged THEN
    State := 0;
ELSIF ReqA < 0.5 AND zHad THEN
    State := 4;
ELSIF Offer >= 6.0 THEN
    State := 2;
ELSIF LmPause THEN
    State := 3;
ELSE
    State := 1;
END_IF;
IF State <> 2 THEN
    Offer := 0.0;
END_IF;
Enable := State = 2;

IF State <> zPrev THEN
    Trail := (Trail MOD 100000) * 10 + TO_DINT(State);
END_IF;

(* times of the session *)
IF State = 2 THEN
    IF zPrev <> 2 THEN
        RunS := 0.0;
        IF TChgS < 0 THEN
            TChgS := NowS;
        END_IF;
    END_IF;
    RunS := RunS + TS;
    ChgS := ChgS + TS;
    zHad := TRUE;
    IF Episode THEN
        ChMin := ChMin + TS / 60.0;
    END_IF;
    IF Offer >= MaxA AND TMaxS < 0 THEN
        TMaxS := NowS;
    END_IF;
END_IF;
IF State = 3 THEN
    IF zPrev <> 3 THEN
        PauseS := 0.0;
        NPause := NPause + 1;
    END_IF;
    PauseS := PauseS + TS;
ELSIF zPrev = 3 THEN
    MinPauseS := MIN(MinPauseS, PauseS);
END_IF;
IF EpReset THEN
    ChMin := 0.0;
END_IF;
zPrev := State;

(* the car's phases: learnt after 10 s of charging *)
IF State = 2 AND NPh > 0 AND NOT PhKnown THEN
    zLearnT := zLearnT + TS;
    IF zLearnT >= 10.0 THEN
        PhKnown := TRUE;
        Single := NPh = 1;
        zL1 := G1 > 1.0;
        zL2 := G2 > 1.0;
        zL3 := G3 > 1.0;
    END_IF;
END_IF;
IF PhKnown THEN
    U1 := zL1;
    U2 := zL2;
    U3 := zL3;
ELSE
    U1 := TRUE;
    U2 := TRUE;
    U3 := TRUE;
END_IF;

(* energy *)
SessKWh := EWh / 1000.0;
EstKWh := EstKWh + (G1 + G2 + G3) * 230.0 * TS / 3600000.0;

AlmComms := Lost;
AlmFault := FaultIn;
