---
name: plcnext-engineer
description: Program Phoenix Contact PLCnext controllers (AXC F 2152 and relatives) through PLCnext Engineer without hand clicking - write IEC 61131-3 Structured Text as plain files, generate the project file, open and compile it in the real tool, write it to the controller, build an eHMI operator page with live values, buttons and library symbols, and check the result. Use whenever the task is to build, change, download or inspect a PLCnext Engineer project (`.plcnx2`), to make an HMI page for a PLCnext controller, or when the user mentions PLCnext, PLCnext Engineer, AXC F, Axioline, eHMI or Phoenix Contact PLC programming.
---

# PLCnext Engineer, scripted

PLCnext Engineer has no command line and no free scripting interface. This skill works around that in two halves:

1. **Files.** A project file (`.plcnx2`) is a zip with the code as plain text inside. `scripts/pxproj.py` builds a
   complete project from Structured Text sources and a Python description of the operator page, on top of an
   empty *base project* that the tool itself made for the controller type and firmware.
2. **The tool.** `scripts/pxe.sh` opens that file in the real PLCnext Engineer, reads the compiler's errors, and
   presses Connect and Write and Start. Controls are found by UI Automation id, not by screen position.

Undocumented behaviour of one tool version (PLCnext Engineer 2026.6, build 9.4.230). On another version prove
each step again. `reference/findings.md` records what was proven and what was only tried; read it before changing
how anything is built.

## First use

**Where the scripts run.** `scripts/vm.sh` reaches the Windows machine that runs Engineer, by one of two
transports: `local` (the default in Git Bash on Windows: the scripts run on the Engineer machine itself and start
PowerShell directly; needs Git for Windows and Python 3 there) or `proxmox` (the scripts run elsewhere and the
Engineer machine is a Windows VM on a Proxmox host, reached through the qemu guest agent; set `PXE_TRANSPORT=proxmox`,
`PLCVM_NODE`, `PLCVM_NODE_IP`, `PLCVM_ID`, `PLCVM_USER`). Settings come from the environment or from
`~/.plcnext-engineer/config` (`NAME=value` lines; all of them described in `scripts/config.sh`), among them
`PLC_HOST`, the controller's address (default 192.168.1.10).

Run `scripts/pxe.sh check` before anything else, and again whenever something basic fails. One line per
requirement; it tells what is missing. Ask the user only for what needs their hands: installing Engineer, its
licence, the transport settings, the controller's password, a base project for a new controller type or firmware
(`reference/findings.md`, "Base project").

**Passwords.** The default way: the user types the controller's user and password into Engineer's own login
dialog once, at the first Connect, with "Remember credentials"; never into the chat. Scripts that need the
password themselves (`plc-ssh.sh` and what uses it: `plc-mqtt.sh`, `plc-opcua-client.sh`; `pxe-login.sh`) read
it from the environment variable named in `PLC_SECRET` (default `PLC_PASSWORD`), set by the user in their own
shell, or through their secret manager when `PLC_SECRET_RUN` names its runner (e.g. `"op run --"`). It travels
on stdin only: never printed, never in a command line, never on disk. Never ask for the value, never print it.

When the password is available that way, `scripts/pxe-login.sh [user]` can fill Engineer's login instead of the
user: press Connect so the dialog shows, then run it. It passes the password to the dialog through a named pipe,
ticks "Remember credentials" and presses OK.

Tell the user once: **hands off the keyboard and mouse of the machine that runs Engineer while a command runs.**

Never write to a controller the user has not named for this work, and never reset one, on your own.

## The loop

```bash
P=scripts/pxe.sh
$P check                      # Engineer machine / Engineer / controller reachable, base projects
$P build <program dir>        # sources -> <program dir>/<name>.plcnx2        (seconds, no tool needed)
$P open <program dir>/<name>.plcnx2    # opens in Engineer under a fresh name; prints "N errors, M warnings"   (1-2.5 min)
$P errors                     # the compiler's messages: run it when errors OR warnings are not 0
$P write                      # connect, Write and Start, wait until the controller runs this project       (2-6 min)
$P state                      # connected / project on the controller / memory / CPU load
$P read M.TE1 M.TV1 M.ALARM   # current values straight from the controller, 3 s, no screen needed
$P wait M.TE1 57 59 300       # block until M.TE1 is inside 57..59, at most 300 s (BOOL: wait M.ALARM 1 1)
$P set M.SQ_CMD=1 M.SIM=true  # write variables over REST ({ EHMI }), as a page button does; no session needed
$P hmi out.png                # the operator page in a browser window over Engineer, screenshot. Read the PNG.
$P mqtt 6                     # what the broker receives in 6 s, "topic payload" lines (section MQTT below)
$P tap 1150 622 [x y ...]     # click on the operator page at PAGE coordinates (the ones in hmi.py); several pairs = several clicks
$P show M                     # Engineer in front, debug mode on, program instance M open with live values in the code
$P shot out.png               # screenshot of the whole desktop. Read the PNG.
```

- One command at a time, in the foreground. Give the shell call a timeout of **at least 420 s** for `write` and
  240 s for `open`; the others finish within 30 s. One `wait` per call, of at most 150 s; wait again if needed.
  If your harness moves a long call to the background, wait for its result: never start another command against
  the Engineer machine while one runs.
- Proxmox transport only, go by the message (a script of your own may exit with the same codes):
  - `MAY HAVE STARTED: the Engineer machine does not answer` (121): the guest agent was quiet for a minute (the
    machine is off, starting, hung or under load); nothing is wrong with the project or the controller. The first
    request may have started the command before the agent went quiet, and a new call would run it a second time.
    Wait two minutes, then look at the state it was meant to change (a file, a window, `errors`, `vm.sh shot`), and
    send it again only if it did not happen. If the machine still does not answer, tell the user and do not go on.
    The same `MAY HAVE STARTED` (121) comes when the connection to the Proxmox host broke during the call or the
    answer could not be read: look before you send it again, the same way. `guest exec failed, nothing was
    started` (1) means the host refused the call (the VM is not running or does not exist): nothing ran.
  - `ALREADY STARTED` (126), `TIMEOUT` (124; from `ui`: `TIMEOUT (still running in the desktop session ...)`),
    `WRONG ANSWER` (125): the command may be running or have run, and its output is lost. Never send it again
    blindly: look first at the state it was meant to change (a file, a window, `errors`), wait for a running one
    to end, then go on. `WRONG ANSWER` with a PowerShell parser error after it: the script never ran; fix it.
  - `BUSY` (125): this call started nothing; the previous `ui` script still runs. Look at the screen (`vm.sh
    shot`); if it hangs, `vm.sh stopui` ends it in the middle of its work (programs it started stay open).
    Not `Stop-ScheduledTask`: that frees `ui` but leaves the script running, and it can still click.
  - `the token file could not be written, nothing was run` (125): nothing ran; see the reason after it.
- A warning counts: `0 errors, 2 warnings` has meant two buttons that do nothing. Read `errors` and fix.
- `write: cannot connect` with "Connection failed, no response from the controller" in the Online Log while
  `check` says the controller answers: the project points at another address. Look at `target.ip` in
  `program.json` first (a generator run without `PLC_HOST` wrote the default one); build and open again.
- A full turn (build, open, write, look) costs about 5 minutes, nearly all of it `open` and `write`. So get as
  much right as you can before each `write`: read your own sources again, and lay the page out on paper.
- Fix errors in the sources and build again: never edit the project in the tool, the next build overwrites it.
- `open` always makes a new file name, so the project name on the controller tells you which build is running.
  It goes offline first (a connected Engineer ignores File > Open) and says `open: FAILED` when the new project did
  not come up.
- Use `wait` to let a loop settle or a reaction arrive, `read` to check values; never poll with screenshots or
  sleep loops. Take screenshots only for what must be seen.
- `write`, `open`, `state` and `show` bring Engineer to the front and close the browser. Run `hmi` again
  afterwards if the operator page is to stay on the screen. `read`, `wait`, `tap` and `shot` disturb nothing.
- Every verb costs 8-10 s of overhead on top of its own work. Do not chain two `wait`s, or a `wait` after
  several other verbs, in one shell call (a `read` right after a `wait` is fine).
- Red entries in Engineer's Online Log after a good `write` (`Connection lost`, `MSG_ONL0156 An error occurred
  while writing ...`) are the controller restarting its runtime. `write: ok` and the project name are what count.

## A program directory

```
<dir>/program.json
<dir>/src/<POU>/Variables.var      declarations, IEC text
<dir>/src/<POU>/Code.st            body, IEC Structured Text
<dir>/src/<POU>/Code.ld.py         instead of Code.st: body as ladder / function block diagram (pxld.py)
<dir>/hmi.py                       optional: pages() -> [pxhmi.Page]
```

`program.json`:

```json
{
  "name": "MYPROJ",
  "base": "AXCF2152-2025.6",
  "pous": [{"name": "FB_FILTER", "kind": "FunctionBlock"}, {"name": "MAIN", "kind": "Program"}],
  "tasks": [{"name": "Cyclic100", "interval_ms": 100, "instances": [{"name": "M", "program": "MAIN"}]}],
  "target": {"ip": "192.168.1.10"},
  "hmi": "hmi.py",
  "hmi_server": {"login": false, "rest": true}
}
```

- `base`: name of a base project in the work folder (`pxe.sh check` lists them). It fixes controller type and
  firmware; the controller refuses a project made for another firmware.
- `pous`: list every POU, a type before the POUs that use it. `kind`: `FunctionBlock`, `Function` or `Program`.
- `tasks`: cyclic tasks and the program instances they run. The instance name is what the HMI refers to.
- `target`: where the Cockpit connects. `{"simulation": true}` runs without a controller on Engineer's own
  simulation (free for the AXC F 1152, base `AXCF1152-2026.0`): slower to start and with its own names and
  address, see `reference/findings.md`, "Simulation", before using it. `"station": "plc-b"` beside `ip` sets the
  project's Profinet "Name of station" of the controller (lower case, digits, `-`); it labels the PLANT node but
  does not name the device on the network (section "Profinet between controllers").
- `hmi_server.login: false` switches the operator page's login off. Bench use only; say so to the user.
- `links` (optional): connects ports of two program instances, `{"F.T_IN": "M.T_OUT"}` (an `InputPort` of one: an
  `OutputPort` of the other). How a second program sits beside an existing one; proven both ways, REAL and BOOL.
- `modbus_tcp` (optional): the remote Modbus TCP server and the registers to read, `{"ip": "192.168.1.50",
  "unit": 1, "port": 502, "registers": [{"name": "VALUE_HI", "fc": 4, "address": 0}]}`. Needs a base project
  with the client (`reference/modbus-tcp.md`). `io` links ports to process data (section "I/O modules and ports").
- `opcua` (optional): `{"visibility": "marked"}` makes the controller's OPC UA server show the variables flagged
  `{ OPC }`. Every base comes with "none": without this the flag shows nothing (`reference/opcua.md`).
- `datalogger` (optional): DataLogger sessions (TSDB) that record ports for trend charts on the page,
  `[{"name": "Speed", "sampling_ms": 1000, "variables": ["M.TR_SPEED_ACT"]}]`. Ports only (`{ OutputPort }` copies
  of the page's values). Write and Start starts them. `reference/hmi-trends.md`.
- `opcua_client` (optional): connections of the firmware's OPC UA client to other servers and the variables it
  copies (`connections`, `groups` of type `Subscribe` / `Write`, `trust_all`). Section "OPC UA between
  controllers".

### Structured Text, as this tool takes it

`Variables.var` holds only declarations, `Code.st` only the body (no `PROGRAM` / `END_PROGRAM` lines):

```
VAR_INPUT
    X   : REAL;          (* comment *)
    TAU : REAL := 10.0;
END_VAR
VAR_OUTPUT
    Y : REAL;
END_VAR
VAR
    xInit : BOOL;
    fbLag : FB_FILTER;   (* instance of another POU of this project *)
END_VAR
```

- One variable per line, `NAME : TYPE [:= init] [{ flags }];  (* comment *)`. The generator adds the ids the
  tool wants.
- Flags: `{ EHMI }` makes a variable visible to the operator page, `{ OPC }` to OPC UA; `{ EHMI, OPC }` both.
  Only program variables of an instantiated program can be shown; flag every one the page uses.
- Proven to compile: `REAL`, `BOOL`, `INT`; plain literals (`0.5`, `-5.0`, `TRUE`, `2`), also as initial values;
  `IF / ELSIF / ELSE / END_IF`; `AND`, `OR`, `NOT`, comparisons (`<`, `<=`, `>`, `>=`, `=`, also against negative
  literals); `ABS`; expressions as arguments of a call; initial values on a block's own `VAR` and `VAR_OUTPUT`; function block calls
  `fb(IN := x, T := y);` and `fb.OUT`; BOOL from an expression (`X := (A < -45.0) OR (A > 50.0);`), brackets,
  division; statements over several lines; `(* comments *)`; blank lines and
  comment-only lines inside `VAR` blocks.
- Proven on the controller (`examples/mqtt-subscribe`): `UDINT`, `DINT`, `BYTE`, `WORD`, `DWORD` and typed
  literals (`BYTE#16#22`, `DWORD#16#FF`); `ARRAY[0..n] OF BYTE` declared inline, as `VAR`, `VAR_OUTPUT` and
  `VAR_IN_OUT`; `STRING` and `STRING[120]`; `LEN`, `MID`, `FIND`; `WHILE`, `FOR`, `CASE`; `TO_BYTE`, `TO_INT`,
  `TO_DINT`, `TO_UDINT`, `TO_REAL`, `TO_DWORD`, `SHL`, `SHR`, `AND` on bit strings; the output array of one block
  passed to the `VAR_IN_OUT` of another (`JT(BUF := MQ.PAYLOAD, ...)`, no copy).
- Proven on the controller (`examples/pumpstn`, 0 errors at the first build): function blocks inside function
  blocks (library blocks as `VAR` instances of another block, outputs read as `zVsd.RunCmd`); an instance called
  only inside an `IF` branch (`IF Vsd THEN zVsd(...); ELSE zMot(...); END_IF;`) keeps its state while not called;
  arrays of `BOOL`, `INT`, `DINT`, `REAL` in `VAR` (`ARRAY[1..105] OF BOOL` in a program) and of `BOOL`, `DINT`,
  `REAL` in a block's `VAR RETAIN` (retention of the BOOL and DINT arrays over a restart not tested); `WHILE` in a
  block; `MIN` / `MAX` on `INT` and nested on `REAL` (`MIN(100.0, MAX(NMin, PidOut))`); `TO_REAL` of an `INT`; the
  `DINT` literal 2147483647; one-line `IF x THEN y; END_IF;`; `CASE` on an `INT` with a statement on the label's
  line (`0:  PwrCond := 1;`). Pin names `State`, `Mode`, `Busy`, `Ready`, `Force`, `Storm`, `Hold`, `Flush`,
  `Phase`, `Slope`, `Head`, `Supply`, `Lead` compile. Size: 2151 `{ EHMI }` variables and about 3700 lines of
  generated ST in one program.
- A string literal must not contain a backslash, and `$` starts an escape ("String literal contains Invalid
  escape characters"). No direct character-to-byte conversion was found: look the character up with `FIND` in a
  table string (`reference/mqtt-subscribe.md`, "Characters"). No bit cast between DWORD and REAL either
  (`FB_IEEE`).
- System variables of the firmware are declared `VAR_EXTERNAL` in the program and used like any variable
  (**proven** with the Profinet device's `PND_S1_INPUTS : PND_IO_512;`, a 512 byte array indexed `[0]..[511]`,
  and `PND_S1_VALID_DATA_CYCLE : BOOL;`, `reference/profinet.md`). A system variable declared in `VAR` instead
  is a new, empty variable of the same name: no error, no warning, it reads 0 (`RTC` in `VAR` gave a log stamped
  00.00 00:00 until it moved to `VAR_EXTERNAL`, `examples/pidtune`).
- Not tried in ST: `TIME` and the standard timers (`TON`; proven in a diagram), structs. If you need them, write
  a small test POU first and read the errors. Timers can be avoided by counting seconds with the cycle time
  (`acc := acc + TS;`).
- **`AND` / `OR` do not short-circuit**: `IF j > 0 AND a[j] > x` indexes `a[0]` and the task halts at run time
  (0 errors at compile; FAIL lamp, values frozen; the cause is in Cockpit > Notifications, `reference/findings.md`,
  "Energy management"). Index only inside the IF.
- Names are not case sensitive: a local `rT` clashes with an input `RT`. Retained variables go in their own section `VAR RETAIN ... END_VAR`
  (`{ Retain }` is not a pragma; proven over Stop and warm start, `reference/findings.md`, "A device library"); `DINT` arithmetic, `LN`, `EXP`, `SQRT`, `CASE ... ELSE` and `RTC.YEAR / MONTH / DAY` are proven
  (`reference/findings.md`, "Two programs in one project").
- **NaN**: `>=` and `<=` are TRUE for a NaN (evaluated as NOT < / NOT >), the program does not stop and the NaN
  spreads. Check a REAL from outside with strict comparisons, `(x > -1.1E12) AND (x < 1.1E12)`
  (`reference/findings.md`, "NaN, warm start"). OPC UA visibility "All" makes the inside of function blocks
  writable (a NaN into a filter's memory): guard block memory too; an input pin cannot be written inside a block,
  guard a copy (`examples/devlib/guards.py`; findings, "Block memory over OPC UA"). Keep-the-last-good-number is
  for settings only: a measurement or feedback that is no number must make the device bad or faulted, never be
  replaced quietly; a replaced setting shows (`ParLim`). Limit a REAL before `TO_DINT` / `TO_INT`, and a cycle time
  `TS` to above 0. Check every bound of a memory guard against the largest legitimate value of its variable, start
  a thrown-away reference again from the feedback (never 0), and test a block's guard with the bad value put where
  only the block can catch it: a guard in the caller hides it.
- Avoid IEC keywords and type names as variable names: `DT`, `T`, `EN`, `ENO`, `IN`, `TIME`, `DATE`
  (`Out` as an output pin is proven to compile). A
  variable named like a function or POU (`NEG`, `RS`) gives a warning; one named `LEN` clashes with `LEN`. A
  program instance named `D` is refused ("Invalid program instance name"); `DRV` works.
- **A pin named like a standard function or a firmware enumeration value compiles with a warning only**: `Sel`
  gave "The variable 'SEL' was named like a program organization unit that does already exist", `Abort`
  "identifier 'Abort' is ambiguous ... enumeration value" (`examples/pidtune` renamed them `Drive`, `Cancel`).
  Avoid `SEL`, `MUX`, `MAX`, `MIN`, `LIMIT`, `MOVE`, `Abort` as names; read the warnings `open` prints every time.
- `%%ENV:NAME%%` anywhere in a source is replaced at build time with the environment variable `NAME` (the build
  stops when it is not set): for a password the program itself needs, such as a database client's. Build
  through the secret manager's runner; the built `.plcnx2` then holds the value, so never commit or share it.
  Never pass a secret through a page variable: with login off, REST reads it back.
- A program does not know its cycle time. Keep it in one variable (`TS : REAL := 0.1;` for a 100 ms task) and
  pass it to the blocks that integrate or delay.
- **Time-warp for tests of hours and days: sub-step, do not scale.** One scaled `TS` makes a call 60 s of model
  time at x600, far too coarse for a wet well that fills in minutes or a 10 s on-delay. Every block that times
  anything takes `TS : REAL` (model seconds per call) and counts with it; nothing reads a clock. The program calls
  the plant model and every block `NSUB` times per task cycle with the same small `TS`:
  `NSUB := (WARP + 9) / 10; DTS := 0.1 * TO_REAL(WARP) / TO_REAL(NSUB);` then
  `FOR iSub := 1 TO NSUB DO ... fb(..., TS := DTS); ... END_FOR;` (100 ms task: at most 1 s per call at any `WARP`
  1..600). Keep a model clock (whole seconds in a `DINT` plus a fraction, a one-call midnight pulse, a settable
  clock) inside the same loop. Write each block so it is right for `TS` 0.1..1.0 s and for several calls per task
  cycle. Proven at x600 (`examples/pumpstn`: 27 block instances in one 100 ms task, 60 sub-steps of 1.0 s per
  cycle, 18060 model seconds in 30 s of wall time). The tests ran at x1..x10 and at multiples of 10 only; between
  them the step was read back (x15: 2 calls of 0.75 s), no test ran there. A plain `WARP / 10` would give 1.5 s
  per call at x15: round up. Sub-step the plant model, the controller and anything that measures them together:
  a PID auto-tuner run at x10 this way gave the x1 result to 3 digits on its plain loops, within 3 % where noise or guard timing count (`examples/pidtune`, 0.1 s steps, at most
  50 per cycle); a warp that only scales `TS` changes the measured period and so the tuning.
- With no I/O modules, put a plant model in a function block and feed the controller from it (`SIM` switch).
- **No long expressions**: one assignment summing 50 `SEL(x, 0, 1)` compiled with 0 errors at `open` and then
  failed `write` at native code generation (`E1001 ... critical internal error`, `CILC0001`, only in `pxe.sh
  errors`). Count with one `IF x THEN n := n + 1; END_IF;` per term. After any failed `write`, read `pxe.sh errors`.
- **Run the logic offline before the first build** when the program carries its own plant model:
  `examples/yard/offline/stsim.py` runs the program's own ST (no short-circuit, bounds, overflow, case clashes as on
  the controller); the tests run against it unchanged. It proves the logic, not the tool (`reference/findings.md`,
  "Housing yard"). For it, an array a block fills is a `VAR_IN_OUT` owned by the program (it cannot index
  `fb.PE[i]` from outside), and a comment inside a declaration block stays on one line.
  Offline one call is often a whole second: a stimulus shorter than a supervision time plus one call (a 3 s dip
  against a 3 s feedback-loss time) passes there and trips on the controller; make it longer than the supervision.
  A test of old blocks: `PUMPSTN_SRC=<copy>` style, the same tests on a copy of the published sources.
- **A slow memory in REAL stops short**: `Y := Y + (X - Y) * TS / TAU` or an integral `I := I + Kp * TS / Ti * e`
  stops moving once the step is below half a unit of the last place of a 32-bit REAL (TAU 900 s: 0.004 units short
  at a 100 ms cycle, 0.86 at 1 ms). Keep such a memory in an `LREAL` (`TO_LREAL` / `TO_REAL` at its edges; the two
  do not mix without them) and test it with `STSIM_F32=1` (`examples/devlib/f32check.py`, `examples/dh-ex2/lagcheck.py`).
  A time sum `T := T + TS` is the same: exact to 0.1 % up to 600 s at cycles from 1 ms; above that it runs off
  (3600 s at 3671.5 s with 1 ms), from 16 384 s at 1 ms it runs twice as fast and from 32 768 s it stands still. An
  age or since-time gets an upper stop or an LREAL (a start age that stands still never frees a start).
  LREAL memories in the device library's blocks are built and run on the controller (its whole suite passes).
- **Read a client-writable value once per call**: a value checked in place (`IF x > hi THEN x := hi`) and read again
  later in the same call is open to a write that lands in between: an in-out set value, a page command read in
  several `IF`s and then cleared, `WARP` clamped and then used, a loop bound on the page. Copy it at the start, check
  and use the copy; write an in-out back only when the block changed it and the pin still holds the value read
  (`IF (z <> zIn) AND (x = zIn) THEN x := z`), so a write made meanwhile stays for the next call. Hand blocks the
  time step as a number, never a variable a client can write (OPC UA visibility "all" exposes every variable).
  Checks by reading: `examples/devlib/midcheck.py`, `guardcheck.py` M2, `pumpstn/offline/midcheck.py`. A write
  does land inside a cycle on PLCnext: over OPC UA 2 to 60 of about 123 calls took a write between their first and
  their last read, the more the longer the call (REST: none); `examples/devlib/midtest.py`, test A6M.
- **Device library lessons** (`examples/devlib/libcheck.py`, any `src`): a "no start yet" age (1E6) must never count
  inside a start window, however long the window; starts in simulation stay out of the start history; a negative
  `Kp` shows `ParLim` and the anti-windup tests the sign of `Kp * e`, not of `e`.
- **An output another block reads in the next call is a writable input**: a client may write it between two calls
  (pump power 3E38 into a total, an alarm priority into an INT). Guard it where it is read, as a set value.
- **Supply and drives, from the pump station rows (`examples/pumpstn`, "Rows R1..R16")**: a drive that loses
  "ready" with the voltage is no fault (stop without a latch, a fault only 15 s after the supply is back); two or
  more pumps that lose feedback together are a dip, not drive faults; a feedback without current holds no place on
  a generator; little current at the high float is a shut main, not a dry run.

### I/O modules and ports

Hardware modules come with the base project: add the module in Engineer once (PLANT > Axioline F > Device List,
type its name), set its parameters, save, `pxproj.py --strip` it to a base of its own (`reference/findings.md`,
"I/O modules"). The program reaches the module's process data through ports:

```
VAR
    STAT_L : BYTE { InputPort, EHMI };      (* from the module *)
    CTRL_H : BYTE { OutputPort, EHMI };     (* to the module *)
END_VAR
```

and `program.json` says which port goes where: `"io": {"M.STAT_L": "Status Word Low Byte", "M.CTRL_H": "Control
Word High Byte"}` (instance.variable: name of the process data item as the module's Data List shows it). Types
must fit (8 bit item: BYTE, 16 bit: WORD). When several Profinet devices have items of the same name (every
device's DAP has `PN_AR_VALID`, `PN_NO_DIAG`, `PN_APPL_RUN`), put the device's name of station in front:
`"M.B_AR_VALID": "plc-b/PN_AR_VALID"`, `"M.X_AR_VALID": "xc216/PN_AR_VALID"`. A plain name takes the first match
(the build warns when it is ambiguous); text before a `/` that is no station name stays part of the item's name.
Worked examples: `examples/rs-uni-modbus`, `examples/modbus-rtu-room-sensor`
(proven on the controller). The D lamp in the Cockpit is green when the module on the
rail matches the project.

### Modbus RTU devices

A serial module (AXL F RS UNI 1H) makes the controller a Modbus RTU master. Read `reference/modbus-rtu.md`
first: wiring, the base project with the module, the probe (`examples/rs-uni-modbus`: find address, register
base and word order of an unknown device from a page), the exchange with the module, frames, and how a value
with two writers (page and device) is kept. Complete device with page: `examples/modbus-rtu-room-sensor`.

### Modbus TCP devices

The firmware has its own Modbus TCP client: configured in the project, nothing to program. Read
`reference/modbus-tcp.md` first: the base project with the client and one server (made once by hand), the service
switch on the controller, the status items. Then `program.json` gets `modbus_tcp` (server address, unit, registers)
and `io` links one WORD port per register (`"M.VALUE_HI": "VALUE_HI_input"`) and the status items (`"M.MB_STATE":
"STATE"`, UDINT). Reading function 3 / 4 only. Floats: two registers into `FB_IEEE`. Example:
`examples/modbus-tcp-read`. At most 32 registers per server (example at the limit: `examples/spot-price/modbus`).

### Virtual controller (VPLCNEXT CONTROL)

The controller as a container on a Linux host. Read `reference/virtual-control.md` first: host and install, the
licence server (must be physical hardware) and activation by files, the base project from Engineer's "Virtual
Control" templates, and the operator page service that is off by default (page 503, no REST) until switched on.
After that the same `program.json` and `pxe.sh` steps as for a device.

### OPC UA between controllers

Every controller runs an OPC UA server (port 4840); the firmware also has a configured OPC UA client that copies
variables to and from another server. Nothing to program: no client function blocks exist. Read
`reference/opcua.md` first. In short:

- Server (A): flag the variables `{ OPC }` and set `"opcua": {"visibility": "marked"}`. Add a user for the
  client in A's web interface (Security > User Authentication, role DataChanger): no anonymous access.
- Client (B): switch the service "OPC UA Client" on (web interface > System Services), then `opcua_client` in
  `program.json`: groups `Subscribe` (A -> local variable) and `Write` (local -> A), `"M.A_TEMP": "M.TEMP"`.
  Any program variable of B, no port; REAL, BOOL, INT, DINT.
- The password stands in clear in the client's configuration. Prefer `password_secret` (the name of an
  environment variable, read as in "Passwords"): the connection stays out of the project and
  `PLC_HOST=<client> scripts/plc-opcua-client.sh <program dir>` puts it on the controller after the write.
- `"trust_all": true` lets B take A's certificate; bench only, say so.
- Without the vendor's client licence the client runs 4 hours from the start of B's runtime. A Write and Start
  does not start them again; only `sudo systemctl restart plcnext` (or a reboot) does. Tell the user.
- Check in B's `Arp.log`: `ConnectFinished - Connected to server endpoint`. The program sees no link state: when
  the trial ends the mapped variables simply keep their last values on both sides. Send a counting value across
  and watch it move. Example: `examples/opcua-pair`.

### Profinet between controllers

A controller (A) exchanges up to 512 bytes each way with another PLCnext controller (B) that acts as a Profinet
device, in real time beside the other Ethernet traffic. Read `reference/profinet.md` first. In short:

- Device (B): no hardware entry. The program declares the system variables `PND_S1_OUTPUTS`, `PND_S1_INPUTS`
  (`PND_IO_512`) and `PND_S1_VALID_DATA_CYCLE` (BOOL) as `VAR_EXTERNAL` and reads / writes the bytes.
  `"target": {"ip": ..., "station": "plc-b"}`.
- Controller (A): B as a device in PLANT > Profinet (type "AXC F 2152 Rev. >= 2/V21.0.0", module "IO 512", IP
  address, name of station, reduction ratio 16 or more against warning PNIO0112), made once by hand and kept as
  a base project. Ports `PN_IN : PND_IO_512 { InputPort }`, `PN_OUT : PND_IO_512 { OutputPort }`, `"io":
  {"M.PN_IN": "DI4096", "M.PN_OUT": "DQ4096"}`.
- **B's name on the network is set by hand**, once per device: A's project connected, PLANT > Profinet > Online
  Devices, scan, pick B by its MAC address in "Name of station (Online)". `target.station` does not do it. Until
  then A's BF-C lamp is red and nothing moves. Not scripted: ask the user to do it.
- A sets B's IP address from its project at the start: give A's project B's own address.
- Bytes arrive in the order sent; pack wider values yourself (high byte first in the example). Check with
  `PND_S1_VALID_DATA_CYCLE` on B and a counter that B sends back to A. Example: `examples/profinet-pair`.
- **Link state on A**: each device's `PN_AR_VALID` through an `InputPort` (`"plc-b/PN_AR_VALID"`). Take the link
  from it, not from the data: the input bytes fall to 0 when the AR goes, so bits like "safety chain OK" read as
  open before a heartbeat times out. Diagnosis of a device: `RDREC` of record 0xE00C, ring state of an MRP
  manager: `RDREC` of its ring ports' 0x802A (`reference/profinet.md`, "Diagnosis on the controller").
- **MRP ring** (a managed switch as MRP manager, A and B as clients): set in A's project, by hand, in the base
  (switch from its GSDML, role Manager, ring ports; B's role Client is the default; A has no setting). Give the
  unused instances MRP 2..4 domain UUIDs of their own, or the switch refuses the parameters (F lamp red). Cable a
  line first, close the ring last. `reference/profinet.md`, "MRP ring redundancy"; example with a Network page,
  ring state, device diagnosis and a third-party p-net device: `examples/profinet-mrp-ring`.

### MQTT in

The firmware's MQTT client only publishes. To receive, `FB_MQTT_SUB` (a small MQTT 3.1.1 client on the socket
blocks of the "PLCnext Controller" library) and `FB_JSON_NUM` (one number from a JSON payload) go into the
program: copy them from `examples/mqtt-subscribe/src/`. A complete use (electricity spot prices from a bridge on
another machine: area, hourly or 15 minute prices, cheapest consecutive hours, bar graph):
`examples/spot-price`. Plain TCP, no login, one topic, QoS 0, reconnects by
itself. Read `reference/mqtt-subscribe.md` first: pins, states, error codes, the characters a topic may hold
(no `#`, no space), a ChirpStack uplink as example.

### Step sequences

SFC needs a licence of its own (`LIC001 No license for SFC found`; without it the editor does not open) and
`pxproj.py` does not generate it. Write the sequence in ST: one INT for the step, per step a list of requirements
walked one by one, a settle time, a supervision time, an alarm held until Reset or Continue, Manual Next / Go to
below the forced stop, outputs computed from step and interlocks after the sequence. Read
`reference/sequence-st.md` first. Worked example with a drive simulator over Profinet, pages and a test script of
41 checks: `examples/pump-sequence` (proven on two controllers). A whole unit built this way (air handling unit:
device modules with Off / Manual / Auto, step chain, staged PI sequence with bumpless hand-over, protection chain
in ladder, alarm list, plant model, device panels on the page): `examples/ahu01`. Many instances of one
function block type generated from a list, a second program linked to the first by ports, a floor plan page with
one shared panel and a trend drawn by the page itself: `examples/confroom`. Reusable device blocks (motor, valve,
analog, PID, speed-controlled motor, positioning valve, totaliser) with retained state, one faceplate per type bound to the selected device, and tests that count
cycles inside the controller: `examples/devlib`. Two rules from it: a "stage
below at 100 %" stage-up timer must count only while that stage itself controls (a higher stage holds it at
100 %), and a controller output into a strongly curved actuator (a heat recovery rotor's speed) should be the
wanted effect, with the speed from the inverse curve. A unit type instantiated per station with its plant model,
step chains in ST (anti-ragging, supply restore, pump-down), a time-warp to x600 by sub-stepping, telemetry
between stations with stale data, one faceplate for nine pumps and 17 scripted tests: `examples/pumpstn`.
Machines chosen by demand from a generated selection table (one trim machine, fixed ones as base load, make-before-
break, rotation, set-back, power return), a second plant copy as energy baseline, leak and hall tests, 19 scripted
tests: `examples/compair`; read `reference/findings.md`, "Compressed air station", before writing any selection on a
demand (hysteresis, dead zones, near-duplicate rows).
Twelve EV chargers of one type with per-phase load management (water-fill in a block that takes arrays by
`VAR_IN_OUT`), a peak limit with a shedding ladder as a step chain, spot price from a bridge, an EV scheduler, PV
surplus, metering with roll-over and meter replacement, four pages, 16 scripted tests: `examples/energy-ev`.
A housing company's yard (24 car heating outlets of one type with a feeder group limit and rotation, snow melting,
lighting on an astronomical clock, garage, booked sauna and laundry, a site budget ladder; a model clock with a
date and summer time, x600; three pages and one outlet pop-up; 16 tests that also run offline): `examples/yard`.
A relay PID auto-tuner (Åström-Hägglund: Check, Settle, Relay, Result; guards, abort reasons, the operator
applies or discards the proposal, Undo; one shared pop-up with the test's trend; 15 of 15 tests (T1..T14 and T13a) offline and on a virtual
controller), bound to model loops and to the two loops of `examples/dh-ex2` without changing its blocks:
`examples/pidtune`. Its rule: **a helper that acts on a loop (tuner, logger) is bound, never built in**. Keep the
maths in one block without platform calls and write one binding block per PID type, generated from a list
(`loops.json`); the target's code stays untouched. A PID with a tracking input (`LibPid`: `TrkOn` / `TrkVal`) is
held during the test. One without it (the example's `FB_PI`) gets a selector on its output line: the PID
integrates on meanwhile and its output jumps when it takes over again (1.4 % / 2.8 % there): say so. Unit
conversion belongs in the binding, with one worked number in the README: the tuner gives `Kp` in % output per %
of span, a proportional band in engineering units is span / `Kp` (100 K / 2.193 = 45.6 K), `Ti` is seconds on both
sides.

### Values into a database (ClickHouse)

`FB_CH` and `FB_TXT` (`examples/clickhouse-log/src/`) store up to 16 values every second in ClickHouse over its
HTTP interface (plain HTTP, batched inserts every 10 s, time stamps from the age of each sample, so the
controller's clock is not used) and read a query's numbers back for display. A user of its own with
`INSERT, SELECT, CREATE TABLE ON plc.*`; its password goes in with `%%ENV:NAME%%`. Read `reference/clickhouse.md`
first: design, proven numbers, limits, security, Grafana.

### Ladder and function block diagram (`Code.ld.py`)

A POU may have `Code.ld.py` instead of `Code.st`. It describes the diagram; `pxld.py` places the objects in
columns along the signal flow, routes the wires and writes Engineer's LD/FBD worksheet. Declarations stay in
`Variables.var`, including every function block instance (`TON1 : TON;`). Mix freely: one POU in ST, the next
as a diagram. Worked example: `examples/ld-demo` (proven on the controller).

```python
def code(d):
    d.network("Start with delay")
    a = d.fn("AND", "START", d.neg("STOP"))            # function, inputs in pin order; d.neg = negated pin
    t = d.fb("TON1", "TON", IN=a, PT="T#5s")           # function block instance, inputs by pin name
    d.out("RUN", t["Q"])                               # RUN := TON1.Q
    lim = d.fb("LIM1", "FB_LIMITS", VALUE="LEVEL", LOW_LIMIT="10.0", HIGH_LIMIT="40.0")   # a POU of this project
    d.out("ALARM", d.fn("OR", lim["TOO_LOW"], lim["TOO_HIGH"]))
    d.rung("START", d.par("A", ["B", "/C"]), coils=["LAMP", "S:LATCH"])       # ladder rung
    d.rung("RUN", d.fb("TON2", "TON", PT="T#2s"), coils=["R:LATCH"])          # a block in a rung
```

- An input is a text (variable or constant), a block (its first output), `block["PIN"]`, or `d.neg(...)` of one.
- `d.network(title)` starts a group; blocks of one network are laid out together. A value may be used in a later
  network (the wire runs there); for a value used far away, write it to a variable and read the variable.
- Rung: items in series; a list is a series, `d.par(a, b, ...)` parallel branches. Contacts `"X"`, `"/X"`
  (normally closed); coils `"X"`, `"/X"`, `"S:X"`, `"R:X"`. A block in a rung takes the rung on its first free
  input and passes it on from its first output.
- Pins: this project's function blocks are read from their `Variables.var`; standard ones are in `PINS` in
  `pxld.py` (AND OR XOR ADD MUL MAX MIN take any number of inputs). For another library block name the pins:
  `d.fn("X", A=..., B=..., outs=["Y"])`.
- Edge contacts: `"P:X"` rising, `"N:X"` falling (compile; not exercised).
- A plain copy is `d.out("Y", "X")`. A comparison cannot sit in a rung (no BOOL input): put `d.out("TOO_HIGH",
  d.fn("GT", "TE1", "65.0"))` in a block network and read `TOO_HIGH` with a contact.
- A sheet is one column of networks and gets tall (26 networks: nine screens). `show` shows its top. To see
  more: zoom out with the "-" of the zoom slider at the right end of the status bar (`pxe.sh click <x> <y>`, 10 %
  per click; find it on a `shot`) and click on the
  overview map at the right edge of the sheet to jump. The title of `d.network(title)` is not drawn.
- Proven at size: sheets of 19 and 26 networks, a whole district heating controller in each.
- No feedback wires: write the value to a variable with `d.out` and read the variable (it is then the value of
  the previous cycle where it is read before it is written). Objects run in the order they are created.
- Not there: EN / ENO, jumps, comments on the sheet, the NOLD worksheet type, SFC.
- A page wider than 1300 gets a browser window over the whole screen width (three panels side by side fit).
- Look at the result: `pxe.sh show <instance>` after `write`, then `shot`. Wires may cross; a wire through a block
  means too much in one network: split it.

### The operator page (`hmi.py`)

```python
from pxhmi import Page

def pages():
    p = Page("Home", 1280, 800, fill="#FFF3F4F6")             # first page = start page
    p.rect("card1", 20, 60, 300, 200, fill="#FFFFFFFF", line="#FFD5D9DD", radius=8)
    p.text("t1", 36, 72, 260, 24, "Outdoor temperature", size=16, weight=700, color="#FF2B2F33")
    p.value("v1", 36, 110, 90, 34, "M.TOUT", size=26, weight=700, color="#FF1F5FD0", align="Right", fmt="fixed1")
    p.text("u1", 130, 110, 60, 34, "°C", size=26, weight=700, color="#FF1F5FD0")
    p.button("b1", 36, 160, 56, 32, "-5", step=("M.TOUT", -5))            # add to a variable
    p.button("b2", 100, 160, 80, 32, "Trip", write=("M.P1_TRIP", "TRUE")) # set a variable
    p.ellipse("lamp1", 36, 210, 18, 18, fill="#FFB8BCBF", fill_by=("M.ALARM", [(0, "#FFB8BCBF"), (1, "#FFD93A32")]))
    p.text("s1", 60, 208, 80, 22, "RUN", color="#FF1E8E3E", visible="M.P1_ST = 1")   # shown while the expression is true
    p.rect("bar", 36, 240, 110, 8, fill="#FFF29D0C", grow=("M.TV1_POS", 0, 100))     # bar: grows from its left edge, full width at 100
    p.line("d1", 200, 260, 260, 60, color="#FF2B2F33", width=2)
    p.pump("pump1", 400, 303, "M.P1_ST", flow="left")          # centre point on the pipe; red 0, green 1, red 2
    p.valve("valve1", 500, 303, "M.TV1_POS")                   # centre point on the pipe; coloured by position 0..100
    return [p]
```

- A variable is `<instance>.<VARIABLE>` (`M.TOUT`): instance name from `program.json`, variable flagged `{ EHMI }`.
  A missing flag gives `The field or variable 'X' does not exist in '<program>'` at `open`.
- Every object needs its own id (first argument): letters, digits, underscore, unique on the page. Colours are
  `#AARRGGBB`.
- Signatures (all in `scripts/pxhmi.py`):
  `text(id, x, y, w, h, text, size=16, color, weight=400, align="Left", visible=None)`;
  `value(id, x, y, w, h, expression, fmt="fixed1", + the keywords of text)`;
  `rect(id, x, y, w, h, fill, line, line_width=1, radius=0, fill_by=None, grow=None, axis="x", visible=None)`
  (`axis="y"`: a `grow` bar that grows upward from its bottom edge);
  `ellipse(id, x, y, w, h, fill, line, line_width=1, fill_by=None, visible=None)`;
  `line(id, x1, y1, x2, y2, color, width=1)`; `poly(id, points, fill, line, line_width=2, fill_by=None)`;
  `button(id, x, y, w, h, text, write=None, step=None, size=14, page=None)` (`page="Trends"`: switch to that page);
  `chart(id, x, y, w, h, session, pens, minutes=15, sampling_ms=1000, left=(0, 0), right=(0, 0), font=18, visible=None)` (trend chart over a
  DataLogger session: `reference/hmi-trends.md`);
  `pump(id, cx, cy, state, r=24, flow="right")`; `valve(id, cx, cy, position, size=20)`.
- `value(...)` shows one decimal by default (`fmt="fixed1"`; `fixed0`, `fixed2` ...; `fmt=None` for a whole number
  or a text). Put the unit in a separate `text`.
- A controller that is switched off by a fault (P2 trip closes TV2) starts from 0 after the reset: its loop needs
  its settling time again. Plan the proof so nothing waits on that, or `wait` on the measured value.
- `fill_by=(expression, [(threshold, colour), ...])`: colour of the highest threshold the value reaches. Works
  for BOOL (0 / 1) and numbers. The expression may subtract (`"M.P - M.SP"`, proven): colour against a moving set value.
- `visible="<expression>"`: ST expression, e.g. `M.ST = 2`, `NOT M.SUMMER`.
- Text is one line and is **clipped at the box width**; it does not wrap. Arial needs about 0.45 x font size
  per character (a 23-character label at size 13 measured 126 px). Make boxes generous; a too wide box costs
  nothing, but leave room for what stands to the right of it.
- `button(..., step=(var, -5))`: whole numbers only, also negative, on REAL and INT (`0.1` is rejected with a
  warning and the button does nothing, `0.5` with "Invalid step value": keep the value as an INT x 10, step by 5). `button(..., write=(var, "10.0"))` sets a REAL, `"TRUE"` / `"FALSE"` a BOOL.
- `Pump`, `Valve`, `Control Valve` draw white while their BOOL is TRUE and grey while FALSE.
- `pump(id, cx, cy, state, r=24, flow="right")`: a circle with an arrow, **centred on (cx, cy)**. Put the centre
  on the pipe's centre line (for a pipe `rect(x, y, w, 7)` that is `y + 3.5`). `state` is an expression: red at
  0 (stopped), green at 1 (running), red from 2 on (fault); a BOOL works too. `flow` is the way the arrow points:
  on a return line it points back towards the exchanger. It covers `cx - r .. cx + r`, `cy - r .. cy + r`.
- `valve(id, cx, cy, position, size=20)`: a control valve with actuator, **centred on (cx, cy)** on the pipe.
  Its body is grey when closed, light green when open, full green from half open on. `position` is 0..100 %
  (or a BOOL). It covers about `cx - size .. cx + size` and reaches `1.75 * size` above the pipe.
- `poly(id, [(x, y), ...], fill=..., fill_by=...)`: any closed, filled shape.
- The tool's own library `Symbols-Schematic` also has `Pump`, `Valve`, `Control Valve` (`p.symbol(id, x, y, name,
  bool_variable, scale, rotation)`, library listed under `libraries`): they only turn white / grey with one BOOL
  and are placed by their top left corner. Prefer `pump()` and `valve()`.
- No heat exchanger symbol exists; draw a `rect` with a diagonal `line`.
- Draw pipes as thin `rect`s. Objects are drawn in the order you add them: backgrounds first.
- `pxe.sh hmi` shows the page in a browser window over Engineer (three quarters of the screen wide, as high as
  the page needs), scaled to fit. `tap` takes PAGE coordinates and works out the place on the screen itself.
- Every `write` restarts the program from its initial values. With slow tuning (integral times of a minute) a
  loop then needs minutes to settle. Start near the steady state: give the model's temperatures initial values
  near their set values, and give the PI block an initial output (an input `Y0`, taken over on the first
  cycle), e.g. 30 %. Then `wait` on the measured value before the "settled" screenshot.
  Take the "settled" screenshot before any disturbance test: after a load step a slowly tuned loop swings for
  3 to 5 minutes. A PI with a dead band creeps toward the edge of the band and may never cross it: make the
  `wait` window the dead band plus 1 degree on each side, or the wait times out (one run lost three waits of
  150 s that way). For a bench demonstration a shorter integral time than the description's is fair; say so.
- Check the page with `pxe.sh hmi out.png` and Read the picture; fix overlaps and build again.
- Before a build, check the page offline: `examples/pumpstn/hmi_preview.py` renders the pages of `hmi.py` to PNG
  with made-up values (rectangles, ellipses, polygons, texts, buttons, `fill_by` thresholds, `grow` bars,
  `visible=`) and lists texts wider than their box, texts over each other and objects off the page. It needs only
  `pxhmi` and Pillow; its two scenarios of values are that example's, adapt them for another page. Close to the
  browser, not equal: the last look is still `pxe.sh hmi`. It saves a build / open / write / picture round per
  correction.
- For a page that looks finished (palette, cards, status banner, step chips, checklist, mode switch, interlock
  ladder, bars): `reference/hmi-design.md`, with `examples/pump-sequence/a/hmi.py`.
- **One pop-up for many instances**: the info button writes the instance number to one variable (`PSEL`); the
  program copies that instance's values into page variables (`Q_*`) every cycle and writes operator edits back,
  with a lock (`PLOCK`) while an edit is open (else the next copy overwrites it); commands go through one integer
  (`Q_CMD`) that the program clears. The pop-up is drawn once (`examples/pidtune/hmi.py`, `gen.py`).
- **A trend of a test, drawn by the page**: the eHMI trend chart records only while its page is shown. For a
  trend that starts with the test, keep up to 120 points in program arrays (`TuneTrend`: interval doubling and
  decimation when full) and draw each point as a dot: a coloured column that `grow`s with the value and a mask
  column in the background colour above it, up to value minus the dot size. Put the columns on whole pixels and
  the masks 1 px wider on each side, or the browser leaves a thin line from every dot down to the axis.
- Start a pop-up below the page's title bar or cover it fully: never cut a title in half.
- A light / dark look: a BOOL in the program, two buttons that write it, `fill_by=(var, [(0, light), (1, dark)])`
  on the areas, and each text twice with `visible=` (`examples/modbus-rtu-room-sensor/hmi.py`, helper `both`).

## Values out over MQTT (and a FUXA view)

The controller's firmware publishes by itself; nothing to program, only to flag (findings, section MQTT).

1. **Flag** the variables in the program's `VAR` block: `TE1 : REAL { EHMI, OPC, OutputPort, PROFICLOUD };`.
   Build, open, write as usual. BOOL arrives as 1/0. Not `VAR_OUTPUT` (error in a program).
2. **Broker, once per controller**: `scripts/plc-mqtt.sh <broker ip> <topic> [client id]` writes the settings file
   and reboots the controller (2.5 minutes; `plc-mqtt.sh off` undoes it). The broker must be reachable when the
   controller starts, or reboot it again. Publish only, QoS 0, plain TCP, one broker.
3. **Look**: `pxe.sh mqtt 6` prints what the broker receives. One JSON message a second on `<topic>` with all
   flagged values, and, from `mqtt-flatten.js` beside the broker, one retained topic per value: `<topic>/TE1 57.5`.
4. **FUXA view**: a `fuxa_view.py` with `pxfuxa.Fuxa` (`tag(name, topic)`, `text`, `box`, `line`, `value`,
   `lamp`, `save`; example `examples/dh-ex2/fuxa_view.py` where the skill came with its examples), then `pxe.sh fuxa <project.json> out.png` and Read the picture.
   The view only reads: the firmware client cannot subscribe.

Values **into** the program from a broker: section "MQTT in".

## The MCP server app (read-only, optional)

If Phoenix Contact's "MCP for PLCnext Control" app runs on the controller (port 58080), `scripts/plc-mcp.py`
logs in (OAuth with the controller's user, password from your secret runner) and calls its tools: device status,
any program variable (`gds_read_variables`, also without `{ EHMI }`), notifications, files and logs, the Axioline
configuration. Setup on an AXC F 2152 (its app manager does not start the container; image on an SD card) and
what each tool did: `reference/mcp.md`. It cannot write: writing and testing stay with `pxe.sh`.

## Checking the result

- `pxe.sh state` after `write`: `Project name:` must be the name `open` printed, CPU load sane.
- `write` ends with `program: running`. `program: left in 'Stop|Warm'` is followed by one runtime restart; if it
  still says stopped, see `reference/findings.md` (write leaves the program stopped).
- `pxe.sh read ...`: values must be live and plausible. `ERROR NotExists` = wrong name or no `{ EHMI }` flag.
- To exercise logic, give the page buttons that write test inputs (trip a pump, step a temperature), press them
  with `pxe.sh tap <x> <y>`, then `read` the reaction (a few seconds later) and take one `shot` as proof.
  `tap` returns before its last click has landed (one pair or several): `sleep 3` before a `read` in the same call.
  `hmi` needs about 15 s before its picture is taken and the process moves on meanwhile: for a picture of a
  passing state, take `hmi` first and `shot` at the moment (the page window stays open; `shot` is immediate).
  `wait` returns on the first sample inside its window, also when the value is only passing through: wait on a
  signal that comes from one side (a valve output, a filtered set value) or wait twice.
  `tap` wants the centre of the button: `button()` takes the top left corner and size, so x + w/2, y + h/2.
- For a demonstration, `pxe.sh show <instance>` puts the program with its live values on the screen, and
  `pxe.sh hmi` the operator page.
  `show` leaves Engineer in debug mode with the program's editor open; that is harmless, `write` and `open`
  work from there.
- **At a high time-warp, test against event outputs, not polls.** At x600 a REST poll every 50 ms of wall time
  sees the model every 30 s: a pump start at a given level cannot be caught. Give the blocks outputs written at
  the moment (`EvStart1` = level at the last duty start, `EvPump1` = which pump, `EvStop`, end level and reason of
  a sequence, a counter per event) and compare counters before and after the stimulus. Polls are for slow values
  and a low warp: measure a delay at x5..x10, wait out hours at a high one (`examples/pumpstn`).
- A test in several parts starts each part from a defined still state (stations stopped, rested), or its checks
  ignore what the part before left running: a fault injected while the pump the previous part had just started
  was still running failed a test once.
- **A test limit respects the controller's own dead zone**: "settled within 0.3 K" never came true on a PI with
  a 0.5 K dead zone; use dead zone plus a margin and say so in the test's text.
- `write` once printed `write: ok` and exited 1 (its state check failed while the program ran, checked over
  REST): after an exit 1 read `write:` and `program:` before deciding. A generator that writes `program.json`
  keeps the existing target unless `PLC_HOST` is set (else a run without it moves the project to the default
  address and the next `write` cannot connect).
- A virtual controller's REST interface may be reachable through its host's forwarded port when its own network
  is not routed to the workstation: point the test bench there (`PXC_URL=https://<host>:<port>` in
  `examples/pidtune/px.py`); nothing else changes.
- Say plainly what was checked on the controller and what was only compiled.

## Where things are

| Path | What |
|---|---|
| `scripts/pxe.sh` | the driver, one verb per step |
| `scripts/pxproj.py` | project generator; `--strip` makes a base project from one the tool saved |
| `scripts/plc-ssh.sh` | a shell on the controller, password as in "Passwords"; `--out` / `--in` for backup and restore, `PLC_SECRET` / `PLC_HOST` for another controller |
| `scripts/plc-backup.sh` | `backup [name]` / `restore <archive>` / `check <archive>`: the controller's project and settings into a local archive with checksum, and the project back (findings, "Backup and restore") |
| `scripts/pxld.py` | ladder / function block diagram worksheets with layout and wires |
| `scripts/pxhmi.py` | operator page elements |
| `scripts/config.sh` | the settings (transport, controller address, password variable), read from the environment or `~/.plcnext-engineer/config` |
| `scripts/vm.sh` | transport to the machine that runs Engineer, `local` or `proxmox`: PowerShell (`ps`, `ui`), files (`put`, `get`), screenshots, mouse and keys, UI Automation |
| `scripts/plc-mqtt.sh` | broker settings of the controller's MQTT client, then reboot |
| `scripts/pxfuxa.py` | FUXA project generator (MQTT tags, a view with live numbers and lamps) |
| `scripts/win/mqtt-flatten.js` | beside the broker: one topic per value out of the controller's JSON message |
| `scripts/win/` | PowerShell that runs on the Engineer machine |
| `scripts/plc-opcua-client.sh` | OPC UA client connections onto the controller, passwords as in "Passwords", then runtime restart |
| `scripts/pxe-login.sh` | fills Engineer's controller login with the password (first connect to a controller) |
| `reference/modbus-rtu.md` | Modbus RTU through a serial module: steps, probe, frames, pitfalls |
| `reference/modbus-tcp.md` | Modbus TCP with the firmware's own client: base project, registers, status items |
| `reference/opcua.md` | OPC UA server and the firmware's client between two controllers: users, passwords, certificates, log |
| `reference/profinet.md` | Profinet between two controllers: device by system variables, controller base by hand, naming, byte layout, MRP ring, diagnosis on the controller (RDREC), a device from its GSDML |
| `reference/mqtt-subscribe.md` | MQTT subscriber in Structured Text: the two blocks, states, characters, ChirpStack |
| `reference/hmi-trends.md` | trend charts on the page: DataLogger sessions, port copies, time range and point limits, page switch |
| `reference/hmi-design.md` | operator pages that look good: palette, cards, banner, step chips, checklist, mode switch, interlock ladder, bars |
| `reference/sequence-st.md` | step sequences in ST (why not SFC), requirements, settle and supervision times, alarms, overrides, the page |
| `reference/clickhouse.md` | values into ClickHouse over HTTP: batching, time stamps, read back, security, Grafana, alternatives |
| `reference/findings.md` | file format, tool behaviour, controller facts: proven / seen / untested |
