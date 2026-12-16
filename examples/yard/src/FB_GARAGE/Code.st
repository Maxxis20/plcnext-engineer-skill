(* GARAGE zone (the task): extract fan staged by the worst good sensor of the zone, a step chain 0 / 1 / 2:
     up at once to the stage the gas, the minimum air change or a sensor fault asks for;
     down one stage when nothing holds the stage (gas below Down x the threshold) and the stage has run MinStageS.
   Thresholds: a rule of thumb from common garage practice; a real project takes them from its ventilation design
   and the local code. A sensor with a bad status or out of range does not count and puts the zone at stage 2. *)
CoOk := NOT CoBad AND CO >= -1.0 AND CO <= CoMax;
NoOk := NOT NoBad AND NO2 >= -0.1 AND NO2 <= NoMax;
AlmFlt := NOT CoOk OR NOT NoOk;
(* gas stage with the down hysteresis *)
gas := 0;
IF (CoOk AND CO >= CoT2) OR (NoOk AND NO2 >= NoT2) THEN
    gas := 2;
ELSIF Stage = 2 AND ((CoOk AND CO >= Down * CoT2) OR (NoOk AND NO2 >= Down * NoT2)) THEN
    gas := 2;
ELSIF (CoOk AND CO >= CoT1) OR (NoOk AND NO2 >= NoT1) THEN
    gas := 1;
ELSIF Stage >= 1 AND ((CoOk AND CO >= Down * CoT1) OR (NoOk AND NO2 >= Down * NoT1)) THEN
    gas := 1;
END_IF;
air := TodH >= AirFrom AND TodH < AirTo AND TO_REAL(Minute) < AirMin;
tgt := gas;
Why := 0;
IF gas > 0 THEN
    Why := 1;
END_IF;
IF air AND tgt < 1 THEN
    tgt := 1;
    Why := 2;
END_IF;
IF AlmFlt THEN
    tgt := 2;
    Why := 3;
END_IF;
IF tgt > Stage THEN
    Stage := tgt;
    LastS := StageS;
    StageS := 0.0;
    TUp := TUp + 1;
ELSIF tgt < Stage THEN
    IF StageS >= MinStageS THEN
        Stage := Stage - 1;
        LastS := StageS;
        StageS := 0.0;
        TDown := TDown + 1;
    ELSE
        StageS := StageS + TS;
        Why := 4;
    END_IF;
ELSE
    StageS := StageS + TS;
END_IF;
IF Stage = 2 THEN
    Speed := 100.0;
ELSIF Stage = 1 THEN
    Speed := 50.0;
ELSE
    Speed := 0.0;
END_IF;
IF Stage > StageMax THEN
    StageMax := Stage;
END_IF;
IF Clear THEN
    StageMax := Stage;
    Clear := FALSE;
END_IF;
(* gas alarm: above the alarm level for AlarmS, cleared below it for AlarmS *)
IF (CoOk AND CO >= CoTA) OR (NoOk AND NO2 >= NoTA) THEN
    tA := tA + TS;
    tC := 0.0;
    IF tA >= AlarmS THEN
        AlmGas := TRUE;
    END_IF;
ELSE
    tA := 0.0;
    tC := tC + TS;
    IF tC >= AlarmS THEN
        AlmGas := FALSE;
    END_IF;
END_IF;
