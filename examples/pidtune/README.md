# pidtune: a relay PID auto-tuner, one copy per control loop (PLCnext Engineer example)

**Tuning on a real plant needs a person present.** The test steps the valve by +- `d` (10 % by default) and makes
the measured value swing round its set value for several minutes. Someone who knows the process starts it, watches
it, and can stop it. The tuner only proposes: nothing changes the controller's settings until the operator presses
Apply, and Undo puts the old ones back.

**Known fault in this version: the PID rule can make a loop unstable where the dead time is much longer than the
lag.** The third rule (PID: `Kp` = `Ku` / 2.2, `Ti` = 2.2 `Tu`, `Td` = `Tu` / 6.3) was applied and the loop closed on
three model loops with a lag of 5 s and a 10 % set value step: with a dead time of 20 s the loop settled; with
30 s and 50 s it did not settle and swung between the output limits for good. The calm PI rule settled on all
three loops (the fast PI rule was not run on them). Do not apply the PID rule on such a loop (a long pipe, a long transport time) until the
repaired version. Measured in the offline runner (the program's own Structured Text, tuner, `LibPid` and plant
model, 100 ms cycle); the run on the controller follows.

**Also a known fault in this version: the calls of `LibPid` leave its simulation input `Sim` unset** (and
`SpExt`, `SafeOut`, `DevLim`, `DevDly`; in `LibTune` `TSet` and `Band`). Not reachable as delivered: the example sets
no OPC UA visibility, and the pages reach only page variables. With OPC UA visibility "All", one write of `Sim` TRUE
would stay until the next download; by the block's own description the controller would then close on a simulated
loop-back of its own output instead of the measurement (not run). Offline test, every BOOL input of every block
written once with the opposite value: 3 of 48 stayed, `Sim` of the three loops. Repaired in the next version.

**Unit conversion, one worked number** (the district heating hot water loop, T13): the relay measures the
ultimate gain `Ku` 7.02 % output per % of span and the ultimate period `Tu` 13.27 s. Calm PI: `Kp` = 7.02 / 3.2 =
2.193 % per % of span, `Ti` = 2.2 x 13.27 = 29.2 s. The example's PI takes a proportional band in K over a span of
100 K: band = span / `Kp` = 100 / 2.193 = **45.6 K** (was 60 K); `Ti` stays seconds: **29.2 s** (was 15 s).
On `LibPid` no conversion is needed: its `Kp` is already % output per % of span.

**Not tested:** a real valve (dead band, stiction, a non-linear characteristic), integrating processes (level,
some pressures), a noisy fast flow loop, two coupled loops tuned together (the group lock prevents it),
a real I/O card, users and roles (the page has no login on the test controller, so "who applied" is not
recorded). In the code but driven by no test: abort reasons 6 (held), 7 (not repeatable), 8 (not steady),
9 (output limit at the end of Settle); refusals 11 (not Auto), 12 (PV bad), 15 (held); rule 3 (PID with `Td`) on
a loop; a proposal clamped to its limits (`Clamp`). Stage 3 (the tuner on the two loops of `dh-ex2`) wires the interlock input `Ilk := FALSE`: the hot
water alarm of the district heating example does not stop a test. All runs are on plant models; the district
heating loops got a dead time added for the test (below).

**Known:** the district heating PI (`FB_PI` of `dh-ex2`, the skill's district heating example) is **not held** during the test: it has no tracking input
and its blocks stay unchanged, so it integrates on and its output jumps 1.4 % (hot water) / 2.8 % (heating) at the
hand-back, on both benches. The model loops with `LibPid` are held and do not jump. Controller pictures
3 and 7 show the page before two wording fixes made after them (no controller run since): the start question now
says "the test aborts if the PV leaves +- 10.0 % of span" (that is the guard; the real swing is about 2 %), and
`Ku` / `Tu` / `a` shown outside Result are marked "(last result)". The offline previews in `img/preview/` show
the new wording.

## What it is

| Part | Where | What |
|---|---|---|
| `TuneCore` | `src/TuneCore` | the maths and the step chain, plain IEC 61131-3 ST, no platform calls, no timers, no strings: ports as SCL as it is |
| `LibTune` | `src/LibTune` | the binding to `LibPid` (the device library's PID): reads the loop, drives the output through `TrkOn` / `TrkVal`, writes `Kp` / `Ti` / `Td` on Apply |
| `TuneBindPb` | `src/TuneBindPb` | the binding to a PI with a proportional band and no tracking input (the district heating example's `FB_PI`): a selector between PI and actuator |
| `TuneTrend` | `src/TuneTrend` | 120 points of E and output over the test for the pop-up |
| `FB_FOPDT` | `src/FB_FOPDT` | the test plant: first order plus dead time, noise, load, stuck valve, gain factor |
| `gen.py`, `loops.json` | | model loops A, B, R: one entry per loop, then `python3 gen.py` |
| `dh/gen_dh.py`, `dh/loops.json` | | stage 3: dh-ex2 copied byte for byte plus two tuners bound by name |
| `hmi.py` | | plant page with the info button per loop, the shared pop-up (layout 3 of `img/popup-versions.png`), the log |
| `tests.py`, `tests_dh.py` | | T1..T12 on the model loops, T13a / T13 / T14 on the district heating loops |
| `replot.py`, `plot.py` | | the T6 and T13 pictures from the stored traces |
| `offline/stsim.py` | | runs the program's own ST on the workstation, one call = one 100 ms task cycle |
| `bench.py`, `px.py` | | the same tests against the controller over its REST interface |

## Method (for the other platforms: this is the part to copy)

Relay test after Astrom and Hagglund. Everything in `TuneCore` is normalised: the error `E` in % of the PV span
with the sign "positive = the output must rise" (the binding makes a direct and a reverse loop look alike), the
output in %.

1. **Check** (step 1, one cycle): the loop in Auto, PV good, no other tracking, no other tuner of the same plant
   group running, not already running. With the present output `U`: min(`D0`, `U` - `OutLo`, `OutHi` - `U`) below
   2 % refuses the start (reason 14); the same check on `Out0` comes again at the end of Settle and aborts there
   with reason 9. Refusals: 11 not Auto, 12 PV bad, 14 output too near its limit, 15 held, 16 group busy,
   17 already running.
2. **Settle** (step 2): `|E|` < `Band` (2 %) for `TSet` (30 s) without a break. Meanwhile `Out0` = mean output,
   noise = half the peak-to-peak of (`E` minus a 5 s filter of it), taken after the first 5 s.
   `Hz` = max(`H0` 0.5 %, 3 x noise). Not steady within `TMax` -> reason 8.
3. **Relay** (step 3): output `Out0 + Dz` while `E` > -`Hz`, `Out0 - Dz` while `E` < +`Hz`, switching when `E`
   crosses the far side. Period from up-switch to up-switch; `a` = (max `E` - min `E`) / 2 per period. Cycle 1
   is discarded; a result needs the last 3 periods and amplitudes within 10 % of their mean (at least 4 cycles),
   and **`a >= 2 h`**: below that the swing is hardly wider than the hysteresis, the root in the formula is noise
   and there is no dead time to measure (reason 10). Not repeatable after 10 cycles -> reason 7.
   `Ku` = 4 `Dz` / (pi sqrt(`a`^2 - `Hz`^2)), `Tu` = mean period.
4. **Result** (step 4): output handed back at `Out0` in one cycle (the PID tracks it, so it takes over without a
   jump), proposal by the selected rule, clamped to `KpMin..KpMax`, `TiMin..TiMax` and flagged:
   calm PI (Tyreus-Luyben) `Ku`/3.2, 2.2 `Tu`; fast PI (Ziegler-Nichols) 0.45 `Ku`, `Tu`/1.2; PID (Tyreus-Luyben)
   `Ku`/2.2, 2.2 `Tu`, `Tu`/6.3. The rule can be changed in step 4: the proposal follows at once.
5. **Aborted** (step 9) from 2 or 3: 1 operator, 2 PV bad, 3 PV guard (`|E|` > `Guard` 10 %), 4 time-out (`TMax`,
   no oscillation), 5 mode changed, 6 held / interlocked, 7 not repeatable, 8 not steady, 9 output limit, 10 `a` <
   2 `h`. The output is handed back at `Out0` only where the tuner drove it: in Relay for 1, 3, 4, 7, 10. No
   hand-back for 2 (the PID's own bad-value action rules), 5 (the operator's manual output stands), 6 (the
   interlock owns the output), nor from Settle (8, 9, or 1 there: the tuner drove nothing).
6. Steps 4 and 9 stay until the next Start or Cancel. Apply (in the binding) writes the proposal and keeps the old
   values; Undo puts them back, one level. Result, proposal, old values, rule and date / time of the last result
   are `VAR RETAIN`: after a restart they are back and put into the PID's variables again.

A relay with hysteresis reads `Ku` low and `Tu` long against the exact ultimate values (model A: 6.70 / 47.8 s
against 10.1 / 37.6 s): on this loop the proposals are calmer than the rule intends. That is not a rule: on the
three loops with a dead time much longer than the lag (see "Known fault" above) the relay read `Ku` 9 to 23 %
HIGH (1.297, 1.278, 1.275 against the exact 1.189, 1.098, 1.040), and there the proposals are less calm than the
rule intends.

Time: the model loops have a time-warp (`WARP`, at most 50): each 100 ms cycle runs `WARP` sub-steps of 0.1 s of
model, tuner and PID together, so the result does not depend on the warp (warp 1 offline and 10 on the controller
ran: the same numbers to 3 digits for T1, T2 and the reverse loop, within 3 % for T7 and T11, whose noise and
guard timing differ). The district heating example has none:
stage 3 runs in real time.

## Results

Benches: **offline** = `offline/stsim.py`, the program's own ST on the workstation; **controller** = virtual PLCnext
Control 2000, firmware 2026.6.1, task 100 ms, values over the page's REST interface, time-warp 10 for T1..T12.
Every file in `results/sim` and `results/rest` names its bench, build and commit. `+uncommitted` (T2..T8 on the controller) means what it says: the
run was made from a working tree with changes not yet committed, and that tree was not recorded. Its changes went
into the next commit of this folder (`83b3b59` for T2..T6, `fe7a0eb` for T7, T8), which may also hold later
changes. The `a` >= 2 `h` rule came after builds PIDTUNE_192623 and PIDTUNE_193859 (T2..T10 on the controller); T1, T11, T12 were rerun on clean commits after it.
Numbers in the result files are kept to 7 significant digits (rounded once after the runs, at the same time as
`tests.py` started writing them so; verdicts and checks unchanged); the limits of the checks are written the same
way. `results/rest/T13a.json`: its bench label was corrected by hand after the run (it named the time-warp of the
model loops; the dh program runs in real time), as its notes say. In both `T7.json` only the `what` text was edited
afterwards (reworded); numbers and verdicts are as the runs wrote them.
T13 / T14 name the repository's head at the time of the run (the repository had later commits outside this folder); the example's files were
those of `52906fe`.

| Test | Offline | Controller | Limits | Controller build, commit |
|---|---|---|---|---|
| T1 model A | `Ku` 6.70, `Tu` 47.8 s, `a` 1.97 %, PV 48.0..52.0 %, 234 s | same to 3 digits | 5.5..11, 36..56 s, +- 5 %, 10 min | PIDTUNE_195312, `09219ba` |
| T2 model B | `Ku` 2.64, `Tu` 19.8 s, `a` 4.85 % | same | 1.9..3.8, 17..27 s | PIDTUNE_192623, `acf4c4f+uncommitted` |
| T3 no jump | output moves by `d` only, back at `Out0` within 0.0 %, values untouched | same | 1 % | PIDTUNE_192623, `acf4c4f+uncommitted` |
| T4 calm PI on A, 10 % step | overshoot 0 %, in the band at 202 s | 0 %, 206 s | <= 5 %, 6 `Tu` | PIDTUNE_192623, `acf4c4f+uncommitted` |
| T5 fast PI on A | overshoot 16.7 %, 81 s | 16.7 %, 85 s | <= 25 %, 3 `Tu` | PIDTUNE_192623, `acf4c4f+uncommitted` |
| T6 model B before / after | overshoot 22.9 % -> 0.0 % | 22.9 % -> 0.0 % | <= 5 % after | PIDTUNE_192623, `acf4c4f+uncommitted` |
| T7 gain x 5 / x 8 | x 5: `a` 8.1 % (largest error 8.2 %), Result, `Ku` 1.57; x 8: reason 3, 0 s after the crossing | x 5: `a` 8.0 % (largest error 8.1 %), `Ku` 1.59; x 8: reason 3 | within 1 s | PIDTUNE_193859, `83b3b59+uncommitted` |
| T8 gain 0 | reason 4 at `TMax` (set to 240 s for the test) | same | | PIDTUNE_193859, `83b3b59+uncommitted` |
| T9 Abort; Man in mid-test | reason 1, back at `Out0`; reason 5, the manual output stands | same | | PIDTUNE_193859, `fe7a0eb` |
| T10 PV bad | reason 2, the PID's bad-value action rules | same | | PIDTUNE_193859, `fe7a0eb` |
| T11 noise +- 0.3 % | noise 0.30, `h` 0.91, shortest half cycle 25.7 s, `Ku` 5.94, `Tu` 52.2 s | 0.32, 0.95, 26.1 s, 5.80, 52.9 s | T1 limits widened by a quarter | PIDTUNE_195312, `09219ba` |
| T12 limits, reverse, Undo, restart, `a` < 2 `h` | all pass | all pass | | PIDTUNE_195312, `b6a05a2` |

T6 trend: `img/T6-before-after-rest.png` (controller), `img/T6-before-after-sim.png` (offline). The T6 and T13
pictures are drawn from the traces stored in the result files (`python3 replot.py`): every panel starts at the
moment the set value step is written (the set value before it at t = 0), in the unit of the loop.

**Apply only in Result (after the controller runs).** Up to `b6a05a2` the bindings `LibTune` and `TuneBindPb`
accepted Apply whenever a result was valid and no test ran: also in Idle and after an abort. A second Apply then
stored the applied values as the old ones and Undo lost the original tuning (the page showed the button only in
Result; the block did not enforce it). Now Apply needs step 4. T12 has three new checks (Apply after an abort
changes nothing; a second Apply in Idle is refused and Undo still holds the original `Kp` 2.0 / `Ti` 120 s; Undo
after a restart) and passed offline. **The blocks are one commit newer than every controller run**; the
controller has not run T12 with this change.

What some tests prove less than they look:
- T1 limits `Ku` 5.5..11, `Tu` 36..56 s: wide on purpose. They hold both the exact ultimate values of model A
  (10.1 / 37.6 s) and what a relay with hysteresis reads (lower `Ku`, longer `Tu`: 6.70 / 47.8 s).
- T12 "restart keeps ...": offline the simulator copies the `VAR RETAIN` variables over the restart itself; only
  the controller run is a real test of retention.
- T12 "`a` < 2 `h`" and T13a: `AMP` in their result data is the last valid result's (TuneCore writes `Amp` only
  with a result); the rejected swing is not exposed, so T13a shows reason 10 and no number for the swing.

### Stage 3: the district heating example (dh-ex2)

`dh/gen_dh.py` copies every block of `examples/dh-ex2` byte for byte (and checks it) and adds the binding to the
copy of its program `DH_EX2` only: a tuner call per loop before the outputs, and the output line of each loop made a
selector (`TV1_OUT := TV1;` -> the tuner's value while it drives). Both loops are in one plant group.

The example's PI (`FB_PI`) has no tracking input, and its blocks are not changed, so it is **not held** during the
test: it keeps integrating on the swinging error and the output jumps when it takes over again. Measured: 1.4 %
(hot water), 2.8 % (heating), on both benches. A platform PID with a tracking or hold input
avoids that: the model loops with `LibPid` are held and do not jump (T3: 0.0 %).

**The example's plant model has no dead time** (pure lags of 8 s and 30 s). Without dead time the relay swing is
only as wide as the hysteresis and there is nothing to measure. So both:

- **(a) as it is, the record (T13a):** both loops end in reason 10 "swing under twice the hysteresis", no
  proposal, tuning untouched.
- **(b) with a dead time IN THE LOOP (T13, T14):** 3 s on the hot water temperature, 10 s on the heating supply
  temperature (rule of thumb for a pocket sensor and a pipe run), wired in the copy between the plant model and
  the control blocks (`TE1_IN`, `TE2A_IN` delayed), so the PI and the tuner read the same delayed value. A delay
  in front of the tuner alone would tune a loop that does not exist. Proposals and step tests come from (b).

| Loop | present | bench | `Ku`, `Tu` | proposal (calm PI) = applied | output jump at hand-back | 5 K step before / after |
|---|---|---|---|---|---|---|
| TC1 hot water | band 60 K, Ti 15 s | offline | 7.02, 13.3 s | band 45.6 K, Ti 29.2 s | 1.4 % | overshoot 0 % / 0 % |
| | | controller | 7.00, 13.2 s | band 45.7 K, Ti 29.1 s | 1.4 % | overshoot 0 % / 0 % |
| TC2 heating | band 40 K, Ti 60 s | offline | 6.45, 43.5 s | band 49.6 K, Ti 95.7 s | 2.8 % | overshoot 0 % / 0 % |
| | | controller | 6.45, 43.5 s | band 49.6 K, Ti 95.7 s | 2.8 % | overshoot 0 % / 0 % |

The controller ran the dh program in real time (no time-warp: test time TC1 88 s, TC2 219 s). The hot water loop
is the faster one, as expected. "Stable" is judged as inside +- 1 K for the second half of the hold: the PI has a
dead zone of 0.5 K, so +- 0.5 K would fail on the example's own tuning. Trends: `img/T13-dh-sim.png` (offline),
`img/T13-dh-rest.png` (controller). T13a on the controller: both loops reason 10, as offline.

T14: with tuner T1 in Relay a second start on T1 is refused (17), a start on T2 is refused (16, same group), T2's
actuator and temperature stay still, its tuning is untouched.

## The page (layout 3 of the three in `img/popup-versions.png`)

Plant page: one card per loop with valve, sensor, controller bubble, the teal **i** button and a `TUNE` marker
while its tuner runs; the tuner log below (start, result, abort with reason, apply, undo, refused), with the
controller clock, which is UTC. The pop-up is one for all loops: the button writes the loop number to `PSEL`,
the program copies that loop's values into `Q_*` page variables each cycle and writes edits back (`PLOCK` while
an edit is in progress), commands go through `Q_CMD`. Left the values and the tuner, right the trend of the test
(PV minus set value above, output below, drawn as dots). Screenshots from the controller in `img/controller/`:
1 plant page with `TUNE`, 2 pop-up idle, 3 the start question, 4 Relay with the trend, 5 Result with the proposal,
6 after Apply with Undo and the values it would put back, 7 an abort, 8 the log.

## Run it

Needs Python 3 and Pillow. Stage 1 = T1..T6 (the tuner on the model loops), stage 2 = T7..T12 (its guards),
stage 3 = T13a, T13, T14 (`tests_dh.py`, the two loops of the skill's district heating example `dh-ex2`).
The controller is named by `PLC_HOST=<address>` (written into `program.json` by the generators; else the last one
is kept) and, for the tests, `PXC_URL=https://<controller>` with `PIDTUNE_BENCH=rest`.

    python3 gen.py && python3 tests.py all                 # offline, T1..T12 (or stage1, stage2, T7 ...)
    python3 dh/gen_dh.py && python3 tests_dh.py            # offline, T13a, T13, T14
    python3 replot.py                                      # T6 / T13 pictures from the stored traces
    python3 hmi_preview.py 3                               # page pictures without a controller
    # on the controller, from the skill root:
    PLC_HOST=<address> python3 examples/pidtune/gen.py
    scripts/pxe.sh build examples/pidtune
    PLC_HOST=<address> scripts/pxe.sh open examples/pidtune/PIDTUNE.plcnx2
    PLC_HOST=<address> scripts/pxe.sh write
    cd examples/pidtune && PIDTUNE_BENCH=rest PXC_URL=https://<controller> PIDTUNE_WARP=10 python3 tests.py stage1
