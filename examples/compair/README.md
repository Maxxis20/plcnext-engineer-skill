# Compressed air station on PLCnext: three compressors under one master, dryers, leak and energy monitoring

A compressed air station with three oil-injected screw compressors: C1 (fixed speed, 85 l/s), C2 (fixed speed,
165 l/s) and C3 (variable speed, 32.5..130 l/s). One master control holds the station pressure in one narrow band:
C3 trims, C1 and C2 are base load, and the combination of machines is chosen from the demand. Behind the
compressors: a wet receiver, two refrigerant dryers on duty / standby, filters, a dry receiver, a flow meter, the
main and three halls with zone valves. On top: leak measurement outside production, a hall-by-hall leak test,
energy figures, and a second copy of the plant under a plain pressure-band cascade for comparison.

The compressor is one function block type, instantiated from a data file; adding a machine is one entry and a
regenerate. A plant model in function blocks lets everything run on a virtual controller without I/O, with a
time-warp up to x600. Operator pages with one shared compressor faceplate; scripted tests with result files.

Pressures are gauge in kPa (100 kPa = 1 bar). Air flows are free air delivery (FAD) in l/s; 1 m3/min = 16.67 l/s.
Figures marked "rule of thumb" in the data files are typical values, not a maker's data.

"The task" in this example's files (README, tests, result files, block headers) means the full prompt in
`PROMPT.md`: the requirements and pass limits the example was built and tested against.

**Library version: the device library 2.1.0.** `LibAnalog`, `LibMotor`, `LibPid`, `LibTotal` and `LibValve` are byte
copies of `examples/devlib/src` at 2.1.0 (before: this example's own older copy of 1.x). Every call of a library block
gives `TS := DTS`, the model time of the time warp, so the blocks count the step they are given, never the measured
one; the pins are those of 1.x (`../devlib/pinwrite.py src`: 375 BOOL pins of 13 block types written once with the
opposite value, each back after one call).

**Repaired in this version (known faults of the version before):**
- **The two energy counters inside the compressor block were not fully set by the program in every call**: the
  calls of `LibTotal` in `FB_COMP` left `FlowBad` and `Sim` unset, so with OPC UA visibility "All" one write to such a
  pin stayed until the next download. `FB_COMP` now sets both in every call (the offline test above).
- **The controller's start took ONE measured value**: in every call that started the PID part (the first call after
  a start, Manual to Auto, the end of tracking, a bad value good again) the integral was set from the error of that
  one call. The blocks of 2.1.0 start from the middle one of three good values, and a held output is the middle one
  of the last three (`devlib/README.md`). Offline, the pressure controller of this station alone (`startrow.py`:
  Kp 15, Ti 20 s, output 25..100 %, the output in Manual at 60 %, the PV standing at the set value 630 kPa; Manual to
  Cascade with the PV 30 kPa wrong in that one call, both signs; the output's largest distance from a twin with the
  right PV over 60 s, limit 1 point): on the version before 40.00 and 35.00 points (`results/startrow-1.x.txt`), on
  2.1.0 0.00 for both (`results/startrow.txt`).

**Known fault in this version: the trim compressor's "loaded" feedback switches the pressure controller to
tracking on its own.** `FB_MASTER` sets `TrkOn := NOT Loaded` of the trim machine, so a Loaded signal that is wrong
for one sample takes the controller's integral to the minimum speed. Offline, beside the same station without the
wrong sample (demand fixed, production set value; lab runs on the library blocks of the version before, 1.x, no record shipped; not measured again on 2.1.0): at 50 l/s (trim at 64.5 %) one call of 0.1 s with Loaded FALSE
put the trim output 39.5 points low and kept it more than 1 point off for 583 s, the pressure up to 9 kPa off;
2 s and 10 s gave the same (594 s at 10 s). At 190 l/s (trim at 45.2 %): 20.2 points, 496 to 506 s, 4.4 to 5.0 kPa.
The machines ran in the same combination as without the wrong sample. The repair, in a later version: Loaded must be gone for a time
before the controller tracks; the drive's own fault and the interlocks still act at once. A Loaded that is really
gone then lets the controller integrate on an unloaded machine for that time (calculated, not run: Kp 15 and Ti 20 s
of this station give 0.75 % per second for each 1 % of pressure error, at most to the output limit), so the trim
can start from above its minimum speed when it loads again.

## Status

On a Virtual PLCnext Control 2000 (x86, base project `VPLC2000X86-2026.0`, firmware 2026.6.1), PLCnext Engineer
2026.6, 2026-12-11.

Each result file names the build it ran on. The sources changed between builds; a test was rerun when a change
touched what it checks:

- `COMPAIR_134536`: T1..T5 (the single compressor) and T14.
- `COMPAIR_141526`: T12, T13, T15, T16, T18.
- `COMPAIR_212434`: T6..T9, T17, T19, after the master's selection changes (see "Master control"); T6..T9 were
  rerun on it because they test the selection.
- `COMPAIR_224444`: the four-machine build, T11.
- `COMPAIR_232228`: the sources as they are here, three machines: T10, and the pictures. It differs from `212434`
  by the near-duplicate rule (see "Adding a machine"), which leaves nothing out with three machines, and by three
  page corrections seen live (trail colours against the set value, wider step counters, no leak reference before
  two weeks).

**Runs on DevLib 2.1.0** (2027-01-01, a Virtual PLCnext Control 2000, firmware 2026.6.0, records in
`results/2.1.0/`): the blocks `LibAnalog`, `LibMotor`, `LibPid`, `LibTotal` and `LibValve` are byte copies of
`../devlib/src` at 2.1.0, sources `d00b69f2762f`, blocks `1f3e72cc8baf`. Build `COMPAIR_151417` (three machines):
T1..T10, T12..T19 in one run (`suite-run1.log`); build `COMPAIR_164517` (`gen.py compressors-4.json`): T11. Against
the expectation committed before the run (`results/2.1.0/suite-expect.txt`): the same verdicts as the records
before, with ONE exception, T16.
- T13, T14 and T19 fail for the reasons below, with their numbers of before: T13 back in the band after 225.8 s
  (224.2 before) against 180 s; T14 dew point peak 13.8 and 5.7 degC at 15 min (13.7, 5.7); T19 6.79 kW per m3/min against the baseline's 6.88, about 1.3 % better (the same).
- **T16 failed in that run** (`T16-run1-fail.json`): the dp read 30.1 kPa against 40 +- 3, the warning off. The
  alarm had been TRUE for the 120 s in which the dp read 40.0; 3 s before the read the master changed its row
  (delivery 282.5 -> 197.5 l/s) and the dp, which goes with the square of the delivery, fell with it. What took the
  master there: T16 began one model second after T15, with the 393 l/s of T15 still flowing (in the run of
  `COMPAIR_141526` 314 model s lay between them and 199 l/s flowed); T16 sets 250 l/s, the master's estimate rides
  the flow down, the row goes up to three machines (`M_Comb` 7) for 250 l/s, PT01 rises to 662 kPa (inside the band
  650 +- 20), and the row comes back by the master's down rule (below the lower row's top minus its margin for
  120 s), not by a limit of the band. The test was at fault: one read at a fixed time across a row change.
- The library is out of that path, shown offline: `offline/suite.py` runs `tests.py` unchanged on the ST runner
  (`../pumpstn/offline/stsim.py`, a model clock in place of the wall clock). It makes what the controller made:
  T15 then T16 on a fresh program go up to row 7, fall at the read, T16 fails (31.9 kPa). With the same master and
  test code, the published DevLib 2.0.0 blocks and the 2.1.0 blocks give equal logs call for call
  (`results/2.1.0/offline/before-repair/`, with a note). The run of `COMPAIR_141526` cannot tell: its master was the
  one before the selection changes, and its sources are not kept.
- **The repair:** T16 reads only after 120 s in which the delivery held within 2 %; otherwise it sets the fouling
  again from the measured dp and waits 120 s again (at most three times). `offline/t16rows.py`
  (`results/2.1.0/offline/t16rows.txt`): the 2.0.0 and 2.1.0 blocks equal call for call with the repaired test,
  T16 passes on the path with the row change, and fails with the warning limit at 45 kPa (no warning at 40). On
  the controller (`T15-T16-run2.log`) T15 and the repaired T16 pass; T16 met the same row change and set the
  fouling again twice. T15's record in `results/2.1.0/` is that of this second run (the first run's record was
  written over; its PASS is in `suite-run1.log`).
- The published T16 has the same single read: it can fail the same way, by the time between the tests.

Written by `results_table.py` from `results/2.1.0/T*.json`: 19 of 19 tests have a result file, 16 pass.

| Test | Build | Result | Checks | WARP | Model time | Wall time | Failed checks |
|---|---|---|---|---|---|---|---|
| T1 | `COMPAIR_151417` | **PASS** | 8 / 8 | 60, 1, 120, 2, 5, 10 | 37 min | 86 s |  |
| T2 | `COMPAIR_151417` | **PASS** | 3 / 3 | 120, 20, 5 | 298 s | 29 s |  |
| T3 | `COMPAIR_151417` | **PASS** | 8 / 8 | 120, 20, 60, 10, 5 | 2.0 h | 80 s |  |
| T4 | `COMPAIR_151417` | **PASS** | 8 / 8 | 120, 10, 1, 60 | 14 min | 57 s |  |
| T5 | `COMPAIR_151417` | **PASS** | 9 / 9 | 120, 10, 1 | 269 s | 29 s |  |
| T6 | `COMPAIR_151417` | **PASS** | 3 / 3 | 20 | 1.1 h | 200 s |  |
| T7 | `COMPAIR_151417` | **PASS** | 18 / 18 | 10, 5 | 48 min | 471 s |  |
| T8 | `COMPAIR_151417` | **PASS** | 6 / 6 | 10, 60 | 1.7 h | 121 s |  |
| T9 | `COMPAIR_151417` | **PASS** | 3 / 3 | 10 | 1.2 h | 423 s |  |
| T10 | `COMPAIR_151417` | **PASS** | 6 / 6 | 10, 5, 1 | 11 min | 100 s |  |
| T11 | `COMPAIR_164517` | **PASS** | 3 / 3 | 60, 1, 10, 600 | 24.7 h | 218 s |  |
| T12 | `COMPAIR_151417` | **PASS** | 8 / 8 | 20, 1, 5 | 2.1 h | 378 s |  |
| T13 | `COMPAIR_151417` | **FAIL** | 8 / 9 | 60, 1, 10, 5, 2 | 25 min | 253 s | in the band within 3 min |
| T14 | `COMPAIR_151417` | **FAIL** | 5 / 7 | 60, 1, 10, 20 | 52 min | 170 s | peak <= +10 (task); <= +5 within 15 min (task) |
| T15 | `COMPAIR_151417` | **PASS** | 10 / 10 | 60, 1, 20 | 53 min | 81 s |  |
| T16 | `COMPAIR_151417` | **PASS** | 4 / 4 | 10, 5, 1 | 552 s | 100 s |  |
| T17 | `COMPAIR_151417` | **PASS** | 3 / 3 | 600 | 14.0 d | 34 min |  |
| T18 | `COMPAIR_151417` | **PASS** | 8 / 8 | 5, 20, 1 | 39 min | 123 s |  |
| T19 | `COMPAIR_151417` | **FAIL** | 0 / 1 | 60, 300, 20, 1 | 24.0 h | 324 s | master at least 3 % better |

T12 and T13 also involve the master and ran on the build before its selection changes; the changes touch the
choice of row on the demand, not the set value, the interlock or the power return those tests check.

<!-- status:start -->
**19 of 19 tests run, 16 pass, 3 fail** (T13: one check, T14: two checks, T19: one check; reasons under "Tests").
<!-- status:end -->

All pictures are the controller's own operator page in a browser, from build `COMPAIR_232228` after 15 model
days at x600 (so the leak page has weeks and hall tests to show).

**Overview, mid-shift** (Tuesday 09:02): C2 and C3 loaded at 233 l/s, C1 stopped; dryer D1 on duty; halls at 618
kPa with the remote set value at 629; the band and demand bars with the row's switching points.

![Overview mid-shift](img/overview-day.png)

**Overview at night** (23:47): set-back to 580 kPa, C3 alone at minimum speed against the 32 l/s of leaks, the
specific power orange (9.7 kW per m3/min: a machine at minimum speed for leaks only).

![Overview at night](img/overview-night.png)

**Overview with C2 faulted**: C1 took its place at once, C3 at 100 %; 85 + 130 l/s cannot carry 224, so the
pressure sits at 602 kPa, above the low alarm (set value - 50). Filter F1 fouled by injection.

![Overview with a compressor fault](img/overview-fault.png)

**Pressure band during a step** from 200 to 330 l/s: demand 308 above the up point 290, the up timer at 3 of 20 s,
the prediction arrow pointing down, the trail of the last 10 min, the selection table with the active row.

![Pressure band during a step](img/band-step.png)

**Compressor faceplates**, one drawing for all machines: C3 (variable speed, loaded at 53 %) and C1 (stopped,
waiting for a run request).

![Faceplate C3](img/faceplate-c3.png)

![Faceplate C1](img/faceplate-c1.png)

**Air quality**: dryers with the changeover chain, dew point against target and alarm, bypass, hall isolation,
filters with the cost note, drains.

![Air quality](img/quality.png)

**Leak**: two measured weeks of 35 l/s (15 % of the production mean), the 4-week median and the alarm threshold,
the Saturday hall test results (12 / 8 / 5 l/s, main 10), the test chain with its interlock.

![Leak](img/leak.png)

**Energy**: power and specific power now, today and yesterday, per machine, master against the cascade baseline
since the restart (15 days: 6.97 against 7.07 kW per m3/min), cost and waste, heat recovery.

![Energy](img/energy.png)

**Alarms** with the C2 fault and the filter warning: priority, model time, unit, text, operator action, state,
acknowledge per row.

![Alarms](img/alarms.png)

## What is built

| Part | Where |
|---|---|
| Compressor unit `FB_COMP` (modes, start / load / unload / stop with minimum times, start budget, run-on, fault latch, counters, step chain), one type for fixed and variable speed | `src/FB_COMP/` |
| Master control `FB_MASTER` (common band, combination from demand, anticipation, low demand, rotation, substitution, set-back, remote set value, power return, station alarms) | `src/FB_MASTER/` |
| Air treatment `FB_TREAT` (dryer duty / standby and changeover chain, wet-air hall isolation, manual bypass, drains, filter cost note) | `src/FB_TREAT/` |
| Leak monitoring `FB_LEAK` (leak rate outside production, 52 weekly values, leak-rise alarm, hall leak test chain) | `src/FB_LEAK/` |
| Energy `FB_ENERGY` (station power, specific power now and per day, unloaded waste, cost, heat recovery estimate) | `src/FB_ENERGY/` |
| Cascade baseline `FB_CASC` (one machine on its own pressure band, for the energy comparison) | `src/FB_CASC/` |
| Plant model: `FB_CSIM` one compressor package, `FB_NET` the air network (volumes, main pipe, halls, leaks, demand, dryers, filters, valves, fault injection) | `src/FB_CSIM/`, `src/FB_NET/` |
| Library blocks, copied unchanged from `examples/devlib`: `LibMotor` (dryers), `LibValve` (zone, dryer and bypass valves), `LibAnalog` (measurements), `LibPid` (pressure controller), `LibTotal` (kWh inside `FB_COMP`) | `src/Lib*/` |
| Machines, station numbers, halls | `compressors.json` (`compressors-4.json` adds a fourth), `station.json`, `halls.json` |
| Instances, wiring, time base, alarm list, shared faceplate, selection table | `gen.py` -> `src/MAIN/`, `program.json` |
| Pages: Overview, Band, Quality, Leak, Energy, Alarms | `hmi.py`; offline preview `hmi_preview.py` |
| Tests T1..T19 (one per call, one result file each) and the table below | `tests.py` -> `results/T<n>.json`, `results_table.py`, `px.py` (REST) |

Project `COMPAIR`, one task `Cyclic100` (100 ms) with program instance `M` of `MAIN`, two DataLogger sessions
(`Trend_P`: PT01, set value and predicted pressure every 1 s; `Trend_S`: flow, power, dew point and the faceplate's
power every 5 s), page server login off (a bench setting). Sizes with three machines: 37 block instances, 51
alarms, 1968 page variables (`{ EHMI }`), about 2500 lines of generated ST in `MAIN`.

## Program structure

`gen.py` writes `MAIN`. Every pin of every instance becomes a program variable `<prefix>_<Pin>` flagged `{ EHMI }`,
so the pages and the REST tests reach them by name:

| Prefix | Instance | Example |
|---|---|---|
| `C<id>_` | compressor unit `FB_COMP` | `C1_State`, `C3_StartWait` |
| `C<id>W_` | its machine model `FB_CSIM` | `C3W_Spd`, `C1W_InjFault` |
| `M_` | master `FB_MASTER` | `M_Sp`, `M_Base`, `M_Dem` |
| `PIC_` | pressure controller `LibPid` | `PIC_Out` |
| `N_` | air network model `FB_NET` | `N_DemFix`, `N_InjPwrFail` |
| `PT01_ PT02_ FT01_ DEW_ PH<h>_ DPF1_ DPF2_` | measurements `LibAnalog` | `PT01_Pv`, `DPF1_AlmH` |
| `TR_` | air treatment `FB_TREAT` | `TR_Duty`, `TR_HallOk3` |
| `D<d>_ DV<d>_ BV_ ZV<h>_` | dryers `LibMotor`, valves `LibValve` | `D2_Running`, `ZV3_Closed` |
| `LK_` / `EN_` | leak / energy | `LK_W1`, `EN_SpecDay` |
| `BN_ B<id>W_ B<id>_ BE_` | the cascade baseline plant | `BE_SpecDay` |

- **Call order** in each sub-step: the network model first (it feeds every measurement and every feedback), then
  the machine models, the measurements, the master and the pressure controller, the compressor units, air
  treatment, dryers and valves, leak and energy, and last the baseline plant (only while `BL_ON`).
- **Wired inputs** are assigned from their source before every call (`C1_ReqLoad := M_ReqLoad1;`); a test or a page
  cannot change them. **Free inputs** are plain variables with their initial value from the data files: set
  values the page may change, parameters, the model's injections.
- **Retained** (`VAR RETAIN` in `MAIN`): what an operator changes on the page (compressor modes and manual speed,
  the master's production and night set values and the remote set value switch, hall isolation enables, dryer and
  valve modes). The compressor units keep their counters retained inside the block.
- The baseline plant's instances are "quiet": only the few values the Energy page shows are flagged `{ EHMI }`.

**Time-warp: one time base for the model and every timer.** No block reads a clock; every block that times
anything has an input `TS` (model seconds per call). `MAIN` runs a `FOR` loop around all calls:
`NSUB = (WARP + 4) / 5` calls per 100 ms task cycle, `TS = DTS = 0.1 x WARP / NSUB`, so one call is never more than
0.5 s of model time (the model needs that step). `WARP` 1..600; the page offers x1 / x10 / x60, the tests used
x1..x120. The model clock (`CLK` s of the day, `CLKS`, `DAYNO` from a Monday, `WDAY`, `MT` s since the start, a
one-call `DayPulse`, `CLK_SET` / `DAY_SET` to set it, `HOLIDAY` from a day list in `station.json`) counts inside the
same loop. Only the page's blink, the flow animation and the trend charts' time axes run on wall time.

## The compressor type

`FB_COMP` stands between the master and the machine's own controller: the master asks (`ReqRun`, `ReqLoad`,
`SpdReq`), the block decides when the machine may start, load, unload and stop. One type for both kinds of
machine (input `Vsd`).

- **Modes**: 0 out of service, 1 local (faceplate start / stop / load / unload / speed), 2 auto (the master).
  Available = auto, remote, ready, no fault, mains present. Service due ranks a machine last; overdue by 100 h
  raises a warning.
- **Start**: star-delta 10 s, then the machine may load. Minimum loaded 20 s, minimum unloaded 20 s, minimum run
  5 min, minimum stop 2 min, at most 6 starts per rolling hour for C1 / C2 and 10 for C3. A start request that
  meets a spent start budget is refused (alarm, counted) and stays: the machine starts by itself when the first
  start leaves the hour (`StartWait` shows the seconds).
- **Run-on**: an unloaded machine without a run request runs on 4 min, or 15 min while at most one start is left
  in the hour, and never stops before its minimum run. The variable speed machine stops instead of unloading.
- **Fault** (package fault, outlet temperature 105 degC, no running feedback): stop at once, latched; the
  operator's reset clears it only when the cause is gone. Outlet temperature warning at 100 degC.
- **Counters**: hours running / loaded / unloaded, starts (hour, total), load cycles (hour, total; alarm above 40
  an hour), kWh and unloaded kWh (total, today, yesterday), service countdown (interval from the data file),
  hour preset from the faceplate. The machine's own auto-restart is assumed off.

Step chain (`Step`, `StepTime`, `StepCond`, shown on the faceplate):

| Step | State | Waits for |
|---|---|---|
| 0 stopped | | a run request; the minimum stop; a free start; permission (auto, ready, remote, mains) |
| 1 star-delta | starting | star-delta time and running feedback |
| 2 unloaded | running, no delivery | a load request (minimum unloaded over); or run-on over and minimum run over: stop |
| 3 loaded | delivering | the load request going (minimum loaded over) |
| 4 fault | stopped | operator reset with the cause gone |

## Master control

**One common band** at PT01: set value 650 kPa +- 20. The pressure controller (`LibPid` in cascade on the
master's set value, Kp 1.5 % per kPa, Ti 20 s, output limited to C3's 25..100 %, tracking while C3 does not
deliver) drives C3's speed. The master is the only place that decides which fixed machines are loaded; C3's own
pressure controller is assumed off.

**Combination from demand.** Demand = delivery of the loaded fixed machines + 1.3 l/s x C3's speed - what the
receivers store (9 m3 x pressure slope), filtered 10 s. Up when the demand has been above the row's top for 20 s
with C3 at 95 % speed or more, down when it has been below the next lower row's top minus a margin for 120 s.
Neither counts in the first 60 s after a row change (the estimate rides the switching transient), and both
timers count down again, instead of resetting, while the demand is back on the other side for a moment: the
decision follows the demand's mean. Which machines make a base: fewest starts, then rotation order.

`gen.py` computes the selection table from the data files and checks for a control gap. `python3 gen.py --table`
prints it without writing anything:

| Row | Fixed base | Covers D | Up when D > | Down when D < |
|---|---|---|---|---|
| C3 | 0 | 32..130 | 125 | - |
| C1+C3 | 85 | 118..215 | 210 | 120 |
| C2+C3 | 165 | 198..295 | 290 | 200 |
| C1+C2+C3 | 250 | 282..380 | - | 284 |

no control gap: every step between neighbouring bases is inside the trim span

(The lower ends are 32.5 and 282.5 l/s; the table prints them rounded.)

Up = base + 130 - 5 l/s. Down = the next lower row's base + 130 - 25 l/s, but never below the row's own low end
+ 2 l/s (base + C3 at minimum speed). **Two numbers differ from the task's table**: C2+C3 goes down below 200 l/s
(task 203), C1+C2+C3 below 284 (task 285). Why: the task's margin of about 10 l/s leaves only 5..7 l/s between
C1+C3's up point and C2+C3's down point. The first full production day showed what that costs: the evening demand
of the profile, about 205..209 l/s with its noise and blow-gun pulses, sits right in that gap, and the master
swapped C1 for C2 and back every 10..20 min from 18:30 to 22:00 (21 row changes an hour at a fixed 205 l/s). Each
swap left one fixed machine running on unloaded: about 20 kWh in that evening. A wider margin alone (down at 105,
190, 270) cured the evening (2.6 kWh unloaded) but put the down points below the rows' own ranges: at 108 l/s in
C1+C3, C3 sat at its minimum, the pressure crept up and the step back into the band took 3 min (T7 failed on it).
The clamp keeps both. With C3 at minimum speed in a row the pressure rises to the top of the band and the "above
the band at minimum speed" rule steps down without waiting for the demand. The table is generated from the data,
not typed, so it stays consistent when a machine is added.

**Control gap**: when the step between neighbouring bases is larger than the trim span (97.5 l/s), C3 sits at a
limit and a fixed machine cycles. Here the largest step is 85 l/s: no gap. `gen.py` warns for any data file and
sets `GAP` in the program.

- **Make-before-break**: a machine that leaves the row is unloaded only when every machine of the new row is
  loaded (30 s at most). From C1+C3 to C2+C3: C2 loads, C3 slows, then C1 unloads.
- **Anticipation**: p_pred = PT01 + slope (filtered 5 s) x 15 s. Up at once when p_pred is below the band with C3
  near full speed; no down while p_pred is more than 5 kPa below the set value. Above the band (or in its top
  5 kPa with the demand already below the down point) with C3 at minimum speed for 5 s: down at once.
- **Low demand** (no fixed machine wanted): C3 at minimum speed stops at set value + 30 kPa and starts again at set
  value - 10 kPa.
- **Rotation**: machines of equal size and group take turns by loaded hours; the lead changes when the gap exceeds
  50 h, only when a row is chosen anyway, at most once per 24 h.
- **Substitution**: a wanted machine that drops out (fault, not remote, out of service) leaves the row at once and
  the row is chosen again without the up delay. C3 unavailable: the fixed machines load below the band and unload
  above it, one at a time, alarm "trim machine unavailable".
- **Set value**: production (Monday to Friday 06:00..22:00, not on a holiday, or the production input) uses the
  remote set value, otherwise 580 kPa; ramped 2 kPa/min, the up-ramp starting 40 min before the shift. **Remote set
  value**: every 60 s in production, PT02 below 610 kPa -> +5, above 625 -> -2, limits 620..690; PT02 bad -> 650.
- **Power return** (`PwrStep`): mains lost -> every request off -> mains back -> wait 10 s -> starts one at a time
  15 s apart, C3 first, then by the table. The demand filter is held over the outage, so the row is the one from
  before it. A machine's own minimum stop still holds (see T13).
- **Alarms**: low pressure (set value - 50 kPa for 10 s), high pressure (above 720 kPa), production interlock output
  (PT01 below 550 kPa for 5 s in production, reset above 600), all compressors unavailable (at once, priority 1),
  trim machine unavailable, PT02 bad.

## Plant model

`FB_CSIM` per machine, `FB_NET` for the network, every number from the data files.

- **Compressor**: stopped 0 l/s, 0 kW; starting 10 s at 30 % power; fixed machine loaded at its FAD and loaded
  power, unloaded at 28 % power; C3 Q = 1.3 x n l/s, P = 4 + 0.354 x Q kW, speed ramp 5 %/s. Every power x (1 +
  0.00065 x (p_dis - 650)), p_dis = PT01 + the treatment drop. Outlet temperature first order, tau 120 s, towards
  25 + 55 x load fraction (+30 K with a fouled cooler); the package trips itself at 110 degC. Injections: fault,
  warning, service due, not ready, cooler fouled, local.
- **Network**: volume 1 = receivers and header, 9 m3 (PT01); volume 2 = the main 4 m3 plus every hall with its zone
  valve open (PT02); a hall behind a closed valve is its own volume. Isothermal: dp/dt = 101.3 x (Q_in - Q_out) /
  (1000 x V) kPa/s. Main pipe: p1 - p2 = 30 x (Q/380)^2 kPa, solved implicitly each step (bisection, 24 fixed
  steps) because the coupling is stiff near zero flow. Safety valve at 760 kPa.
- **Leaks** at 650 kPa: Hall A 12, B 8, C 5, main 10 = 35 l/s, each x (p + 101.3) / 751.3. A test factor `N_LeakK`
  (0 = tight network) and an extra leak per hall.
- **Demand** Monday to Friday by the clock (ramp to 200 l/s from 06:00 over 10 min, 120 / 320 / 150 / 260 / 180 /
  240 / 170 l/s through the day, 0 after 22:00 and at weekends), split 45 / 35 / 20 % to the halls, noise +-5 l/s,
  random blow-gun pulses +20 l/s for 30 s; consumers stop below 400 kPa in their hall. `N_DemFix` replaces the
  profile by a fixed total (tests).
- **Treatment**: drop 25 x (Q/400)^2 kPa clean (dryer 15, filters 2 x 5), the filter part times an injectable
  fouling factor. Dryer dew point first order: running tau 300 s towards 3 + 2 x (own flow / 400) degC, stopped or
  faulted tau 600 s towards 30 degC; 4 kW running. The station dew point is the mean over the open paths
  (bypass counts 30) with a 30 s lag.
- **Injections**: compressor faults, dryer fault, dew point drift, filter fouling, drain fault, PT02 bad, power
  failure, zone valve stuck, extra leak per hall.
- Random numbers: Park-Miller, computed with Schrage's method so no product leaves a `DINT`.

**Cascade baseline**: a second `FB_NET` with three `FB_CSIM` on the same hall demands (noise and pulses
included), each machine under `FB_CASC`: C2 loads at 640 / unloads at 690 kPa, C1 at 620 / 670, C3 holds 660 kPa
with its own PI; run-on 10 min, no set-back, no remote set value. Its dryer always runs.

## Dryers, leak and energy

**Dryers** (`FB_TREAT` with two `LibMotor` and their isolation valves). Target dew point +3 degC. Above +7 degC
for 10 min, or the duty unavailable, or the operator: changeover, only when the standby is available.

| Step | Does | Waits for (-> next) |
|---|---|---|
| 0 | normal: duty runs, valves open; standby stopped, valves closed | a cause and the standby available (-> 1) |
| 1 | start the standby | standby running, 30 s at most (-> 2) |
| 2 | cool-down: both run, air still through the old duty | 300 s (-> 3) |
| 3 | open the new duty's valves | open, 60 s at most (-> 4) |
| 4 | stop the old dryer, close its valves | done: duty swapped (-> 0) |

A time-out or a lost standby goes back to 0 with the duty kept. Dew point alarm above +10 degC for 5 min. Halls
with `isolate_on_wet` (Hall C, paint) and the operator's enable: a new dew point alarm or an open bypass closes the
zone valve; only the operator reopens it. **Bypass**: allowed only while neither dryer is available; ask, then
confirm within 10 s; closed only by the operator; alarm while open. Drains: alarm contact for 60 s -> fault.
Filters: dp warning 35, alarm 60 kPa; cost note EUR/year = P_avg x 0.00065 x (dp - dp_clean) x 4000 h x 0.15
EUR/kWh. The mains are a process interlock of each dryer's motor block: a mains failure stops it without a fault
latch, and it runs again by itself.

**Leak rate** (`FB_LEAK`): outside production (30 min after the shift, every zone valve open, no hall test, FT01
steady: standard deviation below 5 l/s over 10 min) each 10 s sample adds (FT01 - what the network volume absorbs)
x 751.3 / (p + 101.3) to the week. The week ends on Monday: leak in l/s and in % of the mean production flow, 52
weeks kept, the page shows 12. Alarm above min(1.15 x the median of the 4 weeks before, that median + 10 l/s).

**Hall leak test** (Saturday 10:00 or by button, one hall at a time): raise to the production set value until
PT02 >= 640 kPa, close the zone valve, settle 10 s, log the hall pressure for 120 s or 100 kPa of decay: Q_leak =
1000 x V_h x (p_start - p_end) / (101.3 x dt) l/s, normalised to 650 kPa at the mean pressure, reopen. Abort and
reopen within 5 s on the production input, PT02 below 560 or the hall below 450 kPa. Main leak = total leak - sum
of the halls. Start interlock shown on the page (production, a test running, a zone valve not open).

| Step | Waits for (-> next) |
|---|---|
| 0 | test hour on the test day, or the button, interlock free (-> 1) |
| 1 | PT02 >= 640 kPa, 1 h at most (-> 2) |
| 2 | zone valve of the hall closed, 30 s at most (-> 3) |
| 3 | settle 10 s (-> 4) |
| 4 | 120 s logged or 100 kPa lost: result stored (-> 5) |
| 5 | zone valve open again, then 30 s (-> 6) |
| 6 | next hall (-> 1), after the last (-> 0) |
| 9 | after an abort: zone valve open (-> 0) |

**Energy** (`FB_ENERGY`): station power = compressors + dryer; specific power now = P / (FT01 in m3/min),
filtered 1 min; per day = 60 x kWh / m3; target 7.0 kW per m3/min. kWh per machine and day, unloaded hours and kWh
as waste, cost at 0.15 EUR/kWh today and this month. Heat recovery estimate: 75 % of the compressor power, kWh
per day, value at 0.06 EUR/kWh. Day totals are added minute by minute and hour by hour, so a `REAL` keeps its
precision over a day of thousands of kWh.

## Alarms

The program's own alarm list: 51 alarms with three machines (58 with four). 13 for the station, 7 per compressor
(fault, temperature alarm, temperature warning, machine warning, start refused, excessive cycling, service
overdue), 1 per dryer, 2 per hall (isolated, zone valve fault), 2 per filter, 1 per drain. Priority 1 (call-out:
all compressors unavailable, production interlock), 2 or 3; each with an operator action text (`KINDS` in
`gen.py`). A new alarm is unacknowledged and gets the model time; the page lists eight rows sorted by priority,
acknowledge per row or all.

## Pages

`hmi.py` writes six pages, each with the same top bar: page buttons, model weekday and clock, time-warp x1 / x10
/ x60, and the alarm banner (lamp, unacknowledged and active counts, the top alarm in words; a click opens the
list).

- **Overview** (start page): the station drawn: compressors as circles with a two-lobe rotor mark (loaded green
  with a turning mark, unloaded amber outline, stopped grey, fault red lamp, C3's speed bar), flow marks only from
  loaded machines through the duty dryer, the filters with dp bars, the receivers with pressure as a fill, the
  meter, the main and bow-tie zone valves into the halls (pressure, flow); dew point large with a lamp; kW, l/s,
  kW per m3/min, the combination. Right column: the compressor list (click to open the faceplate), the power
  return chain, energy today.
- **Compressor faceplate**: one drawing for all machines, bound to copies `QC_*` of the selected machine: mode
  buttons, state, power, outlet temperature, speed (variable speed machine only), hours loaded / unloaded, starts
  this hour against the limit, run-on and service countdowns, step chain, alarms, a small power trend. Commands go
  through `FCMD`. **Weakness: `FSEL` is one variable of the controller, so every browser shows the same machine.**
- **Band**: 540..720 kPa, the band shaded, set value, set-back, low alarm and interlock lines, the active row's
  switching points, live pressure as a mark with a 10 min trail (20 bars, blue within 20 kPa of the set value,
  orange below; the colour is an expression `M.TRLn - M.M_Sp` on the page) and a p_pred arrow; a pressure trend; the rows of the
  selection table with the active one lit; demand and supply today 00..24 h in 30 min buckets, stacked per machine
  under the demand.
- **Quality**: dryers and the changeover chain, filters with dp and cost note, dew point, the bypass (ask /
  confirm / close, refused count), halls with their isolation state and reopen buttons, drains.
- **Leak**: weekly leak bars (l/s and %) with the 4-week median and the alarm threshold; this week and the
  reference; hall test results as bars with date, the start button with its interlock state.
- **Energy**: power and specific power now, today and yesterday against the target (colour), heat recovery,
  per machine today, the master against the cascade baseline, cost and waste.
- **Alarms**: eight rows sorted by priority with time, unit, text, operator action, active / cleared,
  acknowledged or not, an Ack button per row and "Acknowledge all".

Page expressions hold only names, comparisons, AND / OR / NOT and subtraction: a text that depends on a number is
one text object per value with `visible=`, and a moving mark (set value, switching point, median) is two `grow`
bars on the same value, a coloured one and over it one in the background colour shifted by the mark's thickness.
`hmi_preview.py` renders the pages offline with made-up values, lists clipped texts, overlaps and objects off the
page, and checks that every variable a page uses exists in the generated `MAIN`.

## Adding a machine

`compressors-4.json` adds C4, a twin of C1 (85 l/s, group g30), with preset loaded hours C1 1000 h, C4 1100 h.

```sh
python3 gen.py --table compressors-4.json     # the table and the control-gap check, nothing written
python3 gen.py compressors-4.json             # MAIN and program.json for four machines
COMPAIR_DATA=compressors-4.json pxe.sh build .   # hmi.py reads the same file: a tile, a chip, a row, a colour
```

The blocks do not change: `FB_MASTER` takes up to five machines (`Has1..5`), `gen.py` adds the instances, wiring,
alarms and the faceplate slot. Limits checked by `gen.py`: at most five machines, exactly one variable speed
machine, at most four fixed ones, at most four halls. With C4 the table has five rows:

| Row | Fixed base | Covers D | Up when D > | Down when D < |
|---|---|---|---|---|
| C3 | 0 | 32..130 | 125 | - |
| C1+C3 | 85 | 118..215 | 210 | 120 |
| C2+C3 | 165 | 198..295 | 290 | 200 |
| C1+C2+C3 | 250 | 282..380 | 375 | 284 |
| C1+C2+C4+C3 | 335 | 368..465 | - | 370 |

**Near-duplicates are left out.** C1+C4 makes 170 l/s, only 5 more than C2 alone. Taken as a row of its own, it
would be the next step above C2+C3: at 290 l/s the master swapped C2 (60 kW) for C1 and C4 (66 kW) to gain 5 l/s,
and went on to C1+C2+C3 a moment later. So a combination that an available one with fewer machines matches within
10 l/s (`NearDup`) is not a row, in `FB_MASTER` and in the table `gen.py` prints. It comes back by itself when the
smaller one is not available (C2 faulted: C1+C4+C3 makes 170). Checked on the four-machine build: at 293 l/s the
master went from C2+C3 straight to C1+C2+C3. The twins C1 and C4 (85 each) make two equal rows, and the rotation
picks between them (T11).

`hmi_preview.py` checks the three-machine program only; T11 needs the four-machine build and refuses to run on the
other.

## How to run

```sh
export PLC_HOST=<controller> PXC_URL=https://<controller>
python3 gen.py --table                # the selection table only
python3 gen.py                        # MAIN and program.json from the data files
pxe.sh build .                        # the skill's scripts/pxe.sh: COMPAIR.plcnx2 with the pages
pxe.sh open COMPAIR.plcnx2
pxe.sh write
python3 tests.py list                 # the tests and what they do (offline)
python3 tests.py check                # every variable name the tests use, against src/MAIN (offline)
COMPAIR_BUILD=<build name> python3 tests.py T1     # one test (or several in order: tests.py T6 T7)
python3 results_table.py              # prints the table below from results/*.json
python3 hmi_preview.py                # offline page check
```

`gen.py` writes the controller address into `program.json`: `PLC_HOST`, else `controller.ip` in `station.json`,
else the address of the last `program.json`, else the factory default 192.168.1.10. Set it before generating.
Before the folder is shared, delete `program.json` and regenerate without `PLC_HOST`.

There is no "run everything" mode on purpose: a test takes minutes of wall time and drives the model; run one,
read its result. Each test starts from a defined still state (x1, injections off, everything in auto, faults reset,
alarms acknowledged) and ends with the same cleanup. The baseline plant is switched off in every test but T19 to
save controller time. The production input is held on in every test that does not test the schedule, so the
automatic Saturday leak test cannot start in the middle of another test.

## Tests

Times are model time. Long waits run at a high time-warp, moments to be caught at a low one; the blocks' event
outputs (`EvRunOn`, `EvIlkT`, `EvChgT`, `AbortT`, minimum loaded / unloaded seen, the master's band statistics) are
read instead of catching a moment by polling. A delay check passes within the larger of 20 % and two polling
intervals + 1 s. T1..T10 and T13 run with a tight network (`N_LeakK` 0, the demand is the station flow, so the
table's numbers apply directly); T12 and T14..T18 run with the leaks.

<!-- results:start -->
From `results/T*.json` (`results_table.py`): 19 of 19 tests have a result file, 16 pass.

| Test | What | Build | Result | Checks | WARP | Model time | Wall time | Failed checks |
|---|---|---|---|---|---|---|---|---|
| T1 | C1 start -> load -> unload -> stop: no loading in star-delta, run-on 4 min | `COMPAIR_134536` | **PASS** | 8 / 8 | 120, 1, 2, 5, 10 | 349 s | 56 s |  |
| T2 | C1 load / unload toggled every 5 s for 2 min: minimum times kept | `COMPAIR_134536` | **PASS** | 3 / 3 | 120, 20, 5 | 296 s | 29 s |  |
| T3 | seven start requests in 60 min: the 7th refused, long run-on, logged | `COMPAIR_134536` | **PASS** | 8 / 8 | 120, 20, 60, 10, 5 | 2.0 h | 80 s |  |
| T4 | fault while loaded: stop within 1 s, reset rules; fouled cooler 100 / 105 degC | `COMPAIR_134536` | **PASS** | 8 / 8 | 120, 10, 1, 60 | 14 min | 57 s |  |
| T5 | C3 speed 25 -> 100 %: 5 %/s ramp, flow and power within 1 % of the model | `COMPAIR_134536` | **PASS** | 9 / 9 | 120, 10, 1 | 282 s | 29 s |  |
| T6 | ramp 50 -> 350 -> 50 l/s over 60 min: in band >= 98 %, never below 615 | `COMPAIR_212434` | **PASS** | 3 / 3 | 20 | 1.1 h | 196 s |  |
| T7 | steps +-80 l/s across each table boundary: excursion <= 35 kPa, back in 60 s | `COMPAIR_212434` | **PASS** | 18 / 18 | 60, 1, 10, 5 | 1.4 h | 518 s |  |
| T8 | 20 min each at 20, 80, 170, 250, 340 l/s: rows A, A, B, C, D | `COMPAIR_212434` | **PASS** | 6 / 6 | 10, 60 | 1.8 h | 128 s |  |
| T9 | 100 <-> 140 l/s every 90 s for 1 h: C1 <= 6 starts, idles rather than stops | `COMPAIR_212434` | **PASS** | 3 / 3 | 10 | 1.1 h | 392 s |  |
| T10 | C2 fault at 200 l/s: C1 at once, never below 600, in band in 90 s; C2 back | `COMPAIR_212434` | **PASS** | 6 / 6 | 10, 5, 1 | 10 min | 104 s |  |
| T11 | rotation of the twins C1 / C4 (four-machine build): C4 leads after the next natural switch | `COMPAIR_224444` | **PASS** | 3 / 3 | 10, 600, 60 | 24.3 h | 193 s |  |
| T12 | set-back 580 at 2 kPa/min, 650 at 06:00, remote set value, PT02 bad | `COMPAIR_141526` | **PASS** | 8 / 8 | 20, 1, 5 | 2.1 h | 378 s |  |
| T13 | all machines faulted: alarm, interlock; power failure 60 s: restart | `COMPAIR_141526` | **FAIL** | 8 / 9 | 10, 1, 5, 2 | 18 min | 248 s | in the band within 3 min |
| T14 | duty dryer fault at 250 l/s; dew point drift on the duty | `COMPAIR_134536` | **FAIL** | 5 / 7 | 60, 1, 10, 20 | 52 min | 170 s | peak <= +10 (task); <= +5 within 15 min (task) |
| T15 | Hall C isolates on a dew point alarm; bypass refused while a dryer is available | `COMPAIR_141526` | **PASS** | 10 / 10 | 60, 1, 20 | 20 min | 56 s |  |
| T16 | filter dp 40 kPa: warning, cost within 2 % of the formula | `COMPAIR_141526` | **PASS** | 4 / 4 | 10, 5, 1 | 320 s | 56 s |  |
| T17 | two weeks of leak measurement; +10 l/s in Hall B -> leak-rise alarm | `COMPAIR_212434` | **PASS** | 3 / 3 | 600 | 14.0 d | 34 min |  |
| T18 | hall leak test, +10 l/s in Hall B: 12 / 18 / 5 l/s; abort on production | `COMPAIR_141526` | **PASS** | 8 / 8 | 5, 20, 1 | 556 s | 39 s |  |
| T19 | one production day, master beside the cascade baseline: >= 3 % less specific power | `COMPAIR_212434` | **FAIL** | 0 / 1 | 60, 300, 20, 1 | 24.0 h | 324 s | master at least 3 % better |
<!-- results:end -->

### The failures

**T13, "in the band within 3 min": back in band after 224 s, the limit is 180 s.** Everything else passed: the
all-unavailable alarm came at once (0.2 s), the interlock output 5 s after PT01 fell below 550 kPa, the alarm
row was there, C3 started first and the starts were at least 15 s apart (C3 at 60 s after the mains came back,
C1 at 90.6 s, C2 at 110.6 s). The cause: C3 keeps its 2 min minimum stop, counted from the moment the power
failure stopped it. After a 60 s outage it may start only 60 s after the mains return, not after the 10 s wait.
PT01 fell to 576 kPa meanwhile and took 224 s to come back into the band. Decision: the minimum stop protects the
motor winding, which does not care why the machine stopped, so it stays. Reported as a failed check with this
reason.

**T14, the two dew point checks: peak 13.7 degC (limit +10), 5.7 degC at 15 min (limit +5).** The changeover
itself passed: the standby was asked for at once (0.2 s), the changeover completed, and the drift case changed
over after 600 s above +7 degC. The two dew point limits cannot be met with the task's own dryer model:

- At 250 l/s demand + 35 l/s leaks = 285 l/s the duty sits at 3 + 2 x 285/400 = 4.4 degC; the stopped standby at
  30 degC.
- Fault at t = 0. The air stays on the faulted dryer through the 300 s cool-down (step 1 + step 2, about 303 s).
  The faulted dryer rises towards 30 with tau 600 s: 30 - 25.6 x e^(-303/600) = 14.6 degC. The standby, running
  without flow, falls from 30 towards 3 with tau 300 s: 3 + 27 x e^(-303/300) = 12.8 degC. The outlet (mean of
  the open paths, 30 s lag) peaks at about 13.7 degC: measured 13.74.
- At 900 s the new duty, from 12.8 degC towards 4.4 with tau 300 s for the remaining 597 s: 4.4 + 8.4 x
  e^(-597/300) = 5.6 degC; measured 5.72.
- Switching the air at once would not help: the standby starts at 30 degC, so it needs 300 x ln(27/7) = 405 s to
  get below 10 degC, and after 900 s (3 tau) it is still at 4.4 + 25.6 x e^(-3) = 5.7 degC. Only a standby kept
  cold (running) would meet both limits; the task asks for a stopped standby.

Both checks are kept as the task wrote them and fail for that reason, not for the control.

**T19, "master at least 3 % better": 6.79 against 6.88 kW per m3/min, 1.3 % better.** Over the production day the
master used 1669 kWh, the cascade 1708 (2.3 % less), for 14 739 against 14 891 m3; unloaded running 8.1 against
7.4 kWh. Where the difference comes from, with the model's own numbers:

- Pressure: in production the master holds about 633 kPa (the remote set value walks down until PT02 sits in its
  610..625 dead band), the cascade's trim machine holds 660. 27 kPa x 0.065 % per kPa = 1.75 % less compressor
  power for the same air.
- Leaks: they scale with absolute pressure, (633 + 101.3) / (660 + 101.3) = 0.965, at night (580 against 660)
  0.895. The master's network loses less air, so it also delivers fewer m3. That saving shows in the kWh (-2.3 %)
  but not in the specific power, which is kWh per delivered m3.
- The baseline is a cascade with a variable speed trim machine on its own PI at 660 kPa, not three stacked
  pressure bands: it sits only 27 kPa above the master, not the 100..150 kPa the task's argument for one common
  band assumes. 3 % in specific power would need the master about 46 kPa below the cascade, which the remote set
  value's rules (PT02 >= 600, dead band 610..625, at least 620) do not allow.

The first day run showed a real fault the check did catch: the master swapped C1 and C2 every 10..20 min through
the evening (see "Master control"); with that fixed the unloaded energy is the same as the cascade's, and the
remaining gap is the arithmetic above. Reported as a failed check.

### Notes from the runs

- T3: after the refusal the machine started by itself 1908 s later; `StartWait` had shown 1899 s.
- T6, T7, T9, T11: every test that holds the production input waits for the production set value first; after a
  download the set value starts at the night value and ramps at 2 kPa/min (an earlier T7 ran its first steps on
  that ramp, an earlier T6 failed on it).
- T8: at 20 l/s C3 stopped twice and started once in 20 min.
- T9: C1 made no start in the hour (20 load cycles, no stop): it idles.
- T10: after the fault the row is C1+C3 (200 l/s is inside its 118..215); C2 comes back when the demand asks for
  row C2+C3 again (checked at 230 l/s, make-before-break: C2 loaded 1 s before C1 unloaded).
- T12: the remote set value walked down to 634 kPa with PT02 at 623 kPa (inside the 610..625 dead band), not to
  the last kPa above 600.
- T16: the test sets the filter fouling from the measured flow and corrects it from the measured dp; the dp read
  37.0 kPa at the check (40 +- 3).
- T18: the halls measured 12.0, 18.0 and 5.0 l/s against the model's 12, 18, 5; the abort reopened the valve in
  3 s. The main leak read 0.0 l/s (truth 10): it is total - halls, and the test ran with no weekly leak value yet.
  In T17, with a week measured, the Saturday tests gave A 12.0, B 8.0 (18.0 in week 2), C 5.0, main 10.0 l/s.
- T17: week 1 measured 35.0 l/s (truth 35.0, 14.6 % of the production mean), week 2 45.0 (truth 45.0); the
  leak-rise alarm came with a threshold of 40.2 l/s from the 4-week median 35.0.
- T19, first run (before the selection changes): 1691 / 1709 kWh, unloaded 27.1 / 8.2 kWh, 6.88 / 6.89 kW per
  m3/min; second run with only the trim and settle conditions: unloaded still about 26 kWh a day.

## Deviations from the task

The task is the full prompt in `PROMPT.md`.

1. **Selection table**: down points 25 l/s below the lower row's top but not below the row's own range (120, 200,
   284 l/s; the task's table has 120, 203, 285); an up on the demand needs C3 at 95 % or more; no row decision in
   the first 60 s after a change; the up / down timers count down instead of resetting. See "Master control" for
   the evening that showed why.
2. **Demand includes the storage term** (- 9 m3 x dp/dt), not only the delivery of the loaded machines: without it
   the demand read too high while the receivers refilled after a step up, one machine too many was added, and the
   demand could not rise above the capacity of the row in force. The leak rate subtracts what the network volume
   absorbs in the same way (at night the trim machine at minimum speed lets the pressure creep).
3. **Power return**: a machine's minimum stop still holds after a power failure (T13 fails its 3 min on that).
4. **Alarm system**: the program's own alarm list (priorities, model time, acknowledge, eight rows), not the
   platform's alarm server: no history, no shelving.
5. **Step chains in ST** (compressor, dryer changeover, power return, hall leak test), not SFC: SFC needs its own
   licence in this tool.
6. **Time-warp up to x600** with one time base for model and timers, step at most 0.5 s.
7. **Stretch items not built**: the unloaded power curve (70 % falling to 28 % over 30 s of blow-down; here 28 % at
   once), weekly dryer duty rotation (the operator can swap), the drain "no discharge pulse for 2 h" warning.
   Built: heat recovery.
8. **Cascade baseline**: its dryer always runs; it gets the same hall demands as the real plant, noise and pulses
   included.
9. **Shared faceplate**: one selection per controller, not per viewer.
10. **Trend charts**: their time axis is wall time; at x60 the 15 min trend holds 15 model hours. The pressure trail
    and the demand / supply chart run on model time.

## Not tested

- The four-machine build beyond T11 and the one near-duplicate check at 293 l/s.
- Time-warp between the multiples of 10 that the tests used (x1..x20, x60, x120, x300, x600).
- Alarms with no test of their own: high pressure, PT01 bad, trim machine unavailable (fixed machines on the band),
  excessive cycling, service due ranking and the overdue warning, drains, zone valve fault, specific power above
  target.
- Holiday calendar, production interlock reset above 600 kPa, rotation's once-per-24-h limit, dryer changeover by
  the operator.
- Retention over a stop / warm start or a power cycle: declared (`VAR RETAIN`), not tested in this project.
- Two browsers on the faceplate at once.
- Real I/O, real compressors and dryers: everything ran on the virtual controller with the plant model.

## What the platform cannot do (here)

- **SFC** needs a licence of its own; without it the editor does not open. The sequences are ST step chains.
- **The alarm server** of the platform is not generated by the skill's tools; the alarm list is the program's own.
- **Page expressions** are limited (see "Pages"): no arithmetic beyond subtraction, no conversions; every text
  that depends on a number is its own object.
- **A page selection is per controller**, not per browser (`FSEL`).
- **No local time** in the program (the controller's clock is UTC); the model clock is the program's own, and a
  real station would need local time and summer time computed in ST.

## Files

`compressors.json`, `compressors-4.json`, `station.json`, `halls.json`, `gen.py`, `hmi.py`, `hmi_preview.py`,
`src/` (hand written `FB_COMP`, `FB_MASTER`, `FB_TREAT`, `FB_LEAK`, `FB_ENERGY`, `FB_CASC`, `FB_CSIM`, `FB_NET`;
library `LibMotor`, `LibValve`, `LibAnalog`, `LibPid`, `LibTotal` copied from `examples/devlib`; generated `MAIN`;
each a `Code.st` and a `Variables.var`), `program.json` (generated), `tests.py`, `px.py`, `results_table.py`,
`results/` (one JSON per test: build, model and wall time, warps, checks, notes, samples, snapshots of the station
at the start and the end), `img/`.
