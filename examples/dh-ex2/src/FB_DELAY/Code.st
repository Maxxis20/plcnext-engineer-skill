(* On-delay: Q follows X after X has been TRUE for DELAY seconds, drops at once. The sum is an LREAL: in a REAL,
   adding TS runs late or early on a long delay (3600 s: reached at 3671 s with a 1 ms cycle) and stands still once
   TS is below half a unit of its last place. *)
IF X THEN
    IF rAcc < TO_LREAL(DELAY) THEN
        rAcc := rAcc + TO_LREAL(TS);
    END_IF;
ELSE
    rAcc := 0.0;
END_IF;
Q := X AND (rAcc >= TO_LREAL(DELAY));
