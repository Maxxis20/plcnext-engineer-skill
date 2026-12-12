(* FB_FILL: the water-fill of the task, per grid phase. (3) per phase p, n[p] = chargers taking part that use p,
   share s = the lowest A[p] / n[p] over the phases in use; (4) a charger whose own cap is below s gets its cap
   (rounded down; below 6 A it gets 0), leaves, A[p] reduced, back to (3); (5) otherwise the chargers on the
   tightest phase get s rounded down to whole A and leave, the rest go on with what is left on their own phases;
   (6) a share below 6 A is a fail: the caller pauses the first in pause order on phase FailP and calls again.
   With only three-phase cars (5) gives everyone the same s, as in the task; a single-phase car is held back only
   by its own phase. *)

r1 := A1;
r2 := A2;
r3 := A3;
Fail := FALSE;
FailP := 0;
FOR i := 1 TO 16 DO
    dn[i] := TRUE;
    Alloc[i] := 0.0;
END_FOR;
FOR i := 1 TO N DO
    dn[i] := NOT Inc[i];
END_FOR;
go := TRUE;
it := 0;
WHILE go AND it < 40 DO
    it := it + 1;
    n1 := 0;
    n2 := 0;
    n3 := 0;
    FOR i := 1 TO N DO
        IF NOT dn[i] THEN
            IF U1[i] THEN
                n1 := n1 + 1;
            END_IF;
            IF U2[i] THEN
                n2 := n2 + 1;
            END_IF;
            IF U3[i] THEN
                n3 := n3 + 1;
            END_IF;
        END_IF;
    END_FOR;
    smin := 1000000.0;
    pm := 0;
    IF n1 > 0 THEN
        s := r1 / TO_REAL(n1);
        IF s < smin THEN
            smin := s;
            pm := 1;
        END_IF;
    END_IF;
    IF n2 > 0 THEN
        s := r2 / TO_REAL(n2);
        IF s < smin THEN
            smin := s;
            pm := 2;
        END_IF;
    END_IF;
    IF n3 > 0 THEN
        s := r3 / TO_REAL(n3);
        IF s < smin THEN
            smin := s;
            pm := 3;
        END_IF;
    END_IF;
    IF pm = 0 THEN
        go := FALSE;                                (* everyone has an allocation *)
    ELSE
        cm := 1000000.0;
        ci := 0;
        FOR i := 1 TO N DO
            IF NOT dn[i] AND Cap[i] < smin AND Cap[i] < cm THEN
                cm := Cap[i];
                ci := i;
            END_IF;
        END_FOR;
        IF ci > 0 THEN
            k := TO_DINT(cm);
            IF TO_REAL(k) > cm THEN
                k := k - 1;
            END_IF;
            a := TO_REAL(k);
            IF a < 6.0 THEN
                a := 0.0;
            END_IF;
            Alloc[ci] := a;
            dn[ci] := TRUE;
            IF U1[ci] THEN
                r1 := r1 - a;
            END_IF;
            IF U2[ci] THEN
                r2 := r2 - a;
            END_IF;
            IF U3[ci] THEN
                r3 := r3 - a;
            END_IF;
        ELSIF smin < 6.0 THEN
            Fail := TRUE;
            FailP := pm;
            go := FALSE;
        ELSE
            k := TO_DINT(smin);
            IF TO_REAL(k) > smin THEN
                k := k - 1;
            END_IF;
            a := TO_REAL(k);
            FOR i := 1 TO N DO
                IF pm = 1 THEN
                    up := U1[i];
                ELSIF pm = 2 THEN
                    up := U2[i];
                ELSE
                    up := U3[i];
                END_IF;
                IF NOT dn[i] AND up THEN
                    Alloc[i] := a;
                    dn[i] := TRUE;
                    IF U1[i] THEN
                        r1 := r1 - a;
                    END_IF;
                    IF U2[i] THEN
                        r2 := r2 - a;
                    END_IF;
                    IF U3[i] THEN
                        r3 := r3 - a;
                    END_IF;
                END_IF;
            END_FOR;
        END_IF;
    END_IF;
END_WHILE;

P1 := 0.0;
P2 := 0.0;
P3 := 0.0;
FOR i := 1 TO N DO
    IF U1[i] THEN
        P1 := P1 + Alloc[i];
    END_IF;
    IF U2[i] THEN
        P2 := P2 + Alloc[i];
    END_IF;
    IF U3[i] THEN
        P3 := P3 + Alloc[i];
    END_IF;
END_FOR;
