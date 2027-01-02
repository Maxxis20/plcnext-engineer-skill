# pidtune: a relay PID auto-tuner, one copy per control loop (PLCnext Engineer example)

**Tuning on a real plant needs a person present.** The test steps the valve by +- `d` (10 % by default) and makes
the measured value swing round its set value for several minutes. Someone who knows the process starts it, watches
it, and can stop it. The tuner only proposes: nothing changes the controller's settings until the operator presses
Apply, and Undo puts the old ones back.

**Repaired: the PID rule no longer proposes a D part where the dead time is long against the lag.**
The published version before had this as a known fault: the third rule (PID: `Kp` = `Ku` / 2.2, `Ti` = 2.2 `Tu`,
`Td` = `Tu` / 6.3), applied and closed on three model loops with a lag of 5 s and a 10 % set value step, settled with
a dead time of 20 s and swung between the output limits for good with 30 s and 50 s (measured offline on an
intermediate state of the blocks; its record is not kept and that state cannot be rebuilt, so these numbers cannot be
checked again). The reason: `LibPid` filters
its D part with `Td` / 10, so at high frequency the controller's gain is 11 x `Kp`; a loop with dead time crosses
-180 degrees again and again, and with a long dead time the second and third crossing lie above gain 1 (worked out
with the exact ultimate values: largest loop gain 0.82, 0.99, 1.36 at dead time 4, 6, 10 x the lag). Now the tuner
measures the time from each relay switch to the turn of the PV (`Dead`, the mean of the last two half cycles), read
at the LAST moment the error is still within 0.7 `h` of its extreme: with noise on a flat top the highest point
comes early and would read the dead time short. Where the turn is later than 0.34 `Tu` the PID rule proposes the same
`Kp` and `Ti` with `Td` 0, flags it (`NoTd`) and the page says why ("Td 0: long dead time"). The decision is made in
the controller, the page only shows it. The bound and the form of the read come from the same analysis on two other
platforms of this skill set (their calculation over many plants, not repeated here and with no record in this
folder). Here, offline and on the controller (tests T15, T15b: dead time 1, 2, 3, 4, 6,
10 x the lag and models A, B, noise 0 and 0.6 %; T15c: A and B at noise 0.6 to 1.4 %; T15 gives the same numbers on
both benches to 3 digits): the measured turn lies within 0.8 s of the model's dead time on the dead-time rows (A
and B have more than one lag and turn later: A 11.7..13.9 s on a dead time of 10 s, B 5.2..6.8 s on 5 s), moves by no more than 0.02 `Tu` at 0.6 % noise, and sorts the same way at every noise level: dead time 1 x the lag (0.31..0.32 `Tu`) and A, B
(0.25 `Tu`) keep their D, 2 x the lag and more (0.35..0.46 `Tu`) get `Td` 0. That shuts out loops that would have
settled with their D, such as 4 x the lag (margin only about 1.2): on purpose. Every proposal, applied and closed,
settled.

**With noise, where the tuner gives a result (T15c):** models A and B, rule 3, each noise level started from 8
start values of the model's noise generator. Results of 8 at noise 0.6 / 0.8 / 1.0 / 1.2 / 1.4 %: offline A 8 / 8 /
8 / 2 / 0, B 8 / 8 / 8 / 0 / 0; on the controller A 8 / 8 / 8 / 5 / 0, B 8 / 8 / 8 / 0 / 0. On both benches: always a
result up to 1.0 %; never from 1.4 % for A, from 1.2 % for B. Between them the outcome depends on the phase of the
noise and on the loop's state at the start, so the same start value can go either way: A at 1.2 % gave 2 of 8
offline and 5 of 8 on the controller with the same start values, and offline the start value 30011 gave a result
when run alone in a fresh program and reason 3 inside the sweep. Every case that gave no result was refused by the PV guard (reason 3: the relay must swing
`a` >= 2 `h` = 6 x the noise, and that plus the noise does not fit in the guard of 10 %), the designed safe answer:
no proposal, tuning untouched. No case gave another reason, a wrong sort of the D, or a loop that did not settle.
(The published version said that A gets a result at 1.2 %: that run landed on a lucky phase of the noise.)

These counts hold for the relay amplitude the test sets: T15c sizes `D0` to about 2.15 `h` x pi `Ku` / 4 (A at
1.0 % noise: 33.9 %). The tuner does not size it itself. With the loop's own `D0` of 10 % (offline, rule 3, the same
8 start values): A ends in reason 10 ("swing under twice the hysteresis") at every level from 0.6 to 1.4 %, 8 of 8;
B gives 8 of 8 results up to 1.0 %, 4 of 8 at 1.2 % (the other 4 reason 10) and reason 10 at 1.4 %. So with 1.2 %
noise a user gets reason 10, reason 3 or a result, depending on `D0` and the phase of the noise. Every one of those
outcomes leaves the tuning untouched.

**With noise the proposal is shifted to the calm side** against the noise-free one (T15), as measured on both
benches: A (noise-free `Kp` 3.045, `Ti` 105.2 s, `Td` 7.59 s) with noise 0.6 to 1.2 %: `Kp` 10 to 16 % lower, `Ti`
and `Td` 7 to 14 % longer; B (noise-free `Kp` 1.199, `Ti` 43.6 s, `Td` 3.14 s) with noise 0.6 to 1.0 %: `Kp` 15 to
23 % lower, `Ti` and `Td` 18 to 31 % longer. Within one noise level the proposals scatter by up to 6 % (A) and 7 %
(B) over the 8 start values; all of them settle. Cause: the hysteresis of 3 x the noise. The tuner sets its hysteresis to 3 x the measured
noise, and the test sizes the relay amplitude to match. Runs without noise, offline, one each, separate the two:

- With the hysteresis of 1.0 % noise (`h` 3.0 %) the shift comes back, and it shrinks as the amplitude grows. A:
  `d` 28 % `Kp` 2.628 (-14 %), `d` 33.9 % `Kp` 2.738 (-10 %, `Ti` 123.2 s, `Td` 8.89 s), `d` 45 % `Kp` 2.892 (-5 %).
  B: `d` 13.4 % `Kp` 1.003 (-16 %, `Ti` 56.3 s, `Td` 4.06 s).
- With the normal hysteresis (`h` 0.5 %) the larger amplitude alone moves the proposal the other way. A: `d` 10 %
  `Kp` 3.045 (the noise-free result), `d` 33.9 % `Kp` 3.485 (+14 %, `Ti` 88.9 s), `d` 60 % `Kp` 3.563 (+17 %). B:
  `d` 13.4 % `Kp` 1.221 (+2 %).

A relay with hysteresis switches where the phase is short of -180 degrees, so `Ku` reads low and `Tu` long; the
larger amplitude takes part of that back. The tuner's 10 % (below) is the agreement between the cycles of one run, not
an accuracy against the noise-free result.

**`LibPid` is the device library's block (`examples/devlib`), and that repairs a fault of the version before.**
With `Td` 0 the published block and this one give the same output. With `Td` above 0 they differ near a start into
Auto: beside the plain PID law (the D starting from 0 on the way to Auto), the published block was up to 30.3 points
off for 68 s (`Td` 10 s, 2 s in Man, `Kp` 2, `Ti` 30 s, a lag of 20 s with a dead time of 3 s), and 2.8 points off
for 227 s on a slow loop; this block is 0.000 off in every case (a reader's model, ported from the sources, not a
test of this folder). A user with `Td` above 0 sees another start into Auto than with the published version.

**Repaired in this version: every call of `LibPid` now sets every input pin**, its simulation input `Sim`
included (and `SpExt`, `SafeOut`, `DevLim`, `DevDly`; in `LibTune` `TSet` and `Band`). The version before left them
unset. That was not reachable as delivered: the example sets no OPC UA visibility, and the pages reach only page
variables. With OPC UA visibility "All", one write of `Sim` TRUE would have stayed until the next download, and the
controller would have closed on a simulated loop-back of its own output. Offline test (`devlib/pinwrite.py`), every
BOOL input of every block written once with the opposite value: before 3 of 48 stayed (`Sim` of the three loops),
now 48 of 48 are back after one call.

**Unit conversion, one worked number** (the district heating hot water loop, T13): the relay measures the
ultimate gain `Ku` 7.02 % output per % of span and the ultimate period `Tu` 13.27 s. Calm PI: `Kp` = 7.02 / 3.2 =
2.193 % per % of span, `Ti` = 2.2 x 13.27 = 29.2 s. The example's PI takes a proportional band in K over a span of
100 K: band = span / `Kp` = 100 / 2.193 = **45.6 K** (was 60 K); `Ti` stays seconds: **29.2 s** (was 15 s).
On `LibPid` no conversion is needed: its `Kp` is already % output per % of span. `LibPid` keeps its integral in an
LREAL (2026-12-26, as the device library: in a REAL, `Kp` 1, `Ti` 900 s near 60 % stops for errors below 0.017 % at
this program's 100 ms cycle and 1.7 % at 1 ms; test `../devlib/f32check.py`, measured at 1 ms). `TuneCore` sums its
time since Start (`RunT`, against `TMax`, and the switch times that give `Tu`) and the time in a step in LREAL: a REAL
sum reaches `TMax` 1800 s after 1828 s at a 1 ms cycle (`timecheck.py`, 1 ms: 1800.001 s). The trend's point timer
starts again at every point (below 32 s) and stays REAL.

Writes inside a call (2026-12-26): `LibTune` and `TuneBindPb` read their in-outs (the PID's tuning, `Cmd`, `Rule`)
once at the start into `io<pin>` and write back at the end only what they changed and no client wrote meanwhile;
`MAIN` reads each pop-up value (`Q<loop>_KP100`, `_TI1`, `_TD1`, `_RULEW`, `_CMD`) once into `zW` and clears a
command only when it still holds the value read; `WARP` once into `zWarp`. `midcheck.py` fails on the sources
before (LibTune: `Kp` 14, `Ti` 16, `Td` 14, `Cmd` 10, `Rule` 6 places).

**Not tested:** a real valve (dead band, stiction, a non-linear characteristic), integrating processes (level,
some pressures), a noisy fast flow loop, two coupled loops tuned together (the group lock prevents it),
a real I/O card, users and roles (the page has no login on the test controller, so "who applied" is not
recorded). In the code but driven by no test: abort reasons 6 (held), 7 (not repeatable), 8 (not steady),
9 (output limit at the end of Settle); refusals 11 (not Auto), 12 (PV bad), 15 (held); rule 3 with its `Td` applied
and closed on models A and B (T15 only checks that the D stays there and the loop settles); a proposal clamped to its limits (`Clamp`). Stage 3 (the tuner on the two loops of `dh-ex2`) wires the interlock input `Ilk := FALSE`: the hot
water alarm of the district heating example does not stop a test. All runs are on plant models; the district
heating loops got a dead time added for the test (below).

**Known:** the district heating PI (`FB_PI` of `dh-ex2`, the skill's district heating example) is **not held** during the test: it has no tracking input
and its blocks stay unchanged, so it integrates on and its output jumps 1.4 % (hot water) / 2.8 % (heating) at the
hand-back, on both benches. The model loops with `LibPid` are held and do not jump. Controller pictures
3 and 7 show the page before two wording fixes made after them (the pictures were not taken again in the later
controller runs): the start question now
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
| `FB_FOPDT` | `src/FB_FOPDT` | the test plant: first order plus dead time, noise, load, stuck valve, gain factor, a new start value for its noise generator (`SeedSet`) |
| `gen.py`, `loops.json` | | model loops A, B, R: one entry per loop, then `python3 gen.py` |
| `dh/gen_dh.py`, `dh/loops.json` | | stage 3: dh-ex2 copied byte for byte plus two tuners bound by name |
| `hmi.py` | | plant page with the info button per loop, one pop-up page per loop (layout 3 of `img/popup-versions.png`), the log |
| `tests.py`, `tests_dh.py` | | T1..T12 on the model loops, T13a / T13 / T14 on the district heating loops |
| `tests_g.py` | | G1..G17: faults found in other builds of such a tuner, one test each |
| `replot.py`, `plot.py` | | the T6 and T13 pictures from the stored traces |
| `offline/stsim.py` | | runs the program's own ST on the workstation, one call = one 100 ms task cycle (REAL and LREAL both 64 bit here) |
| `bench.py`, `px.py` | | the same tests against the controller over its REST interface |

What a page client can write: every page variable of a loop (`<loop>_...`), and `WARP`. The operator's values are the
mode, the set value, the manual output, the tuning and the tuner's rule, command, time limit and relay amplitude.
The **test inputs of the plant model** (`FB_FOPDT`) are `<loop>_GAINF`, `_STUCK`, `_NOISEA`, `_LOAD` and `_SEEDSET`
(a value above 0 restarts the model's noise generator from it; read once per call, set back to 0 once taken). Two
more test inputs reach the tuner's own pins: `_PVBAD` (the PV bad) and `_ILK` (the output interlocked elsewhere). The
recorders (`_REC`, `_SEQ`, `_J0`, `_JB`, ...) only record. A real plant drops the model and its test inputs, and wires `_PVBAD` and `_ILK` to real signals.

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
   is discarded; a result needs the last 3 periods and amplitudes within 10 % of their mean (at least 4 cycles; that
   is the agreement between cycles of one run, not an accuracy against the process: with noise the result is
   shifted, see the dead-time rule above),
   and **`a >= 2 h`**: below that the swing is hardly wider than the hysteresis, the root in the formula is noise
   and there is no dead time to measure (reason 10). Not repeatable after 10 cycles -> reason 7.
   `Ku` = 4 `Dz` / (pi sqrt(`a`^2 - `Hz`^2)), `Tu` = mean period.
4. **Result** (step 4): output handed back at `Out0` in one cycle (the PID tracks it, so it takes over without a
   jump), proposal by the selected rule, clamped to `KpMin..KpMax`, `TiMin..TiMax` and flagged:
   calm PI (Tyreus-Luyben) `Ku`/3.2, 2.2 `Tu`; fast PI (Ziegler-Nichols) 0.45 `Ku`, `Tu`/1.2; PID (Tyreus-Luyben)
   `Ku`/2.2, 2.2 `Tu`, `Tu`/6.3, but `Td` 0 where the PV turns later than 0.34 `Tu` after a relay switch (a long
   dead time: a D part would make the loop unstable; flagged `NoTd`, shown on the page). The rule can be
   changed in step 4: the proposal follows at once.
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
Control 2000, firmware 2026.6.1, task 100 ms, values over the page's REST interface, time-warp 10 for the model loops
(T1..T12, T15*, G1..G17; the district heating program has no time-warp). Every file in `results/sim` and
`results/rest` names its bench, its build and the fingerprints of what ran: on the controller `SRCID` / `LIBID` as
the running program reports them (written into the project at build time), offline the fingerprint of the sources
the simulator loaded. Model loops: sources `d0992ce6847e`, blocks `99858b2615e1`; the dead-time build
(`PIDTUNE_DT=1`, T15*): sources `669fe7e3b0eb`, the same blocks. Controller builds: `PIDTUNE_205841` (T1..T3,
T7..T12, G1..G8, G10, G11, G13, G16), `PIDTUNE_020121` (the same sources, built again: T4..T6 and G9 after the two
test repairs below; G12, G14, G15, G17 recorded NOT RUN), `PIDTUNE_214607` (T15, T15a, T15b, T15c), `DHTUNE_021518`
(T13a, T13, T14). 2026-12-31, the device library's `LibPid` with the start of three values, the final pause rule and no wait after
a fault (sources `79c1f32353be`, blocks `99599c78f92d`): T1..T12 pass offline and on `PIDTUNE_034309`; the other
tests keep the builds above. (Earlier builds had the first pause rule, `PIDTUNE_124954`, the wait after a fault,
`PIDTUNE_202321`, and the same code with older comments, `PIDTUNE_223003`, whose records named no controller: the
variable was not set, and a controller run now refuses to start without it. Their records are replaced.) Numbers in the result files are kept to 7
significant digits.

DevLib 2.0.0 (the common form of 2026-12-31, as repaired): `LibPid` as in `../devlib` 2.0.0, build `PIDTUNE_005608`
(2027-01-01 00:59 to 01:21, sources `7ff5aca19661`, blocks `9ff787d45e2d` as the controller reports them, the same as
the tree). Every `LibPid` call of this example gets `TS := DTS`, so the block counts that step as given. T1..T12 pass
in one run, 12 of 12, on the virtual controller named in each record; records in `results/2.0.0/`
(`PIDTUNE_RES=results/2.0.0`) with the run log `tests.log`. The `commit` field of a record names a commit of the author's working repository, not of this one;
the build is named by its `sources` and `library` fingerprints. The 2.0.0 records carry three values there, as
that head moved during the run; their fingerprints are one build. The records in `results/rest` stay those of the builds above.

Two faults of the test scripts, found on the controller and repaired; their failed records are kept beside the
new ones:

- `results/rest/T6-PIDTUNE_205841-fail.json`: T6 settled in 119.0 s against its limit of 6 `Tu` = 118.8 s
  (offline 113.0 s; the controller run before this version 116.2 s; the same tuning to 4 digits). The recorder's
  clock started with one write and the set value step came in a second one; on the controller the time between
  them (the poll and the REST round trip, at time-warp 10) was counted as settling. Now both go in one write. T6
  measures the gap in its own record (the recorder clock at the first read that shows the step): on the controller
  2.0 / 5.0 / 5.0 s the old way, 1.0 s now (one read at time-warp 10); offline 0.3 s and 0.1 s.
- `results/rest/G9-PIDTUNE_205841-fail.json`: G9 read the step before its start had landed and took the idle
  step 0 as the end. Now it waits until the start is recorded, as the other tests do.

| Test | Offline | Controller | Limits | Controller build |
|---|---|---|---|---|
| T1 model A | `Ku` 6.70, `Tu` 47.8 s, `a` 1.97 %, PV 48.0..52.0 %, 234 s | same to 3 digits | 5.5..11, 36..56 s, +- 5 %, 10 min | PIDTUNE_205841 |
| T2 model B | `Ku` 2.64, `Tu` 19.8 s, `a` 4.85 % | same to 3 digits | 1.9..3.8, 17..27 s | PIDTUNE_205841 |
| T3 no jump | output moves by `d` only, back at `Out0` within 0.0 %, values untouched | same | 1 % | PIDTUNE_205841 |
| T4 calm PI on A, 10 % step | overshoot 0 %, in the band at 202.5 s | 0 %, 202.6 s | <= 5 %, 6 `Tu` = 286.8 s | PIDTUNE_020121 |
| T5 fast PI on A | overshoot 16.7 %, 80.7 s | 16.7 %, 80.5 s | <= 25 %, 3 `Tu` = 143.4 s | PIDTUNE_020121 |
| T6 model B before / after | overshoot 22.9 % -> 0.0 %, in the band at 112.8 s | 22.8 % -> 0.0 %, 112.4 s | <= 5 % after, 6 `Tu` = 118.8 s | PIDTUNE_020121 |
| T7 gain x 5 / x 8 | x 5: largest error 8.16 %, Result, `Ku` 1.57; x 8: reason 3, 0 s after the crossing | x 5: 8.14 %, `Ku` 1.57; x 8: reason 3, 0 s | guard 10 %, within 1 s | PIDTUNE_205841 |
| T8 gain 0 | reason 4 at `TMax` (set to 240 s for the test) | same (`RunT` 240.0 s) | | PIDTUNE_205841 |
| T9 Abort; Man in mid-test | reason 1, back at `Out0`; reason 5, the manual output stands | same | | PIDTUNE_205841 |
| T10 PV bad | reason 2, the PID's bad-value action rules | same | | PIDTUNE_205841 |
| T11 noise +- 0.3 % | noise 0.30, `h` 0.90, shortest half cycle 25.1 s, `Ku` 6.09, `Tu` 51.4 s | 0.32, 0.96, 26.2 s, 5.59, 54.5 s | T1 limits widened by a quarter | PIDTUNE_205841 |
| T12 limits, reverse, Undo, restart, `a` < 2 `h` | all pass | all pass | | PIDTUNE_205841 |
| T15 dead-time rule, noise 0: rule 3 on dead time 1, 2, 3, 4, 6, 10 x the lag (5 s), A, B | turn 5.2, 10.1, 15.1, 20.1, 30.1, 50.1 s (0.32..0.46 `Tu`); A 11.7 s, B 5.2 s (0.25 `Tu`); `Td` 0 on 2..10 x, kept on 1 x, A, B; all settle, overshoot 0 % | same to 3 digits | turn 0.95..1.15 x the dead time, `Td` 0 exactly above 0.34 `Tu`, last / second window < 0.5, end inside +- 1 % | PIDTUNE_214607 |
| T15b the same with noise +- 0.6 % | turn within 0.6 s of the dead time (A 13.2 s, B 5.9 s), 0.31..0.46 `Tu`, sorted as at noise 0; all settle (end inside +- 0.8 %) | turn within 0.5 s (A 13.3 s, B 5.8 s), sorted the same; all settle (end inside +- 0.8 %) | as T15, end band + noise | PIDTUNE_214607 |
| T15c A and B, noise 0.6 / 0.8 / 1.0 / 1.2 / 1.4 %, 8 start values of the noise generator each | results of 8: A 8 / 8 / 8 / 2 / 0, B 8 / 8 / 8 / 0 / 0; every other case reason 3; every result sorted as at noise 0 (turn A 12.2..13.9 s, B 5.8..6.5 s) and settled (end inside +- 1.3 %) | A 8 / 8 / 8 / 5 / 0, B 8 / 8 / 8 / 0 / 0; every other case reason 3; turn A 12.2..13.7 s, B 5.9..6.8 s; settled (end inside +- 1.3 %) | per case: a result that sorts and settles, or reason 3; nothing else | PIDTUNE_214607 |
| T15a calm PI on 4, 6, 10 x | settles, ratio 0.064..0.066 | 0.065..0.066 | as T15 | PIDTUNE_214607 |

T11 differs between the benches by more than the others (`Ku` 6.09 / 5.59): its noise runs through the model's
generator from the program's start, so the two benches see another stretch of the noise. Both are inside the
limits.

The settle times of T4, T5 and T6 stand beside their limits as they are. T6 has the thinnest margin: 112.4 s on
the controller and 112.8 s offline against 118.8 s, about 5 %. That is not a comfortable margin: a slower poll of
the test bench, a noisier loop or a set value step from a less settled start could fail T6 without a fault in
the tuner (offline, a start 0.05 to 0.2 % away from the set value moved the settle time between 112.3 and 115.3 s).

T6 trend: `img/T6-before-after-rest.png` (controller), `img/T6-before-after-sim.png` (offline). The T6 and T13
pictures are drawn from the traces stored in the result files (`python3 replot.py`): every panel starts at the
moment the set value step is written (the set value before it at t = 0), in the unit of the loop.

**Apply only in Result.** Up to `b6a05a2` the bindings `LibTune` and `TuneBindPb`
accepted Apply whenever a result was valid and no test ran: also in Idle and after an abort. A second Apply then
stored the applied values as the old ones and Undo lost the original tuning (the page showed the button only in
Result; the block did not enforce it). Now Apply needs step 4. T12 has three new checks (Apply after an abort
changes nothing; a second Apply in Idle is refused and Undo still holds the original `Kp` 2.0 / `Ti` 120 s; Undo
after a restart). T12 checks this, offline and on the controller (`PIDTUNE_205841`, built from the sources
`d0992ce6847e` of this version).

What some tests prove less than they look:
- T1 limits `Ku` 5.5..11, `Tu` 36..56 s: wide on purpose. They hold both the exact ultimate values of model A
  (10.1 / 37.6 s) and what a relay with hysteresis reads (lower `Ku`, longer `Tu`: 6.70 / 47.8 s).
- T12 "restart keeps ...": offline the simulator copies the `VAR RETAIN` variables over the restart itself; only
  the controller run is a real test of retention.
- The restart of T12 and G8 on the controller (found 2027-01-01, by reading the records): `bench.py` `restart()`
  checks only the return code of `pxe.sh warmstart`, and the records `results/2.0.0/T12.json` (`PIDTUNE_005608`),
  `results/rest/T12.json` (`PIDTUNE_034309`) and `results/rest/G8.json` (`PIDTUNE_205841`) carry no controller
  clock. Whether the program was restarted cannot be told from them: not shown void, not shown either. The same
  command did not take in runs of the device library (the program ran on and the command returned 0; `../devlib`,
  "Known fault of the records: A4D's warm start"). In T12 the 15 checks "restart keeps ..." need the restart, and so
  does the claim "Undo after a restart" of the three Undo checks after it (they pass without one as well); the
  other 18 checks come before the restart and do not need it. In G8 both checks (Kp and Ti after the restart) need
  it. This example was not run again for 2.0.0 after the device library's restart proof was added.
  **Since 2027-01-01 the restart proves itself:** `restart()` sets MAIN's `WARP` (a plain VAR, not retained, initial
  value 1) to the time-warp before the warm start and needs 1 after it, else the test ends in error under that name;
  the record keeps `WARP` and the model clock `CLK` before and after. T12 and G8 run again on build `PIDTUNE_070434`
  (the same sources `7ff5aca19661`, blocks `9ff787d45e2d`, the virtual controller named in each record), both pass
  with the restart shown: T12 `WARP` 10 before, 1 after, `CLK` 3305.2 s before, 18.9 s after; G8 `WARP` 10 / 1,
  `CLK` 528.9 s / 18.7 s (`results/2.0.0/T12.json`, `results/2.0.0/G8.json`, log `results/2.0.0/restart-proof.log`).
  The offline bench proves its restart the same way (`bench.py` Sim).
- T12 "`a` < 2 `h`" and T13a: `AMP` in their result data is the last valid result's (TuneCore writes `Amp` only
  with a result); the rejected swing is not exposed, so T13a shows reason 10 and no number for the swing.

### Stage 3: the district heating example (dh-ex2)

`dh/gen_dh.py` copies every block of `examples/dh-ex2` byte for byte (and checks it) and adds the binding to the
copy of its program `DH_EX2` only: a tuner call per loop before the outputs, and the output line of each loop made a
selector (`TV1_OUT := TV1;` -> the tuner's value while it drives). Both loops are in one plant group.

**The copy carries dh-ex2's known faults** (see `../dh-ex2/README.md`): a temperature that is no number (NaN) is taken
as good (range checks with `<` / `>`, FALSE for a NaN): one NaN outdoor call made the filtered outdoor value NaN for
good, the heating set value 58 degC, TV2 46.8 % instead of 23.6 % (offline, found by reading); the outdoor filter
(900 s) starts from one sample (a first reading 30 K wrong: the set value 10.6 K off after 15 min); one call of a P2
trip empties the heating integral (TV2 22 points off, more than 1 point for 141 s). Repaired in dh-ex2's next version.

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
| | | controller | 6.46, 43.4 s | band 49.5 K, Ti 95.6 s | 2.8 % | overshoot 0 % / 0 % |

The controller ran the dh program in real time (build `DHTUNE_021518`, sources `e126c6fcedb6`; no time-warp: test
time TC1 88 s, TC2 219 s). The hot water loop
is the faster one, as expected. "Stable" is judged as inside +- 1 K for the second half of the hold: the PI has a
dead zone of 0.5 K, so +- 0.5 K would fail on the example's own tuning. Trends: `img/T13-dh-sim.png` (offline),
`img/T13-dh-rest.png` (controller). T13a on the controller: both loops reason 10, as offline.

T14: with tuner T1 in Relay a second start on T1 is refused (17), a start on T2 is refused (16, same group), T2's
actuator and temperature stay still, its tuning is untouched.

### Faults found in other builds (G1..G17)

A reader found seventeen faults in finished builds of this tuner on other platforms. Each has a test in
`tests_g.py` (loop A, offline bench; G12, G14, G15, G17 write values the REST interface refuses, or block memory, so
they stay offline on the controller bench too). On the blocks as published first, twelve were present:
G1, G2, G3, G4, G5, G9, G10, G12, G13, G14, G16, G17 (`results/sim/asis/`, offline). Those as-is records were
made on the blocks as first published, from a working tree with changes that were not recorded; they name only a
commit, carry no fingerprint of the sources or the blocks, and that state was not rebuilt. Repaired, all seventeen
pass offline.
On the controller (`PIDTUNE_205841`, G9 on `PIDTUNE_020121`) thirteen pass: G1..G11, G13, G16. G12, G14, G15 and
G17 are offline only, recorded NOT RUN on the controller: G12 writes numbers that are no number (NaN, infinity),
which the REST interface refuses (TypeMismatch), and G14, G15, G17 write block memory, which REST cannot reach at
all. That refusal was seen on REST only: whether OPC UA or the page server would carry a NaN or reach those
memories was not tried.

| # | Was | Now |
|---|---|---|
| G1 | output limit narrowed in the relay: the test went on, output 5 % past the new limit | limits checked every cycle: the test ends (no result), never past the limit |
| G2 | PV bad in the relay, PID on "hold": it held the relay's level | handed back at `Out0` in the same cycle: the PID holds the output from before the test |
| G3 | a refused start threw the waiting result away | a refusal keeps the step it came from: the result still waits and can be applied |
| G4 | "a test already runs" (17) stayed on the finished result | cleared at the end of the test |
| G5 | Abort + Man + a manual output in one cycle: the output went back to `Out0` | the manual output stands (also a `LibPid` change: entering Man no longer copies the output over `OpOut`, `../devlib/guardcheck.py` M1) |
| G9 | noise above the guard: the relay started and moved the valve | refused at the end of Settle, before the valve moves (19) |
| G10 | `Good` showed cycles that did not agree | counts only cycles that agree |
| G12 | NaN in `Kp`, `Ti`, a limit, `D0` or the PV: output NaN for good, or a test without end | settings and limits that are no number refuse the start or end the test (18); `LibPid` throws away memory that is no number |
| G13 | span or direction changed while a result waits: Apply wrote the old gain | Apply refused (21) |
| G14 | NaN, infinity or 1E-30 in the kept old tuning: Undo wrote it | Undo refused (22): `Ti` must be exactly 0 (no I) or 0.1 s and more |
| G16 | one pop-up selection for every browser | one pop-up page per loop (above) |
| G17 | NaN / infinity / 3E38 written into tuner or PID memory: output NaN, a test ended only by its time-out | memory thrown away; a running test ends with its own code (20) and hands the loop back |

Not present on the blocks as published first: G6, G7, G8, G11, G15 (tests kept). The page shows the new codes 18..22 in the pop-up and in the log.

## The page (layout 3 of the three in `img/popup-versions.png`)

Plant page: one card per loop with valve, sensor, controller bubble, the teal **i** button and a `TUNE` marker
while its tuner runs; the tuner log below (start, result, abort with reason, apply, undo, refused), with the
controller clock, which is UTC. The **i** button loads the loop's own pop-up page (`TunerA`, `TunerB`, ...; the
same drawing for every loop): the program copies loop A's values into `QA_*` page variables each cycle and writes
edits back, commands go through `QA_CMD`; Close loads the plant page again. Which page a browser shows is its own,
so two browsers on two loops each see their loop (G16; until 2026-12-26 one pop-up for all loops was chosen by one
controller variable, and a second browser switched the first one's pop-up). Left the values and the tuner, right the trend of the test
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
    python3 tests_g.py all                                 # offline, G1..G17
    python3 replot.py                                      # T6 / T13 pictures from the stored traces
    python3 hmi_preview.py 3                               # page pictures without a controller
    # on the controller, from the skill root:
    PLC_HOST=<address> python3 examples/pidtune/gen.py
    scripts/pxe.sh build examples/pidtune
    PLC_HOST=<address> scripts/pxe.sh open examples/pidtune/PIDTUNE.plcnx2
    PLC_HOST=<address> scripts/pxe.sh write
    cd examples/pidtune && PIDTUNE_BENCH=rest PXC_URL=https://<controller> PIDTUNE_WARP=10 \
        PIDTUNE_CONTROLLER="<model, firmware>" PIDTUNE_BUILD=<project name> python3 tests.py stage1
