(* FB_CAR: plant model of one charger with a car on it (the bench has no chargers). What the charger reports
   (plugged, the car's requested current, actual current per charger phase, session register, a heartbeat) comes
   from here; the offer and the enable go in. The car follows the offer after a 2 s dead time and a 3 s
   first-order lag, needs 30 s to wake up after a pause, and tapers linearly from 80 % SOC to 0 at 100 %. *)

(* plug-in / unplug *)
IF Plug AND NOT zPlugOld THEN
    Soc := SocStart;
    EWh := 0.0;
    zHad := FALSE;
    zWake := 0.0;
    zCmd := 0.0;
    zPend := 0.0;
    zPendT := 0.0;
    IAct := 0.0;
END_IF;
zPlugOld := Plug;
Plugged := Plug;
Fault := FaultSim;

(* heartbeat: once per second while the link is up *)
IF NOT CommsCut THEN
    zBeatT := zBeatT + TS;
    IF zBeatT >= 1.0 THEN
        zBeatT := zBeatT - 1.0;
        Beat := Beat + 1;
        IF Beat > 1000000 THEN
            Beat := 0;
        END_IF;
    END_IF;
END_IF;

(* the car's request: its maximum, tapering from 80 % SOC to 0 at 100 % *)
IF Plug THEN
    IF Soc >= 100.0 THEN
        ReqA := 0.0;
    ELSIF Soc > 80.0 THEN
        ReqA := CarMaxA * (100.0 - Soc) / 20.0;
    ELSE
        ReqA := CarMaxA;
    END_IF;
ELSE
    ReqA := 0.0;
END_IF;

(* the pilot the car sees: the charger holds its failsafe current while the link is cut *)
IF CommsCut THEN
    Pilot := FailsafeA;
ELSIF Enable THEN
    Pilot := Offer;
ELSE
    Pilot := 0.0;
END_IF;
IF NOT Plug OR FaultSim THEN
    Pilot := 0.0;
END_IF;

(* 2 s dead time on a pilot change *)
IF ABS(Pilot - zPend) > 0.01 THEN
    zPend := Pilot;
    zPendT := 0.0;
END_IF;
zPendT := zPendT + TS;
IF zPendT >= 2.0 THEN
    zCmd := zPend;
END_IF;
IF NOT Plug OR FaultSim THEN
    zCmd := 0.0;
END_IF;

(* below 6 A a car does not charge; a car paused after charging needs 30 s to wake up *)
zTgt := MIN(zCmd, ReqA);
IF zCmd < 6.0 THEN
    zTgt := 0.0;
END_IF;
IF zTgt > 0.0 AND IAct < 0.5 AND zHad THEN
    zWake := zWake + TS;
    IF zWake < 30.0 THEN
        zTgt := 0.0;
    END_IF;
ELSIF zTgt <= 0.0 THEN
    zWake := 0.0;
END_IF;

(* 3 s first-order lag *)
IF NOT Plug OR FaultSim THEN
    IAct := 0.0;
ELSE
    IAct := IAct + (zTgt - IAct) * MIN(1.0, TS / 3.0);
    IF IAct < 0.05 AND zTgt <= 0.0 THEN
        IAct := 0.0;
    END_IF;
END_IF;
IF IAct > 1.0 THEN
    zHad := TRUE;
END_IF;

IF Phases = 1 THEN
    I1 := 0.0;
    I2 := 0.0;
    I3 := 0.0;
    IF CarPh = 2 THEN
        I2 := IAct;
    ELSIF CarPh = 3 THEN
        I3 := IAct;
    ELSE
        I1 := IAct;
    END_IF;
ELSE
    I1 := IAct;
    I2 := IAct;
    I3 := IAct;
END_IF;

(* energy into the battery and the session register *)
zP := (I1 + I2 + I3) * 230.0;               (* W *)
EWh := EWh + zP * TS / 3600.0;
IF BatKWh > 0.0 THEN
    Soc := Soc + zP * TS / 36000.0 / BatKWh;  (* % = Wh / (kWh * 1000) * 100 *)
END_IF;
IF Soc > 100.0 THEN
    Soc := 100.0;
END_IF;
