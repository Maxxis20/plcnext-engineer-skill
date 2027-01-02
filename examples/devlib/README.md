# Device library 2.1.0 for PLCnext: MOTOR / VALVE / ANALOG / PID, VSD MOTOR / POSITIONING VALVE / TOTALISER, with faceplates

Seven function block types for process devices with one shared faceplate per type, a small demo plant that uses
them (15 devices: 8 of the plant, 7 free test instances), and the tests that prove them. Built from a written
specification (pin tables, state logic, tests, page styles) and refined in several passes; "the task" below is
that specification (its content is the full prompt in `PROMPT.md`). Example prompt:
[PROMPT.md](PROMPT.md).


## 2.1.0: the second call after a start, and the start behind a sensor fault (2027-01-01)

Four changes of behaviour; no default, no pin and no data type changes (a minor version). Change 1 counts as the
other builds of this library count; changes 2 to 4 are the common form of all builds of this library (CODESYS, TIA
Portal, TwinCAT and this one), decided on 2027-01-01: 2 when `Bad` goes, 3 what the filter of `LibAnalog` does behind
a fault, 4 how `LibPid` starts behind a fault.

**1. The second call after a start counts 1 s at most**, as in the other builds. 2.0.0 counted the true time there,
up to 30 s: no step is measured before it, so it is no pause. Now, in that call, `LibTotal` adds at most one second
of flow, the run hours of `LibMotor` and `LibMotorVsd` add at most 1 s, and a delay counts at most 1 s of the gap: a
delay may be late after a late second call, never early (`DlyHL` 5 s, the value above `LimH` from the first call,
the second call 5 s late: `H` 4.1 s after the second call; 2.0.0: 0.1 s). In a task slower than 1 s the second call
counts 1 s and the third the task's step (2 s task: 0, 1, 2, 2 s). Rows: `secondcall.py` K2 (2 s task), K3 and K8, in
all seven blocks; 25 rows fail on the sources of 2.0.0 (`results/secondcall-2.0.0-before-secondcall.txt`, rows
written and committed before the change) and pass now (`results/secondcall.txt`). The two K8 rows named GUARD pass
on both: `LibAnalog`'s filter does not take the gap either way (the first calls after a start show the signal as it
is). The other rows of the file are rows of 2.0.0 and pass on both (guards here). Offline, `secondlate.py`
(`results/secondlate.txt`): the second call 5 s and 30 s after the first, on these sources: `LibAnalog` with `FiltT` 2
shows the same `Pv` whether the gap counts or 1 s does; `LibTotal` at 10 units per s adds 10.0 units;
`LibMotor` and `LibMotorVsd` running add 1.0 s of run hours; `DlyHL` 5 s: `H` 4.1 s after the second call.

**2. `Bad` of `LibAnalog` goes when `BadDly` is over AND three good readings have come since the last bad one**: two good readings before this call and this one, so the middle one
of three stands on readings since the fault only; nothing kept from before a fault enters a middle behind it. 2.0.0
let `Bad` go in the call after the one in which `BadDly` is over, whatever readings were there. The count is kept in
two copies (the smaller counts) and starts again at 0 with every bad reading. If `BadDly` is over in good call n, `Bad`
goes in good call max(n, 3); 2.0.0: n + 1. What changes, in the run and after a restart alike:
- **one call earlier** when `BadDly` covers three good calls or more: `BadDly` 0.5 s in a 0.1 s task, the sixth good
  call (2.0.0: the seventh);
- **the same call** when `BadDly` is over in the second good call (`BadDly` 0.5 s or 1 s in a 1 s task, 0.5 s in a
  0.5 s task: the third);
- **one call later** with `BadDly` 0: the third good call (2.0.0: the second, on two readings, and after a restart into
  a fault one wrong reading in that call came through: the known fault of 2.0.0 below, repaired).
**The price: `Bad` stays TRUE up to two calls longer than the call in which `BadDly` is over** (the output held, or at
the safe value, that much longer): in a 1 s task 2 s with `BadDly` 0, 1 s with `BadDly` 0.5 or 1 s, nothing from
`BadDly` 2 s on; in a 10 s task 20 s with `BadDly` 0, 10 s with `BadDly` up to 10 s, nothing from 20 s on.
**A rule tried and dropped before release** (never published): the rule of the CODESYS build 2.2.0, in which a middle
of three formed before the fault counted (the two raw values kept over the fault and the first new one). When the
process had moved during the fault, the middle of (old, old, new) is the old value: the controller began on a stale
PV with `Bad` FALSE and nothing wrong at all, then got the true PV as a step in the next call (port, states table:
nothing wrong, level peak up to 4.64 % off the plain law where 2.0.0 is 0.85; one reading 30 % wrong in the first
good call made the stale value the middle with `FiltT` 0 too: 16.73 %, output to 100 %; lab record). `release.py` R5
is that trace as rows: the process at 47.8 % before a fault of 30 s and at 25.8 % after it (and the other way), `FiltT`
0: 6 of its 8 rows fail on the dropped candidate (`results/release-2.1.0-dropped.txt`), the two that pass there are
named GUARD; the six pass on 2.0.0 and say so ("GUARD against 2.0.0, fails on the dropped rule").
Rows: `release.py` (offline, the block in the ST runner of `../pumpstn/offline/stsim.py` against the rule written by
hand): R1 all 4096 patterns of 12 calls, good or bad, with nine values of `BadDly` from 0 to 5 s, both sides; R2 the
good call in which `Bad` goes in 84 settings of `BadDly` and call, three events each (a restart into a fault, a fault
behind one and behind two good calls from the start); R3 one reading 30 % wrong, both signs, in good call 1, 2 or 3
after a restart into a fault; R4 one client write into one copy of the count; R5 above; R6 to R8 belong to change 3
below. 303 rows, all pass (`results/release.txt`); on the `LibAnalog` published as 2.0.0 the same script gives 315 rows
(R7 gives a row per good call up to the one in which `Bad` goes, later there) and 185 of them fail
(`results/release-2.0.0-before.txt`, rows committed before the change); the 107 rows that pass on the build before
them (2.0.0, or the candidate named in the row) are named GUARD, and 28 more pass on 2.0.0 and fail only on a
candidate (6 of R5, 22 of R7 at calls of 0.1 s): they name it ("GUARD against 2.0.0, fails on filter form F3 (commit
78c860de)"), they prove the change against that candidate only. On the candidates never published: the release rule
alone 66 fail (`results/release-2.1.0-ebd6589f.txt`), the filter form F3 below 57 (`results/release-2.1.0-78c860de.txt`),
the dropped rule 86 (`results/release-2.1.0-dropped.txt`).
The rule beside the port of the CODESYS build (`pair/port.py`, 2.2.0): equal until the block has had three good
readings since its start (the restart corners: 0 of 36864 patterns, 0 of the 56 restart settings differ); in the run
it differs, as it must (7528 patterns, 10 settings: with two good calls before the fault CODESYS lets `Bad` go in the
second good call, this rule in the third) (`results/release-codesys.txt`). On the controller: A4R, a restart into a
fault on TA1 with `BadDly` 0 and 0.5 s and one 30 % wrong reading (both signs) in good call 1, 2 or 3 (expectation
`results/2.1.0/A4R-expect.txt`, committed before the runs). On a control build (this program with the `LibAnalog` of
2.0.0, never published, `results/2.1.0/control/`) it fails as expected: `BadDly` 0, good call 2, and a wrong second
reading shown, `Pv` 30.0 off 50 for either sign; `BadDly` 0.5, good call 7. On 2.1.0 (the plant build `DEVLIB_084452`, in the suite run, `results/2.1.0/A4R.json`) it passes as expected: `Bad` goes in good call 3 with `BadDly` 0 and in good call 6 with 0.5 s, with a wrong reading in good call 1, 2 or 3 of either sign and without; no wrong reading shown (`Pv` 0.0 off 50 in every good call with `Bad` FALSE).

**3. The filter of `LibAnalog` behind a fault (form F2): not fed while `Bad` holds, SET in the call in which `Bad`
goes to the middle one of the last three good readings.** 2.0.0 (F1) held the filter through the fault and fed it
again from the first good call on, so a part of the value from before the fault was still in `Pv` when `Bad` went
(the known fault of 2.0.0 below). Now nothing from before the fault and nothing from the good calls before the
release enters `Pv`; from the release on the filter runs as before. A form tried and dropped before release (F3,
never published: the filter fed from the first good call, begun anew there): with two wrong readings among the
first good calls it carried them into `Pv` after the release. The wait is a flag kept in two copies (set when a
reading is bad while `Bad` holds or `Sim` is on; either copy set counts); `Sim` and a client write into `Bad` are
the only ways `Bad` becomes FALSE without the release, and the flag holds `Bad` there too (a restart is not one: the
block starts anew).
Rows: `release.py` R6 (the filter behind a fault: not fed while `Bad` holds, set to the middle of three in the
release call, in every `FiltT`, `BadDly` and call step, a fault behind a fault, a bad reading while `Bad` is FALSE),
R7 (wrong readings behind a fault, the process not moved: no call with `Bad` FALSE more than 1 % off, where at most
one of the three readings of the release call is wrong), R8 (`Sim` on and off in a fault, client writes into `Bad`,
its copy and each wait flag: one write never shows a value from before the fault with `Bad` FALSE; four writes at
once recorded without verdict). **Known limit, every form of every build:** two wrong readings in a row among the
three of the release call come through, the middle of three cannot cover them: in calls of 1 s with `BadDly` 0.5
(the default) or 2 s, two readings 30 % wrong in good calls 1 and 2 or 2 and 3 show `Pv` 30 % off with `Bad` FALSE
(R7 lines "not covered", no verdict). The cover: a `BadDly` that spans more than three calls (3 s at 1 s: those rows
pass).

**4. `LibPid` behind a sensor fault (form L5): the output begins where it stands, and only the missed P action comes
in.** When `Bad` goes and the controller takes over in Auto, the output starts from the value it held (`BadAct` 0)
or from `SafeOut` (`BadAct` 1), without a jump, as in 2.0.0. Then the P action the controller missed during the
fault, Kp x (error now - error when the fault came), cut to between 0 and Kp x error now, comes in with a time
constant tau = `Ti` / 10, at least 5 s and at most 10 s (`Ti` 0: 5 s). The error when the fault came is the middle
one of the last three good PVs against the set value of then. Nothing else from before the fault is used; the
integral runs on as always. A second fault while the part still comes in: the rest that had not come in yet is CARRIED OVER (the
error kept at the second fault is the error then less that rest), so behind the second fault it comes in with the
new fade, together with the part missed over the second fault, cut as above: nothing twice (as the CODESYS build;
`l5rows.py` L4). Not all of the rest is sure to come in: at the second release the sum is cut again to between 0 and
Kp x the error then, so a part of a carried rest is dropped when the error has shrunk by then (the L4 lines of the
record say "nothing lost"; they show the case where it has not). The comment at that place in `LibPid`'s source (`src/LibPid/Code.st`, "the
fault comes") says the rest "stays missing": it means "is not in the output yet"; the rest is carried over as written
here, and the comment is corrected with the next change of the sources. Two more comments of that source go with it:
"the lead's decision" (in the comment of the `Sim` branch, where its sentence on a pause in the calls does not
belong; it means the decision of 2027-01-01 on the common form), and the same words "the lead" in a few records of
this round (`results/2.1.0/states-expect.txt`, `results/l5rows-2.1.0-L5-263ac2d1.txt`): the maintainer who decided the common
form on 2027-01-01 and asked for the rows named so. The records stay as their scripts wrote them. Manual or tracking during the fault, a start into a fault and `Sim` switched during the fault: as
2.0.0, nothing comes in. A pause in the calls during the fault keeps the error of then and L5 applies behind it (a
pause for the block: an interval more than 3.5 times the usual one; in the call behind it the kept PVs are dropped
and the three-good wait goes on as before, the error of then is not). No new pin, no new setting. The new memories
(the error then, the right to the missed part, the part still to come) are kept in three copies each; two that
agree win, a value no two agree on gives no missed part.
Rows: `l5rows.py` (offline, the block in the ST runner, open loop: the PV given): the missed part comes in as the
definition says, within 0.05 % at three tau (inside the output limits), with no jump in the release call, at
calls of 0.1 and 1 s, held and `SafeOut`, `Ti` 0 to 300 s; tau for `Ti` 0, 5, 20, 49, 50, 60, 99, 100, 300 s (5, 5, 5,
5, 5, 6, 9.9, 10, 10 s); the cut (the error shrank: nothing; grew: the growth; over to the other side: the error
now; at the set value: nothing); Manual, tracking, a start into a fault and `Sim` switched: as 2.0.0; a pause of
10 s in the fault: L5; a second fault 2 s behind the release: the rest comes in, nothing twice; one client write
into each new memory changes nothing. 0 failed, 23 rows named GUARD (they pass on the candidate with 2.0.0's
start) (`results/l5rows.txt`); of the rows as first written, 46 fail on the `LibPid` published as 2.0.0 and on that candidate
(`results/l5rows-2.0.0.txt`, `results/l5rows-2.1.0-L1.txt`, rows committed before the change); two later corners
were rows first as well: `Sim` in the fault (3 rows fail on an earlier L5, `results/l5rows-2.1.0-L5-78ada447.txt`)
and tau at least 5 s with L5 over a pause (24 fail on the L5 with tau at least 1 s,
`results/l5rows-2.1.0-L5-263ac2d1.txt`). Two client writes into two copies of one memory in the same call are
recorded without verdict: the part still to come set to 0 in the fade moves the output by up to 14.3 %; the error
of then or the right to it, in the fault, by up to 20.0 % (no step larger than 0.33 % behind the release).

**What 2.1.0 costs and buys behind a sensor fault (changes 3 and 4 together), offline.** Measure: the process's
distance from the set value added up over 300 s behind the fault (% s), and the largest output step in one call
in the first 20 s; the loops: `LibAnalog` in front of `LibPid`, an integrating tank (0.02 per s per % off balance) or
a 60 s lag, load from 10 s before a fault of 30 s, set value 50 (`l5price.py`, `results/l5price.txt`, these sources,
beside the `LibPid` and `LibAnalog` published as 2.0.0, the candidate with 2.0.0's start, L5 with tau 1 s, and the
plain law behind the same measurement block). The states table (below) is the wide measure; these loops name the
prices. Against 2.0.0:
- **bought:** a load that came in the fault and stays, `Kp` 2 `Ti` 60: held, tank, calls of 1 s: 510.5 against
  931.9 % s; `SafeOut` 30, load -15: 1357.4 against 2623.2; at 0.1 s alike (485.2 against 838.7). The worst loop of
  the CODESYS and TIA tables where 2.1.0 is better here: int, held, load -15 from the middle, 0.1 s, `Kp` 1 `Ti` 300
  `Td` 10, `FiltT` 2: 2917.2 against 3103.3.
- **(a) output held, the load gone at the end of the fault:** with `Kp` 2 `Ti` 60 nothing to pay in these loops
  (tank, 1 s: 379.8 against 459.2; the output step 2.28 against 0.13). In the worst loop of the other builds (int,
  held, 1 s, load +15 gone, `Kp` 1 `Ti` 300 `Td` 10, `FiltT` 2) it pays: 838.2 against 736.2 % s (+102); the step is smaller, 0.73 against 3.59.
- **(b) a safe value that nearly holds the balance** (`SafeOut` 30 against a load of +15, int, 0.1 s, `Kp` 1 `Ti`
  300, `FiltT` 2): 935.1 against 631.0 % s (+304), load gone at the end 3739.0 against 3438.4 (+301). The filter pays
  here (the candidate with 2.0.0's start is as slow: 945.5 and 3771.2): 2.0.0's stale part pushed the right way. A
  safe value that holds the balance exactly (`SafeOut` 50, no load) leaves the error at 0: nothing moves in any form.
- **(c) the set value changed during the fault:** to 60 in its middle, held, load +15, `Kp` 2 `Ti` 60: 337.7
  against 290.9 (1 s), 317.8 against 218.6 (0.1 s); with load -15 it buys (802.6 against 1582.3). Worst: int, held,
  0.1 s, load +15 from the middle, `Kp` 1 `Ti` 300, `FiltT` 10, set value 60: 2878.1 against 1113.9 (+1764; the
  candidate with 2.0.0's start 1884.6: L5's own part +993). The set value moved to the process in the last call of
  the fault, int, held, 1 s, load -15, `Kp` 1 `Ti` 300, `FiltT` 10: 2862.3 against 1237.7 (the filter's price, the
  candidate the same). The largest of all: `SafeOut` 0, int, 0.1 s, load +15 from the middle, `Kp` 1 `Ti` 300 `Td`
  10, `FiltT` 10, set value moved to the process: 6427.6 against 2339.3 (the plain law 6476.7: 2.0.0's stale part
  happened to help).
- **(d) a second fault of 5 s, 2 s behind the release:** the sum buys (held 606.5 against 1097.1; `SafeOut` 30, load
  -15: 1628.3 against 3116.3), the step pays (3.51 against 0.80; 10.60 against 2.40), calls of 1 s.
- **(e) a fault of 300 s:** the sum buys, the step pays, most with a short tau and long calls. Tank, held, `Kp` 2,
  calls of 1 s: `Ti` 60 (tau 6 s) step 16.43 against 1.67; `Ti` 300 (tau 10 s, the cap) 9.48 against 0.33; calls of
  0.1 s 1.74 and 0.98 against 0.17 and 0.03. The block alone, open loop, the PV 10 % off (`l5rows.py` L6): `Ti` 10
  (tau 5 s) in calls of 1 s 5.63 against 2.00, 2 s 10.59 against 4.00, 5 s 22.64 against 10.00; `Ti` 60 in 5 s calls
  12.97 against 1.67 (2.0.0, the candidate and the plain law equal there). **Not cured by the lower limit of tau:**
  `FiltT` 0 (no stale part in 2.0.0 to compare with: the step of L5 is added, e.g. 12.0 against 3.6 %,
  `results/filterfault.txt`), a short `Ti` in calls of 1 s (`SafeOut` 30, load -15, `FiltT` 2, `Ti` 5 / 10 / 20: step
  18.15 / 13.43 / 11.05 against 14.59 / 10.84 / 8.95; with tau 1 s it was 38.10 / 33.48 / 20.51), tasks of 2 and 5 s.
  In calls of 0.1 s with `FiltT` 2 the step of 2.1.0 is below 2.0.0's in those rows. **The price of the lower limit:**
  with `Ti` below 50 s the fade is slower than with 1 s and the sum grows (held, load +15, `FiltT` 2, calls of 1 s,
  `Ti` 10: 454.9 against 407.8 with tau 1 s; 2.0.0 451.1); with `Ti` 5 the fade is as slow as the integral itself.
  `Ti` of 50 s and more: nothing changes.
- **(f) two wrong readings in a row behind the fault** (the known limit of change 3; `BadDly` 0.5, `FiltT` 0, `Kp` 2
  `Ti` 60): the wrong readings reach the controller in every form; the step is that of the plain law behind the same
  block or larger: held, 2 x -30 from good call 1, calls of 1 s: 52.75 against 46.45; `SafeOut` 30, load +15: 40.28
  against 31.01; the sum pays once (`SafeOut` 30, load -15, 2 x +30 from good call 0: 1185.6 against 929.4) and buys
  elsewhere (held, load +15: 647.0 against 2777.3). With a short `Ti` (10 and 20 s, 64 loops, calls of 1 s) the limit of 5 s
  gives a step larger than 2.0.0's in 12 loops (tau 1 s: 28), worst +11.01 % (tau 1 s: +43.95); against tau 1 s it is
  smaller in 25 and larger in 38 (calls of 0.1 s: smaller in 43, larger in 16).
  Cover: as measured in (f!) below (a cover too short does harm).
- **(f!) KNOWN FAULT of 2.1.0: two wrong readings in the release call's three, a long filter and a short `Ti`: the
  process is pushed away from the set value on a false value.** The worst loop of (f) in the first grid below (`l5false.py`,
  `results/l5false.txt`): int, `SafeOut` 30, calls of 1 s, `Kp` 2 `Ti` 10 `Td` 0, `FiltT` 10, load +15 from 10 s
  before the fault, the readings 30 % too low in good calls 1 and 2: 2381.0 against 67.3 % s, peak 18.25 against 0.42
  (the plain law behind the same `LibAnalog` 112.3 / 0.70). Cause: with `BadDly` short against the calls the release
  comes in good call 2, so the middle of its three readings is a wrong one and the filter, SET to it (change 3), shows
  that false value as good for 10 to 20 s; L5 keeps its integral on the error from before the fault, so it takes the
  whole false error as real and drives the output with it, where the plain law, started bumplessly on the false
  value, lets it go again. It needs all of: two wrong readings among the three of the release call (calls slow
  against `BadDly`), `FiltT` long against `Ti` (`FiltT` 2: 149.7 against 237.4; `FiltT` 0: 158.5 against 652.3;
  `Ti` 60: 246.4 against 234.4; `Ti` 300: 272.7 against 843.3), and L5 behind F2 (this `LibPid` behind the
  `LibAnalog` of 2.0.0: 368.4). Calls of 0.1 s: 299.7 against 306.2. With the two wrong readings in the FIRST two
  good calls (as the CODESYS build counts its loop): 2318.5 against 391.1 % s, peak
  16.29, the plain law 530.5 / 3.28. **A cover that is too short does harm, and the cover depends on where the wrong
  readings fall** (`results/l5false.txt`, calls of 1 s, the good calls counted from 0, the first good reading behind
  the fault being call 0): a longer `BadDly` moves the release, and harm comes wherever two of the release call's three
  readings are wrong. Wrong in calls 2 and 3: `BadDly` 0.5 s 526.1 % s (the right readings 367.0), 3 s 2371.0, 4 s
  2300.4, 5 s 517.1; in calls 3 and 4: 0.5 s 529.8, 4 s 2361.9, 5 s 2276.5, 6 s 582.7. **The cover:** `BadDly` at
  least the time from the first good reading to the last wrong one plus two calls (calls 0-1: 3 s, 397.9; 1-2: 4 s,
  453.4; 2-3: 5 s; 3-4: 6 s), so that the release call's three readings hold at most one wrong one; anything shorter
  but longer than 0.5 s may be worse than none. It costs its own time (the right readings with `BadDly` 5 s: 530.0
  against 367.0 with 0.5 s). What it leaves: a wrong spell longer than `BadDly` allows for comes through in every
  form, as above.
- **(g) one wrong reading with `Td` 10** (`Kp` 2 `Ti` 60, calls of 1 s): a larger step than 2.0.0, a smaller sum:
  held 3.70 against 2.20 % step, 473.4 against 799.4 % s; `SafeOut` 30, load -15: 15.05 against 9.22, 1601.0 against
  2894.6. With a short `Ti` the 5 s limit makes the step smaller than with tau 1 s in 32 of 32 loops (worst above 2.0.0
  +6.65 %, with 1 s +20.21).
- **A pause in the calls during the fault** (L5 over it): output held, load stays, the set value changed to 60 behind
  the pause: 337.7 against 290.9 % s (calls of 1 s), 317.8 against 218.6 (0.1 s), the same as (c): in these loops
  the plant stands still over the pause. In the loops of the CODESYS build (not this library: its
  record `examples/devlib/results-price.txt` in the public repository `codesys-v3-skill`) the plant runs on over the
  pause and the same state costs +1656 % s.

**Every line over its grid** (`l5grid.py`, `results/l5grid.txt`, these sources against 2.0.0, the loops above: tank
or 60 s lag; calls of 0.1, 1 and 2 s; `Kp` / `Ti` 2 / 60, 1 / 300, 4 / 20, 2 / 10; `Td` 0 and 10; `FiltT` 0, 2 and
10; held, `SafeOut` 30, `SafeOut` 0; load +-15 from 10 s before the fault or from its middle; `BadDly` 0.5 s; a
difference counts above 1 % s and 0.05 points). The same grid is run again with calls of 5 s only and with `BadDly` 0
(calls of 0.1, 1 and 2 s). Three measures: the sum (% s), the largest output step in the first 20 s, and the peak (the
process's largest distance from the set value over the 300 s). **The WORST of each line over the three grids, by each
measure, with its loop** (the counts are of the first grid; "5 s" and "BadDly 0" name the grid of the worst):
- bought (load stays), 1728 loops: sum larger in 272, smaller in 1438. Sum worst +398.5 % s, 5 s (int, `SafeOut` 30,
  `Kp` 2 `Ti` 10, `FiltT` 10, load +15: 1647.9 against 1249.5; first grid +311.5); step worst +59.65 points, 5 s (lag,
  `SafeOut` 0, `Kp` 4 `Ti` 20 `Td` 10, `FiltT` 0, load -15 from the middle: 100.00 against 40.35; first grid +52.34);
  peak worst +3.30 points, the loop of the sum worst (18.41 against 15.11).
- (a) the load gone, 1728: larger 567, smaller 1154. Sum +620.2, 5 s (int, held, `Kp` 4 `Ti` 20, `FiltT` 10, load +15
  from the middle: 1575.0 against 954.8; first grid +594.9); step +64.17, 5 s (lag, `SafeOut` 0, `Kp` 4 `Ti` 20 `Td`
  10, `FiltT` 0, load -15: 100.00 against 35.83); peak +4.43, `BadDly` 0 (int, `SafeOut` 0, 0.1 s, `Kp` 1 `Ti` 300 `Td`
  10, `FiltT` 2, load -15: 49.32 against 44.89).
- (b) a safe value near the balance, 1728: larger 421, smaller 998. Sum +417.2, 5 s (int, `SafeOut` 40, `Kp` 4 `Ti`
  20, `FiltT` 10, no load, from the middle: 2094.4 against 1677.2; first grid +326.9); step +30.34, 5 s (int, `SafeOut`
  30, `Kp` 4 `Ti` 20 `Td` 10, `FiltT` 0, no load: 52.34 against 22.00); peak +3.30, 5 s (the loop of bought's sum worst).
- (c) the set value to 60 in the middle, 1728: larger 348, smaller 1375. Sum +1803.1, `BadDly` 0 (the loop named in
  (c): 2879.9 against 1076.8; first grid +1764.2); step +66.98, `BadDly` 0 (int, `SafeOut` 0, 2 s, `Kp` 4 `Ti` 20,
  `FiltT` 0, load -15: 100.00 against 33.02); peak +7.58, `BadDly` 0 (int, held, 2 s, `Kp` 1 `Ti` 300, `FiltT` 10, load
  +15 from the middle: 12.97 against 5.40; first grid +7.43, 12.93 against 5.50).
- (c2) the set value moved to the process in the last call, 1728: larger 969, smaller 602. Sum +4355.6, `BadDly` 0
  (the loop named in (c): 6375.1 against 2019.5; first grid +4088.3); step +32.87, 5 s (int, `SafeOut` 0, `Kp` 4 `Ti`
  20 `Td` 10, `FiltT` 0, load -15 from the middle: 78.37 against 45.50; first grid +5.82); **peak +16.12**, `BadDly` 0
  (int, `SafeOut` 0, 0.1 s, `Kp` 1 `Ti` 300 `Td` 10, `FiltT` 2, load +15 from the middle: 24.57 against 8.45); in the
  first grid +15.24 in the loop of the sum worst (25.07 against 9.83): 2.1.0 more than doubles the peak there.
- (d) a second fault of 5 s, 1728: larger 252, smaller 1465. Sum +1892.2, `BadDly` 0 (int, held, 0.1 s, `Kp` 1 `Ti`
  300 `Td` 10, `FiltT` 2, load -15: 2584.1 against 692.0; first grid +945.4); step +63.67, first grid (int, `SafeOut` 0,
  2 s, `Kp` 4 `Ti` 20, `FiltT` 0, load -15: 85.75 against 22.08); peak +6.36, `BadDly` 0 (the sum worst's tuning, load
  +15 from the middle: 11.33 against 4.97).
- (e) a fault of 300 s, 864: larger 148, smaller 714. Sum +786.2, 5 s (int, held, `Kp` 4 `Ti` 20, `FiltT` 10, load
  +15: 3992.8 against 3206.6; first grid +384.9); step +65.94, first grid (int, `SafeOut` 0, 2 s, `Kp` 4 `Ti` 20 `Td`
  10, `FiltT` 0, load +15: 85.94 against 20.00); peak +0.66, 5 s (lag, `SafeOut` 30, `Kp` 2 `Ti` 10, `FiltT` 10, load
  +15: 5.61 against 4.95).
- (f) two wrong, 6912: larger 1896, smaller 4940. Sum +2390.6, 5 s (int, `SafeOut` 0, `Kp` 1 `Ti` 300, `FiltT` 0, load
  +15, 2 x +30 from good call 0: 6985.8 against 4595.2; first grid +2313.7, the known fault (f!)); step +99.92, 5 s
  (lag, `SafeOut` 0, `Kp` 4 `Ti` 20 `Td` 10, `FiltT` 2, load -15, 2 x -30 from good call 0: 99.92 against 0.00; first
  grid +99.60); peak +17.84, the (f!) loop (18.25 against 0.42).
- (g) one wrong, 5184: larger 1082, smaller 4035. Sum +592.6, `BadDly` 0 (int, `SafeOut` 0, 0.1 s, `Kp` 1 `Ti` 300,
  `FiltT` 0, load +15, +30 in good call 0: 7024.0 against 6431.5; first grid +323.8); step +69.42, 5 s (lag, `SafeOut`
  0, `Kp` 4 `Ti` 20 `Td` 10, `FiltT` 0, load -15, -30 in good call 0: 100.00 against 30.58; first grid +56.81); peak
  +6.36, 5 s (int, `SafeOut` 30, `Kp` 2 `Ti` 10, `FiltT` 10, load +15, -30 in good call 2: 18.76 against 12.41).
- (p) a pause of 10 s in the fault, 1728: as (c) in every grid (the plant stands still over the pause).
- **The measure is against 2.0.0, so it also counts loops where 2.0.0 gains from its own wrong reading or its
  shorter `BadDly`, not where 2.1.0 loses** (the record gives both without the line's own case). So in the sum worsts
  of (f) at 5 s (2.0.0 10025.0 with the readings right, 4595.2 with the wrong ones; 2.1.0 7102.7 and 6985.8) and of (g)
  at `BadDly` 0 (2.0.0 10324.5 against 6431.5; 2.1.0 7024.0 either way), in the step worsts of (f) and (g) at 5 s
  (2.0.0 42.84 and 42.54 with the readings right), in the peak worst of (g) at 5 s (2.0.0 15.11 right, 12.41 wrong);
  and, with `BadDly` 0 in place of 0.5, in the sum worst of (d) (2.0.0 1879.9 to 692.0, 2.1.0 2825.3 to 2584.1) and the
  peak worsts of (a) (2.0.0 50.00 to 44.89), (c2) (12.84 to 8.45) and (d) (9.42 to 4.97). These are prices all the
  same, stated, not cured.
- **The step with `FiltT` 0, `Ti` 60 and more, calls of 1 s** (first grid): larger than 2.0.0 in 94 of 96 loops
  (bought), 89 of 96 (a), 86 of 96 (c), 96 of 96 (d), 48 of 48 (e), 175 of 384 (f), 272 of 288 (g). Worst +38.29
  points in (f) (int, `SafeOut` 0, `Kp` 2 `Ti` 60, load -15, 2 x +30 from good call 3); outside (f) +15.35 (int,
  `SafeOut` 0, `Kp` 2 `Ti` 60 `Td` 10, a fault of 300 s). With `BadDly` 0: +35.64 in (f), +17.09 in (g), +15.64 in (c).
  The missed part is cut to between 0 and `Kp` x the error shown, so its step goes toward the set value of the PV
  shown; the step worsts of the first grid come from the floor of tau (5 s) in calls of 2 s with `Kp` 4 (about three
  times the plain law's); at 5 s tau (5 s at least) is one call long.

**A warm restart during a fault** (by reading, and `l5rows.py` L3 offline, A4R on the controller for the measurement
block): none of L5's memories and neither wait flag of F2 is retained, so a warm restart is a start into a fault:
`LibAnalog` lets `Bad` go in the third good reading since the start (A4R), `LibPid` starts as on any start, nothing of
the missed part comes in (L1). **`Sim` switched off after a fault that came under it** (by reading, `release.py`
R8): the bad reading under `Sim` starts F2's wait; when `Sim` goes off before the wait is over, `Bad` is TRUE (the
alarm of the measurement) until `BadDly` is over and three good readings have come, the filter waiting; `LibPid`
sees `PvBad` TRUE until then and releases behind it as after any fault.

**The states table on 2.1.0** (`states3.py`, the port, 75600 rows: every state of a start, a fault, Manual,
tracking and a pause, nothing wrong, one and two readings 30 % wrong, both signs; `results/states-2.1.0.txt`, with
the expectation committed before each run in `results/2.1.0/states-expect.txt`). Measure (a): the process's distance
from the set value, the decisive one; (b) and (b2): the distance from the plain law (with 2.0.0's filter in front,
and with a filter set to the true value when `Bad` goes): the plain law starts bumplessly behind a fault, so (b) and
(b2) count the missed P part of change 4 as distance by design; they show how far a form leaves the plain law, not
whether it controls worse. Against 2.0.0 by (a): nothing wrong 155 rows worse, 410 better, worst +2.37 % peak
(`faultman1`: Manual through the fault, Auto in the first good call behind it, `FiltT` 2, `Td` 0, 0.1 s, tuning A,
integrating, load -15 moving; L5 is not in force there: it is the filter's price); one wrong 1900 worse, 5060
better, worst +2.40 (the same state); two wrong 2965 worse, 5852 better, worst +25.89 (`faultman1`, `FiltT` 2,
`Td` 0, 0.1 s, tuning B, integrating, load -15 moving, 2 x -30 from good call 3; equal to the digit with 2.0.0's start,
so the filter's price, not L5's). ADDED UP (the closing lines of the record): that row 5464.7 against 1541.1 % s
(+3923.6); the worst sum with two wrong +3969.0 (`faultman1`, `Td` 10, otherwise the same: 5528.6 against 1559.7);
with one wrong +872.5, with nothing wrong +823.4 (both `faultman1`, `FiltT` 2, tuning B). The output step larger than
2.0.0's in 156 of 3024 rows with nothing wrong (worst +2.13, `fault_held`, `FiltT` 0, 1 s: 2.86 against 0.73), 1515 of
36288 with one wrong (worst +29.94, `fault_safe`, alone, 1 s), 4805 of 36288 with two (worst +69.89, `fault_safe`,
`FiltT` 0, `Td` 10, 0.1 s, self-regulating, 2 x -30 from call 5: 100.00 against 30.11). By (b2) against 2.0.0, nothing wrong: 485 rows farther from the plain law, 150
nearer, worst +16.91 (`fault_safe`, `FiltT` 0, 1 s, tuning B): the fade of change 4, as said.

**The examples:** `devlib` (this folder) and `compair` run on 2.1.0; `pumpstn` has the `LibAnalog` and `LibPid` of
2.1.0 and gives every call its step (`TS := DTS`), so change 1 does not reach it; `pidtune` keeps the `LibPid` of
2.0.0 and gives `TS` too: it has no `LibAnalog` (changes 2 and 3 do not reach it), and behind a bad `PvBad` its
controller starts as 2.0.0 does (change 4 not taken; the restart proofs of `pidtune` stand on that copy). Records of 2.1.0: `results/2.1.0/` (the controller
and the build named in each; `results/2.1.0/CONTROLLER.txt` lists the builds). **On the controller** (Virtual
PLCnext Control 2000, each run against an expectation committed before it): the plant suite 72 of 72 (`DEVLIB_084452`,
the shipped sources `ed59e8124ded`, blocks `4d0d2fcbf507`); the bench 64 of 64 (`DEVLIB_170459`,
`results/commonbench-4fb030db0d1c.txt`; the second run of the bench, made again for the number format of the
record: the first record is not shipped); the edge rows 30 of 30 (`DEVLIB_113801`, `results/edgebench-a8ef18628b3f.txt`);
over OPC UA (`DEVLIB_114336`) SBS, JMP, WRI, WRN, WR2, WRT, A4D, A6M and the new WRL (one copy of each memory of L5
written, `zEf`, `zCan` in the fault, `zMiss` in the fade: the output stays with its twin) pass; the runs that ended
in error (no OPC UA client in the first run, a warm start that did not happen in A4D's second) are kept beside them.
The two examples on the same blocks (byte copies of `src/`), on the same controller: `../pumpstn` (build
`PUMPSTN_123020`, the 17 tests of its task and F1..F21) 37 of 38 in the run, F17 failed: a transmitter alarm left
latched by F16 (a known fault of the station's frozen-level check, the same on the published sources, shown
offline), and F17 did not reset at its start; repaired in the test, it passes. `../compair` (build
`COMPAIR_151417`, T11 on the four-machine build `COMPAIR_164517`): the verdicts of before (T13, T14, T19 fail for
the README's reasons) except T16's first run, one read 3 s after a row change of the master; the library is out of
that path (the 2.0.0 and 2.1.0 blocks equal call for call offline, `../compair/offline/t16rows.py`), and the
repaired T16 passes. Both in their READMEs, with the failed records kept.

## 2.0.0: the common form of 2026-12-31 — BREAKING CHANGE

**Breaking change: the default of `TS` goes from 0.1 to 0. `TS` 0 means the true time**: every block measures the
time since its last call and counts that (`steps.py` writes the same section, "the step of this call", into all seven
blocks). A block whose `TS` was left unwired counted 0.1 s per call in 1.x, whatever its task; in 2.0.0 it counts the
task. In a 0.1 s task nothing changes but the first call of a block, which counts 0 where 1.x counted 0.1 s; from the
second call on the step is the task's (`secondcall.py` K1..K4: a motor's feedback fault, `FbTime` 1.0 s from the
first call, comes 1.1 s after the command in a 0.1 s task and 1.5 s in a 0.5 s task, as in 1.x with `TS` = the task); in a slower task every time of the block (I, D, filter, delays, run hours,
totals) runs at its true speed now, where it ran 5 or 10 times too slow before; but a pause counts at most the
usual step, at least 1 s, and a total or the run hours lose the rest of the gap ("Not tested, not proven").
Since the first call counts 0, a motor parameter that is limited against the step (`FbLoss` 1.0 s in a 2 s task)
shows `ParLim` from the second call, one call later than 1.x with `TS` given.
**Run hours repaired:** `LibMotor` and `LibMotorVsd` paid out at most one second of run time per call, so in a task
slower than 1 s their run hours ran slow by the factor of the task (100 calls of 2 s: 100 s of run hours); they now
pay whole seconds, as `LibTotal` pays whole units (`secondcall.py` K7: 1, 2 and 5 s tasks and a pause, 6 of its 8
rows fail on the blocks before, `results/secondcall-before-runhours.txt`; the two rows of the 1 s task pass there
too and are guards). 1.x has the same fault with a given `TS`
above 1 s: a known fault of that version (`runhours.py`, record `results/runhours-1.x.txt`, offline on the blocks
published as 1.x; the same script on these blocks: `results/runhours.txt`). **The controller:** 2.0.0 runs on a
Virtual PLCnext Control 2000, firmware 2026.6.0 (Arp 26.6.1.54), on another host than the 1.x records, which were
made on a Virtual PLCnext Control 2000 with firmware 2026.6.1: the same type, another host and another firmware patch.
The side by side rows (published 1.x beside 2.0.0 beside the plain law, in one task of one controller) carry the
comparison across. Records of 2.0.0: `results/2.0.0/`; every other controller record in this README belongs to a 1.x
build. Every 2.0.0 controller record is of the sources as published here, run on 2027-01-01 on the virtual
controller, each naming the build and the sources and blocks fingerprints the controller itself reports. The repair
of the run hours (below) changed `LibMotor` and `LibMotorVsd` after the runs of 2026-12-31, so every controller record
of 2.0.0 was made again on the repaired blocks (the ones before are not shipped):

- the suite, 70 of 71 at the first run (build `DEVLIB_014552`, sources `6120fd6b175c`, blocks `1ffa35068b0a`, 01:50
  to 02:53; `results/2.0.0/tests.log`). A4B failed (`A4B.json`, kept as it is): the cockpit's warm start did not
  take. Every sample carries the controller time `t` (`M.UPMS`, counted from the start of the program, not
  retained); it read 22.4 s before the first warm start and 41.9 s after it, going on, so the program never
  restarted and its first-call capture still held the start of the build. A4B alone, run again at 02:56 on the same
  build, passed (`A4B-rerun.json`; `t` 583.7 s before, 23.5 s after). A4C of the same run passed without a restart
  as well (`t` 524.5 s after its warm start, more than 438.7 s before it): its warm-start part proves nothing there.
  Since then `warmstart()` in `tests.py` proves each start: it sets the plain test variable `T_BIG` (not retained,
  initial value 10.0, read only by the infinity hooks) to 11.0 before the start and needs 10.0 after it; a start
  that did not happen ends the test in error under that name, never as a block row (expectation
  `results/2.0.0/warmstart-expect.txt`, committed before the run). A drop of `t`
  proves a start (`t` is not retained and only counts up), but a missing drop does not prove a missing start: after
  a slow start the time before the next one can be shorter than the time after it (the failing run read 4.9 s after
  one start). `T_BIG` proves a start either way. A4B and A4C with the proof, build `DEVLIB_043207` (the same sources), 04:35 to 04:46: both pass, `T_BIG`
  10.0 after each of the three warm starts (`results/2.0.0/rerun-warmstart/`);
- the bench, 64 of 64 (test build `DEVLIB_COMMON=1`, `DEVLIB_025729`, sources `ec35aa138b32`, blocks
  `27dadd0cc2ff`: not the shipped `1ffa35068b0a`, because this build adds the published 1.x blocks beside them as
  `Lib*Pub`; `results/commonbench-ec35aa138b32.txt`), against the expectation committed before the run. That file is stored
  with 9 significant digits, and the run read it as shipped: the rounding is at most half a unit of the ninth digit,
  the limits are 0.05 and more;
- the edge rows, 30 of 30 (test build `DEVLIB_EDGE=1`, `DEVLIB_042727`, sources `dfbc2bf25563`,
  `results/edgebench-dfbc2bf25563.txt`);
- over OPC UA, with the controller's OPC UA server switched on for them from 04:48 to 05:22, records until 05:21:
  `SBS`, `JMP`, `WRI`, `WRN`, `WR2`, `WRT` (`sidebyside.py`), `A4D` (`memtest.py`) and `A6M` (`midtest.py`) pass
  (test build `OPCUA_VISIBILITY=all DEVLIB_REF=1`, `DEVLIB_044801`, sources `1d1e02474385`, blocks
  `76d700032f08`). A4D's warm start is proven (`T_BIG` 10.0 after it; `t` 1544.9 s before, 19.5 s after): the
  retained copy `zgKp` 2.7 over a warm start with `Kp` no number in every call is shown on the controller for 2.0.0,
  which the 1.x record did not show ("Known fault of the records: A4D's warm start", below the result table);
- `WRTC` (`wrtc.log`, 2026-12-31 21:46) stays from its own control build `DEVLIB_214029` (sources `aa39083c0512`,
  blocks `3de8e5d0b9ad`, never published): that build carries the blocks from before the repair of the step and is
  not touched by the run-hours repair.

The first bench run of 2.0.0 (an earlier build, records not published) failed 11 of 64 rows: its pause test
counted a gap of exactly three steps as a pause, since 3000 ms x 0.001 is 3.0000002 in a REAL, while the
expectation, made in double, did not. Since then the block compares the step in whole ms.

The logs of `results/2.0.0/`: `tests.log` (the suite), `ua.log` (`SBS` to `WRT`), `ua2.log` (`A4D`, `A6M`) and
`wrtc.log` (`WRTC`, below). `tests.log` holds A4B's failed first run (above), `wrtc.log` must fail; the others
hold no refused or failed run.

**Rows that prove the repair** (they fail on a named build of 2.0.0 before it, never published):

- `secondcall.py` (offline): 14 of its 25 rows fail on the sources before the repair
  (`results/secondcall-before-repair.txt`; the rows were written and committed before the repair) and pass now
  (`results/secondcall.txt`);
- `WRT`: both copies of the time of the last call written 10 days ahead in one OPC UA request, on `TS` 0 instances
  of the test build. On the control build (the same test build with the blocks before the repair, `WRTC`, record
  `WRTC.json`) it fails: the controller gives the difference of the two times signed, -863999900 ms (no wrap),
  the call counted -863999.9 s, `LibPid`'s output fell to 0, 50.7 points off its twin, and stayed there for the 5 s watched; `LibTotal`'s total
  read -8639897 for one call. On the repaired blocks that call measures 0 ms and counts 0: the output stays with
  its twin (0.007 points, the one call it did not count), the total never goes down, right after the write too,
  and goes on counting the flow (48 units in the 4.9 s watched, at 10 per s). The first form
  of this test watched instances whose `TS` is given (every plant instance gets the task) and could not fail on any
  build; it was replaced;
- the edge rows: 4 of the 30 count otherwise on the blocks before the repair (a pause in a task under 1 s: 1000
  units where the true time is 51, 71, 351 or 400 ms): on the controller, the edge test build of sources
  `22a854723c9d` / blocks `475b9acdb7fa` (build sources `3f1dd102e6f3`; record not published), and offline
  `edgebench.py offline` on those sources gives the same four rows.

**Rows that guard against a change** (no build fails them; they show the repair changed nothing there): the bench
(64 rows; the blocks before the repair gave the same numbers within its limits), `startcheck.py`'s bounds of V5,
and in `secondcall.py` the rows "ParLim never", the 1 s task, the 0.5 s motor rows, K7's rows of the 1 s task
(`LibMotor` and `LibMotorVsd`: 100 s of run hours from 100 calls, right on the blocks before the repair too), the 5 s pause, the 9 s pause in
a 2 s task and "after it". `latecorner.py`, `unwired.py`, `wrong2s.py`, `balance.py` and `prices.py` are records,
without a verdict. The first line of an offline record names what it was made from: the sources and blocks
fingerprints of `src/`, the port's, and `published blocks devlib-pub-6180be2`: the blocks published as 1.x, commit
6180be2 of this repository (`devlib-pub-6180be2` is the author's name for that commit in the working repository
the records were made in; `prices.py` row 5 names `devlib-pub-5a46fc4` the same way).

Unwired `TS`, published 1.x (0.1 per call) beside 2.0.0 (`TS` 0), LibPid alone and behind LibAnalog (`FiltT` 2 s),
set value 50, load +15 % at 20 s, level off the plain law with the true time (added up %*s / largest %), two
plants, the worst of the two tunings (offline, port `commonport.py`, record `results/unwired-2.0.0.txt`):

| task | alone, published | alone, 2.0.0 | behind LibAnalog, published | behind LibAnalog, 2.0.0 |
|---|---|---|---|---|
| 0.1 s | 0.0 / 0.00 | 0.0 / 0.00 | 0.0 / 0.00 | 1.25 / 0.014 |
| 0.5 s | 1225.0 / 4.70 | 0.0 / 0.00 | 1247.1 / 4.57 | 6.28 / 0.070 |
| 1 s | 1708.9 / 5.88 | 0.0 / 0.00 | 1793.4 / 5.63 | 12.61 / 0.145 |

At 0.1 s LibPid alone is the published block to rounding (largest output difference 0.00, port beside the runner on
the published sources). Behind LibAnalog it is not: the middle one of three raw values (below) costs one call of dead
time, 0.014 % of level at most in this row. **Converting a block that relied on the default, in a task of T s:**
either wire `TS := 0.1` (1.x as it was), or keep `TS` 0 and multiply `Ti`, `Td` and `FiltT` by T / 0.1 to keep the
loop as it was tuned. For LibPid alone that gives the published output exactly (0.5 and 1 s, `Td` 0 and 10: largest
difference 7E-15 points). **Behind LibAnalog it is not exact: up to 0.61 points of output at 0.5 s and 1.03 at 1 s**
(offline, the same rows). The reason: 2.0.0 puts the middle one of three raw values in front of the filter, which
1.x did not have. That middle delays the signal by one call, a call is the task's true time, and no tuning
parameter scales it. The rows carry no further: delays, run hours and totals are times, not tunings, and count the true time between
calls with `TS` 0, but for a pause: a pause call counts at most the usual step, at least 1 s, and the rest of the
gap is lost to a total ("Not tested, not proven", below).

**A given `TS`** (above 0.0005 s) is counted per call as in 1.x, limited to 30 s (above that: 30 s and `ParLim`).
With a given `TS` a missed call still kicks D: Td 10 s, task 1 s, one call missing 13.3 points of output, two missing
26.5 (`prices.py` row 5, offline; the same as 1.x). **`TS` 0 is the form to use**; give `TS` only where the block must
count model time (the examples with a time warp).

The step rules with `TS` 0: true time up to three and a half usual steps (the usual step: the longest of the last
three); a later call is a pause and counts the usual step, at least 1 s, but never more than the true time: a delay
may be late after a pause, never early (`secondcall.py` K6: in a 0.1 s task a pause of 0.4 s counts 0.4 s, one of
5 s counts 1 s; in a 2 s task a pause of 9 s counts 2 s). Before any step is measured (the second call after a
start) no call is a pause. A step is never negative. Compared in whole
milliseconds: a pause when 2 x the gap > 7 x the usual step; a gap of up to 50 ms is never a pause; with a `TS` given
the same comparison in whole ms. No call counts more than 30 s. The edge lies between two and three missed calls,
where no real gap falls: at three steps, as in the first sources of 2.0.0, two missed calls were a pause or not by
1 ms of the clock. Its price (`edgeprice.py`, `results/edgeprice.txt` on these sources, every number as on 2.0.0 in
`results/edgeprice-2.0.0.txt`; port, offline, 1620 rows; level peak from the
set value, a gap of 3.01 to 3.49 steps against a pause there): `LibPid` WITHOUT `LibAnalog`, a task that hangs for 3
to 3.5 steps and one wrong reading in the very next call: the block takes it with the true time, up to +3.06 % of
the span at `Td` 10 (2 s task), +5.98 % at `Td` 30 (5 s task) and +4.54 % at `Td` 0 (5 s task); behind `LibAnalog`
at most +0.04; with nothing wrong at most +0.04, except `LibPid` alone with `Td` 30 in a task of 5 s (+0.86). The
same price is paid for every gap up to three steps. A long gap: the block holds the gap at 1E8 ms (27.8 h) before it
multiplies, so the comparison stays inside 32 bits, and its timer stops at 20 days and starts again after 10, so
the clock of the block never runs over: a gap longer than 10 days counts at least 10 days, a pause (offline rows of
20 days, 24 d 20 h 31 min 24 s and 30 days: a pause, `results/edgebench-expect.txt`). `ParLim` compares a time with the
shorter of this step and the step before, less 5 %. **The second call after a start counts the true time** (at most
30 s): the block knows no usual step yet, so the call is no pause. (2.1.0: at most 1 s, above.)

**The price of the pause rule for calls that come late now and then: the output moves further off the plain law
than in 1.x** (`startcheck.py` V5, offline, closed loop Kp 2, Ti 60, Td 20, plant 60 s, against the plain law with
the true time). A 0.1 s task with every 4th call 1 s late: the output 7.3 off the plain law, published 1.x 6.1
(further off); the PV 2.3, published 3.3 (better). A 0.1 s task held up 3 s at every 10th call: the output 19.1
off, published 8.7 (more than twice as far off); the PV 2.56, published 3.64 (better). Why: a gap of 1 s or 3 s is
ten or thirty usual steps, so it is a pause, and D stands still for two calls after each one. The checks hold these
numbers as guards (output at most 1.25 x the published distance in the first pattern, 1.05 x 19.13 in the second,
the PV not worse than published); the guards were set after the numbers were seen, so they keep the price from
growing, they do not prove it small. The first pattern first failed an expectation of the plain law ("`TS` 0: the
plain law within 0.01", output 7.84 off) on the sources before the repair (`22a854723c9d`, record
`results/startcheck-2.0.0-before-repair-fail.txt`); the check was then written to say which patterns have pauses
and to hold the price. Calls that alternate 1.1 / 0.9 s or
1.9 / 0.1 s and a 1 s task with +-2 ms of jitter have no pause: there `TS` 0 is the plain law itself (within 0.01 of
output).

**Calls missing behind a load step: with three or more missing calls and a D part, 2.0.0 is further off than 1.x**
(`commonport.py`, section "slow", record `results/commonport.txt`, offline; a load step of +15 % at 20 s, nothing
wrong, 1, 2, 3 or 5 calls left out after it; 1.x with `TS` = the task, 2.0.0 with `TS` 0, both against the plain law
on the same calls; numbers: output added up %*s / output largest % / level added up %*s / level largest %). 40 of
192 rows are worse than 1.x. All 40 have `Td` 10 and 3 or 5 calls missing. A gap of 4 or 6 usual steps is a pause
by the edge above, so D stands still for two calls after it, while I and P count the true time. Example, a 0.1 s
task, three calls missing, `Td` 10, `LibPid` alone, integrating plant: 3.54 / 1.76 / 1.42 / 0.03 against
1.03 / 0.55 / 0.42 / 0.01 published; behind `LibAnalog`: 1.07 / 0.47 / 0.38 / 0.01 against 0.40 / 0.29 / 0.07 / 0.00.
The worst row: behind `LibAnalog`, a 1 s task, five calls missing, integrating: 27.0 %*s of output against 7.9.
With one or two calls missing no row is worse: no pause, 2.0.0 is the plain law itself, 1.x is off it by its `TS`
count. With `Td` 0 no row is worse either; with three or five missing in a 0.5 s or 1 s task 2.0.0 is off the plain
law too (a pause counts 1 s, less than the gap; 1 s task, five missing: 11.58 %*s of output, the same as 1.x).

What else is new in 2.0.0:
- LibPid begins at once after a sensor fault (a): the first good call after the fault starts it. In 1.x it waited for
  three good values.
- After a pause and after a fault, D stands still for two good calls; the third starts from the middle one of the
  three (e).
- LibAnalog: the middle one of three RAW values in front of the filter. It keeps its values over a pause and over a
  fault; `Bad` clears one call later than the signal. `FiltT` is 60 s at most (above: 60 s and `ParLim`).
- The held output is the middle one of the last three, as in 1.x.
- Sim (LibPid's loop-back) runs with the step of the call too, 30 s at most: at 30 s the closed Sim loop still swings
  to the output limits at Kp 1 and above (PV +-40 %) and settles at Kp 0.5; 1.x at its 59 s limit swung +-2480 %
  at every Kp tried (offline).

**The price of the raw middle, and its gain** (offline, `balance.py`, record `results/balance.txt`; behind
LibAnalog, against the published blocks, every state at 0.1 / 0.5 / 1 s; level added up as the mean difference per
row in %*s, worst peak in %):

| state | nothing wrong: cost, mean | worst peak | one wrong reading: gain, mean |
|---|---|---|---|
| first call after a start | +0.7 / +2.9 / +4.1 | +0.26 | -168 / -257 / -233 |
| fault, output held | +0.4 / +2.7 / +7.7 | +0.62 | -200 / -355 / -409 |
| fault, safe value | +0.9 / +5.1 / +8.0 | **+0.85** | -169 / -294 / -338 |
| Man to Auto | +0.9 / +4.5 / +8.9 | +0.25 | -4.2 / -9.5 / -13.2 |
| tracking to Auto | +0.9 / +4.5 / +8.9 | +0.25 | -4.2 / -9.5 / -13.2 |
| pause in Auto | -0.4 / +0.3 / +2.1 | +0.24 | -11 / -31 / -48 |
| pause in Man | -0.5 / +6.1 / +2.2 | +0.50 | -9.5 / -78 / -121 |

**All states: nothing wrong, mean +3.0 %*s, 347 of 2016 rows worse and 48 better, worst peak +0.85 (fault with a
safe value, 1 s task). One wrong reading: mean -178.8 %*s, 14307 of 24192 rows better and 1893 worse. Two wrong:
mean -13.2.** The worst rows with one wrong reading: **+5.31** (Auto in the third good call after a fault in Man: the
hole of beginning at once has moved there), **+3.54** (fault with a safe value: the two kept raw values are stale
after the process moved), **+1.61** (pause in Man, 1 s). **At Man to Auto and tracking to Auto, LibPid's own start
from three values already does most of the work: there the raw middle is about even, -4 to -13 %*s gained with one
wrong reading against +0.9 to +8.9 with nothing wrong.**

**A stated step back against 1.x (E4):** after a pause in Man, mostly at 1 s with the process moving, the raw middle
kept over the pause passes an old value in the first call after it. Nothing wrong: level peak up to +0.56 over 1.x
(48 rows); one wrong in the direction of the move: up to +2.31 over 1.x (88 rows; over the plain law 0). Offline,
`commonport.py`, section "four forms".

**A fault straight after a pause** (`BadAct` 0, in the first two calls after the pause): the pause empties the middle
of the held output (the last three outputs), so the held output is the output of the last call before the fault, not
a middle one of three; a wild last reading before the fault stands for the whole fault then.

**A signal that comes back wrong after a fault is not covered in this version** (there is no start time). The raw
middle covers ONE wrong call. A reading that stays wrong for seconds is covered by nothing, `FiltT` included: 30 %
of the span too high for 2 s from the first good call after a 30 s fault, behind LibAnalog, level largest off the
plain law on clean readings (the plain law behind the same measurement block), two plants and two tunings: `FiltT` 0: 14.7..24.4 % at 0.1 s, 15.0..24.8 at 1 s
(2.0.0: 14.7..24.5 and 15.2..25.1); `FiltT` 2: 3.5..6.3 at 0.1 s, 9.5..16.1 at 1 s (2.0.0: 3.5..6.4 and 9.6..16.4).
1.x began at once too and equals the plain law there; 2.0.0 is at most 0.3 worse (offline, record
`results/wrong2s-2.0.0.txt`, the sources of 2.0.0). 2.1.0 holds much of it back, because the P action of a PV that
jumps in the release call comes in with tau 5 s or more (change 4): `FiltT` 0: 2.1..10.7 % at 0.1 s, 3.1..11.6 at
1 s; `FiltT` 2: 1.1..6.6 at 0.1 s, 2.1..9.5 at 1 s (the upper end at 0.1 s, output held, 6.6 against 2.0.0's 6.4)
(`results/wrong2s.txt`, these sources). It is still not covered: a reading wrong for longer than the fade is taken. LibPid alone has nothing in front of it: one wrong reading in its first call after a
fault goes into the output as it is (it begins at once).

**A rule decided after 2.0.0, in 2.1.0 (change 2 above):** `Bad` goes when `BadDly` is over AND three good readings
have come since the last bad one, in the run and after a restart alike (with `BadDly` 0.5: the third good call at 0.5
and 1 s, the sixth at 0.1 s); nothing kept from before the fault counts as one of the three. 2.0.0 lets `Bad` go in
the call after the one in which `BadDly` is over (the third good call at 0.5, 1 and 2 s, the seventh at 0.1 s; the
second with `BadDly` 0).
**Known fault of 2.0.0, repaired in 2.1.0: after a restart into a sensor fault with `BadDly` 0, `Bad` goes in the
SECOND good call, on two readings, and one wrong reading in that call comes through.** With `FiltT` 0 and the reading 30 % too high, `Pv`
shows 80.0 instead of 50 for that call, 30 % too low 20.0, in calls of 0.1 s and of 1 s; a wrong first or third good
reading does not show, and with `BadDly` 0.5 s none does (offline, `restartwrong.py`, record
`results/restartwrong-2.0.0.txt`, the sources of 2.0.0). The cover on 2.0.0: `BadDly` above 0. On 2.1.0 no wrong
reading shows in any of these cases (`results/restartwrong.txt`, these sources).
**Known fault of 2.0.0, repaired in 2.1.0: behind a sensor fault in the run with `FiltT` above 0, `Pv` goes on from the value held
through the fault, so when the process moved during the fault a part of the OLD value is still in `Pv` when `Bad`
goes, with every reading right and with the defaults.** The filter is held through the fault and is fed again from
the first good call on (the middle one of three in that call is one of the two raw values kept from before the
fault). An integrating level, `LibPid` in Auto with a safe value of 30 %, a load of +15 or -15 % from 10 s before a
fault of 30 s, two tunings, `Td` 0 and 10 s, calls of 0.1 and 1 s: with the defaults (`FiltT` 2, `BadDly` 0.5) and
every reading right, `Pv` in the call in which `Bad` goes is up to 16.1 % of the span off the true level at 0.1 s and
8.9 % at 1 s, and the output steps by up to 29.9 % (0.1 s) and 55.6 % (1 s, `Td` 10) in one call, where the plain law
on clean readings (no filter in front) steps by 4.3 % at most. Over `BadDly` 0 and 0.5: every reading right up to 20.5 % off (`FiltT` 2)
and 22.7 % (`FiltT` 10); one reading 30 % wrong in good call 1, 2 or 3, both signs: 22.3 % and 23.7 %, the output
step up to 56.3 %. `FiltT` 0 covers right readings in `Pv` (0.7 % off at most), but the output
still steps by up to 17.6 % in one call there where the plain law (no filter in front) steps 4.3 % (an integrating level, load -15,
`Kp` 4 `Ti` 120 s, `Td` 10, `BadDly` 0.5, calls of 1 s); the cause is the D part: the same row with `Td` 0 steps
3.6 %, as the plain law (how within the D part: not looked at). It does not cover one wrong reading in the first good
call with `BadDly` 0 (21.9 % off, step 70.0 %) (offline, `filterfault.py`, record `results/filterfault-2.0.0.txt`, the
sources of 2.0.0, every row and the worst row of each group named there). 2.1.0 begins the filter anew behind a fault, at the
first middle one of three good readings since it (change 3 of 2.1.0): in the same loops, with every reading right and
the defaults, `Pv` in the call in which `Bad` goes is 0.07 % off the true level at 0.1 s and 0.70 % at 1 s (what the
level moves in one call), 0.70 % with `FiltT` 10; with one wrong reading 1.40 %; the output steps by up to 1.5 % (0.1 s)
and 18.9 % (1 s, `Td` 10) with the defaults. `FiltT` 0 is no cover here any more, it is where `LibPid`'s change 4 shows:
every reading right, `Kp` 4 `Ti` 120 s, `Td` 10, calls of 1 s, the output steps by 25.2 % (2.0.0 17.6 %, the plain law
4.3 %); `Td` 0 12.0 % (2.0.0 and the plain law 3.6 %): the missed P action of change 4 coming in, about Kp x g x
(1 - exp(-1 s / 10 s)) per call; with one wrong reading and `BadDly` 0 41.8 % (2.0.0 70.0 %) (`results/filterfault.txt`,
these sources).

**Per example:**
- `devlib` (this folder): `gen.py` wires `TS := 0.1`, its task, into every instance. Unchanged by 2.0.0 while called
  on time; a missed call kicks as in 1.x. Built and run on 2.0.0 (records `results/2.0.0/`).
- `pumpstn`, `pidtune`: their copies of `LibPid` / `LibAnalog` are 2.0.0; they wire `TS := DTS`, the model time of the
  time warp, which must stay given.
- `compair`: stays on its own copy of 1.x; its README names that version.
(In 2.1.0 `compair` and `pumpstn` move on: section 2.1.0 above.)

## Status

On a Virtual PLCnext Control 2000 (x86, firmware 2026.6.1), PLCnext Engineer 2026.6: stages 1 to 4 of the task
are built and tested (2026-12-10). Stage 5, the task's stretch stage (a motor on a variable speed drive, a valve
with position feedback, a totaliser: `LibMotorVsd`, `LibValvePos`, `LibTotal`), is built on top and tested
(2026-12-11). All results are in the table under "Tests".

**Build `DEVLIB_200915`: every test of stages 1 to 4 passes in one run** (`results/run-all-3.log`). After a
download the devices come up with no trip and no fault. What failed on the way is under "History". One test was
added after that run and ran alone, on `DEVLIB_212748` (same control code): `STS`, the status bits per type and the
first-out of a trip while the motor is stopped; its row in the table names that build.

**Build `DEVLIB_233404` (stage 5): all 21 stage 5 tests pass** (S1..S7, Z1..Z6, Q1..Q6, D5, RST5; see "Stage 5
tests"). Of the tests of stages 1 to 4 only the demo plant tests D1..D4 were run again on this build (the control valve
now sits in the level loop): all four pass. The others were not rerun: the four older blocks are unchanged, but
the generated program and the pages around them are new. Their rows keep the build they ran on.

**Build `DEVLIB_125101` (2026-12-26): numbers that are not numbers** (section "Values that are no number"). Every
block refuses a parameter or a signal that is NaN, +-infinity or beyond 1.1E12, shows a replaced parameter
(`ParLim`), and throws away memory that is no number, a reference starting again from the feedback; an analog
signal that is bad in the first call after a start is bad at once. Tests A4B, A4C, A4N and A4D pass on it; each of
them fails on the blocks as they were before the guards (`DEVLIB_120552`: those blocks with this program and its
test hooks, `results/old-blocks/`). The whole suite was run again on it (table); `guardcheck.py` passes offline
and fails on the blocks of the build before this one (`DEVLIB_105048`). (A4D's last check, the retained copy over
a warm start, was void in that run: see "Known fault of the records: A4D's warm start" below the result table.)

**Builds of 2026-12-27.** `DEVLIB_040229`, the sources of this folder (sources `84c4feea697c`, blocks
`c8dc832a3f80`): the whole suite, 71 of 71 pass (table; `results/P12/tests.log`). `DEVLIB_051052`, the same sources
built as the test build, with OPC UA visibility "all" and the plain law `LibPidRef` beside `TP1`
(`OPCUA_VISIBILITY=all DEVLIB_REF=1 python3 gen.py`; sources `5b61dca6db6a`): A4D (`memtest.py`) and A6M
(`midtest.py`) pass (A4D's warm-start check is void: "Known fault of the records: A4D's warm start"). After these runs the sources changed in comments only (numbers of internal findings taken
out; without comments the code is the same): sources now `ba37fa649447`, blocks `340bc288b80c`. The test build
of these sources (sources `d964d6065eb4`, blocks `729cf2ed90a9`; the records carry no build name):
SBS, JMP, WRI, WRN and WR2 (`sidebyside.py`) pass (`results/P12/sbs.log`). `DEVLIB_161923`, the control build: that
test build with `LibPid` as it was before the copy guard: WR2C, the writes of WR2 on it, fails
27 of 27 (10.1 points at the limit, 7.9 free, 9.4 at the limit with a jump). Every record names the build and the
sources and library fingerprints the controller itself reports (`SRCID`, `LIBID`, written into the program by the
build), not those of the folder at the time of the test. All records of these builds: `results/P12/`.

**Build `DEVLIB_023621` (2026-12-31): the start of three values, with the final pause rule and no wait after a fault** (sources `b2ca89d0739d`, blocks `adcbc16bef49`;
section "The start of three values"). `tests.py all`: 71 of 71 pass (table). A4D (`memtest.py`, the memory writes
from outside) is not part of `all`: it needs the test build with OPC UA visibility "all" and was not run on these
blocks; its row stays from `DEVLIB_051052` (2026-12-27, the blocks before). Its last check, the retained copy
over a warm start, is void: see "Known fault of the records: A4D's warm start" below the result table. The new memories are checked offline
instead (`startcheck.py`, `guardcheck.py`). The blocks were changed three times before this build (section "The start
of three values"): earlier builds of the same day had the first pause rule (`DEVLIB_114312`: more than 1 s of real
time was a pause, so every call of a task slower than 1 s) and the wait after a fault (`DEVLIB_191547`), and
`DEVLIB_212258` had the same code with older comments; their records are replaced by these. Side by side on the controller
against the plain law (a lab bench, record not shipped; these blocks, one build of their own; Kp 2, Ti 60 s, Td 20 s, a plant of 60 s, set value step and
load step; limits fixed before: output within +-0.5 points, PV within +-0.05): in a 0.1 s task and in a 2 s task the
library was 0.000 points and 0.0000 of PV off the plain law; the first rule's block in the same build was within the
limits in the 0.1 s task and 7.08 points and 1.47 of PV off in the 2 s task.

**Slow memories in 64 bit (2026-12-26; built and run in `DEVLIB_040229`: the suite passes).** A REAL holds about
seven digits. A first-order filter or an integral whose step per call falls below half a unit of the last place of
its memory stops short of its target for good, and the shorter the cycle, the sooner. `LibAnalog` now keeps its
filter memory `zF` and `LibPid` its integral `zI` in an LREAL; every pin and output stays REAL. `f32check.py` runs
each block alone at a **1 ms cycle** (TS 0.001) with every REAL operation rounded to 32 bit (the runner's
`STSIM_F32=1`): F1, in 1.x `FiltT` 900 s, 75 -> 72 %: the filter moved 0.19 % in 60 s (a REAL memory: not at
all); F2, `Kp` 1, `Ti` 900 s, a steady error of 1 % at 50 % output: the output rises 0.067 % in 60 s (a REAL
integral: not at all). Both fail on the blocks before (`results/old-blocks/f32check.txt`). In 2.0.0 `FiltT` is
bounded at 60 s, so F1 runs at 60 s (75 -> 74.9 %: 0.0632 % in 60 s, the first-order value) and F1b shows that
900 s acts as 60 s with `ParLim`; F1, F1b, F2 and F3 pass on 2.0.0 (`results/f32check-2.0.0.txt`) and on 2.1.0
(`results/f32check.txt`). How far a REAL filter stops short
(`FiltT` 900 s, a step of 9.5 units at a value of 15.5, after 20 time constants, a numpy.float32 transcription of
the block): 0.004 units at a 100 ms cycle (this example's task), 0.04 at 10 ms, 0.84 at 1 ms. A REAL integral at
`Kp` 1, `Ti` 900 s, near 60 %: stops for errors below 0.017 % at 100 ms, 1.7 % at 1 ms. The number guards are
unchanged: the same bounds (+-1.1E12) and strict comparisons on the LREAL, no bit check anywhere (a NaN or an
infinity fails them in an LREAL as in a REAL); `guards.py` now guards LREAL memory too, `memtest.py` writes a
Double into it. **Time sums:** the start ages of `LibMotor` and `LibMotorVsd` (`zA`, up to 1E6 s) are LREAL too:
a REAL age at a 1 ms cycle runs twice as fast from 16 384 s and stands still at 32 768 s, and a start never comes
free in a longer window (`f32check.py` F3: 32 760 s + 60 s frees a start in a 32 800 s window; the REAL age stays at
32 768 s). Every other time sum stays REAL and ends at its delay (feedback, loss, travel, bad-signal, alarm and
deviation delays): **exact to 0.1 % for delays up to 600 s at cycles from 1 ms**. A longer delay runs off at short
cycles (3600 s: reached at 3598.9 s at 100 ms, 3596.8 s at 10 ms, 3671.5 s at 1 ms), and at 1 ms a delay above
32 768 s never ends.

**A change a user sees (2026-12-26): Man and a manual output in one write.** `LibPid` no longer copies the output
into `OpOut` on entering Man (`OpOut` follows the output outside Man anyway, so Man alone still holds the output
without a step). An operator or a client that writes Man and a manual output together now gets that output; before,
the output stayed where it was and the typed value was lost. `guardcheck.py` M1 fails on the blocks before (found by
the auto-tuner's G5). P2 (Auto to Man without a step) passes on this block (`DEVLIB_040229`).

**Writes inside a call (2026-12-26).** A client's write can land in the middle of a cycle, after a check and before
the next read of the same value. On the blocks before, `LibPid` (`OpSp`, `OpOut`), `LibMotorVsd` (`OpSpd`) and
`LibValvePos` (`OpPos`) checked their set-value in-outs in place and read them again later in the same call; MAIN read
`FCMD` 8 times and `FSEL` 6 times and then cleared the command. Now every such value is read once: the in-outs into
the guard's copy `zg<pin>` (written back at the end only when the block changed it and no client wrote the pin
meanwhile: that write is checked in the next call), `FCMD`/`FSEL` into `zFcmd`/`zFsel`. `guardcheck.py` M2 and
`midcheck.py` fail on the sources before. Whether a write lands inside a cycle at all on PLCnext: `midtest.py` (A6M)
on the controller, with the probe `MC_X`/`MC_HIT`/`MC_BUSY` in MAIN, on `DEVLIB_051052`: OPC UA writes land inside
a call in 2 of 124 calls with the call as it is, 18 of 123 and 60 of 123 with the call made long (`MC_BUSY` 100000
and 400000); REST writes never (0 of 43 each). The reads once per call hold there: thousands of NaN writes into
`OpSp`, `OpSpd` and `OpPos` with the call made long never reached a reference, and 300 button presses lost none.

**Three lessons of the device library reader (2026-12-26), `libcheck.py`, all fail on the blocks before.** M3: a
start age of 1E6 means "no start yet"; with `StartWin` at or above it (a valid 5E6, or a parked 1E30 the guard
turned into its last number) the motor never started. Now 1E6 is never inside a window, and a window above 1E6 s
shows `ParLim`. M4: a start in simulation (`Sim`, output held 0) no longer goes into the start history, where it
blocked the real motor afterwards. M5: a negative `Kp` works (anti-windup by the sign of `Kp * e`, before it held
the integral at a limit for good) and shows `ParLim`: `Dir` sets the action. A time step a client can
write: MAIN hands every block the cycle time as a number (`TS := 0.1` in the call); the variable `TS` is only shown.
It was never on the page, but with OPC UA visibility "all" a client could write it.

**Findings of a TwinCAT library reader (2026-12-26).** (1) Output pins read back later in the call: every block
does it (`LibAnalog` `Pv` 11 places, `LibPid` `Out` 7 and `Sp` 7, `LibMotorVsd` `SpdRef` 11, `LibValvePos` `PosRef`
11; `Err` is never read back). Not rewritten: see "Who can write what" below. (2) `libcheck.py` M5 holds the output at the limit for an hour
with `Kp` -2 before the error turns: it leaves the limit within 10 s (the behaviour, not the flag). (3) The alarm
list shows every alarm that is active OR not acknowledged; the row is named "start limit". (4) Every parameter that
cannot work shows `ParLim`, the negative ones too (M6: `StartWin`, `MaintHrs`, `SpRate`, `DevLim`, `Hyst`, `BadLo`
above `BadHi`; the positioner had them). Result files carry the date, `library` (devlib version and a fingerprint of the `Lib*` sources) and `sources`.

**Known fault in this version: the level controller tracks on the outlet valve's OPENED limit switch alone.** The
program sets `LIC01_TrkOn := NOT XV01_Opened`, so a switch that is wrong for one sample puts LIC01 to tracking at 0 %
and its output starts again from 0. Offline, the whole program beside the same program without the wrong sample
(level steady at 50 %, LIC01 at 70.6 %; lab runs, no record shipped): the OPENED switch FALSE for one call of 0.1 s or for 2 s took the output
70.6 points off, more than 1 point off for 518 s, the level up to 18.9 % apart; for 10 s the valve block's own
travel supervision acts as well (fault 4) and P01 stops. Tracking on the valve's command instead (`XV01_Out`): 0.0
points at 0.1 s and 2 s; at 10 s the valve fault acts the same. The repair, in a later version: the controller tracks
on the command, or on a feedback that has been gone for a time; the valve's own fault and the interlocks still act
at once.

![Overview, style 1, with the P01 faceplate](img/overview-style1.png)
![Overview, style 2](img/overview-style2.png)
![Both styles side by side](img/styles-side-by-side.png)

## What is built

| Part | Where |
|---|---|
| `LibMotor`, `LibValve`, `LibAnalog`, `LibPid` (function blocks, ST, hand written) | `src/Lib*/` |
| Stage 5: `LibMotorVsd`, `LibValvePos`, `LibTotal` (function blocks, ST, hand written) | `src/Lib*/` |
| Plant model of the demo: tank T01, the field side of P01, XV01, FCV01 (its actuator), LT01, LSHH01, test hooks | `src/FB_TANK/` |
| One instance per device, from the data file | `devices.json` -> `gen.py` -> `src/MAIN/`, `program.json` |
| Pages: Overview (style 1), Overview2 (style 2), Styles (both side by side) | `hmi.py` |
| Test script, one result file per test; the result table of this file | `tests.py` -> `results/<test>.json`; `results_table.py`; `px.py` (REST) |
| Offline loop check (Python, not the controller) | `loopcheck.py` |

Project `DEVLIB`, base `VPLC2000X86-2026.0` (virtual controller), one task `Cyclic100` (100 ms) with program
instance `M` of `MAIN`, one DataLogger session per trended device (`Trend_<tag>`, 1 s), page server login off
(a bench setting).

## Pin tables as built

Names as in the task. What differs or is added:

- Operator pins (`Op...`) are `VAR_IN_OUT`: the block clears its pulses (`OpStart`, `OpReset`, ...) and writes
  back what the task asks it to (`OpOut` outside Man, `OpSp` on leaving Cas, the run state on Auto -> Man).
- Added pins (additions, never renames): motor `RunCmd`, `StartWait`, `IlkAct`, `CntSet` + `SetHrs`, `SetHrsSvc`,
  `SetStarts`, `SetStartSvc`; valve `Sim`, `Mode`, `OpenCmd`, `Travel`, `IlkAct`; analog `PvMeas`; PID `Sim`,
  `Err`, `Trk`, `PvUsed`, `AlmDev`. Every type: `OpAck`, `OpReset`, `Unack`, `Status`, `ParLim`, and `TS`.
- Types: modes are `INT`; `FailPos`, `Dir` are `BOOL` (FALSE = fail closed / TRUE = direct); `BadAct`,
  `SubstMode` `INT`; counters `DINT`; `Status` `INT` (a sum of powers of two).

`LibMotor`: in `AutoCmd RunFb OvlOk LocRem(1) LocStart LocStop(1) ResetIn SafIlk1..4(1) PrcIlk1..4(1)
Perm1..4(1) Sim FbTime(5) FbLoss(1) MaxStarts(6) StartWin(3600) MaintHrs(4000) MaintStarts(10000) Set* TS`;
in-out `OpMode OpStart OpStop OpSvcDone OpReset OpAck CntSet`; out `Out Running RunCmd Fault FaultCode Tripped
FirstOut StartInh StartWait ParLim Mode IlkAct RunHrs RunHrsSvc Starts StartsSvc MaintDue Unack Status`.
`OvlOk` has no healthy default: not wired = fault 4.

`LibValve`: in `AutoCmd ZSO ZSC Ilk1..4(1) ResetIn Sim FailPos(0) TravTime(15) TS`; in-out `OpMode(2) OpOpen
OpClose OpReset OpAck`; out `Out Opened Closed Fault FaultCode FirstOut Mode OpenCmd Travel IlkAct ParLim Unack
Status`.

`LibAnalog`: in `Raw Supp SimVal Sim RawLo(4) RawHi(20) EuLo(0) EuHi(100) Unit('%') BadLo(3.6) BadHi(21)
BadDly(0.5) FiltT(2) LimHH(90) LimH(80) LimL(20) LimLL(10) Hyst(1) DlyHL(5) DlyHHLL(2) SubstMode(0) SubstVal(0)
TS`; in-out `OpReset OpAck`; out `Pv PvMeas Bad HH H L LL AlmHH AlmH AlmL AlmLL AlmBad ParLim Unack Status`.

`LibPid`: in `Pv PvBad SpExt TrkOn TrkVal Sim Kp(2) Ti(120) Td(0) Dir(1) PvLo(0) PvHi(100) SpLo(10) SpHi(90)
SpRate(10) OutLo(0) OutHi(100) BadAct(1) SafeOut(0) DevLim(10) DevDly(60) TS`; in-out `OpMode(1) OpSp OpOut
OpReset OpAck`; out `Out Sp Mode Forced AtLim Err Trk PvUsed AlmDev ParLim Unack Status`. `Mode` is 1 Man, 2 Auto,
3 Cas only; tracking and forced are bits.

The stage 5 types follow the same rules (operator pins in-out, `OpAck`, `OpReset`, `ResetIn`, `Unack`, `Status`,
`ParLim`, `TS` on each). Kind: in = `VAR_INPUT`, in-out = `VAR_IN_OUT`, out = `VAR_OUTPUT`.

`LibMotorVsd`: every pin of `LibMotor` with the same name, default and meaning (so one can replace the other in a
call; `OvlOk` is the motor protection, a thermistor relay or the drive's own, and has no healthy default either),
plus the speed:

| Pin | Kind | Default | Meaning |
|---|---|---|---|
| `AutoSpd` | in | 100 | speed set value in Auto, %; not wired = full speed |
| `SpdFb` | in | 0 | speed feedback of the drive, % |
| `DrvOk` | in | TRUE | drive healthy; FALSE = fault 5 at once, latched |
| `DrvReady` | in | TRUE | drive ready to run; FALSE refuses a start in every mode, never stops, no fault |
| `SpdMin`, `SpdMax` | in | 20, 100 | lowest and highest speed while running, % |
| `RampUp`, `RampDn` | in | 10, 10 | ramps of `SpdRef`, %/s (0 -> 100 % in 10 s); 0 = no ramp (a step); `RampDn` also ramps a ramp stop |
| `RampStop` | in | FALSE | TRUE: a normal stop ramps `SpdRef` down to 0 before the run command drops; FALSE: both drop at once (the drive stops by its own ramp) |
| `SpdDevLim`, `SpdDevTime` | in | 10, 10 | \|`SpdRef` - `Spd`\| above `SpdDevLim` % for `SpdDevTime` s = fault 6; `SpdDevLim` 0 = no supervision |
| `AtSpdBand` | in | 2 | band of `AtSpeed`, % |
| `OpSpd` | in-out | 0 (acts as `SpdMin`) | operator speed in Man and Local, %; limited to `SpdMin`..`SpdMax` and written back; in Auto it follows the Auto set value |
| `SpdSp` | out | | speed set value in force: `AutoSpd` (Auto) or `OpSpd`, limited to `SpdMin`..`SpdMax` |
| `SpdRef` | out | | speed reference to the drive, ramped; 0 while the run command is off |
| `Spd` | out | | the speed the block works with: `SpdFb`, in Sim last cycle's `SpdRef` |
| `AtSpeed` | out | | running, ramp done, `Spd` within `AtSpdBand` of `SpdRef` |
| `Stopping` | out | | a ramp stop is running (`SpdRef` going down, the run command still on) |
| `FaultCode` | out | | as `LibMotor` (1..4), plus 5 drive fault, 6 speed deviation |

`LibValvePos` (a control valve with a positioner: position command out, position feedback in):

| Pin | Kind | Default | Meaning |
|---|---|---|---|
| `AutoPos` | in | 0 | position set value in Auto, % (0 closed, 100 open) |
| `PosFb` | in | 0 | position feedback, %; below -5 or above 105 = out of range |
| `Ilk1`..`Ilk4` | in | TRUE | interlocks to the fail position, no latch |
| `ResetIn` | in | FALSE | reset from the field or a program, rising edge |
| `Sim` | in | FALSE | simulate the feedback; `Out` held at the fail position |
| `FailPos` | in | 0 | position of an interlock or a fault, % (0 fail closed, 100 fail open) |
| `PosRate` | in | 0 | rate limit of `PosRef` in Man and Auto, %/s; 0 = none; the fail position is taken at once |
| `DevLim`, `DevTime` | in | 10, 15 | \|`PosRef` - `Pos`\| above `DevLim` % for `DevTime` s = fault 1; `DevLim` 0 = no supervision |
| `SimLag` | in | 2 | time constant of the simulated feedback, s |
| `OpenLim`, `CloseLim` | in | 95, 5 | `Opened` at a feedback at or above `OpenLim`, `Closed` at or below `CloseLim`, % |
| `TS` | in | 0.1 | cycle time, s |
| `OpMode` | in-out | 0 (acts as 2) | 1 Man, 2 Auto; a value out of range is written back as 2 |
| `OpPos` | in-out | 0 | operator position in Man, %; limited to 0..100 and written back; follows `PosRef` outside Man; set to the fail position by an interlock or a fault |
| `OpReset`, `OpAck` | in-out | FALSE | pulses, the block clears them |
| `PosRef` | out | | position reference: what the block asks for |
| `Out` | out | | position command to the positioner: `PosRef`, in Sim held at `FailPos` |
| `Pos` | out | | the feedback the block works with: `PosFb`, in Sim the simulated one |
| `PosDev` | out | | `PosRef` - `Pos`, % |
| `Opened`, `Closed`, `Travel` | out | | from the feedback (in range) by `OpenLim` / `CloseLim`; `Travel` = neither |
| `Fault`, `FaultCode` | out | | latched; 1 position deviation, 2 feedback out of range |
| `Track` | out | | the valve does not follow `AutoPos` (interlock, fault or Man): for the `TrkOn` of the controller in front |
| `FirstOut` | out | | first interlock that sent the valve to its fail position, 1..4 |
| `Mode`, `IlkAct`, `ParLim`, `Unack`, `Status` | out | | 1 Man, 2 Auto; an interlock holds the fail position now; as the other types |

`LibTotal` (a totaliser of a flow):

| Pin | Kind | Default | Meaning |
|---|---|---|---|
| `Flow` | in | 0 | flow, units per `TimeBase` |
| `FlowBad` | in | FALSE | quality of the flow; while bad nothing is added (`BadMode` 0) or `SubstVal` is (1) |
| `Run` | in | TRUE | FALSE holds the totals (a batch gate, a closed valve) |
| `ResetIn` | in | FALSE | reset from a program, rising edge, as `OpReset` |
| `Sim`, `SimFlow` | in | FALSE, 0 | in Sim `SimFlow` is counted instead of `Flow`, `FlowBad` is ignored |
| `Unit` | in | 'l' | `STRING[8]`, for display; `gen.py` passes the device's `unit` from `devices.json` |
| `TimeBase` | in | 1 | s per time unit of `Flow`: 1 per second, 60 per minute, 3600 per hour |
| `Cutoff` | in | 0 | a flow below this adds nothing (creep of a stopped meter); a flow of 0 or below never counts |
| `BadMode`, `SubstVal` | in | 0, 0 | on a bad input: 0 add nothing, 1 add `SubstVal` (units per `TimeBase`) |
| `Preset` | in | 0 | above 0: `Done` while `TotalDay` is at or above it (a batch quantity); 0 = none |
| `RollOver` | in | 1000000 | whole units: `Total` starts again at 0 here and `Rolls` counts it |
| `PulseQty` | in | 10 | units per pulse of `Pulse`; 0 = no pulses |
| `TS` | in | 0.1 | cycle time, s |
| `OpReset`, `OpAck` | in-out | FALSE | pulses; reset: `TotalDay` -> `TotalPrev`, `TotalDay` 0, `Total` stays |
| `Total`, `TotalUnits` | out | | grand total, never reset (`REAL`, about 7 digits); its whole units exact (`DINT`) |
| `TotalDay`, `TotalPrev` | out | | resettable total (day, batch); its value at the last reset |
| `Rolls` | out | | roll-overs of `Total` |
| `FlowAct` | out | | the flow counted now (0 while held, bad or below `Cutoff`) |
| `Pulse`, `Pulses` | out | | one cycle TRUE per `PulseQty` units; pulses given |
| `Done`, `Adding`, `Subst` | out | | preset reached; something was added this cycle; the substitute flow is in use |
| `ParLim`, `Unack`, `Status` | out | | as the other types; `Unack` = a new bad input |

`Status` bits, a bit a type does not use is 0:

| Bit | Motor, VSD motor | Valve | Analog | PID | Positioning valve | Totaliser |
|---|---|---|---|---|---|---|
| 0 | `RunFb` (or the simulated feedback) | `Opened` | | | `Pos` above 1 % | adding |
| 1 | `Fault` or `Tripped` | `Fault` | `Bad` | `PvBad` | `Fault` | `FlowBad` (not in Sim) |
| 2 | an interlock holds it | an interlock holds it | | `Forced` | an interlock holds it | held by the bad input (`BadMode` 0) |
| 3 | Man | Man | | Man | Man | |
| 4 | Local | | | waiting at a start: two calls for three good values (the output held) | | |
| 5 | `Sim` | `Sim` | `Sim` | `Sim` | `Sim` | `Sim` |
| 6 | unacknowledged | unacknowledged | unacknowledged | unacknowledged | unacknowledged | unacknowledged |
| 7 | `MaintDue` | | | | | |
| 8 | `StartInh` | travelling: neither limit made | `Supp` | tracking | travelling: \|`Pos` - `PosRef`\| above 1 % | not counting: `Run` FALSE, or the flow 0 or below `Cutoff` (not while held by the bad input) |
| 9 | | | | Cas | | |
| 10 | `ParLim` | `ParLim` | `ParLim` | `ParLim` | `ParLim` | `ParLim` |

`FaultCode`: motor 1 no feedback after start, 2 feedback after stop, 3 feedback lost, 4 overload; VSD motor the
same plus 5 drive fault (`DrvOk` 0), 6 speed deviation; valve 1 did not open, 2 did not close, 3 both limit
switches, 4 left its end position; positioning valve 1 position deviation, 2 feedback out of range. Analog, PID
and totaliser have no fault code.

**`ParLim`**: a parameter the block cannot work with is limited to a safe value and shown, never silently. A parameter
that is no number (NaN, infinity, beyond 1.1E12) sets it too, in every block (section "Values that are no number").
Motor: `MaxStarts` above 32 (acts as 32) or below 0 (acts as 0 = no limit), `FbTime` or `FbLoss` below one cycle
(one cycle). Valve: `TravTime` below one cycle (one cycle). Analog: limits out of order (`LimLL` <= `LimL` <=
`LimH` <= `LimHH`; each limit still acts on its own number), `RawHi` = `RawLo` (the value is `EuLo`). PID: `PvHi`
<= `PvLo` (span 100), `SpLo` > `SpHi` (the PV span), `OutLo` > `OutHi` (0..100). VSD motor: as the motor, and
`SpdDevTime` below one cycle (one cycle), `SpdMax` or `SpdMin` outside 0..100 (the nearer end), `SpdMax` below
`SpdMin` (both act as `SpdMin`: the minimum protects the pump), `RampUp` or `RampDn` below 0 (0 = no ramp),
`SpdDevLim` below 0 (0 = no supervision), `AtSpdBand` below 0 (0). Positioning valve: `FailPos` outside 0..100
(the nearer end), `DevTime` below one cycle (one cycle), `DevLim` below 0 (0 = no supervision), `CloseLim` at or
above `OpenLim` (both act as 5 / 95), `PosRate` or `SimLag` below 0 (0). Totaliser: `TimeBase` below 0.001 s
(1 s), `RollOver` below 1 (1000000) or above 2000000000 (2000000000), `Cutoff` below 0 (0), `BadMode` not 0 or 1
(0: add nothing), `PulseQty` below 0 (0: no pulses), more than 50 pulses owed (50; `PulseQty` too small for the
flow, the rest is dropped).

**Acknowledge and reset**: `OpAck` clears `Unack` and nothing else. `OpReset` / `ResetIn` acknowledge too; on the
motor, the VSD motor and both valves they also clear what has no cause left; on analog and PID they only
acknowledge; on the totaliser they move `TotalDay` to `TotalPrev` and start it from 0. On the page one
acknowledgement does both: the faceplate's Ack and "Ack all" clear the device's `Unack` and its rows in the alarm
list.

**Cycle time `TS`**: an input of every block; the program gives it the interval of its task (`gen.py` writes it
from `program.json`, 0.1 s). It is not a page variable and cannot be written from outside. It is not measured: a
caller in another task must pass that task's interval, or every delay is off by the ratio (see Deviations).

## State logic (as written; see the comments in each `Code.st`)

- **Motor**: priority safety / Tripped / Fault -> Local -> Man -> Auto -> Off. Supervision runs on last cycle's
  command before the priority chain, so a fault stops the motor in the same cycle. Reset clears what has no cause
  left (code 4 stays while the overload relay is open, code 2 while the feedback is there), never starts in Man or
  Local (their run requests are dropped by the trip / fault), in Auto the motor follows `AutoCmd`. `LocStart` and
  `ResetIn` act on their rising edge: a held start never starts again after a stop, a trip, a reset or on entering
  Local. First-out: the lowest unhealthy condition when the command drops or a trip comes, also while the motor
  is stopped; process interlocks do not count in Local. Start limit: ages of the last 32 starts
  (`ARRAY[1..32] OF REAL`), inhibited while the `MaxStarts`-th newest is younger than `StartWin` (type default 6;
  the demo pump P01 has 20: a plant test starts it more often than a plant would). A start is recorded on the
  rising command (an unsuccessful start heats the motor too). Run time is counted in whole seconds (DINT) so
  4000 h keep 1 s resolution. Auto or Local -> Man keeps the run state; Remote -> Local keeps it too (the task
  does not say: an assumption).
- **Valve**: interlock or Fault -> fail position, else Man, else Auto. Travel supervision until the commanded end
  is first reached, then "left end position" (2 s), both limits (1 s). Man waits for the operator after an
  interlock (its command is set to the fail position).
- **Analog**: quality debounced both ways; the filter is exact first order (`1 - EXP(-TS / FiltT)` per cycle,
  63.2 % after `FiltT`), starts from the first good value and takes only in-band values, so a bad signal never
  pulls the value (before the first good value `Pv` is 0); limits with on-delay, no off-delay, hysteresis; while
  bad, limits hold and delays stop.
- **PID**: D on the PV with the sign of e, so `Out = Kp e + I + zD` equals the task's `Kp e + I - D`. Bumpless
  entry into control on the first cycle in Auto / Cas (also after tracking and after a healed PV): `I = Out -
  Kp e - D`. `OpOut` follows the output whenever Man does not set it, so entering Man and the end of tracking in
  Man are bumpless; a manual output written in the same cycle as Man stands (until 2026-12-26 entering Man also
  copied the output over it: `guardcheck.py` M1). Anti-windup by conditional integration at both limits. Sim: the PV is a 30 s first-order
  loop-back of the output with the sign that keeps the loop stable.
- **VSD motor**: the motor's logic unchanged (priority, modes, interlocks with first-out, permissives, start limit,
  counters, reset on edges), plus the speed. Set value: Auto `AutoSpd`, Man and Local `OpSpd`, both limited to
  `SpdMin`..`SpdMax`; in Auto `OpSpd` takes the limited Auto set value every cycle, so Auto -> Man keeps the speed.
  While the run command is on, `SpdRef` ramps to the set value at `RampUp` / `RampDn`, from 0 at every start; off,
  it is 0. A start is refused (the request dropped, as by the start limit) while `DrvReady` is FALSE, in every
  mode. Stops: a trip, a fault or a process interlock (Man, Auto) drops the run command and `SpdRef` at once; a
  normal stop (`OpStop`, `AutoCmd` off, `LocStop`, mode Off) does the same with `RampStop` FALSE, and with
  `RampStop` TRUE ramps `SpdRef` down at `RampDn` with the run command still on (`Stopping`) and drops it at 0. A
  run request during a ramp stop turns the ramp round (no new start). Faults: 5 `DrvOk` FALSE, at once; 6 the
  speed more than `SpdDevLim` from `SpdRef` for `SpdDevTime` while the run command is on, ramps included (last
  cycle's values). A
  reset keeps code 4 while `OvlOk` is 0, code 2 while the feedback is there, code 5 while `DrvOk` is 0; codes 1, 3
  and 6 it clears. Sim: run feedback = command after 1 s, `Spd` = last cycle's `SpdRef`, motor protection and drive
  healthy and ready, `Out` held 0, counters frozen.
- **Positioning valve**: interlock or Fault -> `FailPos` at once (`PosRef` and `OpPos`), else Man (`OpPos`), else
  Auto (`AutoPos`), both limited to 0..100 and rate limited by `PosRate`. Interlocks do not latch: Auto follows
  again, Man waits for the operator. Outside Man `OpPos` follows `PosRef` (Auto -> Man without a jump). Faults
  latch: 1 the feedback more than `DevLim` from `PosRef` for `DevTime` (not supervised while the feedback is out of
  range); 2 the feedback below -5 % or above 105 % (a broken or shorted transmitter) for 1 s. A reset keeps code 2
  while the feedback is out of range and code 1 until the valve is within `DevLim` (at least 0.5 %) of its fail
  position. First-out as the valve: set when an interlock sends the valve to its fail position, cleared by the
  next command away from it or by a reset with all interlocks healthy. Sim: `Pos` is a first-order lag of `SimLag`
  on last cycle's `PosRef` (step `TS / (SimLag + TS)` per cycle), starting from the feedback; `Out` stays at
  `FailPos`, so the real valve does not move.
- **Totaliser**: per cycle `Flow` x `TS` / `TimeBase` is added while `Run`; nothing below `Cutoff`, nothing for a
  flow of 0 or below. While `FlowBad` (not in Sim): nothing (`BadMode` 0, held) or `SubstVal` (`BadMode` 1,
  `Subst`). `Total` never resets; at `RollOver` whole units it starts again at 0 and `Rolls` counts it (in whole
turns: a `RollOver` set below the total counts every turn it holds, once, and keeps the rest). A reset
  moves `TotalDay` to `TotalPrev` and starts it from 0. `Done` while `Preset` > 0 and `TotalDay` >= `Preset` (it
  stops nothing). `Pulse` is one cycle TRUE, one FALSE per `PulseQty` units (at 100 ms at most 5 pulses/s; up to 50
  owed, beyond that `ParLim` and the rest dropped). Each total is a `DINT` of whole units plus a `REAL` remainder
  below one unit: a single `REAL` has about 7 digits, at 100000 its step is 0.0078, so the 0.04 l of a 0.4 l/s flow
  per 100 ms cycle would be off by 10 % and smaller amounts lost; the remainder takes every addition and carries
  whole units into the `DINT` each cycle. `Unack`: a new bad input (the total is uncertain from there). No fault,
  no mode.
- **Timers** count from the cycle after the condition's edge: an on-delay is never early (test `TIM` counts the
  cycles inside the controller), also over a pause, which counts never more than the true time (`secondcall.py` K6:
  `FbTime` 1.0 s, a pause of 0.4 s 0.3 s after the command, the fault 1.1 s after the command).
- **Order of execution** (`gen.py`, `TYPES`): the plant model first, then measurements and totalisers, valves and
  positioning valves, motors and VSD motors, controllers. The plant model's healthy signals are there in the very
  first cycle; called last, it left P01 tripped after every download (found on the page, see History). So FCV01 is
  called before LIC01 and takes LIC01's output of the last cycle; the plant model takes FCV01's `Out` of the last
  cycle.

## Restart

Kept over a stop and warm start of the program (`VAR RETAIN`):

- inside the blocks: `LibMotor` `Tripped`, `Fault`, `FaultCode`, `FirstOut` (retained copies, put back in the
  first cycle), the start history, `Starts`, `StartsSvc`, the run seconds; `LibValve` `Fault`, `FaultCode`,
  `FirstOut`; `LibMotorVsd` the same as `LibMotor`; `LibValvePos` `Fault`, `FaultCode`, `FirstOut`; `LibTotal`
  both totals (whole units and remainder), `TotalPrev`, `Rolls`, the pulse remainder, the owed pulses, `Pulses`;
- in the caller: the operator's mode and what an operator sets. These are the caller's variables (in-out pins and
  parameter inputs), so the caller must declare them retained. `gen.py` does it (`RETAINED`; a bound input is
  not retained, it comes from its binding): motor `OpMode`, `FbTime`, `FbLoss`, `MaxStarts`, `StartWin`,
  `MaintHrs`, `MaintStarts`; valve `OpMode`, `TravTime`; analog the limits, `Hyst`, the delays, `FiltT`, `Supp`;
  PID `OpMode`, `OpSp`, `OpOut`, `Kp`, `Ti`, `Td`, `DevLim`, `SpRate`; VSD motor the motor's list plus `OpSpd`,
  `SpdMin`, `SpdMax`, `RampUp`, `RampDn`, `RampStop`, `SpdDevLim`, `SpdDevTime`, `AtSpdBand`; positioning valve
  `OpMode`, `OpPos`, `DevLim`, `DevTime`, `OpenLim`, `CloseLim`, `PosRate`, `SimLag`; totaliser `Run`,
  `TimeBase`, `Cutoff`, `BadMode`, `SubstVal`, `Preset`, `PulseQty`.

Everything else starts fresh: timers, edges, run requests, the PID's integrator, the VSD motor's ramp (`SpdRef`
0). `Unack` is not retained in any type: a trip or fault still latched after the restart (or a totaliser's input
still bad) is unacknowledged again. What that means for the caller: a valve comes up at its fail position; a
positioning valve starts from `FailPos` and moves (at `PosRate`) to what its mode asks, in Man the retained
`OpPos`; a motor or VSD motor in Man or Local comes up stopped; **a motor or VSD motor in Auto whose `AutoCmd` is
on starts in the first cycle** (the mode is retained and Auto follows its request: hold the request back in the
calling program if a start after a restart must be released by somebody); the totals go on from where they were.
A trip or fault latched before the restart still needs its reset. The ages in the start history do not count the
time the program stood still (the limit errs to the safe side). Test `RST` does a Stop and warm start through
Engineer's cockpit (`pxe.sh warmstart`) and checks one device of each of the four first types; `RST5` does the
same for the three stage 5 types.

## Demo plant and data file

`devices.json`: one entry per device `{"tag", "type", "desc", "bind", "par", "ilk_text"}` plus `"plant"` for the
model (tag `T01`, type `FB_TANK`). A binding is an ST expression over `TAG.Pin`, the plant's pins (`T01.RunFb`)
and the globals `RUN`, `SupplyOk`; `not / and / or` allowed. The wiring of the task:

| Device | Bindings |
|---|---|
| `P01` | `AutoCmd` RUN, `RunFb` / `OvlOk` from T01, `SafIlk1` T01.LshhOk, `PrcIlk1` not LT01.HH, `PrcIlk2` not LT01.Bad, `Perm1` SupplyOk; `MaxStarts` 20 |
| `XV01` | `AutoCmd` RUN, `ZSO` / `ZSC` from T01, `Ilk1` not LT01.LL (fail closed) |
| `LT01` | `Raw` T01.LtMa (4 + 8 h mA) |
| `LIC01` | `Pv` LT01.Pv, `PvBad` LT01.Bad, `TrkOn` not XV01.Opened, `TrkVal` 0.0; Sp 50 %, direct, Kp 2, Ti 120 s |
| `P02` | none: spare, Off, `Sim` 1 |
| `TM1`, `TV1`, `TA1`, `TP1` | none: free test instances for the single-device tests |
| `FCV01` | `AutoPos` LIC01.Out, `PosFb` T01.FcvPos; fail closed (`FailPos` 0), Auto. The plant model's `FcvCmd` is FCV01.Out, its actuator moves at 10 %/s |
| `FQ01` | `Flow` T01.Qout (l/s, `TimeBase` 1 s: the totals in l); `Cutoff` 0.05, a pulse per 10 l |
| `P03` | none: spare on a drive, Off, `OvlOk` 1, `OpSpd` 100 |
| `TS1`, `TZ1`, `TQ1` | none: free test instances of the stage 5 types |

LIC01 still tracks on XV01 (`TrkOn` not XV01.Opened); `FCV01.Track` is not wired to it, so with FCV01 in Man
LIC01 goes on integrating (put LIC01 in Man too, or wire `TrkOn` to `FCV01.Track` in a later task).

Every pin of every device is a program variable `<TAG>_<Pin>` (`{ EHMI }`), so the page and REST reach it; a
bound input is overwritten from its binding every cycle, an unbound one is free.

**Adding a device** = one entry in `devices.json`, `python3 gen.py`, build / open / write. `P02` is that proof:
one entry, and it is in the program, in the alarm list, on both overviews and in the shared faceplate with its
own values (test `P02`, picture below). The stage 5 devices came in the same way: an entry each, the type's
`TYPES`, `ALARMS` and `EDIT` lines in `gen.py`, a faceplate in `hmi.py`.

**How a later task imports it**: copy `src/LibMotor`, `src/LibValve`, `src/LibAnalog`, `src/LibPid` (and
`src/LibMotorVsd`, `src/LibValvePos`, `src/LibTotal` if used) into its program directory, list them first in
`program.json` `pous`, and either call the blocks itself or reuse `gen.py` (its `TYPES`, `ALARMS`, `EDIT`,
`RETAINED`, binding syntax) and `hmi.py` (`pump`, `bowtie`, `bubble`, `markers`, the seven faceplates) with its
own data file. Not a vendor library file (`.pcwlx`): the tool's library format was not looked at; the source
folders are the library. A caller of the bare blocks must do three things itself:

1. pass `TS` = the interval of the task the block is called in, s;
2. wire `OvlOk` (no healthy default) and call the plant's / field's signals before the blocks that latch on them;
3. declare the operator's variables retained, each connected to its in-out pin or parameter input:

```
VAR RETAIN
    P01_OpMode : INT;                      (* motor: mode and what an operator sets *)
    P01_FbTime : REAL := 5.0;   P01_FbLoss : REAL := 1.0;
    P01_MaxStarts : INT := 6;   P01_StartWin : REAL := 3600.0;
    P01_MaintHrs : REAL := 4000.0;   P01_MaintStarts : DINT := 10000;
    XV01_OpMode : INT := 2;   XV01_TravTime : REAL := 15.0;        (* valve *)
    LT01_LimHH : REAL := 90.0;   LT01_LimH : REAL := 80.0;   LT01_LimL : REAL := 20.0;   LT01_LimLL : REAL := 10.0;
    LT01_Hyst : REAL := 1.0;   LT01_DlyHL : REAL := 5.0;   LT01_DlyHHLL : REAL := 2.0;   LT01_FiltT : REAL := 2.0;
    LT01_Supp : BOOL;                                                   (* analog *)
    LIC01_OpMode : INT := 1;   LIC01_OpSp : REAL;   LIC01_OpOut : REAL;  (* PID *)
    LIC01_Kp : REAL := 2.0;   LIC01_Ti : REAL := 120.0;   LIC01_Td : REAL;   LIC01_DevLim : REAL := 10.0;
    LIC01_SpRate : REAL := 10.0;
    P03_OpMode : INT;   P03_OpSpd : REAL := 100.0;                 (* VSD motor: the motor's values ... *)
    P03_FbTime : REAL := 5.0;   P03_FbLoss : REAL := 1.0;
    P03_MaxStarts : INT := 6;   P03_StartWin : REAL := 3600.0;
    P03_MaintHrs : REAL := 4000.0;   P03_MaintStarts : DINT := 10000;
    P03_SpdMin : REAL := 20.0;   P03_SpdMax : REAL := 100.0;          (* ... and the speed's *)
    P03_RampUp : REAL := 10.0;   P03_RampDn : REAL := 10.0;   P03_RampStop : BOOL;
    P03_SpdDevLim : REAL := 10.0;   P03_SpdDevTime : REAL := 10.0;   P03_AtSpdBand : REAL := 2.0;
    FCV01_OpMode : INT := 2;   FCV01_OpPos : REAL;                  (* positioning valve *)
    FCV01_DevLim : REAL := 10.0;   FCV01_DevTime : REAL := 15.0;   FCV01_PosRate : REAL;
    FCV01_SimLag : REAL := 2.0;   FCV01_OpenLim : REAL := 95.0;   FCV01_CloseLim : REAL := 5.0;
    FQ01_Run : BOOL := TRUE;   FQ01_TimeBase : REAL := 1.0;   FQ01_Cutoff : REAL := 0.05;   (* totaliser *)
    FQ01_BadMode : INT;   FQ01_SubstVal : REAL;   FQ01_Preset : REAL;   FQ01_PulseQty : REAL := 10.0;
END_VAR
```

This is the form `gen.py` writes into `src/MAIN/Variables.var` (there with `{ EHMI }`), and the restart test runs
through exactly those variables.

## Alarms

Not the controller's alarm system (none proven with this skill: see Deviations). The program keeps a list:
`AL<n>` active, `AU<n>` not acknowledged (set by a new alarm, cleared by Ack all or the device's faceplate Ack),
sorted high -> medium -> low into the six rows of the alarm strip (`SL<s>D/K/P/U/A`). Priorities: high = trips,
faults, HH / LL, bad; medium = H / L, deviation, a totaliser's bad input; low = maintenance. Numbering: AL1..5 LT01
(HH, LL, Bad, H, L), AL6..9 XV01 (fault 1..4), AL10..15 P01 (trip, fault 1..4, maintenance), AL16..21 P02, AL22
LIC01 deviation, AL23..38 the test instances. Stage 5: AL39..40 FCV01 (fault 1 position deviation, 2 feedback out
of range), AL41 FQ01 (flow input bad, not in Sim), AL42..49 P03 (trip, fault 1..4, fault 5 drive fault, fault 6
speed deviation, maintenance), AL50..57 TS1, AL58..59 TZ1, AL60 TQ1. The numbers follow the order of
`devices.json` (`gen.py`, `alarms()`), so devices added at its end leave the earlier numbers as they were. The VSD
motor shares the motor's alarm texts and adds two.

## Faceplate and pages

- **Shared faceplate**: drawn once per page per type; it shows the selected device (`M.FSEL`, type `M.FSELT`) via
  copies `Q<letter>_<Pin>`; a value the operator changes there is written back. Commands go through `M.FCMD`
  (1 start, 2 stop, 3 reset, 4 ack, 5 service done, 6 open, 7 close, 10 + mode). **Weakness: `FSEL` is one
  variable of the controller, so every browser shows the same device and one operator's click moves the other's
  faceplate.**
- Tabs: motor Operation / Interlocks / Alarms / Maint.; valve Operation / Interlocks / Alarms; analog Operation /
  Limits / Trend; PID Operation / Tuning / Trend (10 min, PV / SP / OUT). Interlock rows carry the device's own
  texts from `ilk_text`, the first-out row is marked. The motor's operation tab says "start inhibited, N s left".
- Stage 5 faceplates (`hmi.py` `fp_vsd`, `fp_valvepos`, `fp_total`; type numbers 5, 6, 7 in `M.FSELT`):
  - VSD motor, tabs Operation / Interlocks / Alarms / Maint.: the motor's faceplate plus the speed. Operation: mode
    Off / Man / Auto (Local as a banner), Start / Stop (Man only), the start limit's wait, speed reference,
    feedback and set value as numbers over bars, a speed setter for Man and Local (covered in Auto: "from the
    program"), lamps for Auto request, run command, drive run (`Out`), running feedback, at speed, ramp stop,
    drive ready, drive healthy, motor protection, remote, interlocked; trip and fault with the code in words
    (1..6), Reset, Ack, Sim. Alarms: the alarm rows, the feedback times and the speed parameters (minimum,
    maximum, both ramps, deviation limit and time, at-speed band, stop Coast / Ramp). Header: TRIPPED, FAULT,
    Stopping, Running, Starting or Stopped.
  - Positioning valve, tabs Operation / Interlocks / Alarms: mode Man / Auto, position reference, feedback and
    Auto set value as numbers over bars, a position setter (Man only), fail position, deviation, the output to the
    positioner ("Sim: held at fail pos."), lamps open, closed, between the end positions, interlocked, not
    following Auto (`Track`), fault with the code in words, Reset, Ack, Sim. Alarms: the alarm rows, deviation
    limit and time, rate limit, simulated lag, the end position limits. Header: the position, or FAULT.
  - Totaliser, tabs Operation / Settings: the day / batch total large with its unit, grand total, previous total,
    roll-overs, flow counted, preset; lamps adding, preset reached, input bad, substitute in use, simulated, held;
    Run / Hold, "Reset day total", Ack. Settings: time base, cut-off (buttons 0 / 0.05 / 0.1 / 0.5 / 1: a page
    button steps whole numbers only), preset, units per pulse, what a bad input adds, substitute flow, Sim and the
    simulated flow, roll-over point, pulses given, the alarm row. Header: the day total, or BAD INPUT.
  - Markers: VSD motor as the motor (`M L I S MNT`), positioning valve `M I S`, totaliser `S`. "a parameter is
    out of range and was limited (ParLim)" shows on each.
- Overview: tank with level fill and limit ticks, P01 / P02 (circle with triangle), XV01 and FCV01 (bow-ties with
  solenoid / diaphragm actuator), LT01, LSHH01, LIC01 (bubbles, LIC01 in a square = shared display, PV / SP / OUT
  box), flow marks only while there is flow, plant run, SupplyOk, alarm strip, device list, test hooks. Markers `M L
  C T I S MNT` as letter boxes at fixed places by each symbol. Stage 5 on the mimic: FCV01 is a device now (alarm
  ring, markers, a click opens its faceplate; the bow-tie filled from 1 % position, the position in % below it);
  P03 on a third pump branch under P02 with its speed reference in % beside it; FQ01's day total in l beside
  Qout (a click opens its faceplate). The device list's rows shrink with the number of devices (at most 48 px; the
  description line only while a row has 44 px or more, up to 10 devices; 31 px without it for the 15 of now).
- Styles: page `Overview` style 1 (high performance: grey; colour only for alarms by priority and blue for
  simulated; the device list's dots and the state lamps "interlocked", "tracking", "start inhibited", "output at a
  limit" are grey too), `Overview2` style 2 (traditional), `Styles` both pictures and both motor faceplates side by
  side. Unacknowledged alarms flash (`M.BLINK`, 1 Hz).

Pictures, all taken on build `DEVLIB_212748` (the tested build `DEVLIB_200915` plus three page corrections found on
its pictures: a cut line of text, the colour of the "maintenance due" lamp, the valve's tag clear of its alarm
ring; `hmi.py` only, the control code is the same). One more page correction after that, build `DEVLIB_214357`: the
header's "Run" and "OK" were green on the style 1 page, now grey there; the style 1 pictures (the overview at the top, the
markers, the trip) are from a build with that header, and `M1` and `STS` were rerun on it (their rows name it):

![P01 in Local with maintenance due and a limited parameter, LIC01 in cascade: markers L, MNT, C; style 1](img/markers-style1.png)
![The same state, style 2](img/markers-style2.png)
![P01 tripped, style 1](img/trip-style1.png)
![P01 tripped, style 2](img/trip-style2.png)
![LIC01 trend: PV, SP, output](img/faceplate-trend.png)
![P02, limits, tuning (earlier build)](img/faceplates-p02-limits-tuning.png)
![Start inhibit live on the operation tab, the wait on the maintenance tab (earlier build)](img/faceplates-start-inhibit.png)
![XV01: alarms, interlocks with first-out (earlier build)](img/faceplate-valve-alarms-interlocks.png)

Seen on the page besides: the flashing of an unacknowledged alarm (seven frames of a tripped P01: the red ring in
five, absent in two; earlier build). **Not on any picture**: the travelling half fill of a valve (the model's valve
travels in a few seconds; a stuck stem keeps its limit switch made, so the valve shows its old end position until
the travel fault) and the marker T on a symbol together with a picture's other markers (T is on the LIC01 pictures
of the earlier build). The pictures above are from before stage 5.

Stage 5 (build `DEVLIB_233404`, plant running, style 1):

- `img/stage5-overview-fcv01.png`: the overview with the 15-row device list; the control valve FCV01 between the
  level controller and the tank outlet, its faceplate open in Auto (position reference, feedback, Auto set value
  all at the controller's output), the totaliser FQ01 under the mimic.
- `img/stage5-faceplate-vsd.png`: the test VSD motor TS1 in Man and Sim, running at 60 %: speed reference,
  feedback and set value with bars, the speed buttons, the drive's signals.
- `img/stage5-faceplate-totaliser.png`: FQ01 counting the tank outflow: day / batch total, grand total, previous
  total, roll-overs, the flow counted now, Hold / Run and the reset.
- `img/stage5-faceplate-valvepos-fault.png`: the test positioning valve TZ1 after a position deviation (Man 50 %
  with the feedback left at 0): FAULT, "1 · position deviation", reference and output back at the fail position,
  the alarm in the list and in the banner.

Not on a picture: the Settings tab of the totaliser, the Interlocks / Alarms / Maint. tabs of the new types, P03.

## Tests (`tests.py`)

`python3 tests.py all` runs every test in one piece; `stage1` .. `stage3`, `stage5`, `more`, `later` or test
names run a part. Every test sets its own stage on the free test instances (TM1, TV1, TA1, TP1; stage 5: TS1, TZ1,
TQ1) or the demo plant, restores what it changed and reads the restore back; one result file per test with every
sample it took. Delays that must hold to a cycle are counted inside the controller by a stopwatch in `MAIN`
(`SW_SEL`, `SW_ARM`, `SW_N`, `SW_DONE`): a poll over REST cannot see one cycle. `RST` and `RST5` need Engineer
connected to this project (they press Stop and Start in the cockpit through the driver `pxe.sh`; the environment
variable `PXE` gives its path when the tests run from another folder, default `../../scripts/pxe.sh` next to this
folder).

### Stage 5 tests

`python3 tests.py stage5` runs the 20 tests below that do not restart the program; `RST5` restarts it and runs
alone: `python3 tests.py RST5`. The single-device tests use the free instances `TS1` (VSD motor), `TZ1`
(positioning valve) and `TQ1` (totaliser); where a test needs a running drive or a moving valve it writes the
feedback itself (`SpdFb`, `RunFb`, `PosFb`), or it uses the block's own Sim. Shortened times (`SpdDevTime`,
`DevTime`) are restored at the end.

- **S1..S7, VSD motor**: the Auto ramps up and down at `RampUp` / `RampDn` and `AtSpeed`; a stop with `RampStop`
  0 (run command and `SpdRef` drop at once) and with `RampStop` 1 (`Stopping`, ramp to 0, then off; a safety trip
  in the ramp drops it at once); the speed limits, written back to `OpSpd`, ramps 0 = a step, `SpdMax` below
  `SpdMin`, `ParLim`; drive fault 5 (`DrvOk` 0) and its reset rule, `DrvReady` 0 refusing a start; speed
  deviation fault 6 and `SpdDevLim` 0 = no supervision; Sim; the behaviour kept from `LibMotor` (trip with
  first-out, permissive, Local start on the button's edge).
- **Z1..Z6, positioning valve**: Auto follows `AutoPos` (limited to 0..100), Man keeps the position and limits
  `OpPos`; `PosRate` and an interlock in the middle of a ramp (fail position at once, Man waits there); fault 1
  position deviation, the reset refused away from the fail position; interlocks with first-out and `Track`; fault
  2 feedback out of range; Sim (the lag of `SimLag`, `Out` held at `FailPos`) and `ParLim`.
- **Q1..Q6, totaliser**: the sums against flow x time (5 %), `OpReset` moving `TotalDay` to `TotalPrev`; `Cutoff`,
  a negative flow, `Run` 0; a bad input (held, `BadMode` 1 substitute, Sim ignoring it, `Unack`); `TimeBase` 60,
  `Preset` / `Done`, `ResetIn` on its edge; roll-over, pulses, `ParLim`; small additions at a count past 2 200 000
  units, where a single `REAL` would lose every one of them.
- **D5, demo plant**: FCV01 in Auto follows LIC01 (`PosRef` = LIC01's output, `Pos` = the plant's valve
  position), FQ01 counts the tank's outflow (the integral of `Qout` within 10 %), P03 stays Off.
- **RST5, restart**: a latched drive fault 5 on TS1 with `OpSpd` and `SpdMin` changed, a latched fault 1 on TZ1
  in Man, the totals, pulses and a changed `Cutoff` on TQ1: all still there after a Stop and warm start, and the
  faults still need their reset.

All 21 ran on build `DEVLIB_233404` on 2026-12-11 and pass. The rows of stages 1 to 4 are from the builds they
name; of those only D1..D4 were run again on the stage 5 build.

<!-- results -->
72 result files, 72 pass. Written by `results_table.py` from `results/*.json`; values in brackets are what the check measured.

| Test | What | Result | Checks | Build, time |
|---|---|---|---|---|
| M1 | Man start with the feedback blocked: code 1 at 5 s; then run and lose the feedback: code 3 at 1 s; reset: off | pass | code 1 [1]; at 5 s +-0.5 [5.1]; code 3 [3]; at 1 s +-0.2 [1.1]; reset: stays off | DEVLIB_023621 12-31 02:40 |
| M2 | Auto; PrcIlk2 0, 0.5 s later SafIlk1 0: off in one cycle, FirstOut 6; healed: no start before reset | pass | off in the cycle the interlock is seen, or the next (cycles counted in the controller) [0]; FirstOut 6 [6]; healed: no start before reset; reset in Auto restarts | DEVLIB_023621 12-31 02:40 |
| M3 | Auto -> Man stop -> Local start -> PrcIlk1 0 (Local runs on) -> SafIlk1 0 (stops) | pass | Auto -> Man keeps running; Local start runs; Local runs on PrcIlk1 0; SafIlk1 stops | DEVLIB_023621 12-31 02:40 |
| M4 | StartWin 120 s, 7 starts in 60 s: the 7th refused (StartInh); accepted once the 1st start is 120 s old | pass | no start limit at the beginning; start 1 accepted; start 2 accepted; start 3 accepted; start 4 accepted; start 5 accepted; start 6 accepted; 7th refused; StartInh; accepted once the 1st start is 120 s old [120] | DEVLIB_023621 12-31 02:44 |
| M5 | since-service hours 3999.95, run 4 min: MaintDue; OpSvcDone resets since-service only | pass | MaintDue within 4 min [4e+03]; since-service reset; totals kept | DEVLIB_023621 12-31 02:47 |
| M6 | fault 2: stopped with the feedback still there for FbTime; reset refused while it is there | pass | code 2 [2]; at 5 s +-0.5 after the stop [5.1]; reset refused while the feedback is still there; reset accepted once it is gone, motor stays off [Fault False, RunCmd False] | DEVLIB_023621 12-31 02:47 |
| M7 | fault 4: overload relay opens while running: off at once; reset refused while it is open; no restart in Man | pass | fault 4, run command off [RunCmd False, Fault True, FaultCode 4]; reset refused while the relay is open; reset accepted, no restart in Man | DEVLIB_023621 12-31 02:48 |
| M8 | a missing permissive blocks a start (Man) and does not start by itself when it comes back | pass | no start without the permissive; permissive back: still off (the refused start is not remembered); a new start runs; a permissive lost while running does not stop | DEVLIB_023621 12-31 02:48 |
| M9 | Local: the start button acts on its rising edge (held: no restart after a trip reset, after LocStop, on entering Local); LocStop stops; the start limit holds a local start too | pass | entering Local with the start held: no start; pressed: runs; trip reset with the start still held: trip gone, no start; pressed again: runs; LocStop stops; LocStop let go with the start still held: no start; real local start 1 inside the window runs; real local start 2 inside the window runs; third local start inside the window: refused, StartInh | DEVLIB_023621 12-31 02:48 |
| M10 | ResetIn acts on its rising edge: resets a healed trip once; held, it does not reset the next one | pass | healed, still tripped; ResetIn: trip cleared; ResetIn still held: the next trip stays | DEVLIB_023621 12-31 02:48 |
| M11 | MaxStarts above the history size (20) is limited and shown: ParLim and Status bit 10; 0 = no limit | pass | MaxStarts 33: ParLim, Status bit 10; MaxStarts 32: not limited [ParLim False, Status 0]; MaxStarts -1: ParLim (acts as 0); FbTime 0 (below one cycle): ParLim; FbLoss 0.05 s (below one cycle): ParLim; all back in range: not limited; MaxStarts 0: three starts in a row, never inhibited | DEVLIB_023621 12-31 02:48 |
| M12 | the start limit with 20 starts (the demo pump's setting) and a full history of 32: the 21st / the 33rd refused | pass | MaxStarts 20: 20 starts accepted; the 21st refused, StartInh; MaxStarts 32: 12 more accepted (32 in the window); the 33rd refused, StartInh, not ParLim; MaxStarts 0: no limit, starts again | DEVLIB_023621 12-31 02:51 |
| M13 | Local -> Man keeps the run state (running stays running, stopped stays stopped) | pass | running in Local -> Man: runs on without a gap; stopped in Local -> Man: stays stopped | DEVLIB_023621 12-31 02:51 |
| V1 | Auto open, ZSO stuck at 0: FaultCode 1 at 15 s +-1, output to the fail position | pass | code 1; at 15 s +-1 [15.1]; fail position | DEVLIB_023621 12-31 02:51 |
| V2 | Man open, Ilk2 0, then 1: fail position in one cycle, FirstOut 2; stays until OpOpen | pass | fail position in the cycle the interlock is seen, or the next (cycles counted in the controller) [0]; solenoid de-energised; FirstOut 2; stays at the fail position; OpOpen opens | DEVLIB_023621 12-31 02:51 |
| V3 | both limit switches: fault 3 after 1 s | pass | code 3; after 1 s [1.1] | DEVLIB_023621 12-31 02:51 |
| V4 | FailPos 1 (fail open): closed = energised; an interlock de-energises: the valve goes open | pass | commanded closed: solenoid energised, at the closed end [Out True, OpenCmd False, Closed True]; interlock: de-energised, commanded open, IlkAct [Out False, OpenCmd True, IlkAct True]; interlock healed: back to closed (energised), no fault [Fault False, Out True] | DEVLIB_023621 12-31 02:51 |
| V5 | fault 2: commanded closed, ZSO stays: not closed after TravTime (3 s for the test) | pass | open, no fault [Opened True, Fault False]; code 2 [2]; at 3 s +-0.3 [3.1] | DEVLIB_023621 12-31 02:51 |
| V6 | fault 4: at rest closed, the closed limit is lost without a command: fault after 2 s; and TravTime 0 is limited | pass | code 4 [4]; at 2 s (2.0 .. 2.4 over REST) [2.1]; reset: fault gone, and acknowledged by the reset [Fault False, Unack False]; TravTime 0: ParLim, Status bit 10 [ParLim True, Status 1024]; TravTime 15: not limited | DEVLIB_023621 12-31 02:51 |
| A1 | 4 / 12 / 20 mA -> 0 / 50 / 100 +-0.1; step 4 -> 20 mA: 63 % after 2 s +-0.2 | pass | 4 mA -> 0 [0.00131]; 12 mA -> 50 [50]; 20 mA -> 100 [100]; 63 % after 2 s +-0.2 [2] | DEVLIB_023621 12-31 02:53 |
| A2 | FiltT 0; 81 for 4 s, 79.5, 81 for 6 s, 79.5, 78.9: no H at 4 s, H at 5 s, held, clear at 78.9 | pass | no H at 4 s; H at 5 s [5.1]; held at 79.5; clear at 78.9 | DEVLIB_023621 12-31 02:53 |
| A3 | 91 for 1.5 s: no HH; then Supp 1 and 91 for 3 s: HH 1 without AlmHH | pass | no HH after 1.5 s; HH 1; no AlmHH | DEVLIB_023621 12-31 02:53 |
| A4 | 3.0 mA (wire break): Bad after 0.5 s +-0.2, Pv held, AlmBad, no limit alarm | pass | Bad after 0.5 s +-0.2 [0.6]; Pv held [50.1]; AlmBad; no limit alarm | DEVLIB_023621 12-31 02:53 |
| A5 | SubstMode 1: while bad the value is SubstVal, marked forced (Status bit 2); back to the measurement after | pass | bad: Pv = SubstVal 33, Status bit 1 [Pv 33, Status 66, Bad True]; good again: Pv = the measurement [Bad False, Pv 50] | DEVLIB_023621 12-31 02:54 |
| A6 | limited parameters are shown: limits out of order, RawHi = RawLo; OpReset during a wire break keeps the last good value | pass | limits in order: not limited; LimH above LimHH: ParLim, Status bit 10; LimLL above LimL: ParLim; RawHi = RawLo: ParLim, value = EuLo [ParLim True, Status 1024, Pv 0]; back in range: not limited; OpReset during the wire break: Pv still the last good value 50, bad, acknowledged [Pv 50, Bad True, Unack False] | DEVLIB_023621 12-31 02:54 |
| P1 | demo loop Auto, LT01 wire break, healed: Out = SafeOut in 1 s; resumes, step < 0.5 % | pass | in control before the break [5.8]; Out = SafeOut in 1 s [0.7]; resumes without a step [0.107] | DEVLIB_023621 12-31 02:54 |
| P2 | Man 40 % with Pv 10 off Sp -> Auto; Auto -> Man: output step < 0.5 % at both | pass | Man -> Auto step < 0.5 [0.0167]; Auto -> Man step < 0.5 [0.0167] | DEVLIB_023621 12-31 02:54 |
| P3 | Out at OutHi 300 s by a fixed error, then reversed: leaves OutHi within 5 s; I frozen at the limit | pass | at OutHi for 300 s; leaves OutHi within 5 s (I frozen: without it I would have grown by 150 %) [0.1] | DEVLIB_023621 12-31 02:59 |
| P4 | OpSp 50 -> 70: Sp at 70 after 120 s +-6, Out without a jump | pass | Sp at 70 after 120 s +-6 [120]; Out without a jump [0.373] | DEVLIB_023621 12-31 03:01 |
| P5 | reverse action (Dir 0): e = Sp - Pv; a PV below the set value drives the output up, above drives it down | pass | Pv 40, Sp 50, reverse: Err +10, output above 50 [Out 51.3, Err 10]; Pv 60: Err -10, output falling [Out 11.2, Err -10, Out 9.83, Err -10] | DEVLIB_023621 12-31 03:02 |
| P6 | Out at OutLo 120 s by a fixed error, then reversed: leaves OutLo within 5 s | pass | at OutLo for 120 s; leaves OutLo within 5 s [0.2] | DEVLIB_023621 12-31 03:04 |
| P7 | deviation alarm: error 30 % against DevLim 10 %: not before DevDly (5 s for the test), there after; gone inside the limit | pass | no deviation alarm 4 s after; alarm at 5 s (5.0 .. 5.4 over REST) [5.1]; gone inside the limit | DEVLIB_023621 12-31 03:04 |
| P8 | BadAct 0: a bad PV in Auto holds the output (not SafeOut), marked forced; back without a step | pass | output held at 40.0, Forced; good again: on from the held output, step < 0.5 | DEVLIB_023621 12-31 03:04 |
| P9 | limited parameters are shown: PvHi = PvLo, SpLo > SpHi, OutLo > OutHi | pass | in range: not limited; PvHi = PvLo: ParLim, Status bit 10; SpLo above SpHi: ParLim; OutLo above OutHi: ParLim; back in range: not limited | DEVLIB_023621 12-31 03:04 |
| P10 | Ti 0: no integral action: a PV step of 5 % moves the output by Kp x 5 = 10 % and it stays there | pass | step +5 % PV: output +10 % [10]; and no drift in 10 s (no I) [0] | DEVLIB_023621 12-31 03:04 |
| P11 | Td 10 s (Ti 0): a PV step gives a kick beyond the P step that dies away | pass | peak above the P step of 10 % (seen +60.0 %) [60]; settles at the P step: +10 % (seen +10.0 %) [10] | DEVLIB_023621 12-31 03:05 |
| PC | cascade: Sp follows SpExt (ramped); leaving Cas copies Sp to OpSp | pass | Sp follows SpExt; Auto -> Cas and the ramp: output moves, without a jump (largest step 0.47 % between samples, 60.0 -> 16.7 %); Cas -> Auto: output without a jump; leaving Cas: OpSp = Sp | DEVLIB_023621 12-31 03:05 |
| PT | tracking: output = TrkVal; back to Auto without a jump | pass | Out = TrkVal; back without a jump [0.00834] | DEVLIB_023621 12-31 03:05 |
| SIM | Sim per type: motor feedback after 1 s with Output held 0; valve limits after 5 s; analog = SimVal; PID loop-back | pass | motor: Running after 1 s [1.1]; motor: Output held 0; valve: Opened after 5 s [5.1]; analog: Pv = SimVal; PID: loop-back PV moves [27.3] | DEVLIB_023621 12-31 03:06 |
| TIM | on-delays edge to edge in cycles (controller-side stopwatch): limit H 5 s, motor feedback 5 s, valve travel 15 s | pass | TA1 limit H delay: 5 s = 50 cycles, measured in the controller; never early, at most 2 cycles late [50]; TM1 feedback supervision: 5 s = 50 cycles, measured in the controller; never early, at most 2 cycles late [51]; TV1 travel supervision: 15 s = 150 cycles, measured in the controller; never early, at most 2 cycles late [151] | DEVLIB_023621 12-31 03:06 |
| STS | Status bits per type as the Status table in the README lists them, read against the outputs in a few states; first-out of a safety trip while the motor is stopped | pass | motor stopped, SafIlk2 opens: Tripped, FirstOut 2 [Tripped True, FirstOut 2, RunCmd False, Status 70]; motor tripped in Off: bits 1 (fault / trip), 2 (interlock holds it), 6 (unacknowledged); not 0, 3, 4, 5 [70]; motor running in Man, simulated: bits 0 (feedback), 3 (Man), 5 (Sim); not 1, 2, 4, 6 [41]; motor in Local: bit 4, not 3 [49]; valve commanded open, neither limit made: bit 8 (travelling), not 0 [256]; valve open at its limit: bit 0, not 8, not 3 (Auto) [1]; valve interlocked: bit 2 [5]; analog suppressed and simulated: bits 5 and 8; 0, 1, 2 clear [288]; PID in Man: bit 3, Mode 1; bit 0 clear [Status 72, Mode 1]; PID in Cas: bit 9, not 3, Mode 3 [Status 576, Mode 3]; PID tracking in Cas: bit 8, Mode still 3 [Status 832, Mode 3]; PID with a bad PV in Cas: bits 1 and 2 (forced), Mode still 3 [Status 582, Mode 3] | DEVLIB_023621 12-31 03:06 |
| S1 | VSD Auto (feedbacks written by the test, SpdDevLim 0): SpdRef ramps to AutoSpd 60 at RampUp 20 %/s (about 3 s), then up to 80 and down to 40; AtSpeed with the feedback at the set value; AutoCmd off: run command, Out and SpdRef 0 at once (RampStop 0) | pass | Auto start: run command and Out, SpdSp 60 [RunCmd True, Out True, SpdRef 2, SpdSp 60, Spd 0, AtSpeed False, Running False, Stopping False, Fault False, FaultCode 0, Status 0]; SpdRef 0 -> 60 at 20 %/s: about 3 s (1.5 .. 4.5) [2.9]; never above the set value; feedback 60: AtSpeed, Running; Status bit 0, not 3 (Auto), not 5 (Sim); OpSpd follows 60 [RunCmd True, Out True, SpdRef 60, SpdSp 60, Spd 60, AtSpeed True, Running True, Stopping False, Fault False, FaultCode 0, Status 1, OpSpd 60]; AutoSpd 80: up at 20 %/s, about 1 s (0.5 .. 2.5) [1]; AutoSpd 40: down at 20 %/s, about 2 s (1.0 .. 3.5) [2]; AutoCmd off: run command, Out and SpdRef 0 in the same sample, at once (within 1 s), no Stopping [RunCmd False, Out False, SpdRef 0, SpdSp 40, Spd 40, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 1] | DEVLIB_023621 12-31 03:06 |
| S2 | VSD ramp stop (RampStop 1, Man, RampDn 20 %/s, feedback written by the test): OpStop: Stopping, SpdRef ramps 60 -> 0 with the run command and Out on (about 3 s), then off; a safety trip during the ramp drops everything at once, FirstOut 1 | pass | Man start: SpdRef at 60; during the ramp: Stopping, run command and Out on [35]; SpdRef only falls and is 0 when the run command drops [RunCmd False, Out False, SpdRef 0, SpdSp 60, Spd 0, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 9]; ramp stop 60 -> 0 at 20 %/s: about 3 s (1.5 .. 5.0) [3.1]; started again; safety trip during the ramp stop: run command, Out and SpdRef 0 at once (within 1 s), Tripped, FirstOut 1 [RunCmd True, Out True, SpdRef 48, SpdSp 60, Spd 0, AtSpeed False, Running True, Stopping True, Fault False, FaultCode 0, Status 9, RunCmd False, Out False, SpdRef 0, SpdSp 60, Spd 0, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 79, Tripped True, FirstOut 1] | DEVLIB_023621 12-31 03:07 |
| S3 | VSD limits (Sim, Man, RampUp / RampDn 0 = a step, no ParLim): OpSpd 90 with SpdMax 70 written back as 70, SpdRef 70 at once; OpSpd 10 -> SpdMin 30; Auto 55 -> Man runs on at 55 (OpSpd follows); SpdMax 25 below SpdMin 30: runs at 30, ParLim, Status bit 10; RampUp -1: ParLim | pass | OpSpd 90: written back as SpdMax 70; ramps 0 are valid (no ParLim) [OpSpd 70, ParLim False]; RampUp 0: SpdRef 70 at once (within 0.5 s of the run command; a 10 %/s ramp takes 7 s) [0]; OpSpd 10: written back as SpdMin 30, SpdRef 30 at once (RampDn 0, within 1 s) [RunCmd True, Out False, SpdRef 30, SpdSp 30, Spd 70, AtSpeed False, Running False, Stopping False, Fault False, FaultCode 0, Status 40, OpSpd 30]; Auto: SpdRef = AutoSpd 55, OpSpd follows 55 [RunCmd True, Out False, SpdRef 55, SpdSp 55, Spd 30, AtSpeed False, Running False, Stopping False, Fault False, FaultCode 0, Status 32, OpSpd 55]; Auto -> Man: runs on at 55, OpSpd 55 [RunCmd True, Out False, SpdRef 55, SpdSp 55, Spd 55, AtSpeed True, Running True, Stopping False, Fault False, FaultCode 0, Status 41, OpSpd 55, Mode 1]; SpdMax 25 below SpdMin 30: runs at SpdMin 30 (OpSpd too), ParLim, Status bit 10 [SpdRef 30, OpSpd 30, ParLim True, Status 1065, RunCmd True]; SpdMax 70 again: not limited; RampUp -1: ParLim, Status bit 10 | DEVLIB_023621 12-31 03:07 |
| S4 | VSD drive (feedback written by the test, SpdDevLim 0): DrvOk 0 while running: fault 5 at once, Out and SpdRef 0, Status bits 1 and 6; reset refused while DrvOk is 0; healed and reset: no restart in Man, a new start runs; DrvReady 0 refuses a start, no fault | pass | DrvOk 0: fault 5; run command, Out and SpdRef 0 in the same sample; at once (within 1 s) [RunCmd False, Out False, SpdRef 0, SpdSp 50, Spd 0, AtSpeed False, Running True, Stopping False, Fault True, FaultCode 5, Status 75]; Status bits 1 (fault) and 6 (unacknowledged) [74]; reset refused while DrvOk is 0 [Fault True, FaultCode 5]; healed, reset: fault gone, no restart in Man; a new start runs [RunCmd True, Out True, SpdRef 5, SpdSp 50, Spd 0, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 9]; DrvReady 0: start refused, no fault | DEVLIB_023621 12-31 03:07 |
| S5 | VSD speed deviation (feedback written by the test, SpdDevTime 2 s for the test): SpdFb held at 30 against SpdRef 50: fault 6 after about 2 s, off at once; SpdDevLim 0: no supervision (4 s with the feedback at 0) | pass | running at 50 with the feedback at 50: no fault [RunCmd True, Out True, SpdRef 50, SpdSp 50, Spd 50, AtSpeed True, Running True, Stopping False, Fault False, FaultCode 0, Status 9]; fault 6 [6]; after about 2 s (1.0 .. 3.5) [2.1]; run command, Out and SpdRef 0 [RunCmd False, Out False, SpdRef 0, SpdSp 50, Spd 30, AtSpeed False, Running True, Stopping False, Fault True, FaultCode 6, Status 75]; reset clears it; SpdDevLim 0: 4 s at SpdRef 50 with the feedback at 0: no fault, still running [RunCmd True, Out True, SpdRef 50, SpdSp 50, Spd 0, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 9] | DEVLIB_023621 12-31 03:07 |
| S6 | VSD in Sim (Man, DrvOk 0, no feedback written): running feedback about 1 s after the run command, Out stays 0, Spd follows SpdRef, no fault although DrvOk is 0, Status bits 0 and 5 | pass | simulated running feedback about 1 s after the run command (0.5 .. 2.0) [1]; Out stays 0 (the real drive is not commanded) [45]; Spd follows SpdRef (a cycle behind on the ramp: within 6 %), Spd 60 at the end [RunCmd True, Out False, SpdRef 60, SpdSp 60, Spd 60, AtSpeed True, Running True, Stopping False, Fault False, FaultCode 0, Status 41]; no fault with DrvOk 0; Status bits 0 and 5 [41] | DEVLIB_023621 12-31 03:07 |
| S7 | VSD keeps LibMotor's behaviour (Sim): a safety trip latches with FirstOut 1 and needs a reset; a missing permissive refuses a Man start; Local starts on the LocStart edge, LocStop stops | pass | SafIlk1 0: Tripped, run command off, FirstOut 1 [RunCmd False, Out False, SpdRef 0, SpdSp 50, Spd 50, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 111, Tripped True, FirstOut 1]; healed: still tripped; reset: trip and first-out gone, no restart in Man [Tripped False, RunCmd False, FirstOut 0]; Perm1 0: Man start refused; Local: LocStart pressed: runs, Mode 3 [RunCmd True, Out False, SpdRef 5, SpdSp 50, Spd 0, AtSpeed False, Running False, Stopping False, Fault False, FaultCode 0, Status 48, Mode 3]; LocStop stops; LocStop let go: stays off (no new LocStart edge) | DEVLIB_023621 12-31 03:07 |
| Z1 | positioning valve, feedback written by the test: Auto follows AutoPos (PosRef = Out = 60, Track 0, Status bit 0, not 3, not 8); AutoPos 130 / -20 limited to 100 / 0; Man keeps the position (OpPos = PosRef 35, Track 1, bit 3); OpPos 150 / -5 written back as 100 / 0 | pass | Auto: PosRef and Out = AutoPos 60, Pos 60, Track 0; Status bit 0, not 3, not 8 [PosRef 60, Out 60, Pos 60, Track False, Fault False, FaultCode 0, Status 1, OpPos 60, Mode 2]; AutoPos 130: PosRef 100 [PosRef 100, Out 100, Pos 100, Track False, Fault False, FaultCode 0, Status 1, OpPos 100, Mode 2]; AutoPos -20: PosRef 0; Status bit 0 clear (Pos 0) [PosRef 0, Out 0, Pos 0, Track False, Fault False, FaultCode 0, Status 0, OpPos 0, Mode 2]; Auto -> Man: PosRef stays 35, OpPos 35, Track 1, Status bit 3 [PosRef 35, Out 35, Pos 35, Track True, Fault False, FaultCode 0, Status 9, OpPos 35, Mode 1]; Man, OpPos 150: written back as 100, PosRef 100 [PosRef 100, Out 100, Pos 100, Track True, Fault False, FaultCode 0, Status 9, OpPos 100, Mode 1]; Man, OpPos -5: written back as 0, PosRef 0 [PosRef 0, Out 0, Pos 0, Track True, Fault False, FaultCode 0, Status 8, OpPos 0, Mode 1]; no fault on the way | DEVLIB_023621 12-31 03:07 |
| Z2 | positioning valve, Man, PosRate 10 %/s (DevLim 0: the feedback is not written here): OpPos 0 -> 30 ramps PosRef (about 3 s), Out with it; an interlock in the middle of the next ramp: FailPos 0 at once, OpPos 0; healed: waits there | pass | PosRef 0 -> 30 at 10 %/s: about 3 s (1.5 .. 4.5) [3.1]; on the way: Out = PosRef [32]; Ilk1 0 in the ramp (at 40 %): PosRef and Out at FailPos 0 at once (within 1 s; the rate would take 4 s), OpPos 0, Track [PosRef 40, Out 40, Pos 0, Track True, Fault False, FaultCode 0, Status 264, PosRef 0, Out 0, Pos 0, Track True, Fault False, FaultCode 0, Status 12, OpPos 0]; healed in Man: waits at FailPos (PosRef and OpPos 0) | DEVLIB_023621 12-31 03:07 |
| Z3 | positioning valve, Auto, DevTime 3 s for the test: feedback stuck at 30 with PosRef 50: fault 1 after about 3 s, PosRef and Out to FailPos 0, Unack, Track; reset refused while the feedback is away from FailPos; feedback at 0 + reset: cleared, Auto back at 50 | pass | feedback at PosRef 50: no fault; fault 1 [1]; after about 3 s (1.5 .. 4.5) [3.2]; PosRef and Out at FailPos 0, Unack, Track [PosRef 0, Out 0, Pos 30, Track True, Fault True, FaultCode 1, Status 323, Unack True]; reset refused with the feedback at 30 (FailPos 0, DevLim 10) [Fault True, FaultCode 1]; feedback at 0, reset: fault gone, acknowledged, Auto back at 50, Track 0 [PosRef 50, Out 50, Pos 0, Track False, Fault False, FaultCode 0, Status 256, Unack False] | DEVLIB_023621 12-31 03:08 |
| Z4 | positioning valve interlocks (feedback written by the test): Auto at 70, Ilk2 0: PosRef and Out at FailPos 0 in the sample IlkAct shows, FirstOut 2, Status bit 2, Track; healed: Auto follows AutoPos again; Man at 40, Ilk1 0 then 1: FirstOut 1, waits at FailPos (OpPos 0) | pass | Ilk2 0: PosRef and Out 0 in the same sample, FirstOut 2, Status bit 2, Track, no fault [PosRef 0, Out 0, Pos 70, Track True, Fault False, FaultCode 0, Status 261, IlkAct True, FirstOut 2]; healed: Auto back at 70, Track 0, IlkAct 0 [PosRef 70, Out 70, Pos 0, Track False, Fault False, FaultCode 0, Status 256, IlkAct False]; Man, Ilk1 0: FailPos 0, OpPos 0, FirstOut 1 [PosRef 0, Out 0, Pos 40, Track True, Fault False, FaultCode 0, Status 269, FirstOut 1, OpPos 0]; healed in Man: waits at FailPos (PosRef and OpPos 0), no fault | DEVLIB_023621 12-31 03:08 |
| Z5 | positioning valve feedback out of range: PosFb 110: fault 2 after about 1 s (0.5 .. 2.5), Status bit 1; reset refused while out of range; feedback 0 again: reset clears it | pass | fault 2, Status bit 1 [PosRef 0, Out 0, Pos 110, Track True, Fault True, FaultCode 2, Status 323]; after about 1 s (0.5 .. 2.5) [1.1]; reset refused while out of range; in range again: reset accepted | DEVLIB_023621 12-31 03:08 |
| Z6 | positioning valve in Sim (SimLag 2 s, Auto): AutoPos 0 -> 50: Pos lags PosRef (63 % = 31.6 after about 2 s, above 45 after about 6 s), Status bits 5 and 8 while it moves, Out held at FailPos 0, no fault; ParLim (Status bit 10): FailPos 150 (Out in Sim at 100), CloseLim 96 above OpenLim 95 | pass | Pos at 63 % of the step (31.6) after about SimLag 2 s (1.0 .. 3.5) [2.3]; above 45 (90 %) about 6 s after the step [47.5]; while it moves: Pos below PosRef 50, Status bits 5 and 8 [86]; Out held at FailPos 0, no fault; FailPos 150: ParLim, Status bit 10; ... acts as 100 (Out in Sim is the fail position) [Out 100]; CloseLim 96 at or above OpenLim 95: ParLim; back in range: not limited | DEVLIB_023621 12-31 03:08 |
| Q1 | totaliser: Flow 2.5 per s for about 20 s: Total and TotalDay both grow by 2.5 x dt (5 %), FlowAct 2.5, Adding, Status bit 0, not 8; OpReset: TotalDay 0, TotalPrev = TotalDay before, Total unchanged | pass | Total grows by 2.5 x dt within 5 % [50.2, 20.1]; TotalDay grows by 2.5 x dt within 5 % [50.2, 20.1]; FlowAct 2.5, Adding, Status bit 0, not 8 [FlowAct 2.5, Adding True, Status 1]; OpReset: TotalDay 0, TotalPrev = TotalDay before, OpReset cleared [Total 51, TotalDay 51, Total 51, TotalDay 0, TotalPrev 51, OpReset False]; ... Total unchanged (the grand total is never reset) [51, 51] | DEVLIB_023621 12-31 03:08 |
| Q2 | totaliser Cutoff 1: Flow 0.5 counts nothing (FlowAct 0, Status bit 8, not 0), Flow 2 counts 2 x dt (5 %); Flow -5 never counts; Run 0 holds (bit 8, not Adding) | pass | Flow 0.5 below Cutoff 1: nothing added, FlowAct 0, Status bit 8, not 0 [0, 0, FlowAct 0, Adding False, Status 256]; Flow 2 above it: 2 x dt within 5 %, FlowAct 2, bit 8 clear [8, 4, FlowAct 2, Adding True, Status 1]; Flow -5: never counted (nothing added, nothing taken off), FlowAct 0 [0, 0, FlowAct 0, Adding False, Status 256]; Run 0 with Flow 2: held, not Adding, Status bit 8, not 0 [0, 0, FlowAct 0, Adding False, Status 256] | DEVLIB_023621 12-31 03:08 |
| Q3 | totaliser bad input: FlowBad holds (nothing added, Unack, Status bits 1, 2, 6, not 8); OpAck clears bit 6 only; BadMode 1 counts SubstVal 4 (Subst, bit 2 off); Sim counts SimFlow 3 with FlowBad still 1 (bit 5, bits 1 and 2 off); a new bad input while Run is 0 is unacknowledged too | pass | bad, BadMode 0: nothing added, FlowAct 0 [0, 0, Status 70, Unack True, Subst False, FlowAct 0]; Unack, not Subst; Status bits 1, 2, 6 set, 8 clear [Status 70, Unack True, Subst False, FlowAct 0]; OpAck: Unack and bit 6 gone, bits 1 and 2 stay [Status 6, Unack False]; BadMode 1: SubstVal 4 x dt within 5 %, Subst, FlowAct 4, bit 1 set, bit 2 clear [16, 4, Status 3, Subst True, FlowAct 4]; Sim with FlowBad still 1: SimFlow 3 x dt within 5 %, FlowAct 3, Status bit 5, bits 1 and 2 clear [12, 4, Status 33, FlowAct 3, Unack False]; Run 0, FlowBad 1 again: unacknowledged (bit 6), bit 1 [Unack True, Status 70] | DEVLIB_023621 12-31 03:09 |
| Q4 | totaliser TimeBase 60 (flow per minute): Flow 120 adds 2 x dt (5 %); Preset 10: Done once TotalDay reaches 10, not before; ResetIn rising edge: TotalDay 0, TotalPrev = it, Done off; ResetIn held: resets once | pass | TimeBase 60, Flow 120 per minute: 2 x dt within 5 % [8, 4]; Done with TotalDay at 10 or more (about 2 s at Flow 5) [Done True, TotalDay 10]; not Done before 10; ResetIn rising: TotalDay 0, TotalPrev = TotalDay before, Done off [TotalDay 10, TotalDay 0, TotalPrev 10, Done False]; ResetIn held: no second reset (TotalDay grows, about 7.5) [TotalDay 8] | DEVLIB_023621 12-31 03:09 |
| Q5 | totaliser roll-over: RollOver set 3 units above the grand total, Flow 2: Rolls up by one, Total starts again below 3, TotalUnits its whole units; PulseQty 2, Flow 4 for 5 s: Pulses grows by TotalDay added / 2 (+-1.5); ParLim (Status bit 10): TimeBase 0, RollOver 0, BadMode 5, Cutoff -1 | pass | Rolls up by one [Total 1e-06, TotalUnits 0, Rolls 1]; Total started again below 3, TotalUnits = its whole units [Total 1e-06, TotalUnits 0, Rolls 1]; Pulses grow by TotalDay added / PulseQty 2 (10.0), +-1.5 [10, 10]; in range: not limited; TimeBase 0.0: ParLim, Status bit 10; RollOver 0: ParLim, Status bit 10; BadMode 5: ParLim, Status bit 10; Cutoff -1.0: ParLim, Status bit 10; all back in range: not limited | DEVLIB_023621 12-31 03:09 |
| Q6 | totaliser, small additions at a large count: TotalDay brought past 2 200 000 units (Flow 1 000 000 per s, PulseQty 0), then Flow 0.3 per s (0.03 per cycle: a single REAL there has a step of 0.25 and would lose every addition) adds 0.3 x dt over 20 s (5 %, +-0.5 for reading a REAL of that size); OpReset at the end. Total rolls over on the way (RollOver 1 000 000) | pass | TotalDay past 2 200 000 [2.2e+06]; Flow 0.3 at TotalDay 2200000: 0.3 x dt within 5 %, +-0.5 [6, 20] | DEVLIB_023621 12-31 03:10 |
| D1 | empty, plant run: level 50 +-2 % within 15 min, never above 60 % | pass | never above 60 % [57.6]; 50 +-2 % at 15 min [49.9] | DEVLIB_023621 12-31 03:25 |
| D2 | LIC01 Man 0 %: H, then HH stops P01, FirstOut 5; LIC01 Auto: P01 runs again below 89 % | pass | H before HH; HH stops P01, FirstOut 5 [5]; P01 runs again below 89 % [89] | DEVLIB_023621 12-31 03:27 |
| D3 | LSHH01: P01 tripped until reset | pass | tripped, FirstOut 1 [Tripped True, RunCmd False, FirstOut 1]; stays tripped until reset; reset clears the trip [Tripped False, StartInh False, StartWait 0]; runs after reset (within 3 s, plus the start limit's wait of 0 s) | DEVLIB_023621 12-31 03:27 |
| D4 | LT01 wire break: P01 off, LIC01 0 % | pass | P01 off; LIC01 0 % | DEVLIB_023621 12-31 03:28 |
| D5 | demo plant with the stage 5 devices (level 50 %, plant running, 20 s): FCV01 in Auto follows LIC01 (PosRef = LIC01_Out, Out = PosRef, Pos = T01_FcvPos, no fault, Track 0); FQ01 counts T01_Qout (FlowAct = Qout, TotalDay grows by the integral of Qout within 10 %); P03 stays Off | pass | FCV01: Auto, no fault, Track 0 throughout; FCV01_PosRef = LIC01_Out (within 2 %: they may be a cycle apart), Out = PosRef [0.0831]; FCV01_Pos = T01_FcvPos (within 2 %) [0]; FQ01_FlowAct = T01_Qout (0 below Cutoff 0.05; within 0.02 + 2 %) [0]; outflow there (integral above 5 l) [20]; FQ01_TotalDay gain = the integral of Qout within 10 % [20.1, 20]; P03 stays Off: Mode 0, no run command, not running, Out 0, no fault | DEVLIB_023621 12-31 03:29 |
| P02 | the spare pump from one devices.json entry: there, Off, simulated, its faceplate copies follow | pass | P02 exists, Off, Sim | DEVLIB_023621 12-31 03:29 |
| RST | restart (Stop and warm start from Engineer's cockpit): a latched trip with its first-out, the start history, the counters, the operator's mode and a changed parameter are still there; the motor does not run; the trip still needs its reset. Needs Engineer connected to this project (as after pxe.sh write). | pass | before: tripped, first-out 1, start inhibited, Man, FbTime 7 [Tripped True, FirstOut 1, StartInh True, StartWait 892, Starts 506, RunHrs 1.2e+04, OpMode 1, FbTime 7, MaxStarts 1, RunCmd False, Sim True, Fault True, FaultCode 4, OpMode 1, TravTime 9, LimH 77, DlyHL 3, OpMode 2, OpSp 61, Kp 1.5, DevLim 22, Out 0, OpOut 0]; Stop and warm start from the cockpit [CPU load (core 2): 1]; the program did restart (a plain test input is back at its initial value: Sim 0) [Tripped True, FirstOut 1, StartInh True, StartWait 847, Starts 506, RunHrs 1.2e+04, OpMode 1, FbTime 7, MaxStarts 1, RunCmd False, Sim False, Fault True, FaultCode 4, OpMode 1, TravTime 9, LimH 77, DlyHL 3, OpMode 2, OpSp 61, Kp 1.5, DevLim 22, Out 0, OpOut 0]; after: still tripped, first-out 1; after: start history kept (still inhibited, wait not longer than before) [847]; after: counters kept; after: operator mode Man and the changed parameters kept (FbTime 7, MaxStarts 1); after: the motor does not run; valve: fault and its code still latched, Man and the travel time 9 s kept [True, 4, 1, 9]; analog: limit H 77 and its delay 3 s kept; PID: Auto, set value 61, gain 1.5, deviation limit 22 kept [2, 61, 1.5, 22]; PID: the output goes on from the last one (0.0 % before; within 5 %, not dropped to 0) [0, 0, 0, 0]; reset: trip gone, no start in Man | DEVLIB_023621 12-31 03:30 |
| RST5 | restart of the stage 5 blocks (Stop and warm start from Engineer's cockpit, as RST): TS1 fault 5 latched (DrvOk 0, then 1 again, no reset), OpSpd 33 and SpdMin 25; TZ1 fault 1 latched in Man; TQ1 totals (Total, TotalDay, TotalPrev, Pulses) and Cutoff 0.7: all still there after the restart, the faults still need their reset. Needs Engineer connected to this project (as after pxe.sh write). | pass | before: TS1 fault 5 with DrvOk healthy again, TZ1 fault 1 in Man, TQ1 totals and pulses above 0 [Fault True, FaultCode 5, OpSpd 33, SpdMin 25, OpMode 0, RunCmd False, DrvOk True, Fault True, FaultCode 1, OpMode 1, PosRef 0, Total 2e+05, TotalDay 10, TotalPrev 10.5, Pulses 32, Rolls 3, Cutoff 0.7, PulseQty 2, SimFlow 1.5]; Stop and warm start from the cockpit [CPU load (core 2): 1]; the program did restart (a plain test input is back at its initial value: TQ1_SimFlow 0) [Fault True, FaultCode 5, OpSpd 33, SpdMin 25, OpMode 0, RunCmd False, DrvOk True, Fault True, FaultCode 1, OpMode 1, PosRef 0, Total 2e+05, TotalDay 10, TotalPrev 10.5, Pulses 32, Rolls 3, Cutoff 0.7, PulseQty 2, SimFlow 0]; TS1: fault 5 still latched, OpSpd 33 and SpdMin 25 kept, Off, not running [Fault True, FaultCode 5, OpSpd 33, SpdMin 25, OpMode 0, RunCmd False, DrvOk True, Fault True, FaultCode 1, OpMode 1, PosRef 0, Total 2e+05, TotalDay 10, TotalPrev 10.5, Pulses 32, Rolls 3, Cutoff 0.7, PulseQty 2, SimFlow 0]; TZ1: fault 1 still latched, Man kept, at FailPos 0 [Fault True, FaultCode 5, OpSpd 33, SpdMin 25, OpMode 0, RunCmd False, DrvOk True, Fault True, FaultCode 1, OpMode 1, PosRef 0, Total 2e+05, TotalDay 10, TotalPrev 10.5, Pulses 32, Rolls 3, Cutoff 0.7, PulseQty 2, SimFlow 0]; TQ1: Total, TotalDay, TotalPrev, Pulses, Rolls as before; Cutoff 0.7 and PulseQty 2 kept [Fault True, FaultCode 5, OpSpd 33, SpdMin 25, OpMode 0, RunCmd False, DrvOk True, Fault True, FaultCode 1, OpMode 1, PosRef 0, Total 2e+05, TotalDay 10, TotalPrev 10.5, Pulses 32, Rolls 3, Cutoff 0.7, PulseQty 2, SimFlow 0]; reset: both faults gone (DrvOk healthy, TZ1 at its fail position), TS1 does not start [Fault False, Fault False, RunCmd False] | DEVLIB_023621 12-31 03:31 |
| A4B | LT01's Raw out of range (0 mA) or NaN already in the FIRST call after a warm start: Bad at once, P01 (interlocked on LT01 Bad) gets no run command in that call and counts no start | pass | Stop and warm start from the cockpit [CPU load (core 2): 3]; Raw NaN from the start: LT01 Bad in the first call, P01 no run command in it [LT01_BAD True, P01_OUT False, Starts 8, Running False, Bad True]; Raw NaN: no start counted, P01 not running 5 s later [8, 8, False]; Stop and warm start from the cockpit [CPU load (core 2): 0]; Raw 0 mA from the start: LT01 Bad in the first call, P01 no run command in it [LT01_BAD True, P01_OUT False, Starts 8, Running False, Bad True]; Raw 0 mA: no start counted, P01 not running 5 s later [8, 8, False] | DEVLIB_023621 12-31 03:33 |
| A4C | NaN, +infinity, -infinity and 3E38 in EVERY REAL parameter of every device, in turn. (1) MAIN's guard: written into MAIN's variable (hook T_NANSET, as a field bus or an OPC UA client could write it): it keeps its last good number in the same call. (2) The blocks alone: put into the pin in the call itself, after MAIN's guard, every call (hook T_PINSET): the block works on (its outputs numbers, ParLim TRUE: the replacement shows), MAIN's variable unchanged; ParLim clears when the pin is good again. (3) LIC01's Kp no number in every call over a warm start: the block runs on (Out a number, ParLim; that the copy zgKp is retained, A4D proves). A pin the block itself follows (OpPos / OpOut / OpSp / OpSpd) is only checked to be a number. The controller runs on, no page value becomes no number | pass | MAIN's guard: 146 parameters x 4 kinds, each kept its number; the blocks alone: 146 pins x 4 kinds, outputs and MAIN's variable numbers; the blocks alone: ParLim TRUE while the pin is no number; the blocks alone: ParLim FALSE again when the pin is good; the controller ran on (controller time advanced) [434]; then: page values that are no number; Stop and warm start from the cockpit [CPU load (core 2): 1]; Kp pin no number in every call over a warm start (hook kept): LIC01 runs, Out a number, ParLim [Out 0, ParLim True, Kp 2, PINSET 32] | DEVLIB_023621 12-31 03:42 |
| A4N | a NaN in the signal input of each test device (TA1 Raw, TP1 Pv in Auto, TQ1 Flow while counting, TS1 SpdFb while running at 50, TZ1 PosFb): TA1 Bad and its value held (50 %), TP1 forced (bad PV), TQ1 a bad flow (Status bit 1, adds nothing), TS1 fault 6 (a speed that cannot be measured is a deviation) and not at speed, also with SpdDevLim 0, TZ1 fault 2 (out of range), neither opened nor closed; no page value becomes no number | pass | before: TS1 at speed 50, no fault; TQ1 counting 5 [AtSpeed True, Fault False, FlowAct 5]; TA1 Bad, TP1 forced [Bad True, Forced True, Pv 50, Out 0, Status 70, FlowAct 0, TotalDay 13.5, Fault True, FaultCode 6, AtSpeed False, RunCmd False, Fault True, FaultCode 2, Opened False, Closed False, Pos 0]; TQ1: a bad flow (Status bit 1), FlowAct 0, the total did not grow [Bad True, Forced True, Pv 50, Out 0, Status 70, FlowAct 0, TotalDay 13.5, Fault True, FaultCode 6, AtSpeed False, RunCmd False, Fault True, FaultCode 2, Opened False, Closed False, Pos 0]; TS1: fault 6, not at speed, run command off [Bad True, Forced True, Pv 50, Out 0, Status 70, FlowAct 0, TotalDay 13.5, Fault True, FaultCode 6, AtSpeed False, RunCmd False, Fault True, FaultCode 2, Opened False, Closed False, Pos 0]; TZ1: fault 2, neither opened nor closed, Pos a number [Bad True, Forced True, Pv 50, Out 0, Status 70, FlowAct 0, TotalDay 13.5, Fault True, FaultCode 6, AtSpeed False, RunCmd False, Fault True, FaultCode 2, Opened False, Closed False, Pos 0]; TA1: the value held while bad (50 %), a number [50]; page values that are no number; TS1 with SpdDevLim 0: fault 6, run command off [Fault True, FaultCode 6, AtSpeed False, RunCmd False] | DEVLIB_023621 12-31 03:42 |
| A4D | Test A4D: NaN, +infinity, -infinity and 3E38 written from OUTSIDE into the MEMORY of every library block (its REAL outputs, internal and retained variables, a motor's start ages), as an OPC UA client can when the controller publishes block internals (OPC UA visibility "All", program.json "opcua": {"visibility": "all"}, and a user who may write). | pass | before: TS1 running at 80 %, TZ1 at 60 %, both without fault, TM1 stopped in Auto, TA1 at 75 % (filter 60 s), LT01 at its measurement [SpdRef 80, Fault False, PosRef 60, Out 60, Fault False, RunCmd False, Pv 75, LL False, Pv 59, PvMeas 59.4]; 239 REAL variables and 5 start-age arrays x 4 kinds: 976 writes, none refused by the server; half a second later: memory variables still no number (none expected); the controller ran on [11.1]; start ages written back (5 motors) [P01 13.8, 1.14e+03, 2.26e+03, P02 1e+06, 1e+06, 1e+06, TM1 1e+06, 1e+06, 1e+06, P03 1e+06, 1e+06, 1e+06, TS1 12.7, 1.14e+03, 2.25e+03]; page values that are no number; TS1 SpdRef stays at 80 %, TZ1 PosRef and Out at 60 % (within 1 %), TM1 does not start; TA1 Pv at 75 % (within 1 %, filter 60 s: Pv and filter spoiled together), no LL; LT01 Pv at its measurement (within 2 %); Stop and warm start from the cockpit [CPU load (core 2): 1]; Kp no number over a warm start: the block's retained copy zgKp 2.7, Out a number, ParLim [2.7, Out 70, ParLim True, PINSET 32] | DEVLIB_051052 12-27 05:56 |
<!-- /results -->

All rows are of `DEVLIB_023621` (2026-12-31, this version's blocks) except A4D: it is not part of `tests.py all`
and ran on `DEVLIB_051052` (2026-12-27, the blocks before the start of three values), as its build column says; it
was not run again on this version.

**Known fault of the records: A4D's warm start (found 2027-01-01, by reading the records).** The check "Kp no
number over a warm start: the block's retained copy zgKp 2.7, Out a number, ParLim" of the shipped A4D record
(`results/A4D.json`, the same file as `results/P12/A4D.json`, `DEVLIB_051052`) is VOID. Every sample carries the
controller time `t` (`M.UPMS`, counted from the start of the program and not retained): the last stimulus before
the warm start is at 2368.9 s, the check reads 2451.8 s. The program was not restarted; the cockpit's Stop did
not take, and `pxe.sh warmstart` still returned 0, which is all `memtest.py` checked. So what the check claims, that
the block takes its retained copy after a warm start while `Kp` is no number in every call, is NOT shown on a
controller for 1.x (for 2.0.0 it is: A4D with its restart proven, section on the records of 2.0.0 at the head). The same check was void in the A4D run on `DEVLIB_125101` named above (t 215.4 s
before, 299.2 s after). The other checks of A4D need no restart and stand: the 976 writes into the memory of the
blocks, the memories and page values afterwards, the references, the motor that stays off and the two measurements;
they all come before the warm start in the record. The counts "71 of 71" in this README are those of `tests.py all`,
which A4D is not part of. The other restart tests here show their restart in the record: RST and RST5 check that a
plain test input is back at its initial value, and `t` drops in every warm start of A4B and A4C (A4B: from 24.6 to
23.0 s, then from at least 23.0 to 23.1 s; a program that ran on would read at least 13 s more, the 8 s `pxe.sh` waits
after Start and the 5 s the test waits; A4C: from above 434 to 20.6 s). The published `examples/pumpstn` F15 stops
when its marker `RSTMARK` is still set after the restart.

## History: failures, findings and changed checks

In the order they happened; each earlier result was on an earlier build.

1. First runs: stage 1 (M1..M5) and stage 2 (V, A, P, SIM) passed at the first run.
2. **D3 failed** at its first run on "runs after reset": the reset had cleared the trip, the starts-per-hour limit
   then held P01 (`StartWait` 1933 s, read out in a rerun alone, in no result file any more) after the starts of
   D1 and D2. The check now reads the trip and the start limit separately and allows the limit's wait (a changed
   check); the demo pump got `MaxStarts` 20; first failing result kept (`results/D3-run1-fail.json`).
3. **On-delays were one cycle early**, 13 timers (found by reading the code:
   the timers counted first and compared after). The tests' tolerances had been too wide to see it. Fixed;
   test `TIM` added. `TIM` never ran on the early build: "early before" is from reading the code.
4. One build did not compile (declarations after `END_VAR`, a generator mistake).
5. **P01 stood tripped after every download** (safety trip and overload latched): found by looking at the page,
   not by a test (every test resets first). The plant model was called after the devices. Fixed: called first.
6. Page faults found by looking and fixed: the faceplate header drew every device's markers at once; the test
   hooks card ran over the page's edge; a tag under the alarm ring; cut texts; "-0.0" at level zero; text over the
   disabled values of the PID faceplate; the trend drew the other devices' curves in white over the one shown (one
   recording session per device now).
7. **M7 and M9 failed** at their first run on their own stages (M7 tested the overload on a simulated motor,
   whose relay is healthy by design; M9 wrote "start held" and "switch to Local" within one cycle, which is a press
   at the switch-over and rightly starts). Stages corrected, both pass; failing results kept
   (`results/M7-run1-fail.json`, `M9-run1-fail.json`).
8. Retention: `VAR RETAIN` found to work (a test project first, then the library); `Out` found to compile as a
   pin name and renamed back from `Output`.
9. Later additions: `ParLim` on every type, the start history of 32, `OvlOk` without a default, the status bits
   per type, what a reset does, a cycle time that cannot be written, style
   1 without colour in the normal state, M2 and V2 counted in the controller, M4's limit at 20 and 32 (M12), more
   tests, this file rewritten with its result table from the files. On that build `M12` failed its
   first run on its stage (starts of the tests before were still in the window; the count was not recorded):
   it now waits for the window first, and passes; failing result kept (`results/M12-run1-fail.json`). The cascade
   test had passed with the output at its lower limit, where it cannot jump: now staged in mid range.
10. Stage 5 (build `DEVLIB_233404`). Before its tests, from reading the code: `LibTotal`'s roll-over subtracted
    `RollOver` once per cycle, so a `RollOver` set below the total could over-count `Rolls`; it now takes whole
    turns at once (`zK := zrWhole / zRoll`). And `ParLim` now shows when more than 50
    pulses are owed. Then 20 of the 21 tests passed at their first run. `RST5` stopped at its first run with
    `FileNotFoundError`: `tests.py` looked for the driver at `../../scripts/pxe.sh` relative to this folder, while
    the run was made from a copy in another folder. The environment variable `PXE` now gives the path (the default
    is unchanged); `RST5` passed on the rerun. No check was changed.

## Who can write what (OPC UA, pages, inside a call)

- The pages (eHMI, REST) and an OPC UA client with visibility "marked" (only variables flagged `{ OPC }`) write
  the variables of MAIN. MAIN reads each of them once per call into a copy and hands the blocks the copy (VAR_INPUT
  by value; an in-out goes through the guard's copy `zg<pin>` and back only when the block changed it and no client
  wrote it meanwhile). A write that lands inside a call waits for the next call.
- When a write arrives, measured on the virtual controller: the pages' REST interface is served between the calls of
  the task, never inside one. `midtest.py` (A6M, `DEVLIB_051052`) saw 0 of 43 calls changed by REST at each call
  length. A separate lab bench (2026-12-30, task 100 ms, one call about 27 ms long; lab run, no record shipped) did 1000 REST writes at random
  moments into a value that a block copies in and writes back unchecked: none was lost, and none of 400 reads saw
  the call open. OPC UA writes DO land inside a call: 2 of 124 calls as built, 18 and 60 of 123 with the call made
  long (A6M). That is why every in-out goes through the guard's copy. A write from another task of the same
  controller was not measured.
- The pins and memory of a block instance (`fbTP1.Out`, `fbTP1.zI`, ...) are reachable only with OPC UA visibility
  "all". Then an output pin and the block's private memory are equally exposed, so computing in a private variable
  and writing the pin last would close nothing: the guards throw away a non-number in memory and outputs at the
  start of the next call (`memtest.py`, A4D), and `midtest.py` part (3) writes NaN thousands of times into
  `fbTP1.Out`, `fbTP1.Sp` and `fbTA1.Pv` with the call made long: every reference is a number again within 0.3 s
  (`DEVLIB_051052`). The guards refuse only what is no number or beyond +-1.1E12. With visibility "all" and a
  client that may write, a finite wrong number near the span written into `LibPid`'s last measured value for the
  D part (`zXOld`) or into the two memories of the D start (`zN1`, `zN2`) gets through, and the D part answers it
  with a kick (Kp x Td x the jump per step, filtered over Td / 10) that can hold the output at a limit for seconds.
  This is by reading the source, not measured. The delivered setting "marked" does not open that memory.
- **The memories of the step of the call** (all seven blocks, `steps.py`): the block's timer `zCTon` / `zCEt`, the
  time of the last call in two copies `zCEtOld` and `zCEtOl2`, the last three steps (`zCIv1..3`, `zCMs1..3`), the
  step counted (`zCyc`, `zCycOld`), and the flags `zCRan`, `zCGap`. One copy of the time written from outside does
  not hide a pause (the longer of the two counts, `startcheck.py` V2). Both copies written ahead in one call, which
  would make the step negative, count 0 for that call (`secondcall.py` K5, offline: LibPid's output and LibTotal's
  totals unchanged; test `WRT` over OPC UA). Written behind, they make one call count more, at most 30 s. A written
  `zCRan` FALSE makes the next call count 0, as a first call.
- **The plant setting is visibility "marked".** "All" is for tests like `memtest.py` and `midtest.py`.

## Repairs after the second CODESYS reader (2026-12-26)

- **Leaving Sim is a start.** A motor running in Sim has its run command on with the output held 0; switching
  Sim off closes the real contactor. It now passes the same gate as any start (start limit, permissives; the
  interlocks act as always) and is counted; refused, the motor stops (the faceplate's Simulation button can no
  longer start a pump without its permissive). `libcheck.py` M9: permissive gone, or limit reached, while running in
  Sim, then Sim off: stops; gate free: runs and is counted. The blocks before failed the refusals; the blocks of
  07b8d6d4 (M4: Sim starts out of the history) also failed to count that start.
- **The time step.** `TS` is the cycle of the calling task and must be exactly it, on both sides: too large and
  every timer and integral runs fast, too SMALL and every delay and supervision runs slow (0.001 in a 100 ms task:
  a 0.5 s delay becomes 50 s). MAIN hands the blocks the number itself (see "Who can write what").
- **The integral from the clamped output.** The bumpless start now builds the integral from
  `LIMIT(OutLo, Out, OutHi)`: from a manual 0 with `OutLo` 20 and an error of +30 % the output sat at 20 for about
  40 s before. `libcheck.py` M8: above 20 within 5 s (22.45 % after 5 s; before 20.0).

## Repairs: memory gets the range of its function (2026-12-26)

The number guards threw away what is no number or beyond +-1.1E12. A finite number inside that bound but outside
what the variable can mean stayed for years. Each memory variable now has the range of its function:

- **The PID's ramped set value.** Its range is the measuring span (`PvLo..PvHi`, and `SpLo..SpHi` where
  they reach beyond it). Outside it, Sp starts again as a thrown-away one: a ramp from the measurement, otherwise
  the target, and the integral bumplessly. Inside the span but outside `SpLo..SpHi` (the operator tightened the
  limits below the running set value) the ramp carries it to the new limit at `SpRate`: no jump to the
  measurement, no bump of the loop. Without a ramp the set value is the target, as for any change.
  `guardcheck.py` G21 (1E11), G22 (100.5 and -0.5; SpHi tightened from 80 to 60 with the PV at 70: 79.0 after one
  call, 60 after 2.5 s), `libcheck.py` M10, M11 (also on the pump station's `LibPid`). The blocks before kept
  99.5 and 0.5 and ramped from 1E11; the blocks with the first range rule jumped to 60.
- **The PID's integral.** NOT a range: no limit worked out from P
  or P + D of one call. Right after Man to Auto with a large error the integral rightly lies far outside
  `OutLo..OutHi` (Kp 2, error +45 %, Man 40 %: -50); two such limits were tried here and both failed:
  `OutLo..OutHi - P - D` (a derivative kick clamped the integral to -900, the output stayed at 0: controller test P11
  on `DEVLIB_191538`, lab run, no record shipped) and `OutLo..OutHi - P` (one sample of the measurement 60 % off: up to 45 points off the plain
  law). Nor working it back from the output after a write: at an output limit `Out - P - D` was 10 points off,
  0.3 s after a jump 100 (these three: offline runs of the forms tried, lab runs, no record shipped). The block keeps the integral three times (`zI`, `zI2`, `zI3`), writes all three last in
  every call and reads each once at the head of the next: two that agree win, a write into one copy is undone in
  the next call. A copy that is no number (NaN, +-infinity, beyond 1.1E12) takes a copy that is a number before
  the vote, so the two good ones still win; a non-number in `Out` takes the last output and leaves the integral to the
  vote. Only when no two agree, or no copy is a number, is the integral worked out again from the last output (the
  guards first threw the vote away for any non-number in `zI` or `Out`: 10 points off for 70 s at the limit, 7.9
  after a jump; a reader found it). On the way to Auto,
  at the end of tracking and of a held output D starts at 0 and the integral takes `Out - P`: the filter of D
  runs in every mode, and a jump of the measurement shortly before left a kick in D that an integral set from
  `Out - P - D` kept (up to 100 points off). Tests, offline (`libcheck.py`): M13 side by side with the plain law
  (`ref/LibPid`, the block before the range rules): Man 40 % to Auto at +-45 %, one sample 60 % off, Td 0 and 5: 0.000. M14 the block that saw a
  jump 0.3 s before against its twin that did not (Man to Auto, end of tracking, end of a held output; step +-20 and
  one sample +-60; Td 0 and 10; both directions): 48 of 48 agree (before: up to 100, lab run, no record shipped). M15 one copy written in Auto at
  the limit and after a jump to 10 % (+5, 1E11, NaN, +infinity, 2E12) and `Out` written with the last three: 72 of 72
  agree (the guard before: 24 of them failed); two copies at once (3 pairs x NaN, +infinity, 2E12 x at the limit,
  free, at the limit with a jump): 27 of 27 agree (a copy that is no number has no vote, so two equal infinities
  cannot win); all three copies NaN at once: the output goes on from the last one
  (three copies set to 0 must not win the vote). That holds for the next call only: the integral is then worked
  out again from the last output, a restart, against the twin 10.1 points off for 70 s at the limit, 7.9 after a
  jump with Td 10, 50.3 in a closed loop during a D transient. No vote catches two copies written with the same
  believable number: they agree and win. Two copies written alike in Auto (Kp 2, Ti 60), against the twin: 0.0 at
  the limit 10.1 points off for 70 s, free 40 points for 100 s; 50: 39.9 and 10.0 points; 1E6 (inside the band):
  89.9 points for 70 s at the limit, 60 points for 100 s free. (Both: a reader's port of the block, offline, lab
  runs, no record shipped.) M12 (P11: Td 10, PV step: kick, back at the P step). G21, G22.
  On the controller (`sidebyside.py`, test build `DEVLIB_REF=1`: the plain law `fbTPR` and the twin `fbTPN` beside
  TP1, the bad sample and the jump made inside the PLC and counted), on the test build `d964d6065eb4`: SBS 4 cases 0.000, JMP 12
  cases 0.000, WRI (one copy written over OPC UA, read back +5 at once, the vote's value 0.5 s later) 4 cases 0.000,
  WRN (one copy or `Out` written NaN, +infinity or 2E12) 24 cases 0.000, WR2 (two copies in one OPC UA request, both
  read back spoiled at once; 3 pairs x 3 values x 3 cases) 27 cases 0.000; WR2C on the control build `DEVLIB_161923`
  (the block before the copy guard): 27 of 27 fail.
  Cost: three LREAL copies and three read-once temporaries per PID instance.
- **The start of three values (repaired 2026-12-30; before: one sample).** A start of the PID part takes
  the error from the MIDDLE ONE of three good raw values in a row. The three are kept through Manual and tracking, so
  Manual to Auto or Cas and the end of tracking release at once, from the middle one of the last three; the first
  call after a restart has no three yet and waits two calls (Status bit 4, the output held). A bad measurement good
  again begins at once from that measurement: no wait after a fault. Offline, Status bit 4 in the first three
  calls: restart 1, 1, 0; bad good again 0, 0, 0; Manual to Auto 0, 0, 0; end of tracking 0, 0, 0 (lab run, no
  record shipped). Why not after a fault (`startcheck.py` V6, offline): waiting there for three good values, on top
  of `LibAnalog`'s middle value and late Bad, cost in a 1 s task with `FiltT` 2 s, the wire broken 30 s, up to 9.9 %
  more deviation added up and up to 0.96 more peak than the published blocks (a safe value of 30 %, a self-regulating
  plant and an integrating level); beginning at once is equal to the published blocks in all 8 rows, with a plant
  that stands still when the fault comes (see the held output below for one that moves). The other side
  of that price (V7, offline): one wrong reading of 40 % of the span in the first good call after the fault, too
  high and too low: behind `LibAnalog` the new blocks equal the published ones (an output step of 4 to 11 points).
  On 2.1.0 (F2 and L5, `results/startcheck.txt`) the same rows: V6 no longer equal to the published blocks:
  deviation added up smaller in the 6 rows with any (148.9 against 226.3 .. 3358.0 against 4589.2), peak smaller or
  equal, the output step behind the release up to 0.20 points larger (3.59 against 3.39); V7 behind `LibAnalog`: the
  wrong reading does not show (output step 0 to 3.59 points against 3.93 to 10.70), the deviation added up larger
  than the published blocks in 4 of 16 rows, those with a safe value where the published blocks' step of the wrong
  reading happened to push toward the set value (up to 3358.0 against 2092.7; stated price of 2.0.0 in the record).
  **A `LibPid` with no `LibAnalog` in front has no protection against one wrong first reading after a fault, as in
  the published version: the output steps 30 to 70 points, the PV goes up to 46.6 % of the span off (an integrating
  level, a safe value of 30 %); put `LibAnalog` (or your own filter and late Bad) in front.** A held output (`BadAct` 0) is the middle one of
  the last three outputs. **Price of the held output: while the loop still moves when the fault comes, the middle
  one of the last three is one call older than the last, and the held output lags by that call** (`prices.py` row
  2, offline: an integrating level, a load step of 20 % 10 s before a fault of 30 s, nothing else wrong; against
  the published blocks, which hold the last output and give 0: LibPid alone in a 2 s task, Td 0, 96.7 %*s added up
  and 1.15 % of PV peak; behind `LibAnalog`, Td 10 s, 1 s task 121.9 and 1.28, 2 s task 157.6 and 1.60; a 0.1 s
  task 2.3 to 4.3 and 0.05). What it buys: a jump in the call before the fault is not held (above); `LibAnalog`'s held value the middle one of its last three good filter values. Taken in with
  it, from the other builds: a block not called for a while forgets its three values: a pause is a call later than 1 s AND
  later than three times the usual step, the longest of the last three intervals (real time, from a TON, not from
  TS; so uneven calls such as 1.9 s / 0.1 s in turn, a late call of up to 1 s, or a task slower than 1 s are no
  pause; a second pause within three calls of the first is not seen); a block that already waits is not set back; a block in Auto stays in control through a pause, and with a D part the D memory takes over the
  value in the first call after it, so the way the PV went during the pause is no D step. What that buys
  (`prices.py` row 1b, offline, a clean pause of 5 s while a load step moves the process, Td 10 s, against the plain
  law with the true time): LibPid alone, the output kick 3.4 points against 14.4 published (0.1 s task) and 3.0
  against 6.8 (1 s), the added-up deviation halved; behind `LibAnalog` it buys nothing (kick 5.2 against 4.4 and
  4.2 against 0.4, added up 11.2 against 10.9 and 10.8 against 9.0). **Price of the take-over: one wrong reading in
  the FIRST call after a pause is taken over into the D memory, and only its way back is seen, as a kick that
  nothing cancels** (`prices.py` row 1, offline, self-regulating, steady, Td 10 s, deviation of the PV from the
  clean published run; both signs give the same numbers): LibPid alone +-10 %: 62.1 %*s added up and 1.44 % of PV
  peak against 6.7 and 0.15 published (0.1 s task), 64.8 and 1.38 against 25.8 and 0.83 (1 s); behind `LibAnalog`
  +-40 %: 16.9 and 0.33 against 4.1 and 0.37 (0.1 s), 130.2 and 2.41 against 51.4 and 1.35 (1 s); behind
  `LibAnalog` +-10 %: 4.2 against 1.0 (0.1 s), 33.2 against 10.1 (1 s). The plain law with the true time costs
  78 to 277 %*s in the same rows. With the take-over cut out the numbers equal the published ones. a change of `Sim` empties the three. The new memories are guarded like
  the others; "it waited" and the time of the last call are kept twice; one written interval only
  shifts the usual step for three calls. Before (one sample): the error of
  the release call alone set `zI := Out - Kp x e - D`, and a held output was the last one: one sample 10 % of the
  span high in the release call, Kp 2, Ti 60 s, plant 60 s: 20 points off, more than 1 point for 90 s; Kp 1, Ti
  300 s: 10 points, 691 s.
  Price: a REAL change of the measurement in the release call is seen one call later, as a P step: Kp 2, Ti 60 s,
  plant 60 s, +10 in the release call against the same +10 one call before it: 20.0 points apart, more than 1 point
  for 89.8 s (offline, lab run); a release while the PV moves begins one call late too (`prices.py` row 4,
  clean, a load step 10 s before, behind `LibAnalog`, Td 0, against the published blocks: Manual to Auto 17.4 %*s
  and 0.15 % of PV peak in a 1 s task, 49.3 and 0.55 in a 2 s task with an integrating level, a restart there 51.4
  and 0.58). A wrong value in the release call behind `LibAnalog` with Td 10 s gives a larger first output kick
  than published, but a shorter one, and every PV measure is better (row 3: 0.1 s task +-40 %, kick 37.5 against
  6.2 points, PV added up 3.9 against 113.4; +-10 %: 9.4 against 1.6, 1.0 against 28.4; 1 s task +-10 %: 28.7
  against 20.5, 6.1 against 230.3); the restart waits two calls; per instance about 20
  more memories (PID) and 10 (analog).
  Measured in a lab bench (a heated room and a fast loop, the library beside a twin that sees no wrong value and the
  plain law, 86 start cases and 21 cases of a pause; no record shipped): the blocks of this version 74 of 86 and
  21 of 21 (offline). **The 12 that fail are all "value good again" cases: a wrong value straight into `LibPid` in
  the first good call after a fault. They are the cover given up by beginning at once after a fault (above). All 12
  fail on the published blocks too, 11 with the same numbers; the 12th (a wild value in the last call before a
  fault of 600 s and in the first good one behind it, output held) has an output step of 55 points against 100,
  and is 2.3 % longer off the twin (4929 s against 4817 s). The cover is a `LibAnalog` in front.** The same
  blocks before that decision (waiting after a fault too): 86 of 86 and 21 of 21, offline only. The one run of the
  bench on a Virtual PLCnext Control 2000 (86 of 86, 21 of 21) was of an earlier form with the first pause rule
  (below), which was found wrong for tasks slower than 1 s. The blocks published before: 45 of 86 (offline; the worst, Manual
  at 100 % to Auto with one value 10 K high in the release call: output 85 % above and 50 % below the twin's, more
  than 5 % apart for 5781 s, the room 3.8 K off). Without the pause rule: 1 of 17 pause cases (offline); without the
  D take-over: 19 of 21 (both Td 10 cases fail, offline). `startcheck.py` (offline): a `Sim` switch (fails 20 %
  without its rule), every new memory written NaN, infinity, 1E30 or out of range (the single-copy variants of the
  pause memories fail), `LibAnalog`'s three, and a slow task (V4): in a task of 0.1 to 10 s a PV ramp gives the
  full D part, a pause of 10 s in a 2 s task is still a pause, the held output repairs a one-call jump; on the first
  rule tried (more than 1 s of real time, or more than 3 x TS, was a pause) every call of a task slower than 1 s was
  a pause: the D part 0 in every call, the held output the last one (V4 fails there). V5, uneven calls in a closed
  loop beside the plain law with the true time, against the block published before: (a) 1.1 s / 0.9 s in turn,
  (b) 1.9 s / 0.1 s, (c) a 0.1 s task with every 4th call after 1 s, (d) a 0.1 s task held up 3 s at every 10th call,
  (e) a 1 s task with +-2 ms of jitter: no case worse than the published block (limits fixed before: + 0.01 points,
  + 0.001 of PV); the second rule tried (three times the LAST interval) made (b) worse (output 4.42 against 4.38
  points off the plain law, PV 0.19 against 0.14) and fails there. Limit, published design and not new: the
  library counts with the TS pin, not with the measured time, so uneven calls lose or gain time in the integral,
  the delays and D: off the plain law with the true time, (c) 6.1 points of output and 3.3 of PV, (d) 8.7 points and
  3.6 (published: 8.8 and 3.7); (a), (b), (e) 0.2, 4.4 and 0.01 points. A call late by one or two task cycles is no
  pause (not more than three usual steps), and the block calculates it with TS: the D part sees two or three cycles
  of movement in one (`prices.py` row 5, offline, open loop: Kp 4, Ti 120 s, set value 50, output not limited,
  the PV standing at 50 until 30 s and then moving 0.7 %/s up or down, one or two calls left out at 60 s; measured:
  the largest output difference to the plain law with the true time from the late call to 15 s after it, less the
  difference in the call before: Td 10 s, task 1 s, one call missing 13.3 points, two missing 26.5; task 0.5 s 9.0
  and 17.9; Td 0: 0.75 / 1.54 and 0.36 / 0.74), the same as the published blocks, which had no pause rule at all.
  With the output limited to 0..100 % and only the late call and the two after it measured, the D kick runs into
  the limit and the numbers are smaller (8.8 and 9.3 in the 1 s task), equal for both versions. Give TS the task's interval and call the
  block in every cycle of that task. Side by side on the controller
  against the plain law, Kp 2, Ti 60 s, Td 20 s, set value step and load step, in a 0.1 s and a 2 s task: see
  "Status".
  Not covered, and not repaired: TWO wrong values of three defeat the middle one. For the held output (`BadAct` 0)
  that means a jump of the measurement two or three calls before it is reported bad is still in the held output
  (offline, Kp 2, jump 20: one call before 0 points, two or three calls before 40 points, at Td 0 as at Td 10;
  lab run). After healing the integral starts from the held output, and only the loop through the plant brings it
  back. The default `BadAct` 1 (`SafeOut`) is not affected. Use `BadAct` 0 only where the measurement fails cleanly
  (a wire break reported at once). `LibAnalog` in front of it holds the middle one of its last three good filter
  values; with `FiltT` 0 those are the last three raw samples before the fault (the last values before a sensor
  leaves its range are often wild). And with `LibAnalog`'s filter in front (`FiltT` above 0) one wrong FIRST
  reading after a restart is in all three, since the filter starts from its first good value: offline, `FiltT` 2 s,
  TS 0.1 s, the first raw reading 30 % of span high: the start takes 27.1 of the 30 % (Kp 1: the output 2.7 points
  off, and the integral with it). The demo's LT01 -> LIC01 and the pump station's level transmitters (`FiltT` 2 s),
  the compressor station's PT01 (`FiltT` 1 s) have that pairing. Repair in the next library version: the middle one
  of the last three good raw values always in front of the filter (also at `FiltT` 0), and the mean until `FiltT` is
  over after a start; price one call of delay. A caller that lets the controller go at a moment of its own choice
  must wait for three good calls itself; the demo's LIC01 lets go at the end of tracking, which the
  block handles itself (three good values in a row).
- **Delay sums.** A count-up delay (`x := x + zgTS`) below 0 held its alarm or trip back for years (-1E11:
  the H alarm never came); below 0 it is now 0. A large one only means "elapsed", and the delay's own reset
  clears it. A motor's run-hour remainder has 0..2: above 1 it added a second of run time on every call (1E11: ten
  times the real run hours). G23: H after 5.1 s with -1E11 written (before: never); one minute of running counts 59
  s with +-1E11 written (before: 600 s and 0 s).

## Repair: PID warm start, output stuck at 0 (2026-12-26)

`Out` is not retained. After a warm start in Auto the first call built the integral from `Out` = 0, so the output
fell to 0; at zero error nothing moved it again: it **stayed at 0 for good**. The caller's `OpOut` is retained and
follows `Out` outside Man, so the first call after a start now takes `Out := LIMIT(OutLo, OpOut, OutHi)` and Auto
goes on from the last output without a step. Test `libcheck.py` M7: Auto at 40.0 %, warm start (a fresh instance,
the retained values and the caller's in-outs put back): 40.0 % at the first call and 10 s later; the blocks before:
0.0 and 0.0. The same repair in the pump station's and the auto-tuner's `LibPid`. On the controller: the restart
test RST checks it too (within 5 %, not 0: the test's PV input starts again from its initial value): passes on
`DEVLIB_040229`, but there the output was 0.0 % before the restart, so the controller run does not show the
property; `libcheck.py` M7 does.

## Values that are no number (NaN, infinity)

A field bus or an OPC UA client can write a NaN or an infinity into any variable it may write; the REST interface
and the page cannot (`TypeMismatch`). On PLCnext a NaN does not stop the program: it spreads (a filter, an
integral, a total keep it for good) and it passes limit checks, because `>=` and `<=` are TRUE for it (they are
`NOT <`, `NOT >`). With OPC UA visibility "All" the controller publishes the **inside of the blocks** as well,
readable and writable for a user with write rights: `M.fbTA1.zF` (the filter), `M.fbLIC01.zI` (the integral). A
NaN written into `zF` of the blocks as they were made the measurement NaN for good, with `Bad` FALSE (proven on
the virtual controller). What the blocks do now (`guards.py` writes it into each `Code.st` and `Variables.var`,
between markers; run it again after a pin is added):

- **Parameters** (every REAL input and in-out pin but the process signal): a value that is no number (NaN,
  +-infinity, beyond +-1.1E12; strict comparisons only) is replaced by the last good one, kept in a retained copy
  `zg<pin>`, and `ParLim` (Status bit 10) is TRUE for as long as the pin is no number; a spoiled copy falls back to
  the pin's declared default, and every copy starts at that default (a pin that is no number in the very first
  call works with the default, not with 0). Alarm limits a user may park far away to switch an alarm off (analog
  `LimHH`, `LimH`, `LimL`, `LimLL`, PID `DevLim`) take every number up to +-3E38: a limit parked at 1E30 stays. That holds for the pins that carry another block's command too (`SpExt`, `TrkVal`,
  `AutoSpd`, `AutoPos`, `SimVal`, `SimFlow`): a PID in Cas whose `SpExt` is no number holds its set value with
  `ParLim` on, it is not forced; a valve whose `FailPos` is no number from a cold start takes the declared 0 %
  (closed), with `ParLim` on. An input cannot be written inside a block
  on PLCnext ("Assignments to read-only variables"), so the code works with `zg<pin>`; an in-out pin (`OpSp`,
  `OpOut`, `OpPos`, `OpSpd`) gets its number back itself. The caller's variable is the caller's: `MAIN` (`gen.py`)
  guards each parameter variable before the call and puts the last good number back in the same call, after a
  start the configured one.
- **Signals** are never replaced by an old number: a `Raw` that is no number is outside the failure band (`Bad`
  after `BadDly`, the value held); a PID `Pv` that is no number is a bad PV (`BadAct` acts); a totalizer `Flow`
  that is no number is a bad flow (`BadMode`: nothing or `SubstVal` is added, Status bit 1); a drive's `SpdFb`
  that is no number is speed 0 and, with the run command on, a deviation (fault 6 after `SpdDevTime`, also with
  `SpdDevLim` 0), never `AtSpeed`; a valve's `PosFb` that is no number is out of range (fault 2 after 1 s, neither
  `Opened` nor `Closed`, `Pos` 0).
- **Cycle time**: `TS` must also be above 0.0005 s and below 60 s, else its last good number (a `TS` of 0 stops
  every timer, so a broken `Raw` would never become bad; a negative one runs a ramp backwards).
- **Large but valid numbers**: a total gains at most 1E8 units per call (`ParLim`), more than 1000 pulses owed are
  cut before the conversion, `SetHrs` is taken within 0 .. 500000 h, the page's `Kp x 10` within an INT; no
  conversion to DINT / INT can overflow.
- **Memory**: every REAL output the block reads back, every internal and retained REAL, a motor's start ages:
  no number is thrown away in the next call, and so is a totaliser remainder outside its legal range (below 0, or
  1E8 and more; the pulse remainder only below 0: it grows up to `PulseQty`). What starts again from where, and
  what it costs, below. The PID output holds when its calculation overflows.
- **First call after a start (A4b)**: `Raw` out of the band or no number makes `Bad` TRUE in that call, without
  `BadDly`: a device interlocked on `Bad` (here `P01` on `LT01`, a process interlock) gets no run command in that
  call in Man and Auto. Before, `P01` got one in the offline runner, and with a NaN `LT01` was never bad on the
  controller. In Local process interlocks do not count (by design, see the motor): a start that must be refused
  on a bad level in every mode belongs on a safety interlock.
- **What a thrown-away value costs** (every other variable is worked out again in the same call: offline, a NaN
  in each memory variable of the PID, positioning valve, VSD motor and analog block moved no output):
  - analog: the value `Pv` from the filter, the filter from the last value (a held value stays held); both spoiled:
    the filter starts again from the measurement in the same call (a healthy level shows its measurement, not 0;
    `guardcheck.py` G8), a held value is 0 until the signal is good. An alarm or `Bad` delay that was running starts
    again (the alarm comes up to one delay later);
  - PID: the output from the last output (`OpOut`), the integral left to the vote; a copy of the integral from
    a copy that is a number, and only when none is, bumplessly from the output; a spoiled
    set value goes on from the measurement while an `SpRate` ramp runs (then on at `SpRate`), else from the target,
    and the integral starts again bumplessly: neither the set value nor the output jumps (G11); a spoiled last PV of
    the derivative from the PV used last (no effect on the set value); the derivative starts at 0; the deviation
    alarm delay starts again;
  - motor and VSD motor: a feedback, loss, off or speed-deviation timer starts again (that fault comes up to one
    `FbTime` / `FbLoss` / `SpdDevTime` later; before, a NaN there faulted at once); a start age counts as a start
    just now (fewer starts allowed, never more); the fraction of a run second is lost; the speed reference of a
    running drive starts again from its speed (`Spd`, or `SpdFb` when that is spoiled too), within 0 .. `SpdMax`:
    never raised, so a ramp stop or a soft start below `SpdMin` goes on from where it is (G9). The reference has the
    range of its function: outside -1 .. 101 % (a huge number that is still a number, which would freeze a ramp
    stop) it is thrown away the same way;
  - totaliser: less than one unit of the totals, part of one pulse, or the previous total (`TotalPrev` 0);
  - valve: a travel or supervision delay starts again;
  - positioning valve: the position reference (bound -5 .. 105 %) from where the valve is (`Pos`, or `PosFb` when
    that is spoiled too, within -5 .. 105 %), else `FailPos` within 0 .. 100 %, then on at `PosRate` (G10); the simulated position from `Pos`; a deviation or range delay starts again.

Tests: `A4B` (LT01's Raw NaN or 0 mA from the first call of a warm start, test hook `T_RAWBAD`, first-call capture
`FC_LT01_BAD`, `FC_P01_OUT`). `A4C` in three parts: NaN, +inf, -inf, 3E38 into each of the 146 parameters in turn,
(1) into `MAIN`'s variable (hook `T_NANSET`): `MAIN`'s guard puts the last good number back; (2) into the pin in
the call itself, after `MAIN`'s guard, every call (hook `T_PINSET` / `T_PINK`): the block alone, its outputs stay
numbers, `ParLim` is TRUE while the pin is bad and FALSE again after; (3) `LIC01`'s `Kp` pin no number in every
call over a warm start (the hook is retained). `A4N` (a NaN into the signal input of each test device, the drive
running and the totaliser counting, the drive again with `SpdDevLim` 0). `A4D` (`memtest.py`: NaN, +inf, -inf,
3E38 written over OPC UA into the 219 REAL memory variables and the 5 start-age arrays (all 32 ages) of the 15
blocks, with the plant running, a test drive running at 80 %, a fail-open test valve at 60 %, a test motor
stopped in Auto and a test measurement at 75 % with a 60 s filter: the references stay, the motor stays off, the
test measurement stays at 75 % without LL and the tank level `LT01` at its measurement; then `LIC01`'s `Kp` 2.7, its pin no number over a warm
start: the block's retained `zgKp` read back over OPC UA is 2.7; this last part is void in the shipped record, see
"Known fault of the records: A4D's warm start").
`guardcheck.py` (offline, the pump station's ST runner): every copy starts at its pin's default, also with the pin
no number in the first call; analog limits and `DevLim` parked at +-1E30 kept, no alarm, no `ParLim`; the
totaliser at its largest legal gain (just below 1E8 units a call) through both roll-overs, 300 calls: the totals
and the pulses (one per 1E9 units, 29 in 300 calls) follow the sum (the largest right value of every total is about
2.1E9, its bound 1.1E12); and the blocks alone with their memory spoiled: analog `Pv` and `zF` (each and both) at a
steady 75 % (G8), the VSD's `SpdRef` running, in a ramp stop, in a soft start and at 1E10 (G9), the valve's `PosRef`
no number and 1E10 (G10), the PID's `Sp` and `zXOld` during a set value ramp (G11). Each of these checks fails with
its repair taken out.
`A4D` needs the OPC UA server switched on (web management > System
Services > "OPC UA Server"), visibility "All" (`OPCUA_VISIBILITY=all python3 gen.py`), port 4840 open in the
controller's firewall, a user who may write, and `pip install asyncua`; see the head of `memtest.py`. On the
virtual controller the server is off and the firewall drops 4840 by default.

## Not tested, not proven

- **Not covered: a pause loses time from a total and from the run hours.** A pause call counts at most the usual
  step, at least 1 s, and never more than the true time; for a delay that only means late, for a sum of time the rest
  of the gap is lost. Offline (`gaploss.py` G1, record `results/gaploss.txt`): `LibTotal` at 10 units per s, a
  0.1 s task, one call 5 s late: adds 10, true 50; 30 s late: adds 10, true 300; a 1 s task, 10 s late: adds 10,
  true 100; a 2 s task, 9 s late: adds 20, true 90. The run hours of `LibMotor` and `LibMotorVsd` lose the same
  way (a 0.1 s task, 5 s late: 1 s of 5). 1.x counted one `TS` per call whatever the gap and lost more.
- **The second call after a start, late.** No step is measured before it, so it is no pause; 2.0.0 counted the true
  time there, up to 30 s, 2.1.0 counts at most 1 s (section 2.1.0 above). `LibPid` does not integrate it: the
  second call enters the controller bumpless (the integral is taken from the output), so its step never reaches the
  integral, and the output is the same as with that call counted 1 s (`gaploss.py` G2, bench tuning Kp 2, Ti 60, PV
  48 standing, second call 5 s or 30 s late: 50.000, 10 s later 50.660, 300 s later 69.993 on 2.0.0 and on 2.1.0).
  `LibAnalog`'s filter does not take it either: the first calls after a start show the signal as it is, so with
  `FiltT` 2 s and the signal going from 20 to 80 % at a second call 30 s (or 5 s) late, `Pv` is 80.0 from the
  second call on, the same as with that call counted 1 s. The delays and the totals count what the call counts: on
  2.0.0 `LibTotal` at 10 units per s added 50 units (5 s late) or 300 (30 s late) in that call, the run hours of
  `LibMotor` and `LibMotorVsd` 5 or 30 s, and `H` of `LibAnalog` (`DlyHL` 5 s, the value above `LimH` from the
  first call on) came 0.1 s after the second call; on 2.1.0 10 units, 1 s, and `H` 4.1 s after the second call
  (late, never early). Records `secondlate.py`: `results/secondlate-2.0.0.txt` (the sources of 2.0.0) and
  `results/secondlate.txt` (these sources). Until 2027-01-01 this paragraph said the 30 s reach the filter; the
  print line of `gaploss.py` and its record said "filter" too, both corrected in 2.1.0 (`results/gaploss.txt`, these
  sources).
- **Not covered: a task whose calls come late again and again, and two wrong readings behind one gap.** Every late
  call is a pause, and D stands still for two calls behind it with its old value frozen in the output; the third
  call starts D from the middle one of three, and with two of the three wrong that is a wrong value. Its kick then
  fades only in the calls that are not held. Offline (`latecorner.py`, record `results/latecorner.txt`, `LibPid`
  alone, Kp 2, Ti 60, a plant of 60 s, every 4th call 1 s late, the first two readings behind one gap +-30 % of the
  span): the process up to 10.2 % off the clean run at `Td` 10 and 20.3 % at `Td` 30 in a 0.1 s task, 25.4 % and
  38.0 % in a 0.02 s task; with the hold cut out 1.3 % to 2.1 %. The
  A `LibAnalog` in front takes one wrong call, not two in a row; the cover is a task that is not late again and
  again.
- `LibPid` on a loop with a long dead time: D (with its Td/10 filter) is the textbook law, and on such a loop it
  can raise the loop gain at the second and third phase crossing above the first (a reader's calculation: lag 5 s,
  dead time 30 s, Kp 0.4, Ti 25, Td 10: 0.46 at the first crossing, 0.72 and 0.73 at the next two; Td 0: 0.42, then
  falling). A margin read at the first crossing alone shows more than there is. The block gives no warning: on a
  dead time above about a third of the period of oscillation set Td 0 (the tuner of `examples/pidtune` does that).
- A power cycle or a restart of the runtime (no SSH to the virtual controller); what a Write and Start does to
  retained values (after every download seen here the devices came up on their initial values).
- "A feedback already 1 in the first cycle is not a start": in the code (the first cycle takes the feedback as its
  old value); a test cannot hold an input over a restart, the test inputs go back to their initial values.
- The analog block's first cycle with a bad signal after a cold start or a download (A4B is a warm start).
- A NaN written into a block's input pin over OPC UA: `MAIN` writes the pin again in every call; A4C part 2 puts
  the NaN there in the call itself instead.
- Retention of the analog and PID blocks themselves: inside they keep only the last good parameter numbers
  (`zg<pin>`; A4D's read-back after a warm start for `LIC01`'s `Kp` is void, the program was not restarted: see
"Known fault of the records: A4D's warm start"); their operator values are the caller's
  (tested through `MAIN` in `RST`).
- A block called in a task of another interval with the wrong `TS`.
- Two browsers on the page at once (the shared selection); the page on a small screen.
- `Td` together with `Ti` in a closed loop; tuning other than the task's on the demo loop.
- Stage 5, small things seen in the code and judged minor (not changed, not tested): a positioning valve's
  `FirstOut` clears in the cycle the interlock heals in Auto, when `AutoPos` is not the fail position (the same as
  `LibValve`); a `LibValvePos` fault 1 can be reset with the feedback slightly out of range near `FailPos` (fault
  2 then follows after 1 s); a `LibMotorVsd` fault 5 can be reset in Sim with `DrvOk` still 0 (Sim takes the drive
  as healthy; the fault comes back when Sim is left).
- Stage 5 on a real drive: the drive's own ramps must be faster than `RampUp` / `RampDn`, or the speed
  supervision (fault 6) sees the drive's lag; only proven with the feedback written by the tests and in Sim.
- The stage 5 faceplates: no test reads their copies (`Q<letter>_<Pin>`) or their commands.
- A real controller, real I/O, a real drive or positioner: everything ran on the virtual controller with the plant
  model and the blocks' own simulation.
- `LibTotal`: `TotalDay` starts again from 0 at 2000000000 units without a count and without `ParLim` (the grand
  total has `Rolls` for this). Not reached in a test.

## Deviations from the task

1. **Cycle time is passed in the plant**: `TS` comes from the task's interval through the generated program; a
   block cannot read its task's interval. Not writable from a page or REST. With `TS` 0 (2.0.0) a block measures the
   time since its last call with its own timer instead.
2. **Shared faceplate** is one drawing bound to copies of the selected device, not bound relative to an instance
   (the page binds only to program variables). One selection per controller, not per viewer.
3. **Restart**: proven over Stop and warm start only (section "Restart" and "Not tested").
4. **Alarm system**: the program's own list and strip, not the platform's alarm server (IEC 62682 / ISA-18.2
   handling reduced to priorities, ack, suppression; no shelving, no time stamps, no history).
5. **Operator values' retention is the caller's** (in-out pins): the declaration to copy is in the import section.
6. Analog and PID faceplates have no interlocks / maintenance tab (they have no interlocks or counters).
7. (none)
8. No SFC: nothing in this task is a sequence.
9. The task's stretch stage (a variable speed motor, a valve with position feedback, a totaliser) is built as
   stage 5, with pins added beyond the TIA Portal build of the same library (next section).
10. **Trends** are the platform's chart object, 10 minutes, PV / SP / output as blue / dark / orange lines (one
    recording session per device). What it cannot do: its clock labels are 12 hour (AM / PM), its legend prints the
    recorded variables' names (kept short for that: `M.LIC01pv`, `M.LIC01sp`, `M.LIC01out`), and it brings a
    scroll bar.

### Differences to the TIA Portal build of the same library

The same library exists for TIA Portal (S7-1500, SCL) in the `tia-portal-skill` repository, `examples/devlib`;
pin names and `Status` bits are the same where the platform allows, the differences are listed below. For the
three stage 5 types every pin of the TIA build is here under the same name, except TIA's `AckIn` / `AckCtl`
(its HMI alarm acknowledgement; here the program's alarm list does that).

What is the same (so a caller or a faceplate can move from one to the other):

- `LibMotorVsd`: every pin of the motor, plus `AutoSpd` (default 100), `OpSpd`, `SpdMin` / `SpdMax` (20 / 100),
  `RampUp` / `RampDn` (10 %/s, 0 = a step), `SpdFb`, `DrvOk` (1 = healthy, default TRUE: unwired, the block runs
  like `LibMotor` at full speed), outputs `SpdSp`, `SpdRef`, `Spd`. `DrvOk` 0 is fault 5 at once; `SpdMax` below
  `SpdMin` makes both act as `SpdMin`; with `RampStop` at its default (FALSE) a stop drops the run command and
  `SpdRef` together;
  `Status` bits and fault codes 1 to 5 the same; Sim: running feedback 1 s after the command, `Out` held 0.
- `LibValvePos`: `AutoPos`, `PosFb`, `Ilk1`..`Ilk4`, `OpMode`, `OpPos`, `FailPos`, `PosRate`, `DevLim` /
  `DevTime` (10 % / 15 s), `SimLag` (2 s); outputs `PosRef`, `Out`, `Pos`, `Track`, `FirstOut`, `Mode`. Interlock
  or fault to `FailPos` at once, no latch on interlocks, Man waits at the fail position; fault 1 position deviation,
  its reset only once the valve is at its fail position; Sim: a lag on `PosRef`, `Out` held at `FailPos`; `Status`
  bits the same (0 `Pos` above 1 %, 8 more than 1 % from `PosRef`).
- `LibTotal`: `Flow`, `FlowBad`, `Run`, `Cutoff`, `PulseQty` (10), `Sim`, `SimFlow`, `Unit`; outputs `Total`
  (never reset), `TotalDay` (reset by `OpReset`), `FlowAct`, `Pulse` (one cycle per `PulseQty` units, at least one
  cycle off between), `Pulses`. A negative flow or one below `Cutoff` never counts; a bad flow holds; `Status`
  bits the same.

What differs:

- All three: operator pins are in-outs here and retained by the caller (`gen.py` `RETAINED`), inputs with
  retained copies inside the block in TIA. `Unack` is not retained here (as on the four older types); TIA keeps the
  unacknowledged state over a restart. The cycle time is the `TS` input here; TIA measures it (`RUNTIME`).
- `LibMotorVsd`:
  - extra inputs `DrvReady` (default TRUE; FALSE refuses a start, no fault), `RampStop` (default FALSE = as TIA:
    run command and reference drop at once), `SpdDevLim` / `SpdDevTime` with fault 6 speed deviation (TIA does not
    supervise the speed; `SpdDevLim` 0 switches it off here), `AtSpdBand`; extra outputs `RunCmd`, `AtSpeed`,
    `Stopping`, `IlkAct`. In TIA `DrvOk` 0 ("not ready or tripped") is fault 5; here not ready is `DrvReady`.
  - `OpSpd` is limited to `SpdMin`..`SpdMax`, written back, and follows the Auto set value continuously in Auto;
    TIA copies the set value into `OpSpd` when Man or Local is entered while running. Its default is 0 here (acts
    as `SpdMin`; the demo sets 100), 100 in TIA.
  - Reset per fault code: 4 is kept while `OvlOk` is 0, 2 while the feedback is there, 5 while `DrvOk` is 0, the
    others are cleared; TIA clears a fault only with the overload relay and the drive healthy and no feedback.
  - `SpdMax` above 100 and `SpdMin` below 0 are limited with `ParLim` here; TIA limits only `SpdMax` below
    `SpdMin`.
  - Sim: `Spd` is last cycle's `SpdRef` here; TIA gives `SpdRef` while the simulated feedback is on, else 0.
- `LibValvePos`:
  - extra fault 2 (feedback out of range, below -5 % or above 105 % for 1 s); extra outputs `Opened`, `Closed`,
    `Travel` (by `OpenLim` / `CloseLim`), `PosDev`, `IlkAct`; extra input `ResetIn`.
  - `DevLim` 0 = no supervision here; TIA takes at least 0.5 (and shows `ParLim` below it).
  - `OpPos` follows `PosRef` outside Man continuously here; TIA copies it on entering Man.
  - After a restart `PosRef` starts from `FailPos` here, from the measured position in TIA.
  - `OpMode` out of range is written back as 2 here; TIA treats it as Auto without writing it.
  - `FailPos` is retained in TIA; here it is a value from `devices.json`, not set on the faceplate, not retained.
  - Sim lag: one step of `TS / (SimLag + TS)` per cycle here, `1 - EXP(-dt / SimLag)` in TIA.
  - `DevTime` below one cycle acts as one cycle (`ParLim`) here; TIA flags only a negative `DevTime`. `CloseLim`
    at or above `OpenLim` is a `ParLim` here (TIA has neither pin).
  - First-out clears with the next request away from the fail position here; in TIA once `PosRef` is more than
    0.5 % from it.
- `LibTotal`:
  - extra `TimeBase` (TIA: units per second), `BadMode` / `SubstVal` (TIA holds while bad), `Preset` / `Done`,
    `RollOver` / `Rolls`, `TotalUnits` (whole units, exact `DINT`), `TotalPrev`, `ResetIn`, `Adding`, `Subst`.
  - The sums are a `DINT` of whole units plus a `REAL` remainder here, `LREAL` inside the block in TIA (its
    outputs `REAL`): a `REAL` sum alone (about 7 digits) adds 0.04 l to 100000 l with a step of 0.0078, 10 % off,
    and loses smaller amounts.
  - Owed pulses: at most 50 here, the rest dropped (`ParLim`); TIA keeps owing them (`ParLim` above 50).
  - Retained: TIA keeps `Cutoff` and `PulseQty` inside the block; here the caller keeps `Run`, `TimeBase`,
    `Cutoff`, `BadMode`, `SubstVal`, `Preset`, `PulseQty`.
  - A bad input already there in the first cycle is a new alarm here, not in TIA.

## Compile notes

PLCnext Engineer 2026.6: 0 errors; warnings, all the same: "The identifier 'Bad' is ambiguous between the variable
'LibAnalog:Bad' and the enumeration value 'UA_StatusCodeEnum#Bad'. The value of the variable is used." `Bad` is
the task's pin name and the variable is what is meant, so it stays. Proven by this project: `VAR_IN_OUT` of
`BOOL`, `INT`, `REAL` written inside the block; `VAR RETAIN` in a block and in a program; `ARRAY[1..32] OF REAL`
in a block, indexed by a variable; `STRING[8]` input with an initial value; `EXP`, `SQRT`, `TO_DINT`, `TO_REAL`;
`visible` on buttons hiding them and stopping their clicks; the 100 ms task holding its cycle.

Stage 5 (build `DEVLIB_233404`) compiled with 0 errors and added to what is proven: a `DINT` input with an
initial value (`RollOver : DINT := 1000000`), a `DINT` literal of 2000000000 and comparisons with it, `DINT`
division (`zrWhole / zRoll`), `TO_DINT` of a `REAL` made the floor by a correction (`IF TO_REAL(zK) > zrFrac THEN
zK := zK - 1`, right whichever way the tool rounds), `TO_INT`; the pin names `Flow`, `Run`, `Done`, `Preset`,
`Total`, `Subst`, `Stopping`, `AtSpeed`, `OpenLim`, `CloseLim` (the block's `Run` beside the program's global `RUN`
is no clash: the program's copy is `FQ01_Run`). Sizes now: about 1200 `{ EHMI }` variables and 5500 lines of
generated ST in one program (before stage 5: 740 and 3400); about 2200 page objects per overview and 3200 on the
side-by-side page (before: 1400 and 1900).

## Files

`devices.json`, `gen.py`, `guards.py` (the number guards of the blocks), `memtest.py` (test A4D over OPC UA),
`hmi.py`, `src/` (hand written `LibMotor`, `LibValve`, `LibAnalog`, `LibPid`, stage 5
`LibMotorVsd`, `LibValvePos`, `LibTotal`, the plant model `FB_TANK`; each a `Code.st` and a `Variables.var`;
generated `MAIN`), `program.json` (generated), `tests.py`, `results_table.py`, `px.py`, `loopcheck.py`,
`guardcheck.py`, `f32check.py` (offline, slow memories in 32 bit), `results/`
(one JSON per test of the last run of each test, the log of the full run of stages 1 to 4, the kept failing
results), `img/`, `PROMPT.md`.
Records of the version before: a record whose first line says "published as 2.0.0" (and every file named `-2.0.0`)
was made from the sources of 2.0.0, public commit f804de9 (`examples/devlib/src` there). The scripts of this folder
that take a source folder make them again when given that folder; the others (`balance.py`, `commonport.py`
sections of 2.0.0, `unwired.py`, `wrong2s.py` with its 2.0.0 port, `edgeprice.py`, the `ffilt` records) are made
again by the scripts as of that commit, not from this tree.

Build and run: `export PLC_HOST=<controller> PLC_SECRET=<name of the password variable> PXC_URL=https://<controller>`,
then `python3 gen.py`, `../../scripts/pxe.sh build .`, `pxe.sh open DEVLIB.plcnx2`, `pxe.sh write`,
`python3 tests.py all` (or `stage5`, then `RST5`), `python3 results_table.py --write`. Set `DEVLIB_BUILD=<build
name>` for the tests so the table names the build; set `PXE=<path of pxe.sh>` when the tests run from another
folder. The controller's address is in `devices.json`
(`controller`): `192.168.1.10` there is the controller's factory default, to be replaced by your own; `PLC_HOST`,
when set, takes its place.
