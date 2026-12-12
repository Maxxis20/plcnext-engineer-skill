(* FB_FLOW: moving marks on a flow line of the page. The page draws four marks per line, each visible at one
   phase; the program steps the phase 0.4..2.5 times per wall second with |kW|, forward for a positive power and
   backward for a negative one, and hides them (-1) below 0.5 kW. Called once per 100 ms task cycle. *)

IF ABS(KW) < 0.5 THEN
    Ph := -1;
    acc := 0.0;
ELSE
    IF Ph < 0 THEN
        Ph := 0;
    END_IF;
    acc := acc + 0.1 * MIN(2.5, 0.4 + ABS(KW) / 40.0);
    IF acc >= 1.0 THEN
        acc := acc - 1.0;
        IF KW > 0.0 THEN
            Ph := (Ph + 1) MOD 4;
        ELSE
            Ph := (Ph + 3) MOD 4;
        END_IF;
    END_IF;
END_IF;
