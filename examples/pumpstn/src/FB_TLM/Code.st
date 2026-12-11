(* FB_TLM: telemetry uplink of one station to the overview, both ends in one block. A message carries all eight
   values (like one retained MQTT message per station). It goes out on a change beyond a deadband (at most one per
   second) or every Hb s; when the link comes back one goes out at once (reconnect, retained message). While the
   link is down nothing arrives: R1..R8 keep the last values and Age grows; Stale (and AlmCom) after StaleT s.
   Local first: nothing here feeds the station's own control. *)

(* ---- inputs to arrays ---- *)
zV[1] := V1;
zV[2] := V2;
zV[3] := V3;
zV[4] := V4;
zV[5] := V5;
zV[6] := V6;
zV[7] := V7;
zV[8] := V8;
zD[1] := D1;
zD[2] := D2;
zD[3] := D3;
zD[4] := D4;
zD[5] := D5;
zD[6] := D6;
zD[7] := D7;
zD[8] := D8;

(* ---- time since the last message, and since the last arrival ---- *)
IF zSince < 1000000.0 THEN
    zSince := zSince + TS;
END_IF;
IF Age < 1000000.0 THEN
    Age := Age + TS;
END_IF;

(* ---- send on change (at most 1/s), heartbeat, or link back ---- *)
zChg := FALSE;
FOR i := 1 TO 8 DO
    IF ABS(zV[i] - zL[i]) > zD[i] THEN
        zChg := TRUE;
    END_IF;
END_FOR;
zSend := FALSE;
IF Link THEN
    IF (zChg AND (zSince >= 1.0 - 0.001)) OR (zSince >= Hb - 0.001) OR NOT zLinkOld THEN
        zSend := TRUE;
    END_IF;
END_IF;
zLinkOld := Link;
IF zSend THEN
    FOR i := 1 TO 8 DO
        zL[i] := zV[i];
    END_FOR;
    Sent := Sent + 1;
    zSince := 0.0;
    Age := 0.0;
END_IF;

(* ---- what the overview has ---- *)
R1 := zL[1];
R2 := zL[2];
R3 := zL[3];
R4 := zL[4];
R5 := zL[5];
R6 := zL[6];
R7 := zL[7];
R8 := zL[8];
Stale := Age > StaleT;
AlmCom := Stale;
