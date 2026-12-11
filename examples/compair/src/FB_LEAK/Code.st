(* FB_LEAK: leak rate outside production, weekly leak values and the hall leak test (the task, leak and energy
   monitoring). Called several times per task cycle; TS is the model time of one call, every timer counts TS.
   - Flow statistics: one sample of Flow every 10 s into a ring of Win / 10 samples (at most 60): FlowAvg, FlowStd.
     A bad flow signal empties the ring.
   - LeakOk: no production for AfterShift s, every existing zone valve open, no hall test (and 60 s after one),
     ring full, FlowStd < StdLim, |DpDt| < SlopeLim, flow signal good. While LeakOk every sample adds
     (Flow - V x DpDt x 1000 / 101.3) x (PRef + 101.3) / (P1 + 101.3) to the week (V = main + halls: at night the
     trim machine at minimum speed lets the pressure creep, and the meter then also fills the network): LeakNow = mean so far, NSamp = its count.
   - ProdAvg: time-weighted mean of Flow over the week's production time.
   - Week end (DayPulse on a Monday, or OpWeek): with NSamp > 0 the week goes into a ring of 52 (l/s and % of
     ProdAvg), then the week's sums restart. W1..W12 newest first. Median4 = median of weeks 2..5 (what exists).
     AlmThr = MIN(AlmFac x Median4, Median4 + AlmAbs); AlmLeak = 2 weeks or more, Median4 > 0, W1 > AlmThr.
   - Hall test: halls 1..4 in order, halls with HV = 0 skipped. Per hall: pressure, close the zone valve, settle,
     log the hall pressure: HLeak = 1000 x HV x (p_start - p_end) / (101.3 x dt) x (PRef + 101.3) / (p_mean + 101.3).
     After the last hall MainLeak = total leak (LeakNow if this week has samples, else W1) - sum of the halls.
   - Start interlock TIlk: 0 free, 1 production, 2 a test runs, 3 an existing zone valve not open.
   - Abort in steps 1..6: production input (TEnd 2), PT02 below TestPAbort (3), hall below TestHAbort in steps 3 / 4
     (4), operator (5); also time-outs (6 pressure, 7 valve). Step 9 opens every zone valve at once; AbortT = s
     until the valve of the hall under test is open again. TestSp (hold the production set value) while TStep <> 0.

   TStep  TCond  waits for                                               next
   0      1      test hour on the test day, or OpTest; TIlk = 0           1
   1      2      PT02 >= TestPMin (3600 s at most)                        2; time-out -> 9, TEnd 6
   2      3      zone valve of the hall closed (30 s at most)             3; time-out -> 9, TEnd 7
   3      4      settle time TestSettle                                   4
   4      5      TestLog s logged, or the hall lost TestDecay             5 (result stored)
   5      6      zone valve open again, then 30 s                         6
   6      7      next existing hall (one call)                            1; after the last -> 0, TEnd 1
   9      8      zone valve of the hall open after an abort               0 *)

(* ==== first call ==== *)
IF NOT zFirst THEN
    zClkOld := Clk;
    zSmpT := 0.0;
    zRi := 0;
    zRCnt := 0;
    zRSizeOld := 0;
    zNoProdT := 0.0;
    zPostT := 1000000.0;
    TStep := 0;
    zTOld := 0;
    THall := 0;
    zHSum := 0.0;
    zSetT := 0.0;
    zFirst := TRUE;
END_IF;
IF NOT zrInit THEN                   (* first start ever: empty history *)
    FOR i := 1 TO 52 DO
        zrWk[i] := 0.0;
        zrWp[i] := 0.0;
    END_FOR;
    zrNWk := 0;
    FOR i := 1 TO 4 DO
        zrHLeak[i] := 0.0;
        zrHDay[i] := -1;
    END_FOR;
    zrNTest := 0;
    zrMain := 0.0;
    zrLkSum := 0.0;
    zrLkA := 0.0;
    zrLkN := 0;
    zrPrSum := 0.0;
    zrPrA := 0.0;
    zrPrT := 0.0;
    zrPrTA := 0.0;
    zrChT := 0.0;
    zrInit := TRUE;
END_IF;

(* ==== inputs to arrays ==== *)
zHV[1] := HV1;
zHV[2] := HV2;
zHV[3] := HV3;
zHV[4] := HV4;
zHP[1] := HP1;
zHP[2] := HP2;
zHP[3] := HP3;
zHP[4] := HP4;
zZvO[1] := ZvOpened1;
zZvO[2] := ZvOpened2;
zZvO[3] := ZvOpened3;
zZvO[4] := ZvOpened4;
zZvC[1] := ZvClosed1;
zZvC[2] := ZvClosed2;
zZvC[3] := ZvClosed3;
zZvC[4] := ZvClosed4;

(* operator pulses: taken over and cleared in the same call *)
zTest := OpTest;
OpTest := FALSE;
zAbort := OpAbort;
OpAbort := FALSE;
zWeek := OpWeek;
OpWeek := FALSE;

zAllOpen := TRUE;
FOR i := 1 TO 4 DO
    IF (zHV[i] > 0.0) AND (NOT zZvO[i]) THEN
        zAllOpen := FALSE;
    END_IF;
END_FOR;

(* ==== flow statistics ==== *)
zRSize := TO_INT(Win / 10.0);
IF zRSize < 2 THEN
    zRSize := 2;
END_IF;
IF zRSize > 60 THEN
    zRSize := 60;
END_IF;
IF zRSize <> zRSizeOld THEN          (* window changed: start the ring again *)
    zRCnt := 0;
    zRi := 0;
    zRSizeOld := zRSize;
END_IF;
zSmpT := zSmpT + TS;
zTick := FALSE;
IF zSmpT >= 10.0 - 0.0001 THEN
    zSmpT := zSmpT - 10.0;
    zTick := TRUE;
    IF FlowBad THEN
        zRCnt := 0;
        zRi := 0;
    ELSE
        zRi := (zRi MOD zRSize) + 1;
        zRing[zRi] := Flow;
        IF zRCnt < zRSize THEN
            zRCnt := zRCnt + 1;
        END_IF;
        zSum := 0.0;
        FOR k := 1 TO zRCnt DO
            zSum := zSum + zRing[k];
        END_FOR;
        FlowAvg := zSum / TO_REAL(zRCnt);
        zDev := 0.0;
        FOR k := 1 TO zRCnt DO
            zDev := zDev + (zRing[k] - FlowAvg) * (zRing[k] - FlowAvg);
        END_FOR;
        FlowStd := SQRT(zDev / TO_REAL(zRCnt));
    END_IF;
END_IF;

(* ==== leak rate ==== *)
IF Prod THEN
    zNoProdT := 0.0;
ELSIF zNoProdT < 1000000.0 THEN
    zNoProdT := zNoProdT + TS;
END_IF;
IF TStep = 0 THEN
    IF zPostT < 1000000.0 THEN
        zPostT := zPostT + TS;
    END_IF;
ELSE
    zPostT := 0.0;
END_IF;
LeakOk := (NOT Prod) AND (zNoProdT >= AfterShift - 0.001) AND zAllOpen AND (TStep = 0)
    AND (zPostT >= 60.0 - 0.001) AND (zRCnt >= zRSize) AND (FlowStd < StdLim)
    AND (ABS(DpDt) < SlopeLim) AND (NOT FlowBad);
IF zTick AND LeakOk THEN
    IF P1 + 101.3 > 1.0 THEN
        (* the meter also fills (or is helped by) the network's own volume while the pressure moves: take that off *)
        zNorm := (Flow - (VMain + HV1 + HV2 + HV3 + HV4) * DpDt * 1000.0 / 101.3) * (PRef + 101.3) / (P1 + 101.3);
    ELSE
        zNorm := Flow;
    END_IF;
    zrLkA := zrLkA + zNorm;
    zrLkN := zrLkN + 1;
END_IF;
(* production mean, time-weighted *)
IF Prod AND (NOT FlowBad) THEN
    zrPrA := zrPrA + Flow * TS;
    zrPrTA := zrPrTA + TS;
END_IF;
(* every hour the hourly parts go into the week's sums *)
zrChT := zrChT + TS;
IF zrChT >= 3600.0 THEN
    zrLkSum := zrLkSum + zrLkA;
    zrLkA := 0.0;
    zrPrSum := zrPrSum + zrPrA;
    zrPrA := 0.0;
    zrPrT := zrPrT + zrPrTA;
    zrPrTA := 0.0;
    zrChT := 0.0;
END_IF;
NSamp := zrLkN;
IF zrLkN > 0 THEN
    LeakNow := (zrLkSum + zrLkA) / TO_REAL(zrLkN);
ELSE
    LeakNow := 0.0;
END_IF;
IF zrPrT + zrPrTA > 0.0 THEN
    ProdAvg := (zrPrSum + zrPrA) / (zrPrT + zrPrTA);
ELSE
    ProdAvg := 0.0;
END_IF;

(* ==== week end ==== *)
IF (DayPulse AND (WDay = 0)) OR zWeek THEN
    IF zrLkN > 0 THEN
        FOR k := 1 TO 51 DO
            i := 53 - k;             (* 52 down to 2 *)
            zrWk[i] := zrWk[i - 1];
            zrWp[i] := zrWp[i - 1];
        END_FOR;
        zrWk[1] := LeakNow;
        IF ProdAvg > 0.0 THEN
            zrWp[1] := 100.0 * LeakNow / ProdAvg;
        ELSE
            zrWp[1] := 0.0;
        END_IF;
        IF zrNWk < 52 THEN
            zrNWk := zrNWk + 1;
        END_IF;
    END_IF;
    zrLkSum := 0.0;
    zrLkA := 0.0;
    zrLkN := 0;
    zrPrSum := 0.0;
    zrPrA := 0.0;
    zrPrT := 0.0;
    zrPrTA := 0.0;
    zrChT := 0.0;
    NSamp := 0;
    LeakNow := 0.0;
    ProdAvg := 0.0;
END_IF;

(* ==== weekly outputs, median and alarm ==== *)
NWeeks := zrNWk;
FOR k := 1 TO 12 DO
    IF k <= zrNWk THEN
        zW[k] := zrWk[k];
        zWP[k] := zrWp[k];
    ELSE
        zW[k] := 0.0;
        zWP[k] := 0.0;
    END_IF;
END_FOR;
W1 := zW[1];
WP1 := zWP[1];
W2 := zW[2];
WP2 := zWP[2];
W3 := zW[3];
WP3 := zWP[3];
W4 := zW[4];
WP4 := zWP[4];
W5 := zW[5];
WP5 := zWP[5];
W6 := zW[6];
WP6 := zWP[6];
W7 := zW[7];
WP7 := zWP[7];
W8 := zW[8];
WP8 := zWP[8];
W9 := zW[9];
WP9 := zWP[9];
W10 := zW[10];
WP10 := zWP[10];
W11 := zW[11];
WP11 := zWP[11];
W12 := zW[12];
WP12 := zWP[12];
LeakPct := zWP[1];
(* median of the four weeks before the newest (fewer when fewer exist) *)
zM := 0;
FOR k := 2 TO 5 DO
    IF k <= zrNWk THEN
        zM := zM + 1;
        zMed[zM] := zrWk[k];
    END_IF;
END_FOR;
FOR i := 1 TO zM - 1 DO              (* sort ascending *)
    FOR j := 1 TO zM - i DO
        IF zMed[j] > zMed[j + 1] THEN
            zTmp := zMed[j];
            zMed[j] := zMed[j + 1];
            zMed[j + 1] := zTmp;
        END_IF;
    END_FOR;
END_FOR;
IF zM = 0 THEN
    Median4 := 0.0;
ELSIF (zM MOD 2) = 1 THEN
    Median4 := zMed[(zM + 1) / 2];
ELSE
    Median4 := (zMed[zM / 2] + zMed[zM / 2 + 1]) / 2.0;
END_IF;
AlmThr := MIN(AlmFac * Median4, Median4 + AlmAbs);
AlmLeak := (zrNWk >= 2) AND (Median4 > 0.0) AND (W1 > AlmThr);

(* ==== hall test chain ==== *)
IF ProdIn OR Prod THEN
    TIlk := 1;
ELSIF TStep <> 0 THEN
    TIlk := 2;
ELSIF NOT zAllOpen THEN
    TIlk := 3;
ELSE
    TIlk := 0;
END_IF;
zTestS := TestHour * 3600.0;
zStartReq := zTest;
IF (WDay = TestWDay) AND (Clk >= zTestS) AND ((zClkOld < zTestS) OR DayPulse) THEN
    zStartReq := TRUE;               (* the test hour has come (a start that is not free lapses) *)
END_IF;
zClkOld := Clk;
(* the hall under test; indexes only inside the bounds *)
IF (THall >= 1) AND (THall <= 4) THEN
    zHVt := zHV[THall];
    zHPt := zHP[THall];
    zZvOt := zZvO[THall];
    zZvCt := zZvC[THall];
ELSE
    zHVt := 0.0;
    zHPt := 0.0;
    zZvOt := TRUE;
    zZvCt := FALSE;
END_IF;

zEnt := TStep <> zTOld;
IF zEnt THEN                         (* step entry *)
    TTime := 0.0;
    zTOld := TStep;
ELSE
    TTime := TTime + TS;
END_IF;
zTNext := TStep;
zAbCode := 0;
IF (TStep >= 1) AND (TStep <= 6) THEN
    IF ProdIn THEN
        zAbCode := 2;
    ELSIF P2 < TestPAbort THEN
        zAbCode := 3;
    ELSIF ((TStep = 3) OR (TStep = 4)) AND (zHPt < TestHAbort) THEN
        zAbCode := 4;
    ELSIF zAbort THEN
        zAbCode := 5;
    END_IF;
END_IF;
IF zAbCode > 0 THEN
    TEnd := zAbCode;
    AbortT := 0.0;
    zTNext := 9;                     (* every zone valve opens in this same call *)
ELSE
    CASE TStep OF
    0:  TCond := 1;
        IF zStartReq AND (TIlk = 0) THEN
            zNext := 0;
            FOR k := 1 TO 4 DO
                IF (zNext = 0) AND (zHV[k] > 0.0) THEN
                    zNext := k;
                END_IF;
            END_FOR;
            IF zNext > 0 THEN
                THall := zNext;
                zHSum := 0.0;
                zTNext := 1;
            END_IF;
        END_IF;
    1:  TCond := 2;
        IF P2 >= TestPMin THEN
            zTNext := 2;
        ELSIF TTime >= 3600.0 - 0.001 THEN
            TEnd := 6;
            AbortT := 0.0;
            zTNext := 9;
        END_IF;
    2:  TCond := 3;
        IF zZvCt THEN
            zTNext := 3;
        ELSIF TTime >= 30.0 - 0.001 THEN
            TEnd := 7;
            AbortT := 0.0;
            zTNext := 9;
        END_IF;
    3:  TCond := 4;
        IF TTime >= TestSettle - 0.001 THEN
            zTNext := 4;
        END_IF;
    4:  TCond := 5;
        IF zEnt THEN
            zPs := zHPt;             (* pressure at the start of the log; TTime counts from here *)
        END_IF;
        IF (TTime >= TestLog - 0.001) OR ((zPs - zHPt) >= TestDecay) THEN
            zDtL := TTime;
            zPe := zHPt;
            zQ := 0.0;
            IF zDtL > 0.0 THEN
                zQ := 1000.0 * zHVt * (zPs - zPe) / (101.3 * zDtL)
                    * (PRef + 101.3) / ((zPs + zPe) / 2.0 + 101.3);
            END_IF;
            IF (THall >= 1) AND (THall <= 4) THEN
                zrHLeak[THall] := zQ;
                zrHDay[THall] := DayNo;
            END_IF;
            zHSum := zHSum + zQ;
            zTNext := 5;
        END_IF;
    5:  TCond := 6;
        IF zEnt THEN
            zSetT := 0.0;
        END_IF;
        IF zZvOt THEN
            zSetT := zSetT + TS;
        ELSE
            zSetT := 0.0;
        END_IF;
        IF zSetT >= 30.0 - 0.001 THEN
            zTNext := 6;
        END_IF;
    6:  TCond := 7;
        zNext := 0;
        FOR k := 1 TO 4 DO
            IF (zNext = 0) AND (k > THall) AND (zHV[k] > 0.0) THEN
                zNext := k;
            END_IF;
        END_FOR;
        IF zNext > 0 THEN
            THall := zNext;
            zTNext := 1;
        ELSE
            IF zrLkN > 0 THEN
                zTotal := LeakNow;
            ELSE
                zTotal := W1;
            END_IF;
            zrMain := zTotal - zHSum;
            TEnd := 1;
            zrNTest := zrNTest + 1;
            zTNext := 0;
        END_IF;
    9:  TCond := 8;
        IF zZvOt THEN
            zTNext := 0;
        ELSE
            AbortT := AbortT + TS;
        END_IF;
    ELSE
        zTNext := 0;
    END_CASE;
END_IF;
TStep := zTNext;

(* ==== outputs from the step ==== *)
FOR i := 1 TO 4 DO
    zZvCl[i] := ((TStep = 2) OR (TStep = 3) OR (TStep = 4)) AND (i = THall);
END_FOR;
TestSp := TStep <> 0;
ZvClose1 := zZvCl[1];
ZvClose2 := zZvCl[2];
ZvClose3 := zZvCl[3];
ZvClose4 := zZvCl[4];
HLeak1 := zrHLeak[1];
HLeak2 := zrHLeak[2];
HLeak3 := zrHLeak[3];
HLeak4 := zrHLeak[4];
HDay1 := zrHDay[1];
HDay2 := zrHDay[2];
HDay3 := zrHDay[3];
HDay4 := zrHDay[4];
NTest := zrNTest;
MainLeak := zrMain;
