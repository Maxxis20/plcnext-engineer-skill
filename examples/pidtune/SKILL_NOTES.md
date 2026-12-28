# What this example taught the skill

Each item: what was seen, and the proposed skill text. Merged into `SKILL.md` (Structured Text, time-warp, offline
runner, Step sequences, the operator page, Checking the result) and `reference/findings.md` ("PID auto-tuner").

1. **How to copy and bind the tuner to any loop.** The tuner is two blocks: `TuneCore` (maths and steps, normalised,
   no platform calls) and a binding block per PID type. For `LibPid`: one entry in `loops.json` (tag, text, group,
   PID values, tune limits) and `python3 gen.py`; the binding is `LibTune`, which drives the output through the
   PID's `TrkOn` / `TrkVal` and writes `Kp` / `Ti` / `Td` only on Apply. For a PID without tracking (the district
   heating `FB_PI`): `TuneBindPb`, wired by name from `dh/loops.json` by `dh/gen_dh.py`, which turns the loop's
   output line into a selector and leaves every block of the example byte-identical (it checks). Proposed
   SKILL.md text, "Reusable blocks": "A tuner, logger or any helper that acts on a loop is bound, never built in:
   a binding block per target type, generated from a list, the target's code untouched; where the target has no
   tracking input the binding is a selector and the README says the PID integrates on meanwhile."
2. **Unit conversion lives in the binding, with one worked number in the README.** `TuneCore` gives `Kp` in %
   output per % of span. `LibPid` takes that as it is. A proportional band in engineering units:
   band = span / `Kp` (100 K / 2.193 = 45.6 K); `Ti` seconds on both sides. Repeats per minute would be
   60 / `Ti`.
3. **A pin may not be named like a standard function or a firmware enumeration value.** `Abort` gave the warning
   "identifier 'Abort' is ambiguous ... enumeration value" (renamed `Cancel`); `Sel` gave "The variable 'SEL' was
   named like a program organization unit that does already exist" (renamed `Drive`). Both compiled; the warning
   is the only sign. Proposed rule in "Structured Text, as this tool takes it": no names `SEL`, `MUX`, `MAX`, `MIN`,
   `LIMIT`, `MOVE`, `Abort`, `Start` / `Stop` only as a pin of your own block; read `pxe.sh errors` after every
   `open` with warnings.
4. **`RTC` declared in `VAR` instead of `VAR_EXTERNAL` compiles without a word and reads 0.** The log showed
   00.00 00:00 until it moved to `VAR_EXTERNAL`. The skill says system variables are `VAR_EXTERNAL`; add: "a system
   variable in `VAR` is a new, empty variable of the same name: no error, no warning".
5. **One pop-up drawing, one page per loop.** The info button loads the loop's page (`Load page`, chosen per
   browser); the program copies loop A's values into `QA_*` page variables each cycle and writes operator edits
   back; commands go through one `QA_CMD` integer that the program clears. The drawing is written once with `Q_*`
   and turned into each loop's names (`hmi.py`, `P.qp`). Not a selection variable: a variable is shared by every
   browser, so a second browser opening loop B switched the first browser's pop-up to B too (G16, 2026-12-26).
6. **A trend drawn by the page itself.** The eHMI trend chart records only while a page shows it. The pop-up trend
   is 120 points in program arrays (`TuneTrend`, interval doubling and decimation when full) drawn as dots: per
   point a coloured column whose height follows the value and a mask column in the background colour above it.
   Works in every browser, starts with the test, no recording session.
7. **Time-warp without a different result.** Each 100 ms task cycle runs `WARP` sub-steps of 0.1 s through plant,
   tuner and PID together (capped at 50); the tests then give the same numbers to 3 digits at warp 1 offline and
   warp 10 on the controller for T1, T2 and the reverse loop (T7, T11 within 3 %: noise and guard timing). A warp that only scales `TS` changes the result.
8. **The offline runner**: a function block's output array cannot be indexed from outside (`fb.PE[i]`): make the
   array `VAR_IN_OUT`, owned by the program. Comments that span lines inside a declaration block are refused: keep
   them on one line.
9. **Test limits must respect the controller's own dead zone.** "Settled within 0.3 K" never came true on a PI with
   a 0.5 K dead zone; use dead zone + margin and say so.
10. **Tool**: `pxe.sh write` printed "write: ok" and exited 1 (its "running" check failed while the program ran:
    checked over REST). `gen.py` without `PLC_HOST` wrote the vendor default address back into `program.json` and
    the next write could not connect: generators now keep the existing target unless `PLC_HOST` is set.
11. **A virtual controller's REST interface may be reachable through its host's forwarded port** when its own
    network is not routed to the workstation: `PXC_URL` points the test bench there; nothing else changes.
