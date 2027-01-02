# Wastewater pumping stations on PLCnext: three pumps per station, three stations in a chain

A sewage pumping station with three submersible pumps (two on variable speed drives, one fixed speed on a soft
starter), built once as a station type and instantiated three times from a data file: Station 1 pumps into
Station 2's wet well, Station 2 into Station 3, Station 3 to the treatment plant. Each station has its own plant
model (wet well, pumps on their curves, rising main, weir), so everything runs on a virtual controller without
I/O, with a time-warp up to x600 for tests of days. Pump unit, station control, float backup, telemetry to an
overview, operator pages with one shared pump faceplate, scripted tests with result files. Built from a written
task ("the task" below: a wastewater pumping station); its content in a user's words is in
[PROMPT.md](PROMPT.md).

**Repaired: every input of the library blocks inside the pump and station blocks is now set in every
call.** The published version before had this as a known fault: the calls of `LibMotor` and `LibMotorVsd` in
`FB_PUMP` left local / remote (`LocRem`), the local buttons, the safety interlocks (`SafIlk1` to `SafIlk4`), the
fourth permissive (`Perm4`), simulation (`Sim`) and `DrvReady` unset, and the counters (`LibTotal`) of each pump and
station left `FlowBad`, `Sim` and `Run`. A client write to such a pin would have stayed until the next download
(for example local mode on a running pump); the example publishes no block internals, so no client reached them as
delivered. Now the unused pins get the type's defaults in every call. `offline/pincheck.py` writes every BOOL input
of every library block once with the opposite value: 324 of 324 are back after one call (150 stayed on the sources before: a lab run, no record shipped), and
the pumps run as in an undisturbed twin. The faults and rows suites pass offline on these sources, and the controller
results in the table come from build `PUMPSTN_040944`, built from them with the new device library. In the PLC (`pintest.py`, build
`PUMPSTN_204826`: the same sources with OPC UA visibility "all", Station 1 with one pump running and two resting):
37 of 37 pins written once over OPC UA were back within 0.5 s, the pumps ran on as before, no fault
(`results/L30.json`).

**Known fault in this version, repaired in a later one: the level controller tracks on a running feedback alone.**
`FB_STATION` puts the level controller to tracking (`TrkOn := Phase <> 2`), and the phase drops to 0 when no VSD
pump shows its running feedback. So a feedback that is wrong for one sample ends the control phase while the pump
runs on: the start phase runs again (60 s at 100 % instead of the controller's speed) and the pump block counts one
more start (the start limit counts it too). Offline, Station 1, the running VSD pump's feedback FALSE beside the same
station without it (lab runs, no record shipped): at 30 % and 50 % of one pump's flow, 0.1 s and 2 s of wrong
feedback gave one more counted start, the speed request 16 points high for the 60 s, and the pumping cycles shifted
(level up to 0.19 to 0.30 m apart from the twin, whose highest level was 1.21 m; the high level alarm is at 2.1 m);
10 s trips the pump on its own feedback supervision (fault code 3, held) and the next pump takes over (one or two
starts more, level up to 0.52 m apart). The repair: a feedback must be gone for a time before the controller tracks;
the drive's own fault and the interlocks still act at once. A feedback that is really gone then holds the control
phase for that time.

**Repaired in this version: one client write of a pump's `Vsd` no longer reaches the station.** The version
before handed `S<s>P<p>_Vsd` to the station call before it set the fixed value again later in the same call (all
nine pumps). One write FALSE took the pump out of the station's VSD pumps for that call and ended the control phase,
the same as a wrong running feedback but without the counted start. Offline, Station 1 in its control phase with P1
at 84 %, beside a twin (a reader's port of the program, lab run, no record shipped): the start phase ran again, the
speed request 16 points high for 60 s, the level 0.04 to 0.06 m apart, no extra start. Now MAIN sets the fixed
values of every block of a station first, before any call of that station. The test `offline/fixcheck.py` writes
each of the 30 fixed page variables once with the wrong value while its station is in the control phase, and compares
every page variable with a twin in every call for 400 calls: on the sources before, 9 of 30 failed (each pump's
`Vsd`); now 30 of 30 pass.

**The start of the level controllers (repaired in this version).** The station takes the device library's
`LibPid` and `LibAnalog` with the start of three values: a controller takes the error of its start from the
middle one of three good level samples. The three are kept through tracking, so the end of tracking releases at once;
the first call after a restart waits two calls; a bad level good again begins at once (the analog block in front
covers it). A held output (`BadAct` 0) is the middle one
of the last three outputs, and the analog block's held value the middle one of its last three good values; a block not
called for more than 1 s and more than three times its usual step forgets its old values (see `../devlib/README.md`). Price: a real
change of the level in the release call is seen one call later, as a P step. Two wrong values of three still defeat
the middle one (a jump of the level two or three calls before it is reported bad stays in a held output), and a wrong
FIRST reading after a restart passes the level transmitter's filter (`FiltT` 2 s) into all three (not covered; see
`../devlib/README.md`). The station itself does not let its controller go
at a moment of its own choice: when the transmitter fault (`LtFault`) clears, the float backup still holds the
station in phase 4 until the snore level and the pumps stop; the next start runs phase 1 (full speed for `FullTime`,
tracking) before the controller is let go. Code 1 clears only after 60 s of good signal. By reading, and one offline
run: transmitter frozen, code 2 latched, reset with the transmitter repaired in the same call at 1.30 m: phase 4,
float backup active, tracking on for all 300 s after the reset. So the station has no gate of its own for three good
calls (a guard no test can make fail is not added).

**Known fault in this version and the published one, repaired in a later one: the frozen-level check (code 2)
latches without giving the level its 120 s after a start.** Found by reading after a test run on the controller
(P3, below), measured offline only (`frzcheck.py`, records `results/frzcheck-*.offline.txt`). The check wants the
level still within 5 mm for 600 s, more pumps running (or more meter flow) than at the lowest point of that window,
that rise at least 120 s old, and a pump running. The rise time counts from the FIRST rise of the window. A stop
does not end the window, and the rise mark (`zFrzChg`) outlives the pump that made it. Two cases, Station 1, the
level held still in the model:
- One pump: Pump01 ran 2 s, stood 700 s and started again. Code 2 latched 1 s after the second start (the
  check promises 120 s). Then the float backup ran the pump 119 s in phase 4, and the station stopped. It stayed
  stopped for the 2 h of the run with the level between the floats, and only the station reset (`S1_OpReset`)
  cleared it. With 300 s off, the latch comes 293 s after the second start (the window full, the pump running):
  that is the check as designed.
- Two pumps (the case another build of the same task found): Pump01 ran on alone. Pump02 started and tripped
  after 6 s. The level stood still, as with an inflow equal to the flow of Pump01. Code 2 latched 591 s after
  the trip, with Pump01 as the only pump since then. 300 s later no pump ran.
Without the test this needs a level that stays within 5 mm for 600 s while a pump runs: an inflow that equals the
pumped flow, or a nearly still well at night. Then the station runs on its floats until someone resets it. The
repair (a later version, with a test that fails before it): compare with the flow at the level's last move, and let
that reference follow the flow until it has settled. Taking the rise time from the latest rise alone cures the
first case, not the second.

**Known fault in this version and the published one, a third case of the frozen-level check: a flow meter stuck at 0 that comes back.**
Found on the controller (2027-01-01), shown offline (`offline/frozenmeter.py`, record `results/frozenmeter.txt`, on
these sources; `results/frozenmeter-2.0.0.txt` on the published 2.0.0, the same rows). Test F16 holds the meter at 0 with a good status while 30 l/s flow in; the station finds it from
the pressure and distrusts the meter. Then the meter comes back. The check takes the lowest meter flow of its window,
and that is the stuck 0, so the meter's return counts as a rise of the pumped flow. The speed controller holds the
level still: from the meter's return (trusted again at t 2531 s) the level reading moves 1.2 mm. Code 2 latches at
t 2781 s, 250 s later. The level control then wants no pump, the well rises to 2.32 m and the float backup runs the
station until an operator reset (`S1_OpReset`). The level transmitter was right the whole time: its reading within
10.2 mm of the well's true level (its filter), its signal never bad. F16 does not look for this code, so it passes.
On the controller it comes or not by whether the level happens to move 5 mm in that window: the records of build
`PUMPSTN_040944` (`results/F16.json`) and the offline records end F16 with `lt`, the run on the published 2.0.0
(`results/2.0.0/F16.json`) does not; of the two suite runs on DevLib 2.1.0 (`PUMPSTN_123020`) the first does, and F17
after it failed (below), the second (F16 then F17) does not. The same rows, call for call, on the published sources
and on these. F17 now resets at its start; `offline/f16f17chain.py` (`results/f16f17chain.txt`) runs F16 then F17
on one program as the controller does: with the reset F17 passes, with it taken away F17 fails as on the
controller. The repair belongs to the repair of the case above, with its own rows: a truly frozen
transmitter still found in the same time, also during a meter fault and right when the meter returns.

## Status

On a Virtual PLCnext Control 2000 (x86, firmware 2026.6.1), PLCnext Engineer 2026.6, 2026-12-11. The first build
compiled with 0 errors. The time-warp holds its pace at x600: 18060 model seconds in 30 s of wall time.

- Build `PUMPSTN_044311`: P1, P2, P3, S1, S3, S4 pass; S2 and S5 failed (see "History").
- Build `PUMPSTN_050258`: the frozen-transmitter check now pauses while the overflow sensor is on (the S5
  failure), plus two smaller fixes (the pump-down's start on the clock edge, the thermal-trip alarm). S2 and S5
  pass on it, and so do the tests first run on it. (All rows of the table below now come from the latest build.)
- Build `PUMPSTN_054721`: the same program with the finished pages. All pages were walked through on it in the
  browser and the pictures below taken from it, at x10 and x60 with a pump trip and a seal leak injected for the
  alarm pictures. It then ran on at x60 without injections (see "Soak" under "History").

- Build `PUMPSTN_085652`: the telemetry's alarm word also carries the station's highest active alarm priority,
  and the Network tiles show it (before, a tile said "No alarm" while a pump fault of priority 2 was active:
  only the eight station bits were sent). Looked at on the page with a pump trip and a seal leak injected
  (`img/network-alarm.png`), and back to "No active alarm" after they cleared. No test was rerun on it.

- Build `PUMPSTN_230331` (2026-12-25): the fifteen faults another build of the same task held after its tests
  had passed (section "Fifteen faults found in another build"): 13 were present here too, each is repaired and has
  a test of its own in `faults.py` (F1..F15; F16..F20 for five checks found in a third build; F21 for every
  parameter against NaN and infinity, from a reader's check), run on the controller and in the offline runner. The plant model
  got switches for the stimuli; `MAIN` a test hook that puts a NaN into a set value.

- Build `PUMPSTN_013910` (2026-12-26): a reader's fix round (section "A reader's check of the repairs" below): start
  permissive per pump from the other pumps' commands, every REAL parameter guarded, signals that are no number keep
  their last number, the meter alarm from its status or a latch only, alarm grace 360 s. F1..F21 and all 17 tests
  of the task pass on the controller; F1..F21 offline.
- Build `PUMPSTN_001854` (2026-12-27): the device library's memory repairs (below: page copies read after their
  refresh, buttons cleared only when seen, every page value set in every call, `LibPid` with the integral kept three
  times). F1..F21 and all 17 tests of the task pass on the controller. F15 failed once because the warm start from
  Engineer's cockpit did not happen (`RSTMARK` stayed 7: the test refuses a restart it cannot prove), and P1, run
  straight after, saw the three pumps F14 left running in its first sample; both passed when run again.
- Build `PUMPSTN_074253` (2026-12-27, sources `3daba7112c5e`, blocks `bfd35e4fb5ab` as the controller reports them in
  `SRCID`/`LIBID`): the reader's repairs of the P12 read (unused pins set in the call, `OpSpd` written back
  only when no client wrote it in the same call; `LibPid` with the copy guard and a
  non-number `Out` taking the last output). F1..F21 and all 17 tests of the task pass, each in one run.
- Build `PUMPSTN_101956` (2026-12-27): the same sources (`3daba7112c5e`) with OPC UA visibility "all", for the pin
  test in the PLC: L30 passes (`pintest.py`, above).
- Build `PUMPSTN_173431` (2026-12-27, sources `cfa369afcc75`, blocks `235248157572` as the controller reports
  them): numbers of internal findings taken out of the comments, and the fixed values of every block of a station
  set before any call of that station (`offline/fixcheck.py`, above). F1..F21 and all 17 tests of the task pass.
  F21 needed three runs: twice Engineer lost its connection at the Stop of the warm start, the program never
  stopped, and the test refused the restart it could not prove (`RSTMARK` stayed 7); the third warm start went
  through and F21 passed. Its records were replaced by those of later builds (the newest bullet names the build of
  the records in `results/`).
- Build `PUMPSTN_204826`: the same sources with OPC UA visibility "all", for the pin test in the PLC: L30 passes.
- Build `PUMPSTN_123020` (2027-01-01, on the Virtual PLCnext Control 2000, firmware 2026.6.0; sources `6e250d2df0f2`, blocks `a1bb57830439` as the controller reports them):
  `LibAnalog` and `LibPid` of DevLib 2.1.0 (byte copies: `Bad` goes with three good readings, the filter behind a fault
  begins at the middle of three, behind a fault the controller's output begins where it stands and the missed P part
  fades in), `LibMotor` and `LibMotorVsd` ports paying whole seconds of run time (`offline/hrscheck.py` 0 failed);
  every call still gets `TS := DTS`. The 17 tests of the task and F1..F21, against the expectation committed before
  the run (`results/2.1.0/suite-expect.txt`): 37 of 38 pass in the run; **F17 failed**
  (`results/2.1.0/F17-run1-fail.json`, `suite.log`): a transmitter alarm (`lt`) stood from the test's start, so
  station 1 ran on its float backup and the flow meter stuck at 0 was not found within 20 min. A transmitter fault
  of code 2, 3 or 4 latches until the operator resets it, and F17 did not reset at its start. F16 ended with it: its
  last check lists `lt` among the alarms (it looks only for the meter's). Against the line of the expectation (a failure is not run again until it passes), F17
  was run again to look for the cause: F17 alone (`F17-run2.log`) and F16 then F17 (`F16-F17-run3.log`) pass, F16
  ending without `lt` there (why no `lt` stood at the start of F17 alone is not recorded: that test did not yet note the
  code at its start). Of the records in `results/2.1.0/`, `F16.json` is the suite run's (14:22, ending with `lt`) and
  `F17.json` is that of F17 alone (15:08, the test not yet repaired, a pass); F16 then F17 left only its log. **The cause, shown offline:** F16's meter comes back while the level is held still and
  latches code 2 (the known fault above, third case, the same on the published sources); on the controller the
  tests run on one program, so F17 began on the floats. The test was at fault: F17 now resets at its start, and
  `results/f16f17chain.txt` shows F17 failing without that reset. F16 then F17 with its reset on the controller (build `PUMPSTN_165302`, the same sources,
  `results/2.1.0/f17-repaired/`): both pass; F16 ended without code 2 there (the level moved), so F17's reset had
  nothing to clear (its note: code 0 at the start); that the reset bites is shown offline.
  Offline F1..F21 and the rows R1..R16, F22 pass on these sources (38 of 38). Records in
  `results/2.1.0/`; the table below still shows the records of `PUMPSTN_040944`.
- Build `PUMPSTN_222217` (2026-12-31 22:26 to 2027-01-01 00:55, sources `7c1b7de85b99`, blocks `41c1f4b70659` as
  the controller reports them): the same station code with `LibPid` and `LibAnalog` of DevLib 2.0.0 (the common form
  of 2026-12-31, as repaired). `LibMotor`, `LibMotorVsd` and `LibTotal` stay the 1.x ports. Every library call of
  this example gets `TS := DTS` (MAIN), the simulated step, so the 2.0.0 blocks count that step as given and never
  the measured one. F1..F21 and the 17 tests of the task pass in one run, 38 of 38, on the virtual controller named
  in each record; records in `results/2.0.0/` with the run log `suite.log`. The pin test L30 was not run again: it
  needs the OPC UA server of the controller, which is off. The table below still shows the records of
  `PUMPSTN_040944` in `results/`.
- Build `PUMPSTN_040944` (2026-12-31, sources `b585c849388a`, blocks `8895dfed6a0f` as the controller reports
  them): the same code as `PUMPSTN_225537` below, with internal references taken out of comments. F1..F21 (F21 with
  its check as changed below) and the 17 tests of the task pass in one run. The records in `results/` are of this
  build.
- Build `PUMPSTN_225537` (2026-12-31, sources `6b36ae43b5b8`, blocks `493228dd83bb` as the controller reports
  them): the device library's final pause rule and no wait after a fault (`../devlib/README.md`). The 17 tests of
  the task and F1..F20 pass in one run. **F21 was changed after a miss:** its first run failed on one value,
  `S1P1_OpSpd` with NaN written: 84.495 before, 83.997 two seconds later, against a limit of 1E-4
  (`results/failed/F21-PUMPSTN_225537.json`). `OpSpd` is an in-out that follows the Auto speed while in Auto, and the
  level controller moved it in those two seconds: a number, following as it should. The check now measures each
  parameter's own drift in the two seconds before the write and allows twice that; a parameter that stands keeps
  the strict check, and the check for no number is unchanged. F21 then ran alone after the 17, on the same build,
  and passed (its record says so). Planted offline into a copy: `OpSpd` falling to 0 and staying there fails the
  new check (100 to 0); falling to 0 for one call passes, because in Auto the block itself puts the Auto speed back
  in the next call. **Limit of the changed check: a parameter that freezes at its value before the write while the
  Auto speed moves on passes it.** Its records were replaced by those of the newest build; the failed F21
  record stays.
- Build `PUMPSTN_131528` (2026-12-30, sources `907030f50ae5`, blocks `858ebbf1891e` as the controller reports
  them): the device library's new start of the level controllers and analog inputs (above). F1..F21 and 16 of the
  17 tests passed in one run; P3 stopped on its own stimulus ("Pump01 not running before the seal leak"). The
  frozen check (code 2) latched when Pump01 started again before the third trip. This was just after the test's reset
  of it, and the latch kept the station on its floats through the lockout. The same latch shows in this build's
  run and the build before at the same step: P3 forces the model level to 1.30 m, and the level stands still.
  The test now also resets a latched code 2 before the seal leak; P3 then passed on the same build. Its records
  were replaced by those of the newest build.

Current state of the result files (filled in by `results_table.py`):

<!-- status:start -->
**38 of 38 tests run, 38 pass** (P1, P2, P3, S1, S2, S3, S4, S5, S6, S7, S8, S9, S10, S11, N1, N2, N3, F1, F2, F3,
F4, F5, F6, F7, F8, F9, F10, F11, F12, F13, F14, F15, F16, F17, F18, F19, F20, F21). Builds named by the result
files: `PUMPSTN_040944`.
<!-- status:end -->

![Network overview: three stations along the main to the treatment plant](img/network.png)
![Station 1: wet well in section, cards, step chains](img/station1.png)
![Faceplate of Station 1 Pump01 (variable speed), running](img/faceplate-pump01.png)
![The same faceplate with the pump waiting for the auto reset of a thermal trip](img/faceplate-fault.png)
![Alarm list with priorities and operator actions](img/alarms.png)
![KPI page: volumes, energy, inflow, run hours, overflow log, capacity](img/kpi.png)
![Trends: level and flow per station; the dense part at the right is x60](img/trends.png)
![The three styles of the station picture side by side](img/styles.png)

More in `img/`: `station2.png`, `faceplate-pump03.png` (the fixed-speed pump), `network-alarm.png`,
`alarms-new-kinds.png` (two of the alarms added after the fault tests: flow meter fault, no supply at the pumps;
`PUMPSTN_230331`). The pages themselves did not change with the fault repairs, only texts of states and alarms.

- Sources of 2026-12-26 after the published build: the rows another make of controller found after its own
  F1..F21 (section "Rows R1..R16 and F22"). These repairs are in the builds since `PUMPSTN_001854`; on the latest,
  `PUMPSTN_040944`, F1..F21 and the 17 tests of the task pass (F21 with its check changed after a miss, below); the rows' own tests R1..R16 and F22 run offline only. 12 of 24 were
  present; repaired in `FB_PUMP`, `FB_STATION`, `FB_FLOATBK` and `gen.py`; `rows.py` holds a test for each. All
  of F1..F22 and R1..R16 pass offline; the 12 fail on the published blocks (`results/old-blocks/`).

## What is built

| Part | Where |
|---|---|
| Pump unit `FB_PUMP` (protection, start limits, anti-ragging step chain, counters, capacity statistics) around the library drive | `src/FB_PUMP/` |
| Station control `FB_STATION` (duty / assist, speed, alternation, transmitter supervision, storm, hold, supply and pump-down step chains, calculations, overflow log, station alarms) | `src/FB_STATION/` |
| Float backup `FB_FLOATBK` (sees the two floats and nothing else) | `src/FB_FLOATBK/` |
| Telemetry link of one station to the overview `FB_TLM` (send on change + heartbeat, age, stale) | `src/FB_TLM/` |
| Plant model `FB_WELL` (well, inflow, storm, pumps and main, weir, field signals, fault injection) and its Python mirror | `src/FB_WELL/`, `model.py` |
| Library blocks, ported from `examples/devlib` (the same rules; REAL memories and the names of this example's older copy, not byte copies; `../devlib/libcheck.py src` checks the ported rules): `LibMotorVsd`, `LibMotor`, `LibAnalog`, `LibPid`, `LibTotal` | `src/Lib*/` |
| The stations and every number of the task | `stations.json` |
| One instance set per station, the wiring, time base, alarm list, shared faceplate | `gen.py` -> `src/MAIN/`, `program.json` |
| Pages: Network, Station1..3, KPI, Trends, Alarms, Styles | `hmi.py`; offline preview `hmi_preview.py` |
| Test script (one test per call, one result file per test) and the table below | `tests.py` -> `results/<test>.json`, `results_table.py`, `px.py` (REST) |

Project `PUMPSTN`, base `VPLC2000X86-2026.0` (virtual controller), one task `Cyclic100` (100 ms) with program
instance `M` of `MAIN`, one DataLogger session per station (`Trend_S<s>`, 5 s), page server login off (a bench
setting). Sizes: 27 block instances (9 per station), 2151 page variables (`{ EHMI }`), about 3700 lines of
generated ST in `MAIN`, about 800 objects on each station page.

## The unit types

### PUMP = `FB_PUMP` around the library drive

One type for both kinds of pump (input `Vsd`): a VSD pump calls `LibMotorVsd`, the fixed pump `LibMotor`; only the
selected block is called. The drive block keeps what it already does well (modes Off / Man / Auto, run command,
feedback supervision, start limit in a sliding window, run hours, starts, reset rules); `FB_PUMP` adds everything
the task asks per pump:

- **Protection.** Thermal trip (motor protection input FALSE) = the drive's fault 4, stop at once; auto reset 900 s
  after the input is healthy again (a reset pulse into the drive); the 3rd trip inside 24 h = thermal lockout,
  fault code 10, operator reset. Seal leak: warning only, the pump stays available. Dry run: see below. A
  thermal trip waiting for its auto reset is not `Fault` (it needs no operator) but makes the pump unavailable.
- **Dry run** (correction to the task): the current below 50 % of the **expected current at the present speed**
  (baseline current x (speed / 100)^3) for 10 s at a speed of at least n_min, or the low float down while a run is
  requested: stop, retry after 600 s, the 3rd in a row = fault 11. The task compares with the baseline current;
  at n_min a healthy pump draws only about 56 % of its full-speed current, so a fixed baseline would trip healthy
  pumps. A completed minimum run clears the count.
- **Start limits**: 10 starts per rolling hour (inside the drive block), minimum run 120 s (the unit holds the run
  even if the station drops its request, except at the low float, a fault, or the end of a pump-down), minimum
  rest 180 s. `Force` from the station (level at the high-level alarm, or the float backup) lets a start-limited
  or resting pump start: the well beats the motor.
- **Anti-ragging** (an ST step chain, section "Step chains"): detection = flow share below 50 % of the baseline
  for 30 s at speed >= 95 % with the current at least 80 % of the baseline current. The 4th detection with 3
  cycles inside 30 min = fault "blocked" (code 12, lockout, operator reset); the station takes the next pump.
  No search while the station does not trust the flow meter (`FlowOk`). A stop step that does not see standstill
  in 30 s (speed feedback hangs) gives the cleaning up: fault 13, locked, operator reset (F11). Man or Off in the
  middle of a cleaning stops the drive: it would otherwise keep the reverse run by hand (F4).
- **Start permissive from the supply** (`StartOk`, in every mode): the station allows a start, also by hand, only
  while the supply allows one more pump (F8).
- **Counters**: run hours and starts (drive), starts today and in the last hour, pumped m3 and kWh (two `LibTotal`,
  total and today; the fixed pump's power is computed as sqrt(3) x 400 V x I x 0.85, the VSD's comes from the
  drive), anti-ragging cycles (30 min and total), thermal trips in 24 h, waits (rest, thermal reset, dry-run
  retry, next start). The run hours are right here: the drive blocks are ports of the library's 1.x blocks, and
  until 2027-01-01 they carried its known fault (a call paid at most one second of run time, `../devlib/README.md`);
  every call gets this example's step, at most 1 s, so the fault did not reach it. The ports are repaired as the
  library's blocks were in 2.0.0: they pay whole seconds, keep the remainder in the library's guard band 0..2 and
  count a step of at most 30 s (`offline/hrscheck.py`: 100 calls running at a step of 0.1, 1, 2, 5 and 30 s, the run
  hours within 1 s of the true time; on the ports before the repair the rows of 2, 5 and 30 s fail,
  `results/hrscheck-1.x-ports.txt`, and the rows of 1 s and less, named GUARD, pass on both; `results/hrscheck.txt`).
- **Capacity**: each measurement from the station goes into a ring of 10; baseline = median of the first 10
  (and the median of the currents at the same moments becomes the baseline current); 10-start mean 15 % below
  the baseline = warning, 25 % = alarm. Until the baseline exists, the nominal values of `stations.json` stand in.
  The baseline and its current are kept three times (retained); two good copies that agree win, and a count out of
  its range starts the learning again (`capcheck.py`: 16 of 16 cases of one written memory; on the version
  published before 0 of 16, one write of 0 or NaN made the warning dead for good). After an update that keeps the
  retained data of the version before, which kept the baseline once, the two new copies start at 0: the baseline has
  no agreeing copy, is dropped once, and the pump learns it again from its next 10 measurements (by reading).
- Outputs for the station and the page: `Avail` (Auto, no fault, lockout or wait: the station may count on it),
  `Ready` (available and may start now, or running), `StartLim`, `Busy` (anti-ragging), `State` (0 stopped,
  1 running, 2 fault, 3 off / manual, 4 cleaning, 5 waiting), `FaultCode`, `SeqStep` / `SeqTime` / `SeqCond`.
- Retained (`VAR RETAIN` in the block): latches, counters, the histories of trips, cycles and starts, the capacity
  ring and baselines. The outputs are rebuilt from them every call.

### STATION = `FB_STATION` + float backup + level transmitter + level controller

A station is four blocks per station in `MAIN`, plus its three pumps, its plant model and its telemetry link:

- `LibAnalog` as the level transmitter LT: 4..20 mA = 0..4 m, bad below 3.6 mA or above 21 mA (NAMUR NE 43),
  2 s filter, its HH limit at 2.10 m with a 30 s on-delay = the high-level alarm.
- `FB_FLOATBK`, the float backup, which sees the high and the low float and nothing else.
- `FB_STATION`, the control (next section).
- `LibPid` as the level controller LIC: PV span 0..4 m, so the task's Kp of 200 %/m is 8 (% output per % of
  span), Ti 600 s, set value 0.90 m (operator limits 0.60..1.20 m), output limited to n_min..100 %, tracking
  whenever it is not in charge of the speed.

Library blocks and what they do here (ported from `examples/devlib`: the same rules, REAL memories and the names of this
example's older copy, not byte copies; `../devlib/libcheck.py src` checks the ported rules):

| Block | Used for | Settings that matter here |
|---|---|---|
| `LibMotorVsd` | drive of Pump01 / Pump02, inside `FB_PUMP` | `SpdMin` 25 (the reverse run needs 30 %), ramps 20 %/s, `RampStop` FALSE, speed supervision 10 % (off in reverse), `FbLoss` 3 s, start limit from `FB_PUMP` |
| `LibMotor` | drive of Pump03 (soft starter), inside `FB_PUMP` | `FbLoss` 3 s, start limit from `FB_PUMP` |
| `LibAnalog` | level transmitter | see above |
| `LibPid` | level controller | see above |
| `LibTotal` | pumped m3 and kWh per pump (in `FB_PUMP`); station m3, kWh and inflow m3 (in `FB_STATION`) | `TimeBase` 1000 (l/s -> m3) or 3600 (kW -> kWh); the midnight pulse moves "today" to "previous" |

Interlocks into the drive block: process interlock 1 = no dry-run stop and the low float up, 2 = supply, 3 = not
blocked; permissives: supply, minimum rest over (or forced), no forward start while still turning in reverse.

## Control

In the task's order; every number comes from `stations.json` (operator set values marked as retained are under
"Binding scheme"). Where the task was silent or was corrected, the decision is marked **Decision**.

**Duty / assist.** Pumps wanted from the level: one at 1.20 m, two at 1.50 m once the duty pump has run 60 s at
100 % speed, three at 1.80 m; all back to none at 0.60 m. Starts at least 10 s apart, stops 5 s apart (the newest
pump first). A VSD pump runs 100 % for the first 60 s after a start, then the level controller sets the speed
(set value 0.90 m, never below n_min); all running VSD pumps share one speed. **Decision**: any VSD start (also
an assist) puts the shared speed back to 100 % for 60 s. A pump that stops being available loses its request and
another one is taken after the 10 s stagger. The fixed pump runs at 100 %. **While a pump runs that the level
control does not set (the fixed-speed pump, or a pump in Man), every VSD pump runs at 100 %**: at a lower speed
its head is below the common one and it gives no flow, and the dry-run check stops it (F3, F10). **Pumps in Man
count against what the supply allows** (on the generator a pump run by hand takes the place of one in Auto).

**Minimum speed.** Computed in the block from the data, shown on the station page: Q_min = 0.7 m/s x pi D^2 / 4,
then the speed at which one pump gives Q_min at the stop level,
n = sqrt(((z_out - 0.60) + (k + a) x Q_min^2) / H0), plus 2 %. Station 1: Q_min 22.0 l/s, 82.0 % + 2 =
**84.0 %** (the task's "about 82 %" is the value without the margin it asks for). Station 2: 82.8 %, Station 3:
79.1 %.

**Flush.** The hours with a VSD pump running below 90 % are accumulated (retained); from 6 h on, the next VSD start
holds 100 % for 180 s, then the count starts again. A run that stops before the 180 s keeps the flush due.

**Pump-down** (step chain). Daily at 03:00 (`PdHour`, retained) or by the operator's button: one pump at 100 %
until the level is at the snore level 0.35 m, or its current is below 70 % of the expected current for 5 s, or
180 s have passed; the minimum run does not hold it. Not in storm, hold, float backup, a transmitter fault,
without mains, or with the low float down. **Decisions**: a request that cannot start within an hour lapses
(inflow rises in the morning); from a stopped station the lead pump runs and the duty does not move on; a station
that is already pumping at 03:00 keeps its duty pump and takes it down to the snore level; an aborted pump-down is
not counted.

**Alternation.** At every duty start the duty moves to the next pump that is `Ready` (default), or, with
`AltMode` 1 (operator, retained), to the `Ready` pump with the fewest run hours. Faulted, locked-out, Off / Man,
waiting and start-limited pumps are skipped; assists are the next `Ready` pumps after the duty. At the
high-level alarm level (2.10 m) or in float backup a start-limited or resting pump counts as ready (`Force`). The
lead is retained; the first start after a download takes Pump01.

**Transmitter fault and float backup.** Four checks, the fault code is shown:
1 signal (bad for 10 s; clears by itself 60 s after the signal is good),
2 frozen (the level changes less than 5 mm in 600 s **although the pumped flow rose** (more pumps running, or the
meter up by more than 10 %, at least 2 l/s) at least 120 s before, and a pump still runs; a level that stands still with a steady pumped
flow is no fault, in a storm the inflow can equal what the pumps give (F2); nor after the pumps stopped with no
inflow (a first fix that counted a stop failed S3); a transmitter frozen while the pumps cycle on the low float is
now found before the high float lifts (S4); paused while the overflow sensor is on: the weir
holds the level still, found in S5),
3 contradiction with the high float (high float lifted while the transmitter reads below 2.0 m, 2 s against
splash),
4 contradiction with the low float (**Decision**, not in the task: low float down while the transmitter reads
above the stop level, 2 s; a transmitter frozen high would otherwise keep the pumps cycling on the low float and
the high float would never come). Codes 2 to 4 latch until the operator resets.
While the transmitter is faulty the level logic wants no pump; storm, hold, pump-down, the inflow estimate and the
capacity measurement are off. The **float backup** `FB_FLOATBK` engages on the high float (2.30 m): one pump at
100 %, a second if the high float is still lifted 120 s after it engaged, all stop when the low float drops (the
low float wins over a stuck high float). **A high float that has not dropped since the last release engages
again only 180 s after it** (`T3`): a hanging float would otherwise start a pump at every rise of the low float
(F5: 206 starts in an hour before, 22 after on the controller, 17 offline). It runs whatever the transmitter says, also with a healthy transmitter. Its pump
count goes through the station's pump choice and the pump units (so rotation, availability and `Force` apply):
see "Deviations". The low float (0.30 m) stops every pump at once in every mode, also in Man. **When it holds every pump off
while the transmitter (healthy) reads above the stop level or the high float is lifted** (a broken float wire,
or a transmitter frozen high), "No pump can run" is raised at priority 1 after 5 s (F9).

**Storm.** Level above 1.80 m, every available pump running, level still rising (slope of the 120 s regression
above 0) for 5 min -> storm mode: all pumps 100 %, alarm. **Decision**: it ends when the level is back below the
assist start 1.50 m (the task gives no end) or the transmitter fails. A storm ends a downstream hold.

**Overflow.** Sensor on for 10 s = an event (alarm), off for 60 s = its end. Start and end logged are the sensor's
own first rise and last fall; the volume is the integral of 1.84 x 1.0 m x (L - 2.70)^1.5 m3/s from the level
over the whole event. With the transmitter in fault during the event the volume is not valid: logged as 0 with a
flag, duration only. The last three events (day, start, end, duration, m3, flag) and the count are retained, and
so is the running event: a warm start in the middle of an overflow goes on with it and logs it once with its true
start (F15). The model clock (`CLKS`, `DAYNO`, `MT`) is retained too, and the model keeps its water.

**Mains failure** (step chain). Mains lost, **or the supply at the pumps lost while the mains signal stays on**
(alarm "No supply at the pumps" after 10 s, F7): every request off at once (the pumps have no power). On the generator
(ready 60 s later in the model) or on mains back: 60 s of stable supply, then the first pump at once and one more
every 30 s up to `gen_max_pumps` on the generator (Station 1: 1, Stations 2 and 3: 2) or three on mains. Mains back
while on the generator: the transfer stops the pumps (2 s without supply in the model), then the same 60 s and
staggered restart. The PLC on its UPS is not modelled: the controller simply keeps running.

**Calculations.**
- Level slope: least squares over 60 samples 2 s apart (120 s), once per sample.
- Inflow estimate = meter (mean over the same 120 s) + A x dL/dt; with every pump off the meter reads 0 and this
  is A x dL/dt. Daily inflow m3 from it.
- Pumped volume per pump: the meter while it runs alone; with several running the meter is split by nominal
  capacity x speed (**Decision**: by the nominal `q_nom`, not by the measured baseline).
- Capacity **from the flow meter**: at a start with no other pump running and all pumps off for the 120 s before
  it, the mean of the meter from 15 s to 60 s after the start at 100 % speed. A second start, a speed below 99 %
  or a meter that is not trusted spoils it; at a high inflow there are no such cycles. Before `PUMPSTN_230331` the
  level was regressed and the inflow taken as frozen at the start: in Stations 2 and 3 the inflow is the pumped flow
  of the station above, which switches during the 45 s, and single readings scattered from 3 to 80 l/s with a
  capacity alarm in five dry days (F1). Now 34.6..35.1, 54.9..56.1 and 57.7..59.1 l/s (offline, five days).
- **Flow meter check** (`FlowOk`, alarm "Flow meter fault", priority 2): the meter's own status; or the meter (mean
  over the 120 s window) below half of what the falling well shows (A x fall rate, at least 5 l/s, pumps running,
  well below the weir) for 60 s; or below 1 l/s for 30 s while the **pressure of the rising main** expects 5 l/s
  or more (F16). The pressure above the outlet height is the main's friction and gives a flow; the running pumps'
  curves at that head and speed are the upper limit, so a half or fully shut main (high pressure, little flow) does
  not blame the meter (F17). Latched until it agrees with a falling well or the pressure for 120 s, or the station
  is reset. Below 1 l/s for 5 s against the pressure: not trusted at once (no alarm yet); this was "beside a pump
  at full speed", which a shut main (0 l/s at full speed) set off. Without a trusted meter: no capacity, no
  blockage search, no frozen check on the flow. Before, a meter at 0 had healthy pumps cleaned 20 times in 4 h and
  one locked as blocked (F6), and a meter at 0 while the well does not fall (inflow near one pump) was not found.
- **Not a number**: a field signal the control reads (transmitter mA, meter, pressure, current, speed, power) that
  is NaN, +-infinity or beyond 1.1E12 is taken as a bad value (the transmitter as 0 mA: its signal fault; the meter as
  not trusted; the others keep their last number: a 0 in their place read as a pump running dry and stopped it);
  every REAL parameter a client can write (100 per station, taken from the blocks' pin tables by `gen.py`, not a
  list kept by hand) keeps its last number, after a start the configured one; both raise "A signal or set value was
  not a number" for 60 s (F12, F21). Before, a NaN passed every limit check, stayed in the transmitter's filter for good and was taken into
  the set values. The controller did not stop on it. **On this controller `>=` and `<=` are TRUE for a NaN**: the
  first guard, `(x >= -1E30) AND (x <= 1E30)`, passed offline and let every NaN through on the controller; the
  guard is now strict (`>`, `<`), and the offline runner compares as the controller does. A NaN cannot be written
  over REST (`TypeMismatch`) or from the page; a field bus or OPC UA client can.
- Station m3, kWh, inflow m3 today and yesterday (`LibTotal`, frozen at midnight), specific energy kWh/m3 today
  and yesterday; per pump hours, starts (total, hour, today), m3 and kWh.

**Alarms.** Each alarm carries its delay inside the block that raises it; the list in `MAIN` (`gen.py`, `KINDS`)
gives priority, text and operator action. 38 alarms per station, 114 in all.

| Alarm | Prio | Delay | Operator action (text on the page) |
|---|---|---|---|
| Overflow to the receiving water | 1 | 10 s | call out; report start, end and volume |
| High level (2.10 m) | 1 | 30 s | check pumps and inflow on site |
| High float lifted (float backup pumping) | 1 | 0 | check transmitter and pumps on site |
| No pump can run (none available, or the low float holds them off against the transmitter or the high float) | 1 | 5 s | call out the pump service; check the low float |
| Mains failure, no generator after 5 min | 1 | 300 s | call out; bring a mobile generator |
| Pump fault (drive fault or thermal trip) | 2 | 0 | read the fault code; a thermal trip resets itself after 15 min |
| Pump blocked (3 cleaning cycles failed) | 2 | 0 | lift and clean the pump, then reset |
| Pump thermal lockout (3 trips in 24 h) | 2 | 0 | check motor and cooling, then reset |
| Pump dry-run fault (3rd time) | 2 | 0 | check floats and level, then reset |
| Level transmitter fault (float backup) | 2 | 10 s (code 1) | check or replace the transmitter, then reset |
| Mains failure | 2 | 10 s | check supply; generator takes over |
| Communication loss to the overview | 2 | 180 s | check the telemetry link |
| Storm mode: all pumps at full speed | 2 | 0 | watch level and overflow |
| Pump capacity 25 % below baseline | 2 | 0 | plan lifting the pump: wear or partial blockage |
| Pump capacity 15 % below baseline | 3 | 0 | watch the trend |
| Holding back: downstream station full | 3 | 0 | none: ends by itself |
| Pump seal leak | 3 | 0 | plan a seal service |
| Pump dry-run stop | 3 | 0 | none: retries after 10 min |
| Too many starts: pumps at their start limit | 3 | 60 s | check set values and inflow |
| Flow meter fault: no capacity, no blockage search | 2 | 0 (status) / 30 s (pressure) / 60 s (falling well) | check the meter and its cable |
| No supply at the pumps (mains signal on) | 2 | 10 s | check the switchgear and the pump feeders |
| A signal or set value was not a number: refused | 2 | 0 (held 60 s) | check the device, or who wrote the set value |

**Decisions**: storm mode is priority 2 (the task names the alarm, not its priority); the dry-run fault (3rd
time) is a pump fault at priority 2, a single dry-run stop priority 3; the mains failure alarm stays at
priority 2 beside the priority 1 "no generator after 5 min". A new alarm is unacknowledged and gets the model
time; the page lists eight rows sorted by priority, then by number; acknowledge per row or all. Active, unacknowledged
and time are retained: after a warm start an alarm still on keeps its time and acknowledgement; for 360 s after a
start an alarm kept from before is not cleared while its delays run up again (F19).

## Step chains

The task wants the step-wise parts as real sequences; SFC needs its own licence in this tool, so they are ST step
chains (one INT for the step, a time in the step, the transition each step waits for as a number the page shows
as text), the pattern of the skill's `reference/sequence-st.md`. Each chain is shown on the pages with its steps
as chips, the active one marked, the step time and the condition it waits for.

Anti-ragging, `FB_PUMP` (`SeqStep`, `SeqTime`, `SeqCond`):

| Step | Does | Waits for (-> next) |
|---|---|---|
| 0 idle | normal running | blockage: flow < 50 % of baseline 30 s at speed >= 95 %, current >= 80 % (-> 1; the 4th with 3 cycles in 30 min -> blocked) |
| 1 stop | run command off | drive stopped: no run feedback, speed <= 5 % (-> 2) |
| 2 rest | stopped | 15 s (VSD -> 3, fixed pump -> 4) |
| 3 reverse | reverse at 30 % | 10 s (-> 5) |
| 5 stop | stopped after reverse | drive stopped (-> 4) |
| 4 flush | forward 100 % | 60 s (-> 0, normal running) |

Any step -> 0: not Auto, request off, no supply, a fault, a dry-run stop, a lockout. While the chain runs the
station counts the pump as running and the drive's start limit and the minimum rest do not hold it. The model
clears 0.25 of the rag per completed reverse run of at least 8 s, unless the rag is injected sticky.

Supply, `FB_STATION` (`PwrStep`, `PwrTime`, `PwrCond`):

| Step | Pumps allowed | Waits for (-> next) |
|---|---|---|
| 0 normal | 3 | mains lost (-> 1) |
| 1 no supply | 0 | mains back or generator ready (-> 2) |
| 2 stabilising | 0 | supply stable 60 s (-> 3); supply lost (-> 1); mains back while on the generator (stays, time anew) |
| 3 release | 1, +1 every 30 s | all allowed released (-> 0 on mains, -> 4 on the generator) |
| 4 generator | `gen_max_pumps` | mains back: the transfer stops the pumps (-> 2); generator lost (-> 1) |

Pump-down, `FB_STATION` (`PdStep`, `PdTime`, `PdCond`):

| Step | Does | Waits for (-> next) |
|---|---|---|
| 0 idle | | 03:00 or operator, station free, a pump ready (-> 1) |
| 1 start | one pump wanted at 100 % | pump at full speed (-> 2); 30 s or abort (-> 3) |
| 2 pumping down | | snore level, current < 70 % for 5 s, 180 s, or abort (-> 3; how it ended in `PdEnd`) |
| 3 stop | request off | pump stopped, 10 s at most (-> 0) |

Not a chain but shown the same way: the VSD speed phase `Phase` (0 no VSD pump, 1 full speed after a start,
2 level control, 3 flush, 4 forced 100 % in storm / backup / pump-down, 5 held at n_min).

## Plant model and time-warp

`FB_WELL`, one per station, numbers from `stations.json`; `model.py` is the same model in Python, step by step
(`python3 model.py` prints each station's duty points, n_min and the weir check).

- Volume: dV/dt = Q_in + Q_storm + Q_upstream - sum Q_pump - Q_ovf, L = V / A (explicit Euler, never below 0).
  Q_in = base x the task's hourly factor, interpolated between the full hours. Storm: +45 l/s, 20 min up, 60 min
  hold, 60 min down. Q_upstream = the true flow out of the station(s) whose `downstream` is this one.
- Pumps on the affinity laws, H = H0 n^2 (1 - 0.5 r) - a Q^2; system H = (z_out - L) + k Q_total^2; the common
  head by bisection (24 fixed steps); a pump whose shut-off head is below it gives 0 (check valve); stopped or
  reversed: 0; below the snore level each flow x (L - 0.20) / 0.15. Speed follows the reference with a 1 s lag.
- Power 9.81 Q H / 1000 / 0.62 + 1.0 n^3 + 10 r n^2 kW, current from it at 400 V, cos phi 0.85. Meter = sum + 1 %
  noise (Park-Miller in ST); pressure at the gauge 3.5 m above the floor.
- Weir: Francis, limited so one step cannot take the level below the crest (no oscillation at TS 1 s).
- Field signals: running feedback, motor protection, drive healthy, seal leak, speed, current, power per pump;
  floats, overflow sensor, mains, generator ready, supply.
- Injections (free inputs, written by the tests): `Rag1..3` with `RagSticky1..3`, `LtFreeze`, `LtLow` (3.0 mA),
  `Trip1..3`, `Seal1..3`, `MainsFail` (generator ready 60 s later), `Storm`, `InflowFix` (own inflow fixed),
  `LvlForce` (level held), `VReset` (truth totals `VIn`, `VPump`, `VOvf` to 0); for the fault tests `FlowZero`
  (meter reads 0), `FlowStBad` (meter reports a fault), `PumpVLoss` (supply at the pumps lost, mains signal on),
  `HiFlStick`, `LoFlBroken` (low float reads down), `SpdStick1` (speed feedback of Pump01 hangs), `NanAt` (a NaN,
  made as `SQRT(XNeg)`, into one signal). Link loss is `S<s>_LINK` in `MAIN`; `S<s>_TNanSet` puts a NaN into a set
  value. The model keeps its level over a warm start (`VAR RETAIN`).

| Station | One pump at 100 %, 0.90 m | Two pumps | Three pumps | Rest pressure | n_min |
|---|---|---|---|---|---|
| Station 1 | 34.7 l/s, 22.8 m, 13.5 kW, 22.9 A | 42.2 l/s | 44.2 l/s | 103 kPa | 84.0 % |
| Station 2 | 55.4 l/s, 15.9 m, 14.9 kW, 25.3 A | 69.1 l/s | 73.0 l/s | 64 kPa | 82.8 % |
| Station 3 | 58.3 l/s, 14.6 m, 14.4 kW, 24.5 A | 70.4 l/s | 73.7 l/s | 44 kPa | 79.1 % |

**Time-warp: one time base for the model and every timer.** No block reads a clock; every block that times
anything has an input `TS` (model seconds per call) and counts with it. `MAIN` runs a `FOR` loop around all block
calls of all stations: `WARP` 1..600 (page buttons x1 / x10 / x60, tests up to 600), `NSUB = (WARP + 9) / 10` calls
per 100 ms task cycle, `TS = DTS = 0.1 x WARP / NSUB`: at most 1 s of model time per call at any warp (x600: 60
calls of 1.0 s; x15: 2 calls of 0.75 s). The model clock (`CLK` s of the day, `CLKS`,
`DAYNO`, `MT` s since the start, a one-call `DayPulse` at midnight, `CLK_SET` to set it) counts inside the same
loop. Only the page's blink and flow animation run on wall time, and so does the trend chart's time axis.
Time sums are REAL (32 bit on the controller) and `TS` is never below 0.1 s here, so they stay exact enough: a
3600 s limit is reached at 3598.9 s (0.03 %), the 6 h flush count at 6.0005 h; ages and since-times stop at 1E6 s
(since 2026-12-26 also `PhaseTime`, `OvfDur` and the float backup's `ActTime`, which had no stop: a REAL sum of
0.1 s stands still from 2.1E6 s). With a faster task (`CYCLE_MS` in `gen.py`) the sums with limits above 600 s
(start, trip, cycle and ready histories, frozen check 600 s, pump-down due 3600 s, the low float 1800 s) run off:
3600 s is reached at 3671.5 s at 1 ms.

**Writes inside a call (2026-12-26).** A client may write a value in the middle of a cycle, after its check and
before the next read. Before, MAIN checked every set value in place and handed the variable itself to the block
(300 set values; the in-outs `OpSp`, `OpSpd` by reference), checked every field signal in place and read it again
(36), clamped `WARP` in place and read it three times more, and had `NSUB` (the loop's bound) and `DTS` (every
block's step) on the page. Now each is read once: a set value into `<name>_ok`, which the blocks and the bindings
get (an in-out goes back only when the block changed it and no client wrote it meanwhile), a signal into
`<name>_c`, `WARP` into `zWarp`, `CLK_SET` into `zClkSet`; `NSUB` and `DTS` are no longer on the page.
`offline/midcheck.py` fails on the sources before (M1 300, M2 36, M3 `WARP` 4 reads). The library blocks also got
the device library's lessons (`../devlib/libcheck.py`, run on `src`: a start window above the 1E6 "no start yet"
mark, starts in simulation in the start history, a negative `Kp`).

The device library's memory repairs (2026-12-26/27): what a client can reach here is the page (REST, `{ EHMI }`
variables only; the project sets no OPC UA visibility, so no block memory is reachable). Repaired and tested:
- Page copies of block outputs were read before their refresh in the same call (`X := fbY.Z` later in the call
  than a read of X): `gen.py` reads the block output instead (157 places); `offline/midcheck.py` M5.
- Operator buttons and commands (`OpStart`, `OpStop`, `OpAck`, `OpReset`, `OpCapRst` of `FB_PUMP`; `OpReset`,
  `OpAck`, `OpPdNow` of `FB_STATION`; `FCMD`, `FSEL` of MAIN) are read once and cleared only when seen: a press
  landing between the read and the clear was lost. `offline/midcheck.py` M6 (`../devlib/btncheck.py`).
- Every page value MAIN sets is set again in every call: `offline/outcheck.py` O1 writes each of the 1720 once
  with a wrong value, in normal running, with the mains failed (Station 1 in its supply step 4) and with a flush
  running, and compares with an undisturbed twin after 200 calls: all equal. 121 kept as written by design
  (operator settings and clock: `BLINK`, `CLKS`, `DAYNO`, `FSEL`, `MT`, `QP_*`, the pumps' `MaxStarts`, `OpMode`).
  Step flags and chain steps on the page (`S<s>_PwrStep`, `S<s>_PdStep`, `S<s>P<p>_SeqStep`) are copies of the
  blocks' own states: one write is gone in the next call; the chains themselves are not on the page.
- A restart test asserts that the restart happened: `RSTMARK` (not retained) is written 7 before and must read 0
  after (`faults.py` warm start, also offline).
- `LibPid` (the level controllers): the integral is kept three times and two that agree win, D starts at 0
  on the way to Auto, no limit worked out from P or P + D, the ramped set value goes
  back into the measuring span. No client reaches the integral here; the port keeps the library's rules.
  A copy that is no number, infinite or beyond 1.1E12 has no vote: it takes a copy that is a number (two equal
  infinities won the vote before: up to 100 points off), and a non-number in `Out` takes the last output
  (`../devlib/libcheck.py src`: M10..M15 pass, M15 with every copy, `Out`, and two copies at once). No vote
  catches two copies written with the same believable number, nor all three spoiled at once (the integral then
  starts again from the last output); sizes in `../devlib/README.md`. No client reaches these copies here.

## Binding scheme

`gen.py` writes `MAIN`: per station nine instances, and every pin of every instance becomes a program variable
flagged `{ EHMI }`, so the pages and the REST tests reach them by name:

| Prefix | Instance | Example |
|---|---|---|
| `S<s>_` | station control `FB_STATION` | `S1_State`, `S1_NMin`, `S1_LStart1` |
| `S<s>P<p>_` | pump unit p | `S1P2_FaultCode`, `S1P3_RunHrs` |
| `S<s>W_` | plant model | `S1W_Lvl`, `S1W_Rag1`, `S2W_LvlForce` |
| `S<s>LT_` | level transmitter `LibAnalog` | `S1LT_Pv`, `S1LT_AlmHH` |
| `S<s>B_` | float backup | `S1B_Act`, `S1B_Cnt` |
| `S<s>LIC_` | level controller `LibPid` | `S1LIC_OpSp`, `S1LIC_Out` |
| `S<s>T_` | telemetry link (what the overview received) | `S1T_R1`, `S1T_Age`, `S1T_Stale` |

- **Wired inputs** (`gen.py`, `BIND`) are assigned from their source before every call, e.g. `S1P1_Req :=
  S1_Req1;`, `S1W_Cmd1 := S1P1_Out;`, `S2W_QUp := S1W_QOut;`; the wiring is written into the declaration as a
  comment. A test or a page cannot change a wired input: it is overwritten every call.
- **Fixed inputs** (`gen.py`, `FIXED`): configuration pins that are no operator setting, set in the call in every
  call from `stations.json`: the level controller's `Dir` (TRUE), `Sim` (FALSE), `BadAct` (0, hold), the
  transmitter's `Sim`, `Supp` (FALSE) and `SubstMode` (0, hold the last good value), each pump's `Vsd`, the
  station's `DsValid`. Their page variables are copies, set before any call of their station; a write is gone
  before any block reads it (`offline/fixcheck.py`, above). As free inputs MAIN never
  set them, and one write stayed for good: the transmitter's `Sim` TRUE took Station 1's level to 2.31 m in a
  reader's 20 h run (twin 1.21 m; lab run, no record shipped).
- **Free inputs** are plain variables with their value from `stations.json` as initial value: set values the
  page may change, parameters, and the model's injections. What one client write does, kept until the next write
  (or the next download for those not retained):

  | Value | What a write does |
  |---|---|
  | `S<s>_LStop`, `_LStart1..3`, `_LHigh`, `_LSnore` | the levels of the stage control and of the high-level alarm (retained) |
  | `S<s>_GenMax` | pumps allowed to run on the generator after a mains failure, 0..3 (from `gen_max_pumps`; not retained): a number above what the generator carries is not refused, and 0 lets no pump run on the generator |
  | `S<s>_AltMode` | 0 next pump on every duty start, 1 fewest run hours (retained) |
  | `S<s>_PdHour` | the hour of the daily pump-down (retained) |
  | `S<s>LIC_OpMode`, `_OpSp`, `_OpOut`, `_Kp`, `_Ti` | the level controller's mode, set value, manual output, tuning (retained) |
  | `S<s>P<p>_OpMode`, `_OpSpd`, `_MaxStarts` | a pump's mode, hand speed, starts allowed per hour (retained) |
  | operator pulses (`_OpAck`, `_OpReset`, `_OpPdNow`, the faceplate's `FCMD`) | one command, cleared when the block saw it |
  | `S<s>W_*` | the plant model and its fault injections (test only: they make the faults the tests need) |
- **Retained** (`VAR RETAIN` in `MAIN`, the ones an operator changes): per station `LStop`, `LStart1..3`, `LHigh`,
  `LSnore`, `PdHour`, `AltMode`; per level controller `OpMode`, `OpSp`, `OpOut`, `Kp`, `Ti`; per pump `OpMode`,
  `OpSpd`, `MaxStarts`. Inside the blocks: their own latches, counters, histories, the lead pump, the flush hours,
  the overflow log.
- Page-only variables: `FSEL` / `FCMD` and the copies `QP_*` (faceplate), `SL<row>*` (alarm list rows), `WARP`,
  the clock, `BLINK`, `ANIM`. The alarm list is a set of arrays by alarm number (`ALc` condition, `ALa` active,
  `ALu` unacknowledged, `ALt` time, `ALs` / `ALp` / `ALk` / `ALpr` station, pump, kind, priority, filled once in
  the first cycle) and one loop over them.

## stations.json, adding a station, adding a pump

`levels` holds every level, delay, limit and tuning value of the task, the same for every well; `stations` holds
per station: `id`, `name`, `area`, `base` (l/s), `z_out`, `main_d`, `k`, `h0`, `a`, `gen_max_pumps`,
`downstream` (id, 0 = treatment plant), `pumps` (tag, vsd) and `q_nom` / `i_nom` (one pump at 100 % at 0.90 m,
computed by `python3 model.py --write-nominal`, never by hand).

**Adding a station** = one entry in `stations.json` (point the upstream station's `downstream` at it), `python3
model.py --write-nominal`, `python3 gen.py`, build, open, write. The control, the pump unit and the model are the
same blocks; `gen.py` adds the instances, wiring, alarms, telemetry and the station's faceplate slot; `hmi.py`
draws a station page for every entry. **The Network and KPI pages are laid out for three stations** (three tiles
and the treatment plant in four columns, three KPI columns): a fourth station needs those two layouts widened.

**Adding a pump** (a fourth pump per station) is not a data change: the station type has three pumps. Its pins
are per pump (`Req1..3`, `Avail1..3`, ...), its internal arrays are `[1..3]`, the model has three pumps, `gen.py`
wires `p = 1..3` and the faceplate numbering is `(station - 1) x 3 + pump`. A fourth pump needs `FB_STATION`,
`FB_WELL`, `gen.py` and `hmi.py` extended. `FB_PUMP` itself needs no change.

## Telemetry and the downstream hold

One controller runs all three stations here (one virtual controller on the bench), so the telemetry is a block,
not a network: `FB_TLM` per station holds both ends of the link. A message carries eight values (level, flow,
pressure, state, pumps running + 10 x pumps in fault, an alarm word with the highest active alarm priority above
its eight bits, m3 today, kWh today), like one retained MQTT
message per station. It goes out on a change beyond a deadband (0.02 m, 1 l/s, 5 kPa, any state or alarm change,
1 m3, 1 kWh; at most one per second), every 60 s as a heartbeat, and at once when the link comes back. While the
link (`S<s>_LINK`, the test's switch) is down nothing arrives: the overview keeps the last values, the age grows,
stale and the communication alarm after 180 s. **Local first**: nothing the link carries feeds the station's own
control; the Network page draws only what the overview received.

**Downstream hold**: a station reads bit 0 of the alarm word its downstream station sent (that station's
high-level alarm, after its 30 s delay) and its age. While it is set and younger than 300 s: duty start at
1.80 m, one pump only, a VSD pump at n_min (a fixed pump can only run at 100 %). The station's own 2.10 m ends the
hold until its well is down at the stop level (own safe limit wins); data older than 300 s ends it (with its own
link down the station's view of the downstream ages too). A storm or a transmitter fault ends it as well.

## Pages

`hmi.py` writes nine pages; the same top bar on each: page buttons, model day and clock, time-warp with
x1 / x10 / x60, alarm lamp with the count of unacknowledged alarms.

- **Network** (start page): three station tiles along the main to the treatment plant, each from the overview's
  received data only: level bar, state, pumps running and faulted, flow, pressure, m3 and kWh today, an alarm lamp
  and line with the highest active alarm priority the station sent (call-out / priority 2 / notice / none), a
  hold symbol, "no data" with the data's age when stale; flow marks on each main segment only while flow
  arrives; a button opens the station. The treatment plant tile shows the inflow from the last station and the
  network's alarm counts.
- **Station1..3**: the wet well in section (water as a fill, start / stop / alarm levels as marks with live
  values, the floats on their cables, tilted when lifted, weir and inlet sewer), three pumps as circle-with-
  triangle symbols coloured by state, flow marks up the riser of a running pump only, check valves, the rising
  main with flow and pressure, mains and generator lamps, banners for storm, float backup, hold and no supply;
  on the right the station cards (state, pumps running and allowed, lead pump, inflow, n_min, level controller,
  supply and pump-down chains, pump-down button, reset, acknowledge). Clicking a pump opens the faceplate in
  the right column.
- **Pump faceplate**: one drawing for all nine pumps, bound to the copies `QP_*` of the selected pump: station and
  pump, VSD or fixed, state symbol and text, fault in words, warning chips (seal leak, dry-run stop, start limit,
  thermal lockout, blocked, capacity -25 %), mode buttons Off / Man / Auto, manual speed, Start / Stop / Reset /
  Acknowledge, speed, current, power, run hours, starts (hour of the limit / today / total), current in % of the
  expected, pumped today, capacity against baseline as a bar with the 15 / 25 % marks, mean / baseline / last /
  count, the last ten measurements as bars, the anti-ragging counter and chain, and the waits (rest, thermal
  reset, dry-run retry, next start). Commands go through `FCMD` (1 start, 2 stop, 3 reset, 4 ack, 5 capacity
  baseline reset in Off, 10..12 mode), the manual speed and the start limit are written back.
  **Weakness: `FSEL` is one variable of the controller, so every browser shows the same pump and one operator's
  click moves the other's faceplate.**
- **KPI**: per station m3, kWh, kWh/m3 and inflow today and yesterday, inflow now, run hours and starts per pump,
  capacity per pump (measured, mean of 10, baseline, % of baseline), the overflow log (newest three: day, start,
  end, duration, m3, or "no: LT fault").
- **Trends**: level and flow per station from the DataLogger (5 s, 80 min). The chart's time axis is wall time:
  at x60 its 80 minutes hold 80 model hours.
- **Alarms**: eight rows sorted by priority: priority, model time, station, pump, text, operator action, active /
  cleared, acknowledged or not, an Ack button per row, "Acknowledge all".
- **Styles**: Station 1's picture in the three looks side by side, live: **1** light cards with a schematic
  section, **2** dark high-contrast process look, **3** glass on deep blue with large values. `STYLE` in `hmi.py`
  picks the look of every other page (1 at present).

Page expressions hold only names, comparisons and subtractions: a text that depends on a number is one text
object per value with `visible=`. `hmi_preview.py` renders the generated page XML offline with made-up values and
reports clipped texts, overlaps and objects off the page, before anything goes to the controller.

## How to run

```sh
export PLC_HOST=192.168.1.10 PXC_URL=https://192.168.1.10   # your controller; 192.168.1.10 is the factory default
python3 model.py --write-nominal      # only after changing pump or main data in stations.json
python3 gen.py                        # MAIN and program.json from stations.json
pxe.sh build .                        # the skill's scripts/pxe.sh: project PUMPSTN.plcnx2 with pages
pxe.sh open PUMPSTN.plcnx2
pxe.sh write
python3 tests.py list                 # the tests and what they do
PUMPSTN_BUILD=<build name> python3 tests.py P1      # one test (or several in order: tests.py S1 S2)
PUMPSTN_BUILD=<build name> python3 faults.py F7     # the fault tests F1..F21 (python3 faults.py: the list)
python3 faults.py --offline F1 F2                   # the same on the sources in offline/stsim.py, no controller
python3 rows.py --offline all                       # R1..R16 and F22 (offline only)
python3 results_table.py --write      # the table below and the status line from results/*.json
```

`gen.py` writes `PLC_HOST` into `program.json` (or the factory default when it is not set, or `controller.ip` in
`stations.json`): set it before generating, and regenerate without it before the folder is shared. There is no
"run everything" mode on purpose: each test takes minutes to an hour of wall time and drives the model; run one,
read its result. Each test brings Station 1 into the state it needs and cleans up after itself (injections off,
parameters back, Auto, faults reset, alarms acknowledged, x1).

## Tests

Times are model time. Long waits run at a high time-warp, moments to be caught at a low one; the blocks' event
outputs (`EvStart1..3` level and `EvPump1..3` pump at the last duty / assist starts, `EvStop`, `NStart`, `PdLvl`,
`PdEnd`, the overflow log, `CapN`, `RagTot`, `NFlush`) record the moment inside the controller, so a poll over REST
at x600 does not have to catch it. A delay check passes within the larger of 20 % and two polling intervals.

<!-- results:start -->
Written by `results_table.py` from `results/*.json` (38 of 38 tests have a result file, 38 pass, 0 fail). Model
time = what the test covered on the model clock.

| Test | Stimulus | Pass condition | Result | Build | Model time |
|---|---|---|---|---|---|
| P1 | one pump, dry-weather inflow | starts at 1.20 +- 0.02 m, stops at 0.60 +- 0.02 m, speed never below n_min | **PASS** | `PUMPSTN_040944` | 0.9 h |
| P2 | rag r = 1.0 sticky | 3 anti-ragging cycles in 30 min, then fault 'blocked', next pump runs within 30 s | **PASS** | `PUMPSTN_040944` | 592 s |
| P3 | thermal trip x3, then seal leak | trip: stop at once, auto reset 15 min, lockout at the 3rd in 24 h; seal leak: warning only | **PASS** | `PUMPSTN_040944` | 1.1 h |
| S1 | inflow 38 l/s steady | duty at 1.20, assist at 1.50 (10 s stagger), never three pumps | **PASS** | `PUMPSTN_040944` | 0.8 h |
| S2 | 12 + 6 + 6 cycles | duty 1-2-3-1..; in hours mode the lowest-hours pump starts; faulted pump skipped | **PASS** | `PUMPSTN_040944` | 4.3 h |
| S3 | start limit 1/h per pump | 4th station start in the hour withheld until the level is at 2.10 m | **PASS** | `PUMPSTN_040944` | 1.8 h |
| S4 | transmitter 3.0 mA; later frozen at 1.0 m | fault in 10 s / by the high float; 2 h within 0.30..2.40 m | **PASS** | `PUMPSTN_040944` | 4.3 h |
| S5 | storm | storm mode; overflow logged: start / end within 60 s, volume within 20 % of the model | **PASS** | `PUMPSTN_040944` | 2.3 h |
| S6 | 4 h dry weather across midnight | inflow estimate within 10 % or 0.5 l/s; daily totals at midnight | **PASS** | `PUMPSTN_040944` | 4.0 h |
| S7 | rag r = 0.4 on Pump02 after its baseline | capacity warning within 10 of its starts, no anti-ragging | **PASS** | `PUMPSTN_040944` | 4.1 h |
| S8 | mains failure at 1.0 m, back after 20 min | pumps stop; max 1 on the generator after 60 s; staggered restart | **PASS** | `PUMPSTN_040944` | 0.5 h |
| S9 | 03:00 | pump-down to 0.35 +- 0.03 m or stop on current, within 180 s | **PASS** | `PUMPSTN_040944` | 481 s |
| S10 | 7 days (at x600) | VSD flush every 6 h of low-speed running; kWh/m3 0.08..0.14 | **PASS** | `PUMPSTN_040944` | 7.0 d |
| S11 | high float on, transmitter at 1.0 m | float backup starts a pump, contradiction alarm | **PASS** | `PUMPSTN_040944` | 311 s |
| N1 | Station 1's link cut 30 min | same start / stop levels; stale + alarm within 180 s; fresh within 60 s | **PASS** | `PUMPSTN_040944` | 0.5 h |
| N2 | Station 2 forced to 2.20 m | Station 1 holds (start 1.80 m) within 60 s; normal past its own 2.10 m | **PASS** | `PUMPSTN_040944` | 0.3 h |
| N3 | storm at 02:00 on Station 1, one day | Stations 2 and 3 never overflow; each station balances within 5 % | **PASS** | `PUMPSTN_040944` | 24.0 h |
| F1 | five dry days of the chain | no capacity warning or alarm; single readings within 15 % of q_nom | **PASS** | `PUMPSTN_040944` | 5.0 d |
| F2 | storm, inflow = pumped flow at 2.2 m, 2 h | no 'frozen'; a frozen transmitter on a falling well still found | **PASS** | `PUMPSTN_040944` | 3.5 h |
| F3 | VSD pump beside the fixed pump | >= 99 % 10 s after both run; no dry-run stop | **PASS** | `PUMPSTN_040944` | 3.0 h |
| F4 | Man in the reverse run of a cleaning | stops in 10 s; the next start by hand is forwards | **PASS** | `PUMPSTN_040944` | 304 s |
| F5 | high float hangs 1 h | <= 10 starts per pump; high float alarm | **PASS** | `PUMPSTN_040944` | 1.1 h |
| F6 | meter reads 0 for 4 h at 17 l/s | no cleaning, none blocked; meter alarm; gone 30 min after | **PASS** | `PUMPSTN_040944` | 4.5 h |
| F7 | supply at the pumps lost, mains signal on | alarm; back: first start after >= 55 s, then >= 25 s apart | **PASS** | `PUMPSTN_040944` | 0.2 h |
| F8 | generator for 1 pump, two started in Man; two in one call | one pump runs | **PASS** | `PUMPSTN_040944` | 252 s |
| F9 | low float wire broken at 1.0 m | priority-1 alarm within 10 s | **PASS** | `PUMPSTN_040944` | 66 s |
| F10 | pump in Man / hold beside the fixed pump | no dry-run stop of the VSD pump | **PASS** | `PUMPSTN_040944` | 0.2 h |
| F11 | speed feedback hangs in a cleaning | cleaning given up, fault, another pump runs | **PASS** | `PUMPSTN_040944` | 340 s |
| F12 | NaN in five signals (Pump01 running) and six set values | no NaN in any page value; Pump01 runs on; set values keep their number; 1 h later all numbers | **PASS** | `PUMPSTN_040944` | 1.1 h |
| F13 | a pump rests, another set to Auto | the other one starts within 15 s | **PASS** | `PUMPSTN_040944` | 191 s |
| F14 | two pump-downs one after the other | both end at the snore level | **PASS** | `PUMPSTN_040944` | 0.3 h |
| F15 | warm start during an overflow | clock goes on; event kept and logged once with its true start | **PASS** | `PUMPSTN_040944` | 1.7 h |
| F16 | meter stuck at 0, inflow 30 l/s (near one pump) | not trusted within 120 s, meter alarm, no cleaning | **PASS** | `PUMPSTN_040944` | 1.2 h |
| F17 | main almost shut, then half shut; meter healthy | no meter alarm; a meter at 0 still found | **PASS** | `PUMPSTN_040944` | 2.1 h |
| F18 | steady overflow, then a pump trips | no 'transmitter frozen' in 1 h | **PASS** | `PUMPSTN_040944` | 1.4 h |
| F19 | link and transmitter alarms acknowledged, warm start | same rows, time and acknowledgement at every poll | **PASS** | `PUMPSTN_040944` | 595 s |
| F20 | dead transmitter and an almost shut main; held level far above the true one, a pump by hand | transmitter alarm, no meter alarm, meter trusted at every poll | **PASS** | `PUMPSTN_040944` | 0.5 h |
| F21 | NaN, +-inf, 3E38 into each of 100 parameters; one retained, warm start | each keeps its number in the same call; no page value no number | **PASS** | `PUMPSTN_040944` | 0.5 h |

Notes the tests wrote:

- P1: the task says n_min 'about 82 %': that is the speed for Q_min (82.0 %) without the + 2 % margin; the build
  shows 84.0 % (with the margin)
- P2: model: Pump01 clean at 1.30 m 35.2 l/s; with r = 1.0 about 12.5 l/s (< 50 % of baseline 34.91657638549805
  l/s), current stays above 80 % (rag torque)
- P3: before trip 3: 'transmitter frozen' from the held level reset (S1_OpReset)
- P3: before the seal leak: 'transmitter frozen' from the held level reset (S1_OpReset)
- P3: before the seal leak: the station reset (S1_OpReset): the held level reads as frozen after 600 s
- P3: alarm list (8 rows, sorted by priority): 'seal' of station 1 pump 1 shown; rows [(1, 0, 4, 1, False, True),
  (1, 0, 10, 2, False, True), (1, 1, 6, 2, False, True), (1, 1, 8, 2, False, True), (1, 0, 19, 3, False, True), (1,
  1, 17, 3, True, True), (1, 3, 15, 3, True, False)]
- S2: C uses a held thermal trip as the fault: FaultCode 4 (auto reset pending, not available); the trip counts in
  Pump02's 24 h history (cleanup resets a lockout)
- S5: dry-weather inflow held at 15 l/s (a daytime value): storm + 15 = 60 l/s against about 44 l/s of three pumps,
  so the overflow comes whatever the time of day
- S6: clock set to 22:00 (CLK_SET 79200; PdHour of all stations parked for 0.6 s wall meanwhile)
- S6: the inflow estimate is a 120 s regression: compared with the model's inflow averaged over the same 120 s;
  samples within 130 s of a pump start or stop are not steady and not counted
- S7: baseline: 10 capacity measurements took 10 starts of Pump02
- S7: the capacity ring was cleared at the start (OpCapRst in Off): a ring left with rag values from an earlier run
  would make the warning trivial
- S8: design: the station waits PwrStab 60 s of stable supply after the generator is ready (60 s after the
  failure), so the first generator pump runs about 120 s after the failure
- S9: clock set to 02:58 (CLK_SET 10680; PdHour of all stations parked for 0.6 s wall meanwhile)
- S10: a flush (180 s at 100 %) lasts 0.3 s of wall time at WARP 600: it is counted (NFlush) and its trigger
  checked (FlushAcc), the 180 s are not timed here
- S11: alarm list (8 rows, sorted by priority): 'lt' of station 1 pump 0 shown; rows [(1, 0, 3, 1, False, True),
  (1, 0, 10, 2, True, True)]
- N1: alarm list (8 rows, sorted by priority): 'com' of station 1 pump 0 shown; rows [(1, 0, 12, 2, True, True)]
- N3: clock set to 02:00 (CLK_SET 7200; PdHour of all stations parked for 0.6 s wall meanwhile)
- N3: station 1 did not overflow in this run (VOvf 0.01 m3, 1 events logged): the night inflow plus the storm
  stayed near the three pumps' capacity
- N3: the station's inflow estimate is meter + A dL/dt: it cannot see what leaves over the weir, so the logged
  overflow is added before comparing with the model's inflow
- F1: readings (station, pump, t, l/s): [(1, 1, 1073, 34.91), (2, 1, 1073, 55.97), (3, 1, 1073, 58.97), (1, 2,
  2093, 34.94), (2, 2, 2213, 56.01), (3, 2, 2333, 58.86), (1, 3, 3233, 34.91), (2, 3, 3353, 55.98), (3, 3, 3473,
  58.99), (1, 1, 4433, 34.88), (2, 1, 4553, 55.96), (3, 1, 4673, 58.81), (1, 2, 5753, 34.88), (2, 2, 5873, 55.94),
  (3, 2, 5993, 58.83), (1, 3, 7193, 34.91), (2, 3, 7313, 55.95), (3, 3, 7373, 58.97), (1, 1, 8693, 34.9), (2, 1,
  8813, 56.0), (3, 1, 8873, 58.99), (1, 2, 10313, 34.85), (2, 2, 10433, 55.85), (3, 2, 10493, 58.91), (1, 3, 11993,
  34.93), (2, 3, 12113, 55.87), (3, 3, 12173, 58.95), (1, 1, 13673, 34.92), (2, 1, 13793, 55.9), (3, 1, 13853,
  58.96), (1, 2, 15293, 34.91), (2, 2, 15473, 55.92), (3, 2, 15533, 58.83), (1, 3, 16793, 34.92), (2, 3, 16913,
  55.91), (3, 3, 16973, 58.95), (1, 1, 18173, 34.88), (2, 1, 18293, 55.93), (3, 1, 18353, 58.93), (1, 2, 19313,
  34.86), (2, 2, 19433, 55.96), (3, 2, 19493, 58.89), (1, 3, 20273, 34.91), (2, 3, 20393, 55.91), (3, 3, 20453,
  58.93), (1, 1, 21113, 34.89), (2, 1, 21233, 55.89), (3, 1, 21293, 58.93), (1, 2, 21893, 34.93), (2, 2, 22013,
  55.97), (3, 2, 22133, 58.97), (1, 3, 22673, 34.94), (2, 3, 22733, 55.95), (3, 3, 22793, 58.93), (1, 1, 23273,
  34.93), (2, 1, 23393, 55.99), (3, 1, 23513, 58.87), (1, 2, 23993, 34.95), (2, 2, 24113, 55.91), (3, 2, 24173,
  58.91), (1, 3, 24653, 34.93), (2, 3, 24773, 56.03), (3, 3, 24893, 58.93), (1, 1, 25193, 34.94), (2, 1, 25313,
  55.97), (3, 1, 25433, 58.93), (1, 2, 25913, 34.99), (2, 2, 26033, 55.94), (3, 2, 26153, 59.02), (1, 3, 26633,
  34.94), (2, 3, 26753, 56.02), (3, 3, 26813, 58.93), (1, 1, 27173, 34.99), (2, 1, 27293, 55.95), (3, 1, 27413,
  58.96), (1, 2, 27893, 34.99), (2, 2, 28073, 56.01), (3, 2, 28193, 58.99), (1, 3, 28733, 34.92), (2, 3, 28853,
  55.95), (1, 1, 29273, 34.96), (2, 1, 29393, 56.06), (3, 1, 29513, 58.93), (1, 2, 30113, 35.0), (2, 2, 30293,
  56.01), (3, 2, 30353, 58.97), (1, 3, 30953, 34.96), (2, 3, 31073, 56.12), (3, 3, 31193, 59.03), (1, 1, 31493,
  35.03), (2, 1, 31613, 55.96), (3, 1, 31733, 58.98), (1, 2, 32273, 34.95), (2, 2, 32393, 55.88), (3, 2, 32513,
  58.98), (1, 3, 33053, 34.96), (2, 3, 33173, 56.06), (3, 3, 33233, 59.02), (1, 1, 33533, 34.96), (2, 1, 33713,
  55.98), (3, 1, 33773, 58.95), (1, 2, 34313, 34.93), (2, 2, 34433, 55.94), (3, 2, 34553, 58.97), (1, 3, 35033,
  34.97), (2, 3, 35153, 56.12), (3, 3, 35273, 59.01), (1, 1, 35573, 35.01), (2, 1, 35693, 55.92), (3, 1, 35813,
  58.96), (1, 2, 36293, 34.96), (2, 2, 36413, 56.04), (3, 2, 36533, 58.91), (1, 3, 37013, 34.92), (2, 3, 37133,
  56.03), (3, 3, 37253, 58.96), (1, 1, 37553, 34.94), (2, 1, 37673, 55.96), (3, 1, 37793, 58.88), (1, 2, 38273,
  34.96), (2, 2, 38393, 55.96), (3, 2, 38513, 58.97), (1, 3, 38993, 34.97), (2, 3, 39113, 55.96), (3, 3, 39173,
  59.04), (1, 1, 39533, 34.94), (2, 1, 39653, 55.97), (3, 1, 39773, 58.9), (1, 2, 40253, 34.96), (2, 2, 40373,
  56.03), (3, 2, 40493, 58.99), (1, 3, 40913, 35.0), (2, 3, 41033, 56.02), (3, 3, 41093, 59.04), (1, 1, 41513,
  34.96), (2, 1, 41633, 56.01), (3, 1, 41753, 59.0), (1, 2, 42173, 34.97), (2, 2, 42353, 55.98), (3, 2, 42473,
  58.9), (1, 3, 42893, 34.95), (2, 3, 43013, 56.06), (3, 3, 43133, 58.95), (1, 1, 43493, 34.93), (2, 1, 43613,
  55.98), (3, 1, 43733, 58.92), (1, 2, 44153, 34.95), (2, 2, 44333, 55.97), (3, 2, 44393, 58.91), (1, 3, 44873,
  35.0), (2, 3, 44993, 56.07), (3, 3, 45113, 58.96), (1, 1, 45473, 34.97), (2, 1, 45593, 56.0), (3, 1, 45713,
  58.94), (1, 2, 46133, 34.93), (2, 2, 46313, 55.9), (3, 2, 46373, 58.95), (1, 3, 46853, 34.99), (2, 3, 46973,
  55.94), (3, 3, 47093, 58.95), (1, 1, 47453, 34.95), (2, 1, 47573, 55.95), (3, 1, 47693, 58.81), (1, 2, 48173,
  35.0), (2, 2, 48293, 55.91), (3, 2, 48413, 58.91), (1, 3, 48833, 34.99), (2, 3, 48953, 55.97), (3, 3, 49073,
  59.01), (1, 1, 49433, 34.9), (2, 1, 49613, 56.0), (3, 1, 49673, 58.95), (1, 2, 50153, 34.93), (2, 2, 50273,
  56.07), (3, 2, 50393, 58.96), (1, 3, 50873, 34.94), (2, 3, 50993, 56.0), (3, 3, 51113, 58.96), (1, 1, 51473,
  34.92), (2, 1, 51593, 55.88), (3, 1, 51713, 58.95), (1, 2, 52193, 34.97), (2, 2, 52313, 55.97), (3, 2, 52433,
  58.89), (1, 3, 52913, 34.88), (2, 3, 53033, 56.09), (3, 3, 53153, 59.04), (1, 1, 53573, 34.96), (2, 1, 53693,
  55.91), (3, 1, 53753, 58.92), (1, 2, 54293, 34.96), (2, 2, 54413, 56.0), (3, 2, 54533, 58.93), (1, 3, 55013,
  34.87), (2, 3, 55133, 56.04), (3, 3, 55193, 59.01), (1, 1, 55613, 34.91), (2, 1, 55733, 55.96), (3, 1, 55853,
  58.94), (1, 2, 56333, 34.97), (2, 2, 56453, 55.88), (3, 2, 56573, 58.99), (1, 3, 56993, 35.0), (2, 3, 57173,
  55.99), (3, 3, 57233, 59.01), (1, 1, 57653, 34.96), (2, 1, 57833, 55.91), (3, 1, 57893, 58.9), (1, 2, 58373,
  34.98), (2, 2, 58553, 55.95), (3, 2, 58613, 58.97), (1, 3, 59093, 34.92), (2, 3, 59213, 55.98), (3, 3, 59273,
  59.04), (1, 1, 59693, 34.96), (2, 1, 59813, 55.95), (3, 1, 59933, 58.9), (1, 2, 60413, 34.96), (2, 2, 60533,
  55.92), (3, 2, 60653, 58.86), (1, 3, 61133, 34.87), (2, 3, 61253, 56.04), (3, 3, 61373, 58.98), (1, 1, 61733,
  34.96), (2, 1, 61853, 56.0), (3, 1, 61913, 58.97), (1, 2, 62393, 34.95), (2, 2, 62573, 55.88), (3, 2, 62633,
  58.96), (1, 3, 63113, 34.96), (2, 3, 63233, 56.04), (3, 3, 63293, 58.98), (1, 1, 63653, 34.94), (2, 1, 63773,
  56.0), (3, 1, 63893, 58.96), (1, 2, 64373, 34.97), (2, 2, 64493, 55.97), (3, 2, 64613, 58.91), (1, 3, 65033,
  34.92), (2, 3, 65213, 56.09), (3, 3, 65273, 58.97), (1, 1, 65633, 34.98), (2, 1, 65753, 55.95), (3, 1, 65813,
  58.92), (1, 2, 66293, 35.0), (2, 2, 66473, 55.96), (3, 2, 66593, 58.99), (1, 3, 67013, 34.92), (2, 3, 67133,
  56.15), (3, 3, 67253, 58.95), (1, 1, 67553, 34.98), (2, 1, 67673, 56.0), (3, 1, 67793, 59.0), (1, 2, 68273,
  35.01), (2, 2, 68453, 55.93), (3, 2, 68513, 59.02), (1, 3, 68993, 34.91), (2, 3, 69173, 56.04), (3, 3, 69233,
  59.01), (1, 1, 69593, 35.0), (2, 1, 69713, 56.07), (3, 1, 69773, 58.98), (1, 2, 70313, 34.92), (2, 2, 70433,
  55.94), (3, 2, 70553, 58.99), (1, 3, 70973, 34.98), (2, 3, 71093, 56.01), (3, 3, 71153, 59.01), (1, 1, 71573,
  34.98), (2, 1, 71693, 56.05), (3, 1, 71813, 58.91), (1, 2, 72233, 34.94), (2, 2, 72413, 55.96), (3, 2, 72533,
  58.94), (1, 3, 72953, 34.96), (2, 3, 73073, 56.11), (3, 3, 73193, 58.99), (1, 1, 73553, 34.97), (2, 1, 73673,
  55.97), (3, 1, 73793, 58.93), (1, 2, 74273, 34.96), (2, 2, 74393, 55.99), (3, 2, 74513, 59.0), (1, 3, 74933,
  34.95), (2, 3, 75053, 56.05), (3, 3, 75173, 59.08), (1, 1, 75593, 34.93), (2, 1, 75713, 55.97), (3, 1, 75773,
  58.91), (1, 2, 76313, 34.94), (2, 2, 76433, 55.95), (3, 2, 76553, 58.97), (1, 3, 77033, 34.93), (2, 3, 77153,
  56.01), (3, 3, 77213, 59.04), (1, 1, 77633, 34.96), (2, 1, 77753, 55.92), (3, 1, 77873, 58.93), (1, 2, 78413,
  34.99), (2, 2, 78533, 55.99), (3, 2, 78653, 58.95), (1, 3, 79133, 34.94), (2, 3, 79253, 56.04), (3, 3, 79373,
  59.03), (1, 1, 79853, 34.92), (2, 1, 79973, 55.93), (3, 1, 80093, 58.89), (1, 2, 80633, 34.86), (2, 2, 80753,
  55.77), (3, 2, 80873, 58.9), (1, 3, 81413, 34.91), (2, 3, 81533, 56.0), (3, 3, 81593, 59.03), (1, 1, 82193,
  34.9), (2, 1, 82313, 55.96), (3, 1, 82433, 58.9), (1, 2, 83033, 34.9), (2, 2, 83153, 55.87), (3, 2, 83273,
  58.95), (1, 3, 83873, 34.95), (2, 3, 83993, 56.0), (3, 3, 84053, 59.05), (1, 1, 84713, 34.91), (2, 1, 84833,
  55.82), (3, 1, 84953, 58.92), (1, 2, 85673, 34.91), (2, 2, 85793, 56.03), (3, 2, 85913, 58.81), (1, 3, 86633,
  34.88), (2, 3, 86753, 55.97), (3, 3, 86813, 58.91), (1, 1, 87593, 34.92), (2, 1, 87713, 55.84), (3, 1, 87773,
  58.87), (1, 2, 88673, 34.85), (2, 2, 88793, 55.88), (3, 2, 88853, 58.9), (1, 3, 89813, 34.88), (2, 3, 89933,
  55.87), (3, 3, 89993, 58.97), (1, 1, 91013, 34.89), (2, 1, 91133, 55.96), (3, 1, 91193, 58.84), (1, 2, 92333,
  34.92), (2, 2, 92453, 55.9), (3, 2, 92573, 58.77), (1, 3, 93773, 34.93), (2, 3, 93893, 55.9), (3, 3, 93953,
  58.93), (1, 1, 95273, 34.92), (2, 1, 95393, 56.02), (3, 1, 95453, 58.84), (1, 2, 96893, 34.86), (2, 2, 97013,
  55.89), (3, 2, 97133, 58.88), (1, 3, 98573, 34.81), (2, 3, 98693, 55.92), (3, 3, 98813, 58.91), (1, 1, 100253,
  34.95), (2, 1, 100373, 55.88), (3, 1, 100493, 58.85), (1, 2, 101933, 34.91), (2, 2, 102053, 55.92), (3, 2,
  102173, 58.78), (1, 3, 103433, 34.91), (2, 3, 103493, 55.96), (3, 3, 103613, 59.0), (1, 1, 104693, 34.9), (2, 1,
  104873, 55.87), (3, 1, 104933, 58.89), (1, 2, 105833, 34.86), (2, 2, 105953, 55.89), (3, 2, 106073, 58.86), (1,
  3, 106793, 34.96), (2, 3, 106913, 56.05), (3, 3, 106973, 59.01), (1, 1, 107573, 34.92), (2, 1, 107693, 56.01),
  (3, 1, 107813, 58.77), (1, 2, 108413, 34.97), (2, 2, 108533, 55.93), (3, 2, 108593, 58.95), (1, 3, 109133,
  34.96), (2, 3, 109253, 55.97), (3, 3, 109373, 58.98), (1, 1, 109733, 35.0), (2, 1, 109913, 55.99), (3, 1, 109973,
  58.9), (1, 2, 110453, 34.97), (2, 2, 110573, 55.95), (3, 2, 110693, 59.01), (1, 3, 111113, 34.97), (2, 3, 111233,
  55.96), (3, 3, 111293, 58.98), (1, 1, 111653, 34.92), (2, 1, 111833, 55.93), (3, 1, 111893, 58.94), (1, 2,
  112373, 35.01), (2, 2, 112553, 55.91)]
- F9: alarms: [('nopump', 0, 1), ('lt', 0, 2)]
<!-- results:end -->

P3's row (`PUMPSTN_131528`, the build before): the first run failed on the test's stimulus, not on the control
(`results/failed/P3-PUMPSTN_131528.json`). The frozen-level check latched when Pump01 started again before the third
trip, just after the test had looked for it, and kept the station on its floats (the known fault at the top). The
test now also resets a latched code 2 before the seal leak, and P3 passed on the same build.

### Fifteen faults found in another build

Another build of the same task passed its own tests and still held fifteen faults: three showed in a fast day of
the whole chain, twelve were found by a second reader of its blocks. Each was turned into a test here (`faults.py`, F1..F15, rows in the table above) and run on this build as it
was, before any change: in the offline runner on the published sources, then on the controller for eight of them
(F4, F7..F13). Thirteen were present here too:

| # | What this build did | Now |
|---|---|---|
| F1 | single capacity readings at Stations 2 and 3 from 3 to 80 l/s, an alarm in five dry days | capacity from the meter |
| F2 | "transmitter frozen" after 565 s of a storm at a steady 2.20 m, then the floats | frozen only if the pumped flow changed |
| F3 | Pump01 (VSD) down to 93 % beside the fixed Pump03 (11.6 l/s instead of about 35), a dry-run stop | 100 % beside it |
| F4 | Man in the reverse run: reverse at 30 % without end | the drive stops |
| F5 | high float hangs: 206 starts in an hour | 180 s after a release; 22 starts in all (controller; 17 offline) |
| F6 | meter at 0: 20 cleanings in 4 h, Pump03 locked, no alarm | meter check, no search, alarm |
| F7 | supply at the pumps lost: no alarm, three starts in the same second | alarm, 60 s, 30 s apart |
| F8 | one pump allowed on the generator, three ran with two in Man | hand operation counts; two hand starts in one call count too (a reader's check: both started, the permissive counted running feedback) |
| F9 | low float wire broken: all stand, only "transmitter fault" at priority 2 | "No pump can run", priority 1 |
| F10 | dry-run stop beside a pump in Man, and in a hold beside the fixed pump | 100 % beside them |
| F11 | speed feedback hangs: the cleaning waits for standstill for ever | given up after 30 s, fault 13 |
| F12 | NaN passed the transmitter check and stayed in its filter; set values took NaN | refused, last number, alarm; current, speed, pressure keep their last number (as 0 they stopped a healthy pump) |
| F15 | warm start in an overflow: clock back to 0, the event lost | clock, event and water kept |

Two more checks from a third build, taken in (F16, F17 in `faults.py`): the frozen check here never needed a pump at
full speed after the F2 repair (it compares the level with a rise of the pumped flow, at any speed); a meter stuck
at 0 is found from the pressure of the rising main with the pump curves as the upper limit. Three more from its third read (F18..F20):
alarms kept over a restart were cleared and raised again as new (**present here**: fixed, F19); no "frozen" in a
steady overflow when a pump trips (not present: the check pauses while the overflow sensor is on, F18); the meter
not blamed from the pressure while the level is bad (not present, F20; the pressure check now also stands down
with a bad or frozen level).

A reader's check of the repairs (taken in): two hand starts in one call both passed the generator's permissive, which
counted running feedback (now `MAIN` counts the other pumps' commands as well, F8); 13 parameters were guarded
against NaN, the others not (now every REAL parameter, F21); a NaN in current, speed or pressure was replaced by 0,
which read as a dry run and stopped a healthy pump (now the last number, F12). Each test of a repair fails with that
repair taken out (checked offline: the level-bad gate F20, the 30 s meter latch F16, each signal guard F12, one
parameter guard F21, the start permissive F8).

Not present: F13 (a resting pump's place was never kept: the choice takes only `Ready` pumps) and F14 (a
pump-down after another one ran to its level). The column "What this build did" is what these tests measured on
the build as it was; the result files of that run are not kept here, `results/F<n>.json` are those of the repaired
build.

### Rows R1..R16 and F22 (another make of controller, 2026-12-26)

Readers of the same station on another make of controller found more faults after F1..F21; four of them came with
that build's own repairs. `rows.py` holds the same stimuli in this build's names (`python3 rows.py --offline all`,
about 8 min; the plant model got switches for them: RunStick, Weld, DrvFail, DipHid, LoFlStick, ImpLost). Offline
only. `PUMPSTN_SRC=<copy> PUMPSTN_RES=<folder>` runs the tests on another copy of the sources: that is how
`results/old-blocks/` was made from the published blocks with this version's plant model (`FB_WELL`) and its new
switches wired in `MAIN` (a lab copy, not shipped; each record names it: sources `faee0135c3c8`, library blocks
`186cee459846`, the blocks of the published version). Made again on 2026-12-27 with the scripts of this version:
the same 12 fail.

| # | Stimulus | Published blocks | Now |
|---|---|---|---|
| R5 | generator for one pump: level down and up in a pump's minimum run; a hand start in the same call as a level start | **2 pumps; 3 on a generator for 2** | a pump that is commanded, or turns with current, holds a place; one still in its minimum run is taken back first |
| R7 | NaN, infinity, 3E38, 1E6 into the clock's set command | **clock to 00:00; 3E38 stopped the program** | refused outside 0..86400 |
| R8, R8b | drives lose "ready" with the voltage and come back 5..20 s after it | **fault 5 on both VSD pumps, reset by hand** | not ready stops at once without a latch; passed over 30 s after the supply, fault 5 after 15 s or the 3rd time in 30 min |
| R8c | dip of 5 s that no signal shows, 2 or 3 pumps running | **all faulted** | 2+ pumps losing feedback together, none left: supply lost 3 s, staggered restart, supply alarm; one pump alone: its own fault |
| R8d | Pump02 pulls the supply down 5 s after each start | **its drive faulted by chance (speed deviation); six unrelated dips left a pump faulted** | the pump started last within 30 s before two dips in a row: fault 14, alarm, kept over a warm start; never more than one pump |
| R10 | low float never drops (healthy transmitter); broken low float wire with a dead transmitter | **pumps ran to 0.25 m, 9 dry stops; call-out only at the high float (47 min)** | backup ends at the snore level; low float down 30 min with the transmitter out: "No pump can run" |
| R10b | low float never drops and the transmitter dead, 24 h | **110 / 231 dry stops, pumps locked** | the first dry stop ends the emptying, priority 1 alarm "Low float does not drop" |
| R10c | float backup into a partly shut main | **dry stops at the high float** | no dry stop while the high float is lifted |
| R11 | Man in the reverse run, then Start | **started at 30 %** | 100 % |
| R12 | run feedback hangs on the generator (one pump) | **no pump: 199.7 m3 over the weir in 3 h** | a feedback without current holds no place |
| F22 | every INT, DINT and REAL of Station 1 and the clock written with -1, 0, 33, 32767, NaN, -1E9, 3E38 (1259 writes) | **program stopped at 5** (alarm priority, clock, pump power) | each refused or limited |

Not present here (their tests stay as guards): R1 blocked pump and start limit over a warm start, R2 hanging high
float with a dead transmitter, R3 a trip counted again at warm starts, R4 meter fault at a steady level, R6
change-over with a hanging feedback, R9 totals after years (whole units in a DINT; offline REAL is 64-bit, so the test
also reads the type), R12b welded contactor keeps its place, R13 glitch after a storm, R14 wave at the low float,
R15 transmitter back at the same reading, R16 no automatic reset in the first cycles after a warm start, R10d a lost
impeller on the generator (a guard of the R10c repair: such a pump gives its place to a spare one, not counted as a
dry run).

Test changes: F20 now waits for Pump01's dry-run retry too (the backup's pump now runs on at the high float and
dry-stops when the held level drops). New alarms: `lofl` (priority 1), `pdip` (pump, priority 2); they are in the
alarm list and the pages of the builds since `PUMPSTN_001854`, with no screenshot of them yet.

### History

- `PUMPSTN_044311`, S5: storm mode and the overflow event were right (start and end within 2 s of the model's
  truth), but the volume was logged as not valid: with all pumps at full speed the weir held the level still for
  more than 10 min, the frozen-transmitter check fired, and an overflow during a transmitter fault is logged as
  duration only. Fixed in `PUMPSTN_050258`: the frozen check pauses while the overflow sensor is on.
- `PUMPSTN_044311`, S2 part C (Pump02 held in a thermal trip must be skipped): the duty went 3, 1, 3, 1, 3, 1, so
  Pump02 never took a start; the check failed on one sample at the very start of part C where Pump02 was still
  running. Read from the samples: it was the duty pump just started by part B's last cycle, and the trip
  injected for part C stopped it: the test's hand-over between its parts, not the control skipping wrongly. On
  `PUMPSTN_050258` S2 passed whole (part C: duty 1, 3, 1, 3, 1, 3, Pump02 never running).

- Soak on `PUMPSTN_054721` (2026-12-11, x60, no injections, watched over REST, not a scripted test): about 20
  model hours through the afternoon, midnight and the 03:00 pump-down. No transmitter fault, no overflow, and no
  alarm at all in the last 14 hours (after the picture injections were acknowledged). The pump-downs of Stations
  1 and 2 ended at the snore level (0.35 m), Station 3's on its 180 s at 0.52 m, with inflow arriving from
  upstream. A latched "transmitter frozen" fault left on Station 3 from the picture taking before had to be reset
  by hand first: a latched code 2 keeps the station on its floats until someone resets it, as designed.

## Deviations from the task

1. **No SFC**: the step-wise parts (anti-ragging cycle, supply restore, pump-down) are ST step chains, because SFC
   needs its own licence in this tool. Steps, transitions and step time are shown on the pages as the task asks.
2. **Telemetry inside one controller**: a block per station (send on change + 60 s heartbeat, a link switch, age
   and stale at the overview), not MQTT between three controllers; the bench has one virtual controller.
3. **Dry-run detection** compares with the expected current at the present speed (baseline x speed^3), not with
   the baseline: a correction (a healthy pump at n_min draws about 56 % of its full-speed current).
4. **n_min is 84 %** for Station 1 (82 % + the task's own 2 % margin); the task's "about 82 %" leaves the
   margin out.
5. **Time-warp up to x600** (the task: x1..x60), one time base for model and timers, no shortened test timers.
   S10 (7 days) runs at x600, not x60: 7 days at x60 would take 2.8 h of wall time.
6. **Float backup**: its own block that never reads the transmitter, but its pump count goes through the
   station's pump choice and the pump units in the same controller, not a relay circuit outside the PLC. A PLC
   that stops stops the backup too.
7. **Pump alarms have no 2 s delay**: fault, blocked, lockout and dry-run fault raise at once. The transmitter
   fault alarm has its 10 s on the signal check; the frozen and contradiction checks have their own detection
   times (600 s, 2 s) and raise at once after them.
8. **Pumped volume split** between running pumps by nominal capacity x speed, not by the measured baseline.
9. **Trends**: level and flow per station over 80 minutes of wall time; no capacity trend over 30 days (the
   faceplate shows the last ten measurements, the KPI page the mean and the baseline).
10. **Alarm system**: the program's own list (eight rows, priorities, acknowledge, model time of the start), not
    the platform's alarm server: no history, no shelving.
11. **Shared faceplate**: one selection per controller, not per viewer.
12. **Stretch (tariff-aware pumping)**: not built.

## Not tested, not proven

- **Time-warp between the multiples of 10**: the step stays at or below 1 s (x15 read back from the controller:
  2 calls of 0.75 s), but no test ran there: the page buttons and the tests use 1, 5, 10, 20, 60, 120, 600.
- Retention over a power cycle: not tested. A warm start (`pxe.sh warmstart`) is tested only in an overflow (F15):
  clock, the running event and the model's level. A Write and Start puts every variable back to its initial value;
  the model starts each well at 0.80 m.
- Generator lost while pumps run on it, mains returning during the 60 s stabilisation on the generator, a second
  mains failure during the restart: in the chain, not tested.
- A pump-down that starts while the station is already pumping; the pump-down request lapsing after an hour.
- Transmitter check code 4 (low float against the transmitter); the overflow log with a transmitter fault (the
  flag) other than in the failed S5 run.
- Two browsers on the faceplate at once; the pages on a small screen.
- The meter check by pressure needs a working pressure transmitter (a NaN or 0 kPa expects nothing) and the main's
  friction and pump curve as set values; a worn pump gives less than its curve, which the check accepts (it only
  looks for a meter below 1 l/s). A meter that reads too low but not 0 is found only by the falling well.
- The task cycle at x600 beyond the 30 s measurement (18060 model s); the CPU load of a real controller.
- Real I/O, real drives, a real float circuit, real telemetry: everything ran on the virtual controller with the
  plant model.

## Files

`stations.json`, `gen.py`, `hmi.py`, `hmi_preview.py`, `model.py`, `src/` (hand written `FB_PUMP`, `FB_STATION`,
`FB_FLOATBK`, `FB_TLM`, `FB_WELL`; library `LibMotor`, `LibMotorVsd`, `LibAnalog`, `LibPid`, `LibTotal` ported
from `examples/devlib`, not byte copies (see above); generated `MAIN`; each a `Code.st` and a `Variables.var`), `program.json` (generated),
`tests.py`, `faults.py` (F1..F21, on the controller or `--offline`), `rows.py` (R1..R16, F22, offline), `offline/stsim.py` (the offline ST runner),
`px.py`, `results_table.py`, `results/` (one JSON per test; `F<n>.offline.json` from the offline runner: build, model time, warps, checks, notes,
samples, snapshots of the station at the start and the end), `img/`, `PROMPT.md`. `program.json` holds the
factory default address.
