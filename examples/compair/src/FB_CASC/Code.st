(* FB_CASC: one machine of the cascade baseline, the usual way without a master control: every machine on its own
   pressure band, stacked. A fixed machine loads below PLoadAt and unloads above PUnlAt, runs on unloaded for RunOn
   and then stops. The variable machine holds PiSp with its own PI, stops at minimum speed above PiSp + 30 kPa and
   starts again below PiSp. Used only to compare the energy of the same demand with and without the master. *)
IF NOT Supply THEN
    Start := FALSE;
    LoadCmd := FALSE;
    zOffT := 0.0;
ELSIF Vsd THEN
    IF P < PiSp THEN
        Start := TRUE;
    ELSIF (P > (PiSp + 30.0)) AND (SpdSet <= (NMin + 1.0)) THEN
        Start := FALSE;
    END_IF;
    LoadCmd := Start;
    zE := PiSp - P;
    IF Start AND RunFb THEN
        zU := Kp * zE + zI;
        IF ((zU < 100.0) OR (zE < 0.0)) AND ((zU > NMin) OR (zE > 0.0)) THEN
            zI := zI + Kp * TS / Ti * zE;
        END_IF;
        zU := Kp * zE + zI;
        SpdSet := MIN(100.0, MAX(NMin, zU));
    ELSE
        zI := NMin;
        SpdSet := NMin;
    END_IF;
ELSE
    IF P < PLoadAt THEN
        LoadCmd := TRUE;
    ELSIF P > PUnlAt THEN
        LoadCmd := FALSE;
    END_IF;
    IF LoadCmd THEN
        Start := TRUE;
        zOffT := 0.0;
    ELSIF Start THEN
        zOffT := zOffT + TS;
        IF zOffT >= RunOn THEN
            Start := FALSE;
        END_IF;
    END_IF;
    SpdSet := 100.0;
END_IF;
