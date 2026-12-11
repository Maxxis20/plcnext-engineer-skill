(* FB_NET: plant model of the compressed air network, called once per sub-step (TS <= 0.5 s).
   Flows in l/s free air, pressures in kPa gauge, p0 = 101.3 kPa, volumes in m3.

   - Volumes, isothermal: dp/dt = 101.3 x (sum Qin - sum Qout) / (1000 x V), i.e. 0.1013 x Q / V kPa/s.
     Volume 1 (V1, pressure P1): both receivers and the header. Volume 2 (pressure P2): the main (VMain) plus
     every hall whose zone valve is not on its closed end. A hall behind a closed valve is its own volume
     (HV, pressure HP). A valve leaving its closed end merges the hall: P2 := (P2 x V2 + HP x HV) / (V2 + HV).
   - Main pipe: P1 - P2 = PipeDp x Q12 x |Q12| / PipeQ^2 (back-flow allowed). Stiff near zero flow, so Q12 is
     solved implicitly each step by bisection (24 fixed steps, -2000..2000 l/s) on
       f(Q) = (P1 - P2) + TS x 0.1013 x ((QIn - QRelief - Q) / V1 - (Q - QOut2) / V2)
              - PipeDp x Q x |Q| / PipeQ^2       (f falls with Q),
     then both volumes are integrated with that Q12. Pressures never below 0.
   - Leaks scale with absolute pressure (choked orifice): leak = L650 x LeakK x (p + 101.3) / 751.3.
     QOut2 = main leak + leak and consumption of every open hall. A closed hall loses its own leak and consumption
     from its own volume. A hall's consumers stop while its pressure is below 400 kPa.
   - Safety valve: QRelief = 50 l/s per kPa above Relief, from volume 1, limited to QIn + 500 (constant in a step).
   - Demand Mon-Fri (WDay 0..4) from the clock: ramp 0 -> 200 from 06:00 in 10 min, 200, 09:30 120 for 15 min,
     10:00 320 for 30 min, 12:00 150 for 30 min, 260 from 13:00, 14:00 180 for 15 min then 240, 170 from 18:00
     to 22:00, then 0; weekend 0. While above 0: uniform noise +-5 l/s (new value each model second) and blow-gun
     pulses +20 l/s for 30 s (one starts with probability 1/600 per model second when none runs). Split to the
     halls by HShare. DemFix >= 0 replaces all of it by that total; DemExt takes the hall demands from DemIn1..4.
   - Treatment drop (only seen by the compressors): (DpDry + DpFil x InjFoul1 + DpFil x InjFoul2) x (QIn/DryQ)^2,
     PDis = P1 + drop.
   - Dryers: dew point first order, running tau 300 s towards 3 + 2 x (own flow / DryQ) + drift, stopped or
     faulted tau 600 s towards 30. QIn splits equally over the open paths (two dryers, bypass). Station dew point
     = mean over the open paths (bypass counts 30; no path open counts as the bypass), then a 30 s lag.
   - Valves (zone, dryer isolation, bypass) travel 0..1 in 3 s; open end >= 0.99, closed end <= 0.01.
   - Random numbers: Park-Miller x := 16807 x mod (2^31 - 1), by Schrage's method so no product leaves DINT. *)

(* ---- first call: pressures, dew points, valves at their commanded ends ---- *)
IF zFirst THEN
    P1 := PInit;
    P2 := PInit;
    IF ZvCmd1 THEN zPos[1] := 1.0; ELSE zPos[1] := 0.0; END_IF;
    IF ZvCmd2 THEN zPos[2] := 1.0; ELSE zPos[2] := 0.0; END_IF;
    IF ZvCmd3 THEN zPos[3] := 1.0; ELSE zPos[3] := 0.0; END_IF;
    IF ZvCmd4 THEN zPos[4] := 1.0; ELSE zPos[4] := 0.0; END_IF;
    FOR zH := 1 TO 4 DO
        zHP[zH] := PInit;
        zWas[zH] := zPos[zH] <= 0.01;
    END_FOR;
    IF DvCmd1 THEN zDv1 := 1.0; ELSE zDv1 := 0.0; END_IF;
    IF DvCmd2 THEN zDv2 := 1.0; ELSE zDv2 := 0.0; END_IF;
    zBv := 0.0;                         (* the bypass starts closed *)
    Dew1 := 3.5;                        (* dryer 1 is the duty at the start *)
    Dew2 := 30.0;
    Dew := 3.5;
    zSeed := 12345;
    zFirst := FALSE;
END_IF;

(* ---- pins into arrays ---- *)
zHV[1] := HV1;
zHV[2] := HV2;
zHV[3] := HV3;
zHV[4] := HV4;
zShare[1] := HShare1;
zShare[2] := HShare2;
zShare[3] := HShare3;
zShare[4] := HShare4;
zLk[1] := (HLeak1 + InjLeak1) * LeakK;
zLk[2] := (HLeak2 + InjLeak2) * LeakK;
zLk[3] := (HLeak3 + InjLeak3) * LeakK;
zLk[4] := (HLeak4 + InjLeak4) * LeakK;
zCmd[1] := ZvCmd1;
zCmd[2] := ZvCmd2;
zCmd[3] := ZvCmd3;
zCmd[4] := ZvCmd4;
zStuck[1] := InjStuck1;
zStuck[2] := InjStuck2;
zStuck[3] := InjStuck3;
zStuck[4] := InjStuck4;
zDemIn[1] := DemIn1;
zDemIn[2] := DemIn2;
zDemIn[3] := DemIn3;
zDemIn[4] := DemIn4;
FOR zH := 1 TO 4 DO
    zEx[zH] := zHV[zH] > 0.0;
END_FOR;

zV1 := MAX(0.1, V1);
zPq := MAX(1.0, PipeQ);
zDq := MAX(1.0, DryQ);
zA := TS * 0.1013;
zStep := TS / 3.0;

(* ---- demand profile, l/s ---- *)
zProf := 0.0;
IF (WDay >= 0) AND (WDay <= 4) THEN
    IF Clk < 21600.0 THEN
        zProf := 0.0;
    ELSIF Clk < 22200.0 THEN
        zProf := 200.0 * (Clk - 21600.0) / 600.0;   (* 06:00 ramp, 10 min *)
    ELSIF Clk < 34200.0 THEN
        zProf := 200.0;
    ELSIF Clk < 35100.0 THEN
        zProf := 120.0;                             (* 09:30 for 15 min *)
    ELSIF Clk < 36000.0 THEN
        zProf := 200.0;
    ELSIF Clk < 37800.0 THEN
        zProf := 320.0;                             (* 10:00 for 30 min *)
    ELSIF Clk < 43200.0 THEN
        zProf := 200.0;
    ELSIF Clk < 45000.0 THEN
        zProf := 150.0;                             (* 12:00 for 30 min *)
    ELSIF Clk < 46800.0 THEN
        zProf := 200.0;
    ELSIF Clk < 50400.0 THEN
        zProf := 260.0;                             (* from 13:00 *)
    ELSIF Clk < 51300.0 THEN
        zProf := 180.0;                             (* 14:00 for 15 min *)
    ELSIF Clk < 64800.0 THEN
        zProf := 240.0;
    ELSIF Clk < 79200.0 THEN
        zProf := 170.0;                             (* 18:00 .. 22:00 *)
    ELSE
        zProf := 0.0;
    END_IF;
END_IF;

(* ---- noise and blow-gun pulses, only while the profile is above 0 ---- *)
IF zPulT > 0.0 THEN
    zPulT := zPulT - TS;
    IF zPulT < 0.0 THEN zPulT := 0.0; END_IF;
END_IF;
IF zProf > 0.0 THEN
    zNsT := zNsT + TS;
    IF zNsT >= 1.0 THEN
        zNsT := zNsT - 1.0;
        (* new noise value *)
        zHi := zSeed / 127773;
        zLo := zSeed - zHi * 127773;
        zSeed := 16807 * zLo - 2836 * zHi;
        IF zSeed <= 0 THEN zSeed := zSeed + 2147483647; END_IF;
        zU := TO_REAL(zSeed) / 2147483647.0;
        zNoise := 5.0 * (2.0 * zU - 1.0);
        (* chance of a new pulse *)
        zHi := zSeed / 127773;
        zLo := zSeed - zHi * 127773;
        zSeed := 16807 * zLo - 2836 * zHi;
        IF zSeed <= 0 THEN zSeed := zSeed + 2147483647; END_IF;
        zU := TO_REAL(zSeed) / 2147483647.0;
        IF (zPulT <= 0.0) AND (zU < 1.0 / 600.0) THEN
            zPulT := 30.0;
        END_IF;
    END_IF;
    zDTot := zProf + zNoise;
    IF zPulT > 0.0 THEN zDTot := zDTot + 20.0; END_IF;
ELSE
    zNsT := 0.0;
    zNoise := 0.0;
    zPulT := 0.0;
    zDTot := 0.0;
END_IF;
IF zDTot < 0.0 THEN zDTot := 0.0; END_IF;
IF DemFix >= 0.0 THEN zDTot := DemFix; END_IF;

FOR zH := 1 TO 4 DO
    IF NOT zEx[zH] THEN
        zDem[zH] := 0.0;
    ELSIF DemExt THEN
        zDem[zH] := MAX(0.0, zDemIn[zH]);
    ELSE
        zDem[zH] := zDTot * zShare[zH];
    END_IF;
END_FOR;

(* ---- zone valves; a hall leaving the closed end merges into volume 2, one reaching it separates ---- *)
zV2 := VMain;
FOR zH := 1 TO 4 DO
    IF zEx[zH] AND (NOT zWas[zH]) THEN zV2 := zV2 + zHV[zH]; END_IF;
END_FOR;
FOR zH := 1 TO 4 DO
    IF NOT zStuck[zH] THEN
        IF zCmd[zH] THEN
            zPos[zH] := MIN(1.0, zPos[zH] + zStep);
        ELSE
            zPos[zH] := MAX(0.0, zPos[zH] - zStep);
        END_IF;
    END_IF;
    zClosed[zH] := zPos[zH] <= 0.01;
    IF zEx[zH] THEN
        IF zWas[zH] AND (NOT zClosed[zH]) THEN
            P2 := (P2 * zV2 + zHP[zH] * zHV[zH]) / (zV2 + zHV[zH]);
            zV2 := zV2 + zHV[zH];
        ELSIF zClosed[zH] AND (NOT zWas[zH]) THEN
            zHP[zH] := P2;
            zV2 := zV2 - zHV[zH];
        END_IF;
    END_IF;
    zWas[zH] := zClosed[zH];
END_FOR;
zV2 := MAX(0.1, zV2);

(* ---- leaks and consumption at the pressures at the start of the step ---- *)
zLkM := LeakMain * LeakK * (P2 + 101.3) / 751.3;
zQOut2 := zLkM;
zQLk := zLkM;
QDem := 0.0;
QCons := 0.0;
FOR zH := 1 TO 4 DO
    zLeak[zH] := 0.0;
    zCons[zH] := 0.0;
    IF zEx[zH] THEN
        IF zClosed[zH] THEN
            zPh := zHP[zH];
        ELSE
            zPh := P2;
        END_IF;
        zLeak[zH] := zLk[zH] * (zPh + 101.3) / 751.3;
        IF zPh >= 400.0 THEN
            zCons[zH] := zDem[zH];
        END_IF;
        IF NOT zClosed[zH] THEN
            zQOut2 := zQOut2 + zLeak[zH] + zCons[zH];
        END_IF;
    END_IF;
    zQLk := zQLk + zLeak[zH];
    QDem := QDem + zDem[zH];
    QCons := QCons + zCons[zH];
END_FOR;
QLeak := zQLk;

(* ---- safety valve, constant over the step ---- *)
zQRel := 0.0;
IF P1 > Relief THEN
    zQRel := MIN(50.0 * (P1 - Relief), QIn + 500.0);
    IF zQRel < 0.0 THEN zQRel := 0.0; END_IF;
END_IF;
QRelief := zQRel;

(* ---- main pipe flow, implicit: bisection on f(Q), f falls with Q ---- *)
zBlo := -2000.0;
zBhi := 2000.0;
FOR zIt := 1 TO 24 DO
    zMid := 0.5 * (zBlo + zBhi);
    zF := (P1 - P2) + zA * ((QIn - zQRel - zMid) / zV1 - (zMid - zQOut2) / zV2)
          - PipeDp * zMid * ABS(zMid) / (zPq * zPq);
    IF zF > 0.0 THEN
        zBlo := zMid;
    ELSE
        zBhi := zMid;
    END_IF;
END_FOR;
Q12 := 0.5 * (zBlo + zBhi);

(* ---- integrate the volumes ---- *)
P1 := P1 + zA * (QIn - zQRel - Q12) / zV1;
P2 := P2 + zA * (Q12 - zQOut2) / zV2;
IF P1 < 0.0 THEN P1 := 0.0; END_IF;
IF P2 < 0.0 THEN P2 := 0.0; END_IF;
FOR zH := 1 TO 4 DO
    IF NOT zEx[zH] THEN
        zHP[zH] := 0.0;
    ELSIF zClosed[zH] THEN
        zHP[zH] := zHP[zH] - zA * (zLeak[zH] + zCons[zH]) / zHV[zH];
        IF zHP[zH] < 0.0 THEN zHP[zH] := 0.0; END_IF;
    ELSE
        zHP[zH] := P2;
    END_IF;
END_FOR;

(* ---- treatment drop: dryer (path factor 1) and the two filters ---- *)
zR := QIn / zDq;
zR := zR * zR;
zDf1 := DpFil * InjFoul1 * zR;
zDf2 := DpFil * InjFoul2 * zR;
PDis := P1 + DpDry * 1.0 * zR + zDf1 + zDf2;
Dpf1Ma := MIN(20.0, MAX(4.0, 4.0 + 16.0 * zDf1 / 100.0));
Dpf2Ma := MIN(20.0, MAX(4.0, 4.0 + 16.0 * zDf2 / 100.0));

(* ---- dryers, isolation valves, bypass ---- *)
Supply := NOT InjPwrFail;
zR1 := DryRun1 AND Supply AND (NOT InjDryFlt1);
zR2 := DryRun2 AND Supply AND (NOT InjDryFlt2);
DryFb1 := zR1;
DryFb2 := zR2;
DryOk1 := NOT InjDryFlt1;
DryOk2 := NOT InjDryFlt2;
IF DvCmd1 THEN zDv1 := MIN(1.0, zDv1 + zStep); ELSE zDv1 := MAX(0.0, zDv1 - zStep); END_IF;
IF DvCmd2 THEN zDv2 := MIN(1.0, zDv2 + zStep); ELSE zDv2 := MAX(0.0, zDv2 - zStep); END_IF;
IF BvCmd THEN zBv := MIN(1.0, zBv + zStep); ELSE zBv := MAX(0.0, zBv - zStep); END_IF;
DvO1 := zDv1 >= 0.99;
DvC1 := zDv1 <= 0.01;
DvO2 := zDv2 >= 0.99;
DvC2 := zDv2 <= 0.01;
BvO := zBv >= 0.99;
BvC := zBv <= 0.01;

zN := 0;
IF NOT DvC1 THEN zN := zN + 1; END_IF;
IF NOT DvC2 THEN zN := zN + 1; END_IF;
IF NOT BvC THEN zN := zN + 1; END_IF;
IF zN > 0 THEN
    zQi := QIn / TO_REAL(zN);
ELSE
    zQi := QIn;                         (* no path open: counted as the bypass *)
END_IF;

(* dryer 1 *)
IF zR1 THEN
    zQd := 0.0;
    IF NOT DvC1 THEN zQd := zQi; END_IF;
    zTgt := 3.0 + 2.0 * zQd / zDq + InjDrift1;
    Dew1 := Dew1 + (zTgt - Dew1) * MIN(1.0, TS / 300.0);
ELSE
    Dew1 := Dew1 + (30.0 - Dew1) * MIN(1.0, TS / 600.0);
END_IF;
(* dryer 2 *)
IF zR2 THEN
    zQd := 0.0;
    IF NOT DvC2 THEN zQd := zQi; END_IF;
    zTgt := 3.0 + 2.0 * zQd / zDq + InjDrift2;
    Dew2 := Dew2 + (zTgt - Dew2) * MIN(1.0, TS / 300.0);
ELSE
    Dew2 := Dew2 + (30.0 - Dew2) * MIN(1.0, TS / 600.0);
END_IF;

(* station dew point: mean over the open paths, then a 30 s lag *)
zDs := 0.0;
IF NOT DvC1 THEN zDs := zDs + Dew1; END_IF;
IF NOT DvC2 THEN zDs := zDs + Dew2; END_IF;
IF NOT BvC THEN zDs := zDs + 30.0; END_IF;
IF zN > 0 THEN
    zDs := zDs / TO_REAL(zN);
ELSE
    zDs := 30.0;
END_IF;
Dew := Dew + (zDs - Dew) * MIN(1.0, TS / 30.0);
DewMa := MIN(20.0, MAX(4.0, 4.0 + 16.0 * (Dew + 20.0) / 60.0));

DryPwr := 0.0;
IF zR1 THEN DryPwr := DryPwr + DryKw; END_IF;
IF zR2 THEN DryPwr := DryPwr + DryKw; END_IF;

(* ---- field signals ---- *)
Pt01Ma := 4.0 + 16.0 * P1 / 1000.0;
IF InjPt02Bad THEN
    Pt02Ma := 2.0;
ELSE
    Pt02Ma := 4.0 + 16.0 * P2 / 1000.0;
END_IF;
Ft01Ma := MIN(20.0, MAX(4.0, 4.0 + 16.0 * Q12 / 500.0));
Drain1 := InjDrain1;
Drain2 := InjDrain2;
Drain3 := InjDrain3;
Drain4 := InjDrain4;
Drain5 := InjDrain5;

(* ---- truth: leaks referred to 650 kPa ---- *)
QLeak650 := LeakMain * LeakK;
FOR zH := 1 TO 4 DO
    IF zEx[zH] THEN QLeak650 := QLeak650 + zLk[zH]; END_IF;
END_FOR;

(* ---- arrays out to pins ---- *)
HP1 := zHP[1];
HP2 := zHP[2];
HP3 := zHP[3];
HP4 := zHP[4];
HpMa1 := 4.0 + 16.0 * zHP[1] / 1000.0;
HpMa2 := 4.0 + 16.0 * zHP[2] / 1000.0;
HpMa3 := 4.0 + 16.0 * zHP[3] / 1000.0;
HpMa4 := 4.0 + 16.0 * zHP[4] / 1000.0;
Dem1 := zDem[1];
Dem2 := zDem[2];
Dem3 := zDem[3];
Dem4 := zDem[4];
HLeakT1 := zLk[1];
HLeakT2 := zLk[2];
HLeakT3 := zLk[3];
HLeakT4 := zLk[4];
ZSO1 := zPos[1] >= 0.99;
ZSO2 := zPos[2] >= 0.99;
ZSO3 := zPos[3] >= 0.99;
ZSO4 := zPos[4] >= 0.99;
ZSC1 := zClosed[1];
ZSC2 := zClosed[2];
ZSC3 := zClosed[3];
ZSC4 := zClosed[4];
