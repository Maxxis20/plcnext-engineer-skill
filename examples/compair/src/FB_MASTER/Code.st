(* FB_MASTER: master control of a compressed air station: one variable speed machine trims, the fixed load /
   unload machines are base load. Up to five machines; which exist comes from the data file through Has1..5.

   1. One common narrow band: set value Sp +- Band at the station pressure. The pressure controller (outside this
      block) drives the trim machine's speed; this block is the only place that decides which fixed machines are
      loaded.
   2. Combination from demand: Dem = deliveries of the loaded fixed machines + flow of the trim machine - what the
      receivers store (VStore x pressure slope), filtered.
      The row in force is a fixed base (sum of the wanted fixed machines). Up when Dem has been above
      Base + trim maximum - UpMargin, with the trim machine at UpSpd or more, for UpDly: the next higher base that
      the available machines can make. Down when Dem has been below (next lower base) + trim maximum - DnMargin
      for DnDly, but never below Base + trim minimum + 2 l/s. Neither counts for SetDly after a row change (the estimate rides the switching transient).
      Which machines make a base: fewest starts first, then the rotation order.
   3. Anticipation: PPred = pressure + filtered slope x TLead. Up at once when PPred is below the band with the
      trim machine near full speed; no down while PPred is more than NoDown below the set value. Pressure above
      the band, or in its top 5 kPa with the demand already below the down point, with the trim machine at
      minimum speed for 5 s: down at once.
   4. Make-before-break: a machine that leaves the row is unloaded only when every machine of the new row is
      loaded (30 s at most).
   5. Low demand (no fixed machine wanted): the trim machine at minimum speed stops at Sp + LowStop and starts again
      at Sp - LowStart.
   6. Rotation: in a group of equal size the lead changes when its loaded hours exceed the other's by RotGap,
      only when a row is chosen anyway, at most once per RotEvery. A machine with service due is ranked last.
   7. Substitution: a wanted machine that drops out leaves the row at once and the row is chosen again for the
      demand, without the up delay. Trim machine unavailable: the fixed machines load below the band and unload
      above it, one at a time (alarm).
   8. Set value: production (schedule Monday to Friday ShiftStart..ShiftEnd, not on a holiday, or the production
      input) = RemSp, else SpNight, ramped RampRate, up from PreMin before the shift. Remote set value: every
      RemEvery in production, PT02 below RemLo -> RemUp more, above RemHi -> RemDn less, RemMin..RemMax; PT02 bad
      -> SpProd.
   9. Power return chain (PwrStep): 0 normal -> mains lost: 1 no mains (every request off) -> mains back: 2 wait
      PwrWait -> 3 staggered: the trim machine first, then one wanted machine more PwrStag after the one before
      has started -> 0.
  10. Alarms: low pressure, high pressure, production interlock (output Ilk), every compressor unavailable, trim
      machine unavailable, PT02 bad. *)

(* ==== pins to arrays ==== *)
aHas[1] := Has1; aVsd[1] := Vsd1; aFad[1] := Fad1; aGrp[1] := Grp1; aAv[1] := Avail1 AND Has1;
aRun[1] := Run1; aLd[1] := Loaded1; aHrs[1] := LHrs1; aSvc[1] := SvcDue1;
aHas[2] := Has2; aVsd[2] := Vsd2; aFad[2] := Fad2; aGrp[2] := Grp2; aAv[2] := Avail2 AND Has2;
aRun[2] := Run2; aLd[2] := Loaded2; aHrs[2] := LHrs2; aSvc[2] := SvcDue2;
aHas[3] := Has3; aVsd[3] := Vsd3; aFad[3] := Fad3; aGrp[3] := Grp3; aAv[3] := Avail3 AND Has3;
aRun[3] := Run3; aLd[3] := Loaded3; aHrs[3] := LHrs3; aSvc[3] := SvcDue3;
aHas[4] := Has4; aVsd[4] := Vsd4; aFad[4] := Fad4; aGrp[4] := Grp4; aAv[4] := Avail4 AND Has4;
aRun[4] := Run4; aLd[4] := Loaded4; aHrs[4] := LHrs4; aSvc[4] := SvcDue4;
aHas[5] := Has5; aVsd[5] := Vsd5; aFad[5] := Fad5; aGrp[5] := Grp5; aAv[5] := Avail5 AND Has5;
aRun[5] := Run5; aLd[5] := Loaded5; aHrs[5] := LHrs5; aSvc[5] := SvcDue5;
zT := 0;
zNF := 0;
FOR i := 1 TO 5 DO
    IF aHas[i] THEN
        IF aVsd[i] THEN
            IF zT = 0 THEN
                zT := i;
            END_IF;
        ELSIF zNF < 4 THEN
            zNF := zNF + 1;
            aFi[zNF] := i;
        END_IF;
    END_IF;
END_FOR;
zNM := 1;
FOR i := 1 TO zNF DO
    zNM := zNM * 2;
END_FOR;
zTrimAv := FALSE;
zTrimMax := 0.0;
IF zT > 0 THEN
    zTrimAv := aAv[zT];
    zTrimMax := aFad[zT];
END_IF;

(* ==== first call: rotation order by loaded hours, set value without a ramp ==== *)
IF NOT zFirst THEN
    IF NOT zrInit THEN
        FOR i := 1 TO 5 DO
            zrRank[i] := 1;
            FOR j := 1 TO 5 DO
                IF aHas[i] AND aHas[j] AND (j <> i) AND (aGrp[j] = aGrp[i]) THEN
                    IF (aHrs[j] < aHrs[i]) OR ((aHrs[j] = aHrs[i]) AND (j < i)) THEN
                        zrRank[i] := zrRank[i] + 1;
                    END_IF;
                END_IF;
            END_FOR;
        END_FOR;
        zrRotT := RotEvery * 3600.0;
        zrInit := TRUE;
    END_IF;
    zPvOld := Pv;
    PPred := Pv;
    StMin := Pv;
    StMax := Pv;
    RemSp := SpProd;
END_IF;
IF zrRotT < 1000000000.0 THEN
    zrRotT := zrRotT + TS;
END_IF;

(* ==== production and the set value ==== *)
zSched := (WDay <= 4) AND NOT Holiday AND (Clk >= ShiftStart) AND (Clk < ShiftEnd);
zPre := (WDay <= 4) AND NOT Holiday AND (Clk >= (ShiftStart - PreMin * 60.0)) AND (Clk < ShiftStart);
Sched := zSched;
Prod := zSched OR ProdIn;
AlmP2Bad := P2Bad;
IF P2Bad OR NOT OpRemEn THEN
    RemSp := SpProd;
    zRemT := 0.0;
ELSIF Prod AND (ABS(Sp - SpTgt) < 0.01) THEN
    zRemT := zRemT + TS;
    IF zRemT >= RemEvery THEN
        zRemT := 0.0;
        IF P2 < RemLo THEN
            RemSp := RemSp + RemUp;
        ELSIF P2 > RemHi THEN
            RemSp := RemSp - RemDn;
        END_IF;
    END_IF;
END_IF;
IF RemSp < RemMin THEN
    RemSp := RemMin;
END_IF;
IF RemSp > RemMax THEN
    RemSp := RemMax;
END_IF;
IF P2Bad OR NOT OpRemEn THEN
    RemSp := SpProd;
END_IF;
IF Prod OR zPre THEN
    SpTgt := RemSp;
ELSIF TestSp THEN
    SpTgt := SpProd;
ELSE
    SpTgt := SpNight;
END_IF;
IF NOT zFirst THEN
    Sp := SpTgt;
END_IF;
zStepKpa := RampRate / 60.0 * TS;
IF Sp < (SpTgt - zStepKpa) THEN
    Sp := Sp + zStepKpa;
ELSIF Sp > (SpTgt + zStepKpa) THEN
    Sp := Sp - zStepKpa;
ELSE
    Sp := SpTgt;
END_IF;

(* ==== slope, prediction, demand ==== *)
IF NOT PvBad THEN
    DpDt := DpDt + ((Pv - zPvOld) / TS - DpDt) * MIN(1.0, TS / SlopeFilt);
    zPvOld := Pv;
END_IF;
PPred := Pv + DpDt * TLead;
zQ := 0.0;
FOR i := 1 TO 5 DO
    IF aHas[i] AND aLd[i] THEN
        IF aVsd[i] THEN
            zQ := zQ + aFad[i] * TrimSpd / 100.0;
        ELSE
            zQ := zQ + aFad[i];
        END_IF;
    END_IF;
END_FOR;
(* what leaves the receivers = what the machines deliver - what the receivers store: while the pressure rises a
   part of the delivery only fills the volume, while it falls the volume helps. Without this the demand reads
   too high during a refill (one machine too many is added) and cannot rise above the row's capacity. *)
IF NOT PvBad THEN
    zQ := MAX(0.0, zQ - 1000.0 * VStore * DpDt / 101.3);
END_IF;
IF NOT zFirst THEN
    Dem := zQ;
    zFirst := TRUE;
END_IF;
IF Supply AND (PwrStep = 0) THEN        (* held over a mains failure: the row for the demand before it *)
    Dem := Dem + (zQ - Dem) * MIN(1.0, TS / DemFilt);
END_IF;

(* ==== power return chain ==== *)
IF NOT Supply THEN
    PwrStep := 1;
END_IF;
IF PwrStep <> zPwrOld THEN
    PwrTime := 0.0;
    zPwrOld := PwrStep;
END_IF;
PwrTime := PwrTime + TS;
CASE PwrStep OF
    0:  PwrCond := 0;
        PwrRel := 5;
    1:  PwrCond := 1;
        PwrRel := 0;
        IF Supply THEN
            PwrStep := 2;
        END_IF;
    2:  PwrCond := 2;
        PwrRel := 0;
        IF PwrTime >= PwrWait THEN
            PwrStep := 3;
            PwrRel := 1;
            zRelT := 0.0;
        END_IF;
    3:  PwrCond := 3;
        zAllRun := TRUE;             (* the stagger time counts from the start of the machine released last: a
                                        machine still waiting out its minimum stop holds the next one back *)
        FOR i := 1 TO 5 DO
            IF aReq[i] AND aAv[i] AND NOT aRun[i] THEN
                zAllRun := FALSE;
            END_IF;
        END_FOR;
        IF zAllRun THEN
            zRelT := zRelT + TS;
        ELSE
            zRelT := 0.0;
        END_IF;
        IF zRelT >= PwrStag THEN
            zRelT := 0.0;
            IF PwrRel > zNeed THEN       (* everything wanted has been released, and its stagger time is over *)
                PwrStep := 0;
                PwrRel := 5;
            ELSE
                PwrRel := PwrRel + 1;
            END_IF;
        END_IF;
END_CASE;

(* ==== the row in force: wanted machines that dropped out leave it ==== *)
zSubst := FALSE;
zBase := 0.0;
FOR i := 1 TO 5 DO
    IF aWant[i] AND (NOT aAv[i] OR aVsd[i] OR NOT aHas[i]) THEN
        aWant[i] := FALSE;
        zSubst := TRUE;
    END_IF;
    IF aWant[i] THEN
        zBase := zBase + aFad[i];
    END_IF;
END_FOR;

(* ==== every combination of the fixed machines: base, available, score ==== *)
FOR m := 0 TO 15 DO
    mBase[m] := 0.0;
    mOk[m] := m < zNM;
    mScore[m] := 0;
    mCnt[m] := 0;
    k := m;
    FOR j := 1 TO zNF DO
        IF (k MOD 2) = 1 THEN
            i := aFi[j];
            mBase[m] := mBase[m] + aFad[i];
            mCnt[m] := mCnt[m] + 1;
            IF NOT aAv[i] THEN
                mOk[m] := FALSE;
            END_IF;
            IF NOT aRun[i] THEN
                mScore[m] := mScore[m] + 1000;
            END_IF;
            mScore[m] := mScore[m] + zrRank[i];
            IF aSvc[i] THEN
                mScore[m] := mScore[m] + 100;
            END_IF;
        END_IF;
        k := k / 2;
    END_FOR;
END_FOR;
(* a combination that an available one with fewer machines matches within NearDup l/s is left out: with a twin
   of C1, C1+C4 (170) would otherwise be the next step above C2 (165), three machines for 5 l/s more *)
FOR m := 0 TO zNM - 1 DO
    mDup[m] := FALSE;
    FOR k := 0 TO zNM - 1 DO
        IF mOk[m] AND mOk[k] AND (mCnt[k] < mCnt[m]) AND (ABS(mBase[k] - mBase[m]) < NearDup) THEN
            mDup[m] := TRUE;
        END_IF;
    END_FOR;
END_FOR;
FOR m := 0 TO zNM - 1 DO
    IF mDup[m] THEN
        mOk[m] := FALSE;
    END_IF;
END_FOR;
zLower := -1.0;
zHigher := -1.0;
FOR m := 0 TO zNM - 1 DO
    IF mOk[m] THEN
        IF (mBase[m] < (zBase - 0.5)) AND (mBase[m] > zLower) THEN
            zLower := mBase[m];
        END_IF;
        IF (mBase[m] > (zBase + 0.5)) AND ((zHigher < 0.0) OR (mBase[m] < zHigher)) THEN
            zHigher := mBase[m];
        END_IF;
    END_IF;
END_FOR;
UpAt := -1.0;
DnAt := -1.0;
IF zHigher >= 0.0 THEN
    UpAt := zBase + zTrimMax - UpMargin;
END_IF;
IF zLower >= 0.0 THEN
    (* never below the row's own low end (base + trim machine at minimum): below it the trim machine sits at its
       minimum and the pressure only creeps up *)
    DnAt := MAX(zLower + zTrimMax - DnMargin, zBase + zTrimMax * NMin / 100.0 + 2.0);
END_IF;

(* ==== up, down, choose again ==== *)
zGo := 0;
IF zAntT > 0.0 THEN
    zAntT := zAntT - TS;
END_IF;
IF zTrimAv AND (PwrStep = 0) AND NOT PvBad THEN
    Ctl := 0;
    (* after a row change the demand estimate rides the transient (a machine starting, another running on,
       the receivers refilling) for about a minute: no up or down decision on the demand until it has settled.
       Up on the demand also needs the trim machine near full speed, else a steady demand just under a switching
       point flips the row back and forth every few minutes. The anticipation path below stays free. *)
    IF zSetT < SetDly THEN
        zSetT := zSetT + TS;
    END_IF;
    (* the timers count down again instead of resetting when the demand crosses back for a moment: a demand that
       swings +-30 l/s around a point between the up and the down limit then keeps its row (the decision follows
       the demand's mean), a real step still switches after UpDly / DnDly *)
    IF (UpAt >= 0.0) AND (Dem > UpAt) AND (zSetT >= SetDly) AND (TrimSpd >= UpSpd) THEN
        UpT := UpT + TS;
    ELSE
        UpT := MAX(0.0, UpT - TS);
    END_IF;
    IF (DnAt >= 0.0) AND (Dem < DnAt) AND (PPred >= (Sp - NoDown)) AND (zSetT >= SetDly) THEN
        DnT := DnT + TS;
    ELSIF (DnAt < 0.0) OR (PPred < (Sp - NoDown)) THEN
        DnT := 0.0;
    ELSE
        DnT := MAX(0.0, DnT - TS);
    END_IF;
    IF (TrimSpd <= (NMin + 1.0)) AND (zLower >= 0.0)
       AND ((Pv > (Sp + Band + 5.0)) OR ((Pv > (Sp + Band - 5.0)) AND (DnAt >= 0.0) AND (Dem < DnAt))) THEN
        zHiT := zHiT + TS;
    ELSE
        zHiT := 0.0;
    END_IF;
    IF zSubst THEN
        zGo := 3;
    ELSIF (zHigher >= 0.0) AND (UpT >= UpDly) THEN
        zGo := 1;
    ELSIF (zHigher >= 0.0) AND (PPred < (Sp - Band)) AND (zAntT <= 0.0)
          AND ((TrimSpd >= 90.0) OR NOT aLd[zT]) THEN
        zGo := 1;
    ELSIF (zLower >= 0.0) AND ((DnT >= DnDly) OR (zHiT >= 5.0)) THEN
        zGo := 2;
    END_IF;
ELSIF zTrimAv AND (PwrStep = 3) THEN
    Ctl := 3;
    UpT := 0.0;
    DnT := 0.0;
    IF zSubst OR ((zBase < 0.5) AND (PwrRel = 1) AND (zRelT <= TS)) THEN
        zGo := 3;                    (* at the first release: the row for the demand before the failure *)
    END_IF;
ELSIF PwrStep <> 0 THEN
    Ctl := 4;
    UpT := 0.0;
    DnT := 0.0;
ELSE
    (* no trim machine: the fixed machines switch on the band, one at a time, UpDly apart *)
    Ctl := 2;
    UpT := 0.0;
    DnT := 0.0;
    zFbT := zFbT + TS;
    IF zFbT >= UpDly THEN
        IF (Pv < (Sp - Band)) AND (zHigher >= 0.0) AND NOT PvBad THEN
            zGo := 1;
            zFbT := 0.0;
        ELSIF (Pv > (Sp + Band)) AND (zLower >= 0.0) AND NOT PvBad THEN
            zGo := 2;
            zFbT := 0.0;
        END_IF;
    END_IF;
END_IF;

IF zGo <> 0 THEN
    (* rotation: at this natural switching moment the lead of a group may change *)
    IF zrRotT >= (RotEvery * 3600.0) THEN
        zSwap := 0;
        FOR i := 1 TO 5 DO
            FOR j := 1 TO 5 DO
                IF (zSwap = 0) AND aHas[i] AND aHas[j] AND NOT aVsd[i] AND NOT aVsd[j] AND (aGrp[i] = aGrp[j])
                   AND (ABS(aFad[i] - aFad[j]) < 0.5) AND (zrRank[i] < zrRank[j])
                   AND (aHrs[i] > (aHrs[j] + RotGap)) THEN
                    k := zrRank[i];
                    zrRank[i] := zrRank[j];
                    zrRank[j] := k;
                    zSwap := 1;
                END_IF;
            END_FOR;
        END_FOR;
        IF zSwap = 1 THEN
            zrRotT := 0.0;
            NSwap := NSwap + 1;
            FOR m := 0 TO zNM - 1 DO      (* the scores hold the old order: correct them *)
                mScore[m] := 0;
                k := m;
                FOR j := 1 TO zNF DO
                    IF (k MOD 2) = 1 THEN
                        i := aFi[j];
                        IF NOT aRun[i] THEN
                            mScore[m] := mScore[m] + 1000;
                        END_IF;
                        mScore[m] := mScore[m] + zrRank[i];
                        IF aSvc[i] THEN
                            mScore[m] := mScore[m] + 100;
                        END_IF;
                    END_IF;
                    k := k / 2;
                END_FOR;
            END_FOR;
        END_IF;
    END_IF;
    (* the new base *)
    zNew := zBase;
    IF zGo = 1 THEN
        zNew := zHigher;
    ELSIF zGo = 2 THEN
        zNew := zLower;
    ELSE
        (* the lowest base whose trim window holds the demand with the up margin; else the highest there is *)
        zNew := -1.0;
        zHigher := 0.0;
        FOR m := 0 TO zNM - 1 DO
            IF mOk[m] THEN
                IF mBase[m] > zHigher THEN
                    zHigher := mBase[m];
                END_IF;
                IF ((mBase[m] + zTrimMax - UpMargin) >= Dem) AND ((zNew < 0.0) OR (mBase[m] < zNew)) THEN
                    zNew := mBase[m];
                END_IF;
            END_IF;
        END_FOR;
        IF zNew < 0.0 THEN
            zNew := zHigher;
        END_IF;
    END_IF;
    (* the machines that make it: fewest starts, then the rotation order *)
    zBest := -1;
    FOR m := 0 TO zNM - 1 DO
        IF mOk[m] AND (ABS(mBase[m] - zNew) < 0.5) THEN
            IF zBest < 0 THEN
                zBest := m;
            ELSIF mScore[m] < mScore[zBest] THEN
                zBest := m;
            END_IF;
        END_IF;
    END_FOR;
    IF zBest >= 0 THEN
        IF zNew > (zBase + 0.5) THEN
            NUp := NUp + 1;
        ELSIF zNew < (zBase - 0.5) THEN
            NDn := NDn + 1;
        END_IF;
        k := zBest;
        FOR j := 1 TO zNF DO
            aWant[aFi[j]] := (k MOD 2) = 1;
            k := k / 2;
        END_FOR;
        zBase := zNew;
        zMbbT := 0.0;
        zSetT := 0.0;
        zAntT := TLead + 5.0;
        UpT := 0.0;
        DnT := 0.0;
        zHiT := 0.0;
    END_IF;
END_IF;
Base := zBase;

(* ==== low demand: the trim machine stops and starts on the pressure ==== *)
IF (zBase > 0.5) OR (Pv <= (Sp - LowStart)) OR PvBad THEN
    zTrimOn := TRUE;
ELSIF (Pv >= (Sp + LowStop)) AND (TrimSpd <= (NMin + 1.0)) THEN
    zTrimOn := FALSE;
END_IF;
IF (Ctl = 0) AND NOT zTrimOn THEN
    Ctl := 1;
END_IF;

(* ==== requests: make-before-break, power return release ==== *)
zMbbT := zMbbT + TS;
zAllLd := TRUE;
zNeed := 1;
FOR i := 1 TO 5 DO
    IF aWant[i] THEN
        zNeed := zNeed + 1;
        IF NOT aLd[i] THEN
            zAllLd := FALSE;
        END_IF;
    END_IF;
END_FOR;
zOrd := 1;
Comb := 0;
zBit := 1;
FOR i := 1 TO 5 DO
    IF aVsd[i] OR NOT aHas[i] THEN
        aReq[i] := FALSE;
    ELSIF aWant[i] THEN
        zOrd := zOrd + 1;
        aReq[i] := (PwrRel >= zOrd) AND (PwrStep <> 1) AND (PwrStep <> 2);
        Comb := Comb + zBit;
    ELSIF aReq[i] AND (zAllLd OR (zMbbT >= 30.0) OR NOT aAv[i] OR (PwrStep <> 0)) THEN
        aReq[i] := FALSE;
    END_IF;
    zBit := zBit * 2;
END_FOR;
IF zT > 0 THEN
    aReq[zT] := zTrimOn AND zTrimAv AND (PwrRel >= 1);
    IF aReq[zT] THEN
        zBit := 1;
        FOR i := 2 TO zT DO
            zBit := zBit * 2;
        END_FOR;
        Comb := Comb + zBit;
    END_IF;
    TrkOn := NOT aLd[zT];
ELSE
    TrkOn := TRUE;
END_IF;
TrkVal := NMin;
ReqLoad1 := aReq[1]; ReqRun1 := aReq[1]; Rank1 := zrRank[1];
ReqLoad2 := aReq[2]; ReqRun2 := aReq[2]; Rank2 := zrRank[2];
ReqLoad3 := aReq[3]; ReqRun3 := aReq[3]; Rank3 := zrRank[3];
ReqLoad4 := aReq[4]; ReqRun4 := aReq[4]; Rank4 := zrRank[4];
ReqLoad5 := aReq[5]; ReqRun5 := aReq[5]; Rank5 := zrRank[5];

(* ==== alarms ==== *)
zAny := FALSE;
zCnt := 0;
FOR i := 1 TO 5 DO
    IF aHas[i] THEN
        zCnt := zCnt + 1;
        IF aAv[i] THEN
            zAny := TRUE;
        END_IF;
    END_IF;
END_FOR;
AlmNoComp := (zCnt > 0) AND NOT zAny;
AlmNoTrim := (zT > 0) AND NOT zTrimAv;
IF (Pv < (Sp - LowOfs)) AND NOT PvBad THEN
    zLowT := zLowT + TS;
ELSE
    zLowT := 0.0;
END_IF;
AlmLow := zLowT >= LowDly;
IF (Pv > HighP) AND NOT PvBad THEN
    zHighT := zHighT + TS;
ELSE
    zHighT := 0.0;
END_IF;
AlmHigh := zHighT >= 2.0;
IF Prod AND (Pv < IlkP) AND NOT PvBad THEN
    zIlkT := zIlkT + TS;
    IF (zIlkT >= IlkDly) AND NOT Ilk THEN
        Ilk := TRUE;
        EvIlkT := zIlkT;
    END_IF;
ELSE
    zIlkT := 0.0;
END_IF;
IF Ilk AND ((Pv > IlkRst) OR NOT Prod) THEN
    Ilk := FALSE;
END_IF;

(* ==== band statistics for the tests ==== *)
IF StatRst THEN
    StatRst := FALSE;
    StT := 0.0;
    StIn := 0.0;
    StMin := Pv;
    StMax := Pv;
END_IF;
StT := StT + TS;
IF (Pv >= (Sp - Band)) AND (Pv <= (Sp + Band)) THEN
    StIn := StIn + TS;
END_IF;
IF Pv < StMin THEN
    StMin := Pv;
END_IF;
IF Pv > StMax THEN
    StMax := Pv;
END_IF;
