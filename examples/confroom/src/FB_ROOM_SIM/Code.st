(* Plant model of one room for a bench without I/O. Numbers per m2:
   2 W/K per m2 to the outdoor, 100 W per person, light 10 W/m2 while somebody is in, radiator 60 W/m2 and
   cooling 80 W/m2 at 100 % (valves a 60 s lag), supply air 1.2 W per l/s and K; room 300 s (a real room: hours). *)
rN := TO_REAL(PEOPLE);
IF rN < 0.0 THEN
    rN := 0.0;
END_IF;
PIR := PEOPLE > 0;

(* valves *)
rK := TS / 60.0;
IF rK > 1.0 THEN rK := 1.0; END_IF;
rHv := rHv + (HV - rHv) * rK;
rCv := rCv + (CV - rCv) * rK;

(* VAV box: the open damper passes 1.25 Q_MAX at P_REF; the box opens as far as its set value needs *)
rPr := P_REF;
IF rPr < 1.0 THEN
    rPr := 1.0;
END_IF;
rFull := 1.25 * Q_MAX * SQRT(MAX(P_DUCT, 0.0) / rPr);
IF VAV_FAIL THEN
    rQ := 0.0;
    IF VAV_SP > 0.5 THEN
        DAMPER := 100.0;
    ELSE
        DAMPER := 0.0;
    END_IF;
ELSIF rFull > 0.5 THEN
    DAMPER := 100.0 * VAV_SP / rFull;
    rQ := VAV_SP;
    IF DAMPER > 100.0 THEN
        DAMPER := 100.0;
        rQ := rFull;
    END_IF;
ELSE                                (* no duct pressure: the box opens fully and gets nothing *)
    rQ := 0.0;
    IF VAV_SP > 0.5 THEN
        DAMPER := 100.0;
    ELSE
        DAMPER := 0.0;
    END_IF;
END_IF;
rK := TS / 20.0;
IF rK > 1.0 THEN rK := 1.0; END_IF;
FLOW := FLOW + (rQ - FLOW) * rK;

(* heat balance *)
rUA := 2.0 * AREA;
rGain := 100.0 * rN + GAIN_W;
IF PEOPLE > 0 THEN
    rGain := rGain + 10.0 * AREA;
END_IF;
rTgt := (rUA * OT + 1.2 * FLOW * T_SUP + rGain + 0.6 * AREA * rHv - 0.8 * AREA * rCv) / (rUA + 1.2 * FLOW);
rK := TS / 300.0;
IF rK > 1.0 THEN rK := 1.0; END_IF;
rTr := rTr + (rTgt - rTr) * rK;

(* CO2: 18 l/h per person diluted by the airflow (and 2 l/s leakage). Humidity the same way, but as moisture
   CONTENT (kept as "%RH the air would have at 21 degC"): the room's RH is that content at the room's own
   temperature (Magnus), so a room that warms up gets drier in RH and its dew point stays where it was. *)
rTgt := CO2_OUT + 5200.0 * rN / (FLOW + 2.0);
rCo2 := rCo2 + (rTgt - rCo2) * rK;
rTgt := RH_BASE + 74.0 * rN / (FLOW + 5.0) + RH_ADD;
rRh := rRh + (rTgt - rRh) * rK;

(* sensors: the model's value plus a little movement (+-0.06 K, +-0.4 %RH, +-4 ppm) *)
rW1 := rW1 + TS / 97.0;
IF rW1 >= 1.0 THEN rW1 := rW1 - 1.0; END_IF;
rW2 := rW2 + TS / 131.0;
IF rW2 >= 1.0 THEN rW2 := rW2 - 1.0; END_IF;
rW3 := rW3 + TS / 61.0;
IF rW3 >= 1.0 THEN rW3 := rW3 - 1.0; END_IF;
IF T_BROKEN THEN
    RT := -40.0;
ELSE
    RT := rTr + 0.06 * (ABS(4.0 * rW1 - 2.0) - 1.0);
END_IF;
rEs := EXP(17.62 * 21.0 / (243.12 + 21.0)) / EXP(17.62 * rTr / (243.12 + rTr));
RH := rRh * rEs + 0.4 * (ABS(4.0 * rW2 - 2.0) - 1.0);
IF NOT CO2_STUCK THEN
    CO2 := rCo2 + 4.0 * (ABS(4.0 * rW3 - 2.0) - 1.0);
END_IF;
