# What this example taught the skill

Each item: what was seen, and where it went. All merged on 2026-12-12 (`reference/findings.md`, section "Energy
management and EV charging"; `SKILL.md`, "Structured Text, as this tool takes it" and "Step sequences").

1. **`AND` / `OR` do not short-circuit** (**proven**). `IF j > 0 AND offS[j] >= x THEN` in the peak ladder indexed
   `offS[0]` when no stage was shed. 0 errors, 0 warnings at compile; on the controller the task threw at the first
   model second, FAIL lamp red, RUN green, every value frozen while REST went on answering. The skill had nothing on
   it; a test only saw "the clock does not move". Merged: a SKILL.md bullet and the findings entry. Proposed rule
   for whoever writes a block: index only inside the IF; grep `> 0 AND .*\[` before the first write.
2. **Where a runtime exception is explained**: Cockpit > Notifications, row `Arp.Plc.Esm.Exception`, double-click:
   the text names the exception, task, program and block (`IndexOutOfRangeException ... at .FB_PEAK.__Process`).
   Engineer's Online Log has `MSG_ONL0156 Array index out of range.` The skill knew MSG_ONL0156 only as harmless
   restart noise. Merged into findings.
3. **Arrays into a block by `VAR_IN_OUT`** (**proven**): 22 array pins (`ARRAY[1..16]` of BOOL / INT / DINT / REAL,
   `ARRAY[1..768] OF REAL`, `ARRAY[0..47]`), and a block's own arrays handed on to an inner block. The skill had
   it only for `ARRAY OF BYTE` (MQTT). Merged.
4. **`TP` as a variable name** gives the warning "named like a program organization unit"; the skill's own
   `FB_MQTT_SUB` has one. Renamed in this example's copy (`TXPOS`); the skill's block is unchanged (proven as it
   is; the warning shows wherever it is copied). Merged as a note; proposed: rename it in `examples/mqtt-subscribe`
   at its next proven run.
5. **More ST proven**: `SIN`, `LIMIT`, `SEL` as a function, a DINT Park-Miller random generator (Schrage's method),
   `WHILE` with a cap, `CASE` with 12 long branches; 19 POUs, about 3000 lines of generated ST, 1569 `{ EHMI }`
   variables, a 350 kB project; a page of about 900 objects. Merged.
6. **One control cycle per model second at every warp**: sub-steps for the plant, the 1 s load management only in
   the sub-step where the model second rolls over. At x60 it stays a 1 s loop (the niagara-workbench-skill example
   energyev's became a 6 s loop). Merged as a pattern next to the time-warp text.
7. **Tests** (found first in the niagara-workbench-skill example energyev; now rules in the findings): latch the evidence with model-second stamps; a
   heartbeat timeout counts from the last beat (9..10 s after a cut for 10 s); a check must move a value (T9 first
   "passed" with every car at risk, which proved nothing about the scheduler: it now also requires planned cars);
   state carried from part to part is a logic question first (the scarcity episode, fixed in the block).
8. **A model can make a requirement unreachable**: T3's 10 s against a car with 2 s dead time and 3 s lag (13 s by
   arithmetic, 11 s measured). Merged: work out the model's own response before calling a test failed.
9. **Subagents**: three subagents wrote six blocks and the pages offline with reference models and preview
   renders; everything compiled 0 / 0 at the first full build. What made it work: the subagent's prompt carried the caller's
   pin names, types, call order and the Tick / TS conventions. Merged as a note.
10. **Three test-design lessons of the site-build run**: keep a test off a rounding edge (T8: 28 A for two cars
    became 27.99 A, the car model's lag never quite reaches its 6 A); time a reaction from where its input crossed
    the level (T14: the cloud's 30 s filter delays the stop-level crossing by about 20 s); check what else the
    scenario's time triggers (T14 at 13:00 on an odd model day hit the profile's cheap hour, the hot water heaters
    took the surplus). Merged into findings (three bullets).

Not merged (domain, not skill): the water-fill per phase, the scheduler's capacity model, the departure-met
latch, the PV surplus sign (surplus = signed net export + the PV cars' power, else a car keeps itself alive on its
own power while importing).
