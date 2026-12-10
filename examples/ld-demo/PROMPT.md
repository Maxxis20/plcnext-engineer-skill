# Example prompt: ladder and function block diagram on one sheet

What a user with the public PLCnext Engineer skill installed would type to get this example: one graphical sheet
with two function block networks and two ladder rungs, placed and wired by the agent, written to the controller
and shown with live values.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, an AXC F 2152. The example was
built interactively over several sessions while the skill's sheet generator was written; the prompt as written
has not been re-run from scratch.

## Short

```text
Show me that you can draw graphical code in PLCnext Engineer, not only Structured Text: one sheet with a couple
of function block networks and a couple of ladder rungs, using one of my own function blocks. Write it to the
controller and show me the sheet with live values.
```

## Full

```text
Make a small demo project on my PLCnext controller with the PLCnext Engineer skill, in LD / FBD (one sheet), not
in Structured Text.

- Network 1, function blocks: RUN = START AND NOT STOP, through a 5 s on-delay timer.
- Network 2, function blocks: TOTAL = LEVEL + OFFSET + 0.5; a limit check with my own function block FB_LIMITS
  (write it in ST: TOO_LOW below 10.0, TOO_HIGH above 40.0); SETPOINT = night or day set value, chosen by the
  start condition; ALARM = too low OR too high OR the timer output; HIGH = too high.
- Rung 1, ladder: contact START in series with a parallel branch (A, or B and NOT C), coils LAMP and a set coil
  LATCH.
- Rung 2, ladder: contact RUN, a 2 s timer in the rung, a reset coil LATCH.

Blocks placed so nothing overlaps and every wire is readable. Build with 0 errors, write it, start it, then show
me a screenshot of the sheet online with live values and toggle a few inputs to prove the logic.
```

## What the builder added by hand or found out that the prompt alone would not produce

- The README of this example is short: it was a proof of the sheet generator (`pxld.py`), not an application.
  What it took to get there (placement, wiring, the sheet's file format) is in the skill's reference and
  generator, not in this folder.
- The live screenshot was taken from Engineer's online view; no test script checks the sheet's logic.

## What you need

- PLCnext Engineer on a Windows machine the agent can drive, and an AXC F 2152 or the virtual controller.
- Python 3 on the machine the agent runs on.
