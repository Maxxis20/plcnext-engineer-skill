(* Plant model of the demo: tank T01, 0.5 m2, 2.0 m high; feed pump P01 (4.0 l/s), outlet valve XV01 (on / off,
   stem 8 s) and control valve FCV01 (10 %/s) in series.
   dh/dt = (Qin - Qout) / 1000 / 0.5;  Qin = 4.0 x running x supply;  Qout = 8.0 x FCV/100 x XV/100 x sqrt(h / 2.0).
   Not the control: the program calls it after the devices, so the devices see last cycle's field values. *)

IF HLoad THEN
    Lvl := HSet;
    HLoad := FALSE;
END_IF;

(* ---- P01: the contactor turns the pump after 1.0 s, both ways; an overload relay trip stops it ---- *)
IF PumpQ <> zPq THEN
    zPq := PumpQ;
    zPt := 0.0;
END_IF;
IF zPt < 0.999 THEN
    zPt := zPt + TS;
END_IF;
IF zPt >= 0.999 THEN
    zRun := zPq;
END_IF;
PumpOn := zRun AND NOT HkOvl;
RunFb := (PumpOn AND NOT HkFbBlk) OR HkFbStk;
OvlOk := NOT HkOvl;

(* ---- XV01: stem 8 s full stroke; stuck hook freezes it ---- *)
IF NOT HkXvStk THEN
    IF XvQ THEN
        XvPos := XvPos + 100.0 / 8.0 * TS;
    ELSE
        XvPos := XvPos - 100.0 / 8.0 * TS;
    END_IF;
END_IF;
IF XvPos > 100.0 THEN XvPos := 100.0; END_IF;
IF XvPos < 0.0 THEN XvPos := 0.0; END_IF;
Zso := XvPos > 95.0;
Zsc := XvPos < 5.0;

(* ---- FCV01 follows its command at 10 %/s ---- *)
zFc := FcvCmd;
IF zFc > 100.0 THEN zFc := 100.0; END_IF;
IF zFc < 0.0 THEN zFc := 0.0; END_IF;
IF FcvPos < zFc - 10.0 * TS THEN
    FcvPos := FcvPos + 10.0 * TS;
ELSIF FcvPos > zFc + 10.0 * TS THEN
    FcvPos := FcvPos - 10.0 * TS;
ELSE
    FcvPos := zFc;
END_IF;

(* ---- tank ---- *)
IF Lvl < 0.0 THEN Lvl := 0.0; END_IF;
IF PumpOn AND Supply THEN
    Qin := 4.0;
ELSE
    Qin := 0.0;
END_IF;
Qout := 8.0 * FcvPos / 100.0 * XvPos / 100.0 * SQRT(Lvl / 2.0);
Lvl := Lvl + (Qin - Qout) / 1000.0 / 0.5 * TS;
IF Lvl > 2.0 THEN Lvl := 2.0; END_IF;       (* overflow at the rim *)
IF Lvl < 0.0 THEN Lvl := 0.0; END_IF;
LvlPct := Lvl / 2.0 * 100.0;
IF HkWire THEN
    LtMa := 0.0;
ELSE
    LtMa := 4.0 + 8.0 * Lvl;
END_IF;
LshhOk := (Lvl < 1.9) AND NOT HkLshh;
