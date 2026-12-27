(* FB_WELL: plant model of one wastewater pumping station (the plant model described in PROMPT.md and the README).
   Mirror in Python: model.py in this folder (same steps, same order, same names; keep them in step).

   Per call, explicit Euler with TS (0.1..1.0 s):
   - inflow  Q_in = QBase x hourly factor (linear interpolation between the full hours: factor[h] holds at h:00,
     the value between h:00 and h+1:00 is interpolated, 23:00..24:00 runs to factor[0]; the daily mean equals the
     table mean) + storm (+45 l/s: 20 min up, 60 min hold, 60 min down) + QUp
   - pumps   H = H0 x n^2 x (1 - 0.5 r) - a x Q^2 (n = speed / 100, Q l/s, r rag 0..1);
     system  H = (ZOut - L) + Kmain x Q_total^2; the common head by bisection, 24 fixed steps;
     a pump whose shut-off head is below the head delivers 0 (check valve); stopped or reversed: 0;
     below the snore level 0.35 m each pump flow x (L - 0.20) / 0.15 (0 below the intake)
   - power   P = 9.81 x Q x H / 1000 / 0.62 + 1.0 x n^3 + 10 x r x n^2 kW; reverse: 1.0 x n^3;
     current I = P x 1000 / (sqrt(3) x 400 x 0.85)
   - weir    Q_ovf = 1.84 x 1.0 x (L - 2.70)^1.5 m3/s (Francis), limited so that one step cannot take the
     level below the crest (no oscillation at the weir at TS 1.0 s)
   - dV/dt = Q_in - Q_out - Q_ovf, L = V / A, never below 0. *)

(* ---- first call: table, generator, level ---- *)
IF NOT zInit THEN
    zFac[0] := 0.60;
    zFac[1] := 0.45;
    zFac[2] := 0.35;
    zFac[3] := 0.30;
    zFac[4] := 0.30;
    zFac[5] := 0.40;
    zFac[6] := 0.80;
    zFac[7] := 1.40;
    zFac[8] := 1.80;
    zFac[9] := 1.60;
    zFac[10] := 1.40;
    zFac[11] := 1.30;
    zFac[12] := 1.25;
    zFac[13] := 1.20;
    zFac[14] := 1.10;
    zFac[15] := 1.05;
    zFac[16] := 1.05;
    zFac[17] := 1.15;
    zFac[18] := 1.40;
    zFac[19] := 1.50;
    zFac[20] := 1.30;
    zFac[21] := 1.10;
    zFac[22] := 0.90;
    zFac[23] := 0.75;
    zSeed := 12345;
    IF zrLvlOk THEN
        Lvl := zrLvl;                (* a warm start: the water is still there *)
    ELSE
        Lvl := LvlInit;
    END_IF;
    zStOld := FALSE;                 (* Storm TRUE at the first call starts the profile *)
    zMfOld := MainsFail;
    zInit := TRUE;
END_IF;

(* ---- pins into arrays ---- *)
zCmd[1] := Cmd1;
zCmd[2] := Cmd2;
zCmd[3] := Cmd3;
zSpd[1] := Spd1;
zSpd[2] := Spd2;
zSpd[3] := Spd3;
zRev[1] := Rev1;
zRev[2] := Rev2;
zRev[3] := Rev3;
zRag[1] := Rag1;
zRag[2] := Rag2;
zRag[3] := Rag3;
zSticky[1] := RagSticky1;
zSticky[2] := RagSticky2;
zSticky[3] := RagSticky3;
zTrip[1] := Trip1;
zTrip[2] := Trip2;
zTrip[3] := Trip3;
zDrvF[1] := DrvFail1;
zDrvF[2] := DrvFail2;
zDrvF[3] := DrvFail3;
zWeld[1] := Weld1;
zWeld[2] := Weld2;
zWeld[3] := Weld3;

zA := Area;
IF zA < 0.1 THEN zA := 0.1; END_IF;
zK := Kmain;
IF MainK > 0.0 THEN
    zK := Kmain * MainK;
END_IF;
IF zK < 0.000001 THEN zK := 0.000001; END_IF;
zAp := Apc;
IF zAp < 0.000001 THEN zAp := 0.000001; END_IF;

(* ---- own inflow: hourly factor, linear between the full hours ---- *)
zHr := Clk / 3600.0;
IF zHr < 0.0 THEN zHr := 0.0; END_IF;
zH := TO_DINT(zHr);                  (* rounds or truncates: made the floor below *)
IF TO_REAL(zH) > zHr THEN
    zH := zH - 1;
END_IF;
zFr := zHr - TO_REAL(zH);
IF zH > 23 THEN
    zH := 23;
    zFr := 1.0;
END_IF;
IF zH < 0 THEN zH := 0; END_IF;
zH2 := zH + 1;
IF zH2 > 23 THEN zH2 := 0; END_IF;
Fac := zFac[zH] + (zFac[zH2] - zFac[zH]) * zFr;
IF InflowFix >= 0.0 THEN
    QOwn := InflowFix;
ELSE
    QOwn := QBase * Fac;
END_IF;

(* ---- storm profile: a rising edge starts it while none is running; it runs to its end ---- *)
IF Storm AND NOT zStOld AND NOT zStOn THEN
    zStOn := TRUE;
    zStT := 0.0;
ELSIF zStOn THEN
    zStT := zStT + TS;
END_IF;
zStOld := Storm;
QSt := 0.0;
IF zStOn THEN
    IF zStT < cStUp THEN
        QSt := cStQ * zStT / cStUp;
    ELSIF zStT < cStUp + cStHold THEN
        QSt := cStQ;
    ELSIF zStT < cStUp + cStHold + cStDn THEN
        QSt := cStQ * (cStUp + cStHold + cStDn - zStT) / cStDn;
    ELSE
        zStOn := FALSE;
        zStT := 0.0;
    END_IF;
END_IF;
StormT := zStT;
QIn := QOwn + QSt + QUp;
IF QIn < 0.0 THEN QIn := 0.0; END_IF;

(* ---- supply: generator ready 60 s after the mains failure; 2 s without supply at the transfer back ---- *)
IF MainsFail THEN
    IF NOT zMfOld THEN
        zGenT := 0.0;
    ELSE
        zGenT := zGenT + TS;
    END_IF;
    GenReady := zGenT >= cGenDly;
    zGap := 0.0;
ELSE
    IF zMfOld AND GenReady THEN       (* mains back while on the generator: transfer *)
        zGap := cGapT;
    ELSIF zGap > 0.0 THEN
        zGap := zGap - TS;
    END_IF;
    GenReady := FALSE;
    zGenT := 0.0;
END_IF;
zMfOld := MainsFail;
Mains := NOT MainsFail;
Supply := ((Mains AND (zGap <= 0.0)) OR GenReady) AND NOT PumpVLoss;

(* ---- pumps: motor state, speed with 1 s lag, rag ---- *)
zLag := 1.0 - EXP(-TS / 1.0);
zHst := ZOut - Lvl;
zHmax := zHst;
FOR zP := 1 TO 3 DO
    zRun[zP] := ((zCmd[zP] AND NOT zTrip[zP] AND NOT zDrvF[zP]) OR zWeld[zP]) AND Supply AND NOT DipHid;
    zTgt := 0.0;
    IF zRun[zP] THEN
        zTgt := zSpd[zP];
        IF zWeld[zP] AND NOT (zCmd[zP] AND NOT zTrip[zP] AND NOT zDrvF[zP]) THEN
            zTgt := 100.0;          (* welded contactor: the motor is on the line *)
        END_IF;
        IF zTgt < 0.0 THEN zTgt := 0.0; END_IF;
        IF zTgt > 100.0 THEN zTgt := 100.0; END_IF;
    END_IF;
    zN[zP] := zN[zP] + (zTgt - zN[zP]) * zLag;
    IF zN[zP] < 0.01 THEN zN[zP] := 0.0; END_IF;
    (* rag: a new injection starts afresh; a completed reverse run of >= 8 s clears 0.25 unless sticky *)
    IF zRag[zP] <> zRagOld[zP] THEN
        zRagClr[zP] := 0.0;
        zRagOld[zP] := zRag[zP];
    END_IF;
    IF zRun[zP] AND zRev[zP] THEN
        zRevT[zP] := zRevT[zP] + TS;
    ELSE
        IF (zRevT[zP] >= 8.0) AND NOT zSticky[zP] THEN
            zRagClr[zP] := zRagClr[zP] + 0.25;
        END_IF;
        zRevT[zP] := 0.0;
    END_IF;
    zRagA[zP] := zRag[zP] - zRagClr[zP];
    IF zRagA[zP] < 0.0 THEN zRagA[zP] := 0.0; END_IF;
    IF zRagA[zP] > 1.0 THEN zRagA[zP] := 1.0; END_IF;
    zFwd[zP] := zRun[zP] AND NOT zRev[zP];
    zNr := zN[zP] / 100.0;
    zHs[zP] := 0.0;
    IF zFwd[zP] THEN
        zHs[zP] := H0 * zNr * zNr * (1.0 - 0.5 * zRagA[zP]);
    END_IF;
    IF zP = ImpLost THEN
        zHs[zP] := 0.0;
    END_IF;
    IF zHs[zP] > zHmax THEN zHmax := zHs[zP]; END_IF;
END_FOR;

(* ---- common head by bisection: sum of pump flows at H = system flow at H (24 fixed steps) ---- *)
IF zHmax > zHst THEN
    zBlo := zHst;
    zBhi := zHmax;
    FOR zIt := 1 TO 24 DO
        zMid := 0.5 * (zBlo + zBhi);
        zF := 0.0;
        FOR zP := 1 TO 3 DO
            IF zHs[zP] > zMid THEN
                zF := zF + SQRT((zHs[zP] - zMid) / zAp);
            END_IF;
        END_FOR;
        IF zMid > zHst THEN
            zF := zF - SQRT((zMid - zHst) / zK);
        END_IF;
        IF zF > 0.0 THEN
            zBlo := zMid;
        ELSE
            zBhi := zMid;
        END_IF;
    END_FOR;
    Head := 0.5 * (zBlo + zBhi);
ELSE
    Head := zHst;
END_IF;
IF Head < 0.0 THEN Head := 0.0; END_IF;

(* ---- snore: below 0.35 m the pumps draw air, flow x (L - 0.20) / 0.15 ---- *)
zSn := (Lvl - cIntake) / (cSnore - cIntake);
IF zSn > 1.0 THEN zSn := 1.0; END_IF;
IF zSn < 0.0 THEN zSn := 0.0; END_IF;

(* ---- flow, power, current per pump ---- *)
zQt := 0.0;
PwrTot := 0.0;
FOR zP := 1 TO 3 DO
    zQ[zP] := 0.0;
    IF zFwd[zP] AND (zHs[zP] > Head) THEN
        zQ[zP] := SQRT((zHs[zP] - Head) / zAp) * zSn;
    END_IF;
    zQt := zQt + zQ[zP];
    zNr := zN[zP] / 100.0;
    zPw[zP] := 0.0;
    IF zRun[zP] THEN
        IF zRev[zP] THEN
            zPw[zP] := 1.0 * zNr * zNr * zNr;
        ELSE
            zPw[zP] := 9.81 * zQ[zP] * Head / 1000.0 / cEta + 1.0 * zNr * zNr * zNr
                       + 10.0 * zRagA[zP] * zNr * zNr;
        END_IF;
    END_IF;
    zI[zP] := zPw[zP] * 1000.0 / (zSq3 * 400.0 * 0.85);
    PwrTot := PwrTot + zPw[zP];
END_FOR;
QOut := zQt;

(* ---- overflow weir (Francis), limited: one step must not take the level below the crest ---- *)
QOvf := 0.0;
IF Lvl > cCrest THEN
    zEx := Lvl - cCrest;
    QOvf := 1.84 * cWeirB * zEx * SQRT(zEx) * 1000.0;
    zNet := QIn - QOut;
    zQmax := zEx * zA * 1000.0 / TS + zNet;
    IF QOvf > zQmax THEN QOvf := zQmax; END_IF;
    IF QOvf < 0.0 THEN QOvf := 0.0; END_IF;
END_IF;

(* ---- volume balance (explicit Euler) ---- *)
zL := Lvl + (QIn - QOut - QOvf) / 1000.0 / zA * TS;
IF zL < 0.0 THEN zL := 0.0; END_IF;
IF LvlForce >= 0.0 THEN zL := LvlForce; END_IF;
Lvl := zL;
zrLvl := Lvl;
zrLvlOk := TRUE;

(* ---- truth totals, m3 (whole units in a DINT, remainder in a REAL) ---- *)
IF VReset THEN
    zVInW := 0;
    zVInF := 0.0;
    zVPuW := 0;
    zVPuF := 0.0;
    zVOvW := 0;
    zVOvF := 0.0;
ELSE
    zVInF := zVInF + QIn * TS / 1000.0;
    IF zVInF >= 1.0 THEN
        zKd := TO_DINT(zVInF);
        IF TO_REAL(zKd) > zVInF THEN zKd := zKd - 1; END_IF;
        zVInW := zVInW + zKd;
        zVInF := zVInF - TO_REAL(zKd);
    END_IF;
    zVPuF := zVPuF + QOut * TS / 1000.0;
    IF zVPuF >= 1.0 THEN
        zKd := TO_DINT(zVPuF);
        IF TO_REAL(zKd) > zVPuF THEN zKd := zKd - 1; END_IF;
        zVPuW := zVPuW + zKd;
        zVPuF := zVPuF - TO_REAL(zKd);
    END_IF;
    zVOvF := zVOvF + QOvf * TS / 1000.0;
    IF zVOvF >= 1.0 THEN
        zKd := TO_DINT(zVOvF);
        IF TO_REAL(zKd) > zVOvF THEN zKd := zKd - 1; END_IF;
        zVOvW := zVOvW + zKd;
        zVOvF := zVOvF - TO_REAL(zKd);
    END_IF;
END_IF;
VIn := TO_REAL(zVInW) + zVInF;
VPump := TO_REAL(zVPuW) + zVPuF;
VOvf := TO_REAL(zVOvW) + zVOvF;

(* ---- meter: true sum +- 1 % uniform noise. Park-Miller generator x := 16807 x mod (2^31 - 1), by Schrage's
   method (q 127773, r 2836) so no product leaves the DINT range ---- *)
zHi := zSeed / 127773;
zLo := zSeed - zHi * 127773;
zSeed := 16807 * zLo - 2836 * zHi;
IF zSeed <= 0 THEN
    zSeed := zSeed + 2147483647;
END_IF;
zU := TO_REAL(zSeed) / 2147483647.0;
Flow := QOut * (1.0 + 0.01 * (2.0 * zU - 1.0));
IF FlowZero THEN
    Flow := 0.0;
END_IF;
FlowSt := NOT FlowStBad;

(* ---- pressure at the gauge, kPa ---- *)
Press := 9.81 * (ZOut - cGauge + zK * QOut * QOut);

(* ---- transmitter 4..20 mA = 0..4 m; frozen holds the value from the edge; 3.0 mA injected ---- *)
IF LtFreeze THEN
    IF NOT zFrzOld THEN
        zMaFrz := LtMa;
    END_IF;
    LtMa := zMaFrz;
ELSE
    LtMa := 4.0 + 4.0 * Lvl;
    IF LtMa > 20.5 THEN LtMa := 20.5; END_IF;
END_IF;
zFrzOld := LtFreeze;
IF LtLow THEN
    LtMa := 3.0;
END_IF;

(* ---- switches ---- *)
HiFloat := (Lvl >= cHiFl) OR HiFlStick;
LoFloat := ((Lvl >= cLoFl) OR LoFlStick) AND NOT LoFlBroken;
OvfSens := Lvl >= cCrest;

(* ---- arrays out to pins ---- *)
RunFb1 := zRun[1] OR RunStick1;
RunFb2 := zRun[2] OR RunStick2;
RunFb3 := zRun[3] OR RunStick3;
OvlOk1 := NOT Trip1;
OvlOk2 := NOT Trip2;
OvlOk3 := NOT Trip3;
DrvOk1 := NOT DrvFail1;
DrvOk2 := NOT DrvFail2;
DrvOk3 := NOT DrvFail3;
SealLeak1 := Seal1;
SealLeak2 := Seal2;
SealLeak3 := Seal3;
IF SpdStick1 AND NOT zSpdStOld1 THEN
    zSpdHold1 := zN[1];
END_IF;
zSpdStOld1 := SpdStick1;
IF SpdStick1 THEN
    SpdFb1 := zSpdHold1;
ELSE
    SpdFb1 := zN[1];
END_IF;
SpdFb2 := zN[2];
SpdFb3 := zN[3];
Cur1 := zI[1];
Cur2 := zI[2];
Cur3 := zI[3];
Pwr1 := zPw[1];
Pwr2 := zPw[2];
Pwr3 := zPw[3];
Qp1 := zQ[1];
Qp2 := zQ[2];
Qp3 := zQ[3];
RagAct1 := zRagA[1];
RagAct2 := zRagA[2];
RagAct3 := zRagA[3];

(* ---- test switch: a NaN into one signal ---- *)
IF NanAt > 0 THEN
    zNan := SQRT(XNeg);
    CASE NanAt OF
    1:  LtMa := zNan;
    2:  Flow := zNan;
    3:  Press := zNan;
    4:  Cur1 := zNan;
    5:  SpdFb1 := zNan;
    END_CASE;
END_IF;
