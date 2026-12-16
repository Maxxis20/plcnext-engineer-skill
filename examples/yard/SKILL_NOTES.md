# What this example taught the skill

Each item: what was seen, and the proposed skill text. All merged on 2026-12-16: `reference/findings.md`, section
"Housing yard: native code generation limit, an offline ST runner, clock sets"; `SKILL.md`, "Structured Text, as
this tool takes it" and "Step sequences".

1. **Run the program's own ST offline before the first build.** `offline/stsim.py` translates every POU of `src/`
   into Python (the subset the examples use) and runs it; the test script runs unchanged against it
   (`YARD_BENCH=sim`) at about 3000 model seconds per second. All 16 tests were made to pass there first; it found
   five logic bugs and eight test faults before any controller time was spent (items 2-5, 8). It evaluates AND / OR
   without short-circuit and checks array bounds, as the controller does. Proposed SKILL.md text, "The loop": "With
   a plant model in the program, run the tests offline first (`examples/yard/offline/stsim.py`): it proves the
   logic, not the tool or the controller; say which results came from where."
2. **Names that differ only in case are one name** (known), and the conventions invite it: the pin `TS` (model
   seconds per call) against a slab temperature `Ts`, a step time `StepS` against a number of contactor steps
   `Steps`, an output `TOvl` (a time stamp) against a local timer `tOvl`, a threshold `No2` against the input `NO2`.
   Eight such pairs in the first draft of 14 blocks. The offline runner refuses them. Proposed rule: stamps `T<x>`,
   timers `tm<x>`, never a variable named like a pin of the cycle (`TS`, `Tick`).
3. **A clock set back makes "recent" stamps lie in the future.** The group limit counted starts with
   `NowS - st[j] < 10`: after a set back every old start looked recent and nothing was granted for hours of model
   time. Any age computed from a stamp must treat a stamp ahead of now as old. Proposed rule in "Time-warp".
4. **Memories of the day survive a clock set.** "This day's weekday time is replaced by a used one-off" kept its day
   when a test set the clock back to the same morning, and the place never heated. A `Jumped` pulse from the clock
   block clears such marks. Proposed: the model clock gives a "set" pulse and every block with a day memory takes it.
5. **A model clock in standard time, the wall clock derived**: timers and stamps on standard time (never jumps),
   schedules on the wall clock with summer time. Calendar arithmetic on days since 1970 in DINT (from the confroom
   example), checked against Python's calendar for leap days, year ends and both change days.
6. **Long sums as whole units plus a remainder** (known from the device library) applied to billing Wh, burn
   seconds, snow energy and on-hours; a learned mean as a running mean (`m := m + (x - m) * dt / t`), not a sum
   divided by a time, which loses steps at 10 h of 0.1 s.
7. **Latch what a test judges at the moment it happens**: the time spent in the stage just left (`LastS`), each
   ladder step's shed and restore time, contactor edges in wall seconds. A poll at x20 sees the model every 10 s.
8. **Test faults found offline**: a wall-time budget too small for the warp (a run to 18:30 at x10 stopped at
   16:25); a stage, lux delay or after-run left over from the previous test after a clock set (wait for the still
   state first); a forced model value released at the trip level (the latched trip then rightly refused its reset);
   a check on a heater's kW where the thermostat was off at that moment (check its session instead).
9. **The prior build's finds taken over** (the same task in the niagara-workbench-skill, example yard): the slab's
   water film capped, the garage leakage, the dark-noon and lux-fault test positions, no start for a block after the
   door was open at its start, snow out of the ladder after 30 min at 50 %, the 10 % bound for estimated billing.

10. **`open` 0 errors, `write` failed at native code generation** (**seen** three times): `E1001: [MAIN].MAIN.
    __Process() IL_182CD : critical internal error` and `CILC0001 Error during generating native code`, visible
    only in `pxe.sh errors` after the write; `write` itself said only "controller does not report". The IL offset
    moved by exactly the bytes removed before it, so it was one statement: an alarm count summing 50 `SEL(x, 0, 1)`
    terms. As 50 counting `IF`s it built and ran. Two earlier changes (a 24-branch `CASE` split into `IF`s, 23 shared
    pins into one `ARRAY OF REAL` by `VAR_IN_OUT`) did not cure it and were kept (smaller, faster at x600). The
    offline runner passed the long expression: it proves logic, not the tool. Merged as a SKILL.md rule.
11. **Also proven**: `ACOS`, `ASIN`, `EXP`; `CASE` label lists; `FOR k := -1 TO 1`; a 64-unit selection sort once per
    model second at x600; a pin `TOn` warns as `TON` (renamed `TOnS`). The vPLC's licence comes from the container's
    own CodeMeter client and a licence server elsewhere: the host's `cmu` listing no container is normal.
