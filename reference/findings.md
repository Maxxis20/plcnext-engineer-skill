# Findings: PLCnext Engineer 2026.6 driven from outside

Worked out in November 2026 against PLCnext Engineer 2026.6 (build 9.4.230.0) on Windows 11 and one AXC F 2152
with firmware 2025.6.0 and no I/O modules. Each fact is marked **proven** (done and checked), **seen** (observed
once, not exercised) or **untested**.

## No scripting interface

- No command line switches beyond opening a project file, no free API (**seen**: nothing in the installation; a
  paid, undocumented add-in "ACI" exists according to Phoenix Contact's forum).
- Engineer is a .NET 10 WPF application. Its controls carry UI Automation ids (`AID_...`), which is what the
  driver uses (**proven**).

## Project file `.plcnx2`

**Proven**: a file built by `pxproj.py` opens with 0 errors, compiles, and when the tool saves it back unchanged
the content is identical apart from the items the tool adds by itself (a `Login` HMI page, its settings file).

- A zip. `PROJECT.proj` is a JSON index: every item has `Id`, `Name`, `Type`, `Stream` (path under
  `PROJECT/Content/`), `ParentId`, `Attributes`. `PROJECT/Manifest.manifest`: tamper protection off by default.
- POU = folder `Logical Elements/<Name>.pou` with `Metadata.meta` (kind, ids), `Variables.var` (declarations as
  IEC text), `Code.st` (body as IEC text), and companions (`.usermeta`, descriptions, `.locres`).
- Declarations must be in the tool's own form, `NAME : TYPE := init { EHMI, OPC, CustomGroupReference('<guid>') }
  {Id('<guid>')};` under a first line `{ CustomGroupDefinition('<guid>', '') }`. Without the `Id` a flag shows as
  ticked in the variable table but the HMI build says `The field or variable 'X' does not exist in '<program>'`.
  `pxproj.py` writes this form; sources carry only `{ EHMI, OPC }`.
- `pxproj.py` reads **one declaration per line**. With several on one line (`A : INT; B : INT;`) only the first
  gets its `Id` and flags; the rest of the line is passed on as it stands, without an `Id`, so its flags do not
  work (**seen**). One per line, always.
- `%%ENV:NAME%%` in a source is replaced by `pxproj.py` with the value of the environment variable `NAME` at build
  time; the build stops when it is not set, or when the value holds `'`, `$`, `\` or a line break (`env_tokens`).
  For a password the program itself needs (**proven** with the ClickHouse client of `examples/pump-sequence`).
  The value then stands in clear in the built `.plcnx2`.
- **Program instance names**: `D` is refused at `open` with "Invalid program instance name" (**proven**); `DRV`
  works, and so does `M` in every example. Probably because `D` is a type prefix of IEC literals (guess); avoid
  other one-letter names (`T`) as well.
- Tasks and program instances are stored twice and must agree: `Hardware/CFG_*/PLCnext/EsmConfiguration.esmc`
  (XML) and `Hardware/CFG_*/RES_*/ResourceSettings.set` (IEC text, `TASK ...; PROGRAM <inst> WITH <task> : <type>;`).
  A stale entry in the second gives `SEM1033 Invalid program instance type`.
- Cockpit target: two lines of `ResourceSettings.set`, `CommunicationMetadata` (`UniqueId=TCP/IP` or
  `UniqueId=TcpIp_Simulation`) and the `-ip` in `CommunicationParameters`.
- HMI server settings are `InstVal` lines of the device settings file `Hardware/CFG_*/<id>.ds`:
  `HMI:AccessRights` 2 = PLCnext user management, 0 = none; `HMI:EnableRestIF` True / False.
- Libraries: `References` in `PROJECT.proj`, `{"Path": "%SYSTEMLIBRARIES%/<name>.plcnlx2", "IsReadOnly": true}`.
- Build output: `Documents\PLCnext Engineer\Binaries\<project>@binary\RES_*\` of the Windows user.

- LD/FBD worksheet (**proven**, 2026-11-23: generated sheets compile and run): stream `Code.ld` in the POU folder,
  index entry as for `Code.st` with `Extension` and `Type` `.ld`. XML close to PLCopen TC6: `<body><LD>` with
  `block` (`typeName`, `instanceName` for function blocks, pins as `variable formalParameter=`), `inVariable` /
  `outVariable` (`expression`), `contact` / `coil` (`variable`; `negated="true"`, `storage="set"|"reset"`),
  `leftPowerRail` / `rightPowerRail`. Every object has `localId`, `position` and size in grid units (about 6.9
  pixels at 100 %); pins are 4 apart, the first at y 6 of a block; contact 18 x 4, variable 8 or wider x 4, rail
  3 x 4. A wire is a `connection refLocalId=<source> formalParameter=<source pin>` inside the input's
  `connectionPointIn`, with `position` points from the input back to the source; several connections on one
  input of a contact = OR. Negated block input: `negated="true"` on the `variable`. Function output pin is named
  like the function. The tool takes sizes, points and `executionOrderId` as written and does not declare
  variables: all go into `Variables.var`. The tool has three sheet types: ST, LD/FBD (free) and NOLD (ladder in
  networks, not looked at). By hand in the editor: click the canvas and type a name; double click a pin and type.
- Components > Programming > Local > right click: "Import IEC 61131-10..." exists (not tried).

**Untested**: NOLD worksheets (SFC needs a licence of its own: `sequence-st.md`), data type worksheets, global variables other than ports, the controller as
Modbus TCP server, alarms. Now known (sections below): I/O modules and their process data, ports, the remote
server of the Modbus TCP client, OPC UA visibility and client connections, a Profinet device on the controller
side.

## HMI pages

- Folder `HMI_Server/Application/<Page>.hmi` with `Definition.hmipagedef` (XML), `Variables.hmivar`,
  `Parameters.hmiparams`, `Definition.hmipagedef.locres`; pages are listed in `Navigation.hminav`; the start page
  has the attribute `StartPage` in the index (**proven**).
- A program variable is `<instance>.<variable>` in expressions (`M.TE1`) and
  `<Name>M</Name><Suffix>.TE1</Suffix>` in actions and symbol parameters (**proven**). It needs the EHMI flag.
- **Proven** elements: `HmiText` with `TextDynamic` (`Format="fixed1"`), `Rectangle` with `FillDynamic`
  (thresholds) and `ScaleDynamic`, `Ellipse`, `Line`, `Button` with `WriteValueAction` and
  `IncrementValueAction`, `SymbolInstance` with `ParameterBindingVariable`.
- `VisibilityDynamic ChangeWhen="True"` hides the object while the expression is true. `pxhmi.py` writes
  `ChangeWhen="False"`, so `visible=` means what it says (**proven**).
- The HMI data list (HMI tags) is not needed for program variables (**proven**); it maps tags to global
  variables.
- Where the element XML came from: the tool's templates (`Templates/*.plcntx2`) and libraries
  (`DefaultLibraries/HMI Standard.plcnlx2`, `Libraries/Symbols-Schematic.plcnlx2`, `Symbols-Chroma.plcnlx2`).
  They are zips of the same format; look there for an element that `pxhmi.py` does not have yet.
- With user management on, the tool adds a `Login` page by itself and the browser asks for the controller's
  user. With `hmi_server.login: false` the page opens directly (**proven**).
- Page address: `https://<controller>/ehmi/hmiapp.html` (**proven**). Self-signed certificate.
- `IncrementValueAction` with a step of 0.5 on a REAL is refused: "Invalid step value" (**proven**; 0.1 gives a
  warning and a button that does nothing). Keep such a value as an INT x 10 and step it by 5.
- The page's REST interface (`hmi_server.rest`, login off) reads **and writes** program variables flagged
  `{ EHMI }` without a session: `pxe.sh set M.SQ_CMD=1` is a `PUT /_pxc_api/api/variables` (**proven**: the 41
  checks of `examples/pump-sequence/test_seq.sh` drive both controllers this way). So with login off, anyone who
  reaches the controller can read and change every page variable: never put a secret in one.

## The tool, driven

- Start takes about 2.5 minutes; opening a project about 30 s; background compile a few seconds more. The error
  count is in the status bar (`N errors, M warnings`) and the messages in MESSAGES > Error List (**proven**).
- File > Open while another project is open asks "save the current project?" only if that project changed.
  Engineer marks a freshly opened generated project as changed when it adds its `Login` page (**seen**).
- Cockpit: PLANT > controller (double click) > Cockpit. The Cockpit tab is a toggle: a second click closes the
  editor (**proven**, cost an hour).
- Buttons must be clicked with the mouse. UI Automation "invoke" on Connect only flips its look (**proven**).
- Connect asks for user and password once per Engineer session; with "Remember credentials" the dialog comes
  filled and only needs OK. Later connects in the same session ask nothing (**proven**).
- Write and Start downloads and restarts the controller's runtime. Engineer usually loses the connection then
  ("Connection lost" in the Online Log); the project is running all the same. Reconnect and read the project
  name in the Cockpit (**proven**; `pxe.sh write` does this).
- The controller in the project must match the firmware, else `MSG_ONL0156 Connection failed ... does not match
  the configured controller` (**proven**).
- After a change of screen resolution the Engineer window keeps its old size until it is restored and
  maximized again (`scripts/win/maximize.ps1`) (**proven**).
- A browser or any other window on top of Engineer takes the clicks. `pxe.sh` closes the browser first.
- Debug view: connected and "Debug On" pressed (`AID_Debug On / Off`), a double click on the program instance in
  PLANT (on its label, not elsewhere in the row) opens code and variable table with online values. Without debug
  mode the double click does nothing (**proven**; `pxe.sh show`).
- A Write and Start click right after the login can be lost: connected, project name on the controller empty,
  RUN off. Clicking again works (**seen** twice; `pxe.sh write` presses again after 25 s).

## Base project

A base project is an empty project for one controller type and firmware. It is Phoenix Contact's data, so it is
made on the user's machine and is not in this repository.

By hand, once per controller type and firmware (**proven**):

1. In Engineer's start page double click the controller (e.g. "AXC F 2152 v00 / 2026.0.0").
2. If the controller's firmware differs: COMPONENTS > search the type > select the entry of the right firmware
   (`AXC F 2152 Rev. >= 00/2025.6.0`) > right click > Copy; PLANT > select the controller > right click > Replace.
3. File > Save As, any name.
4. `python3 scripts/pxproj.py --strip <saved file> ~/.plcnext-engineer/base/<TYPE>-<FW>.plcnx2`

## Controller (AXC F 2152)

Worked out on firmware 2025.6.0; the same was seen on 2026.0.2 unless a line says otherwise.

- Factory address `192.168.1.10/24`, static, no DHCP (**proven**). User `admin`, password printed on the housing.
- Open ports: 22 (SSH), 80 / 443 (WBM, eHMI), 41100 (Engineer), 4840 (OPC UA) (**proven**).
- `admin` has a short sudo list: `date`, `reboot`, `passwd`, `nft`, `dpkg`, and start / stop of `plcnext`, `sshd`,
  `firewall`, `chronyd`. `root` is locked from the factory (**proven**).
- Factory reset from the Cockpit ("Reset to Factory Defaults", one confirmation): back after about 90 s, removes
  everything added to the device, firmware stays (**proven**).
- CPU load with a small program and one HMI page: about 26 % (**proven**).
- Simulation (**proven** 2026-11-23 with the free AXC F 1152, simulation package 2026.0.2, district heating
  example: write, operator page, REST read, button): a separate installer ("PLCnext Engineer Simulation", from
  the PLCnext Engineer product page), QEMU emulating the ARM controller. AXC F 1152 is free; 2152 / 3152 need the
  add-in licence. Restart Windows after installing it: before that Connect does nothing, without a message.
  - Base project: start page > "AXC F 1152 v00 / 2026.0.0"; the new project is already a file,
    `%APPDATA%\PHOENIX CONTACT\PLCnext Engineer\2026.6\NEW\PROJECT1.plcnx2`; `pxproj.py --strip` it.
  - `"target": {"simulation": true}`. The PLANT node is then `Simulation : AXC F 1152`: run the driver with
    `PXE_CONTROLLER='AID_Project_Simulation : AXC F 1152'` and `PLC_HOST=192.168.1.2`.
  - The first Connect starts the emulator; in a VM it needed 5 to 6 minutes, and 14 once (8 vCPUs, Windows' virtualisation-based security off: the emulator is pure software, it needs no hypervisor feature of Windows) (progress box stays at 40 %), then a
    certificate warning (OK) and the login: `admin` / `plcnext`, the vendor's published default for the
    simulation, typed once with "Remember credentials". `pxe.sh write` gives up before that: connect by hand
    the first time (`uia 'click AID_Connect / Disconnect'`, wait, OK, login), then `write`.
  - After the first write the program was loaded but stopped (values 0): `pxe.sh coldstart`.
  - Network: the emulator sits on a TAP adapter `PLCnextSimTAP`, host 192.168.1.250, controller 192.168.1.2;
    page `https://192.168.1.2/ehmi/hmiapp.html`, REST the same host. That is the 192.168.1.0/24 of the factory
    default controller address: on a machine that is also on such a network Windows has two routes to it (here
    it still worked, the real controller at .10 and the simulation at .2 side by side).
  - It stays up until Engineer or the project is closed; it does not keep the project (starts from a snapshot).
  - The image's own start file uses user networking with ports 5555 / 5050 / 41100 on localhost; started that way
    by hand the web server answers but Engineer does not connect over TCP/IP. Not a way in.
  - No field bus, no I/O, not real time. CPU load 2 to 8 % with the example.

- Two controllers on one address (every new one comes up at 192.168.1.10): both answer, in turn. On the Engineer
  machine pin the address to one of them by MAC and talk to that one: `New-NetNeighbor -InterfaceIndex <if>
  -IPAddress 192.168.1.10 -LinkLayerAddress <mac> -State Permanent -PolicyStore ActiveStore` (**proven**).
- Firmware 2026.0: the address is in `/etc/systemd/network/79-if-1.network` (`Address=`), writable by admin;
  takes effect at the next boot (`sudo /sbin/reboot`). A live change with `sudo ifconfig` did not work from a
  script. `79-if-2.network` is the interface of an AXC F XT ETH 1TX module (`enp1s0`) (**seen**).
- `scripts/plc-backup.sh` does all of the following in one command each (**proven** 2026-11-24 on firmware 2026.0.2: backup
  3 MB, 48 project files, checksum equal to the controller's; restore of that archive onto the same controller,
  runtime back with the program running).
- Backup and restore of a controller's project (**proven** 2026-11-23: project of one AXC F 2152 backed up, put
  on a second one with the same firmware, checksum of the folder equal, runtime loads it, `projectCRC` equal,
  state Running, operator page served):
  - Backup: `plc-ssh.sh --out <file on the Engineer machine> 'cd / && tar czf - --exclude=opt/plcnext/logs opt/plcnext
    etc/plcnext etc/systemd/network'` (3 MB). Through the normal paths. **Not** from the overlay's storage
    `/media/rfs/rw/upperdir`: read there, 32 of 75 project files came out with length 0, without any error.
    The restore test found it: the runtime logs `Project integrity check: Hash value of file ... is not
    correct` and the REST interface says `project unloaded`.
  - Check a backup: `find . -type f -exec md5sum {} + | sort -k2 | md5sum` in `projects/PCWE` on the controller
    and on the restored copy must agree; count the files of length 0.
  - Restore: `plc-ssh.sh --in <file on the Engineer machine> 'cat > /tmp/b.tgz; ...'`, extract `opt/plcnext/projects/PCWE`,
    move the present `PCWE` aside, put the new one in place (`chmod -R g+w`), `sudo systemctl restart plcnext`
    in the foreground (a minute). `projects/current` is a link to `PCWE`.
  - Same firmware on both sides: a project compiled for 2026.0 does not load on 2025.6.
  - As admin about 10 entries cannot be read (keys, user database). The firmware is not in it: note the version
    (`cat /etc/plcnext/arpversion`). The web interface has its own Backup & restore page (System), not tried.
  - The project on a controller is compiled (`Plc/Eclr/eCLR.img`): type and variable names can be read out of
    it, the source cannot. `sudo` also lists `recover-plcnext` / `recover-axcf2152`: the factory reset, never.
- **Getting the firmware** (**proven** 2026-11-25, 2026.6.1): the controller's product page on phoenixcontact.com >
  Firmware > the version > the zip (e.g. `AXC_F_2152_FW_2026_6_1.zip`, 243 MB: the `.raucb`, the change notes, the
  user manual). The site refuses scripted downloads (curl: 403 "Access Denied" from its CDN, also with browser
  headers), so it goes through a real browser, and the download dialog asks to **accept the software licence
  terms**: that is the user's decision, ask before ticking it. Check the zip (`unzip -t`), take the `.raucb` and keep
  the change notes; read them before updating (2026.6.0: after a **downgrade** from 2026.6 to 2026.0 LTS or older a
  factory reset is needed, otherwise admin cannot log in over SSH/SFTP; admin may use `loginctl` / lingering).
- Firmware update: file `axcf2152-<version>.raucb` (inside the zip from the product page). Any firmware from
  2022.0 takes a 2026.0 file directly (change notes). Admin has no update command in `sudo -l` (2025.6); the
  web interface does it (Administration, software update: upload through `/arp_api/upload/`, then a service
  call). `su` to root from a script hangs ("must be run from a terminal", and with a forced terminal no answer).
  Not scripted: done by hand in the web interface (System > Update: "Prepare and stop" first, only then the
  file can be selected, then "Start update"; 2025.6.0 to 2026.0.2 took six minutes, address and login kept).
- **Firmware update without the web page** (**proven** 2026-11-25, 2026.0.2 -> 2026.6.1 on an AXC F 2152, about 8
  minutes, address, login, project and Profinet kept; the 2026.0 project ran on unchanged): the same calls the web
  page makes, run on the controller with `curl` against `https://127.0.0.1`.
  - Login: the web page's OAuth flow, not the REST data login (`/_pxc_api/api/auth/access-token` answered
    "wrongPassword" with the right admin password). GET `/_auth_api/authorize?response_type=code&client_id=<the
    WBM client id from /var/www/plcnext/wbm/main*.js>&redirect_uri=%2Fwbm%2Foauth_callback&code_challenge=<S256>&
    code_challenge_method=S256&state=x` -> 302 with `state=`; POST `/_auth_api/login` (form, url-encoded once more:
    `username=..&password=..&state=..`) -> 302 to the callback with `code=`; POST `/_auth_api/token`
    (`grant_type=authorization_code&code=..&client_id=..&redirect_uri=..&code_verifier=..`) -> Bearer token, 20 min.
  - Calls: POST `/arp_internal_rsc/jrpc/Arp/Arp/Services/SoftwareUpdate/Services/Internal/ISoftwareUpdateService/<method>`
    with a JSON body. `GetUpdaterList` -> `RaucUpdater`, `SoftwareUpdater`; the firmware component id is the
    article name (`AXC F 2152`). `Prepare` (stops the PLC; `GetStatus` -> `StateOfPrepareForUpdate` 2),
    `SetSoftwarePackage` {fileType 1 (pending), fileName: the `.raucb` on the controller, async true},
    `GetTransferStatus` until `return` 0, `GetSoftwareVersion` {fileType 1} (the bundle's revision),
    `InstallSoftwarePackage` {manufacturerUri, softwareRevision, patchIdentifiers [], autoResumePrepareForUpdate
    true}; `GetStatus` shows "Verifying signature", "Copying image to rootfs.0" with percent, "The device is going
    to reboot."; back after about 2 minutes. The updater deletes the `.raucb`.
  - Space: the `.raucb` (230 MB) goes on the controller's writable partition (488 MB): installed apps and old
    backups there can leave too little room.
  - Apps through the same API: `/arp_rsc/jrpc/.../AppManager/Services/IAppManagerService/` `EnableInstallationMode`
    {callerName}, `InstallApp` {filename, appIdentifier ""} (file group-writable, else "Access denied"),
    `ListInstalledApps`, `StartApp` (only in installation mode), `DisableInstallationMode`. Unsigned apps are refused
    ("App has no signature extension") unless `allowOnlySignedApps="false"` in
    `/opt/plcnext/config/Services/AppManager/AppSignatureVerification.config` (test benches only). OCI container
    apps install and mount but their container is never started on a controller without the permission layout
    (`ARP_PERMISSION_LAYOUT_ENABLED` false, no `app_user`; still so after 2026.6.1).
- **A full flash reboots the controller** (**proven** twice on an AXC F 2152, 2026-11-25): the system monitor
  `SystemMemLoad.OFs.Load.Swd` (writable overlay file system, `mem="OFs" upperThresh="97" lowerThresh="90"
  upperDur="1s" reaction="Watchdog"`, in `/etc/plcnext/device/System/Monitoring/`) fires at 97 % use of the 488 MB
  partition (under about 15 MB free) and the hardware watchdog restarts the device. After such a restart the PLC
  program is **not** started ("Loading Plc is prevented by 'Arp.System.Watchdog'", "PlcAutoRestart after system
  watchdog is disabled"): a runtime restart (`sudo systemctl restart plcnext`) or a start from Engineer brings it
  back. `data/System/Monitoring/ofsreserve.bin` (56 MB) is the firmware's own reserve: leave it. Keep big copies
  (firmware bundles, app files, container images) in view of this: `df -m /media/rfs/rw` before and while.
- **Container images on the internal flash do not fit** (seen with a 56 MB compressed / 140 MB unpacked image):
  rootless `podman load` stages every layer unpacked in `/opt/system/tmp/container_images_*` (on the same flash)
  besides the 140 MB it writes to its storage, and leaves the staging files behind when it is stopped (delete them
  by hand). The app manager's OCI apps need the newer permission layout (`app_user`) as well. Use an SD card (it
  becomes the writable storage) before running containers on an AXC F 2152. Firmware 2026.6 lets admin set
  `loginctl enable-linger admin` (**proven**), so a container under admin can outlive the session.
- Time (firmware 2026.0.2): chrony runs but has no source (`local stratum 10`) (**proven**). `/etc/chrony.conf`
  is writable by admin: add `server <ip> iburst` lines, `sudo systemctl restart chronyd`, check with `chronyc -n
  sources`. A controller with a second interface can serve the others (`allow <subnet>` in its own file). A
  controller with a static address has no DNS: give servers as addresses. `hwclock` is not available to admin.
  A step of 1.5 years did not disturb the running program (**seen**).

- Serial: the AXC F 2152 itself has none. Module AXL F RS UNI 1H (2688666), data sheet 8533_en_04 (**read**, not
  yet used): RS-485 two-wire on connector 2, data + on terminal 10 (or 20), data - on 11 (or 21); 00 / 01
  (TxD) are not used in RS-485. Module at the end of the bus: bridge 20-30 and 21-31 (built-in termination, also
  polarises the line). Shield to a busbar before the module; no ground terminal for RS-485 (33 is the RS-232
  ground). Protocols: transparent, end-to-end, XON/XOFF, Modbus/RTU master (no slave); 1 or 2 stop bits; baud
  rate, data width, parity and protocol are startup parameters of the module. Connector 1 only passes 24 V on.

## I/O modules (proven 2026-11-23: AXL F RS UNI 1H on an AXC F 2152, firmware 2026.0.2)

- A module is a folder `Hardware/CFG_*/AXLF_Master/<TYPE>/<uuid>.ds` (its parameters as `InstVal` lines), about
  1500 lines of `DataList.dl` (one `Datum` per process data item) and entries in `PROJECT.proj`. Not generated:
  made once in the tool and kept in the base project. By hand: PLANT > Axioline F > Device List, double click
  the first row, type part of the name, pick the entry; then the module's Parameters; Ctrl+S (a new project
  asks for a file name).
- RS UNI parameters in the `.ds`: `p80_0_0` protocol (`0011` Modbus/RTU, `0000` transparent), `p80_0_4`
  interface (`01` RS-485, `11` off), `p80_1_0` data width (`0100` 8N1, `0010` 8E1), `p80_1_4` baud rate (`1001`
  19200, `0111` 9600).
- A port is a program variable with usage IN Port / OUT Port. In the program's `Variables.var` it stands in a
  `VAR_GLOBAL ... END_VAR` block with the flag `InputPort` / `OutputPort`. In a plain `VAR` block the flag
  compiles but the tool shows usage Local and offers the variable nowhere. Each port of each instance also has a
  line in `Hardware/CFG_*/RES_*/GlobalVariables.var` (`VAR_CONFIG`, `M.NAME : TYPE { OutputPort, ...,
  ProgramGlobal } {Id('...')}`) and a `Datum` in `DataList.dl` with a `Role TypeName="OutPort"` whose `ObjectId`
  is that Id and whose `SourceId` is `<PlcIdentifier>.L7_2`. `pxproj.py` writes all three from `{ InputPort }` /
  `{ OutputPort }` in the sources.
- A connection port to process data = both `Role` elements in one `Datum`. By hand: GDS Port List of the module,
  the empty cell beside the item, type the port's name, pick `Arp.Plc.Eclr / M : NAME`.
- RS UNI process data (data sheet 8533_en_04): 20 bytes each way. Out: byte 0 command (`10` transmit, `30` read
  characters, `50` / `70` the same with the toggle bit, for repeating), byte 1 control bits (`06` resets
  transmit and receive error), byte 2 length, bytes 3 to 19 characters. In: byte 0 echo of the command (bit 7 =
  error), byte 1 status (bit 0 receive buffer not empty, bit 1 receive error, bit 2 transmit error = no answer
  in 2.5 s), byte 2 length (bit 7 = more to read), then the characters. Items: `Control Word High Byte` = byte
  0, `Control Word Low Byte` = byte 1, `TxCHAR01` = byte 2 (length), `TxCHAR02`.. the characters; the same with
  `Status Word ...` and `RxCHAR..`. In Modbus/RTU mode the module adds and checks the CRC.
- No bit cast from DWORD to REAL was found; `FB_IEEE` in the example computes it.
- The Modbus RTU room sensor stopped answering once while the network was being changed and came back by itself,
  with nothing done to it (**seen** once, 2026-11-24; cause unclear). The program needs no restart for it: the
  next poll that gets an answer sets `COMM_OK` again.

## Modbus TCP client (proven 2026-11-23: AXC F 2152, firmware 2026.0.2, one remote server, read)

How to use it: `modbus-tcp.md`. The file side:

- Library `Modbus.pcwlx` in the tool's `Libraries` folder; `PROJECT.proj` References gets
  `%SYSTEMLIBRARIES%/Modbus.pcwlx`. `PlmConfiguration.plmc` gets `<ComponentInstance name="Arp.Io.MbC"
  libraryName="Arp.Io.Mb" componentType="Arp.Io.Mb.ControllerComponent">`.
- The client is a folder `Hardware/CFG_*/ModbusTCP_Client/` with `Arp.Io.MbC.acf.config`, `<...>.L7_MOD.pces` and
  `<...>.station`. Per server a folder `Generic_Modbus_TCP_Server/` with `<id>.ds` (`InstVal` lines
  `ModbusTCP:UnitID`, `ModbusTCP:PortNo`, `IP:IpAddress`, `ModbusTCP:SwapBytes`, the timeouts,
  `ModbusTCP:TriggerRate`) and `<id>.mbreg`, JSON: `{"Registers":[{"Id","FunctionCode":4,"Name","DataType":"Word","UnitId":1,"DataItems":
  [{"Id","DataDirection":"Input","Name":"input","Address":0,"Number":1}]}]}`. Not generated: made once in the tool
  and kept in the base project; `pxproj.py` rewrites the registers and the three settings.
- `DataList.dl` gets two `Datum` per register: one with a `Role TypeName="ProcessDatum"` (`ObjectId` = the data
  item's `Id`, `SourceId` = the server's id, `DataType` `Bitstring16`, `Label` `<name>_input`, `Offset` the running
  byte offset, `ObjectIndex` counting), and one with a `Role TypeName="OutPort"` (`ComponentInstance` and `Program`
  `Arp.Io.MbC`, `PortDataTypeDomain` `Fdcml`, `Index` = `Offset`). A connection to a program port is the program's
  `InPort` role inside that second `Datum`.
- The status items of a server (`STATE`, `OFFLINE_CNT`, ...) are in the base project's data list already,
  `Unsigned32`: a UDINT port connects to them by label.
- A deleted server stays in `PROJECT/Content/RecycleBin/` (**seen**). `pxproj.py` skips that folder.
- The tool saves an empty task list as `<Tasks />` (**seen** in a base made this way); `pxproj.py` takes both forms.
- `target.ip` sets the controller's own address in the project too (`IP:IpAddress` of `L34_1` in the controller's
  `.ds`), not only the Cockpit's.
- **Service switch**: WBM > System Services > "Modbus Client TCP". On file it is the line `<Feature id="MODBUS
  CLIENT TCP" enable="true"/>` in `/opt/plcnext/config/System/Scm/Default.scm.config`, writable by admin over SSH;
  `sudo systemctl restart plcnext` afterwards. The same file holds `OPCUA CLIENT`.
- Compile warning `TCPP0007` ("The IP address ... lies below the network's start address") for a server outside
  the project's IP range: harmless, the read works over a route of the controller's Linux.

## OPC UA (proven 2026-11-23: two AXC F 2152, firmware 2026.0.2, server on one, configured client on the other)

How to use it: `opcua.md`. The file and controller side:

- **Server visibility**: in the controller's `.ds`, `Para[@uID='opcuaGdsPortsToProvideType']/Current` =
  `OpcUAConfigurationDocument.GdsPortsToProvide.None | Flagged | All` (Engineer: PLANT > OPC UA > Server Settings
  > Basic settings, "Visibility of variables"). Every base project and template has `None`; `pxproj.py` sets it
  from `"opcua": {"visibility": ...}`.
- Node id of a program variable: namespace `http://phoenixcontact.com/OpcUA/PLCnext/GlobalDataSpace/`, identifier
  `s=Arp.Plc.Eclr/<instance>.<VARIABLE>`.
- The server takes no anonymous client and offers only signed and encrypted policies (Basic256Sha256,
  Aes128Sha256RsaOaep, Aes256Sha256RsaPss). With an empty trust store it accepts any client certificate (**seen**).
- **Client connections** in the project: `Hardware/CFG_*/OPCUA/<id>.L7_5.opcuaclicon`, empty in the bases. Form:
  `<ClientConnectionsConfiguration xmlns="http://phoenixcontact.com/OpcUA/PLCnext/GlobalDataSpace/">` with per
  group `<VariableGroup GroupType="Subscribe|Write" CycleTime="500">` and per variable `<VariableMapping>
  <LocalVariable Identifier="Arp.Plc.Eclr/M.A_TEMP" /><RemoteVariable Identifier="s=Arp.Plc.Eclr/M.TEMP"
  ShortName="" Namespace="<same namespace>" ServerName="PLC_A" /></VariableMapping>`, and per server
  `<Connection Name="PLC_A" ServerUrl="opc.tcp://192.168.1.10:4840" SecurityMode="SignAndEncrypt"
  SecurityPolicy="BestAvailable" UserName=".." Password=".." ServerIndex="1" />`. The password stands there in
  clear.
- Compiled on the controller: `projects/PCWE/Services/OpcUA/Modules/Client/Configs/clientconnections.xml`, an
  `eUAClientConfigurationDocument` (`NamespaceArray`, `ServerConnections` with endpoint URL, `SecurityMode`
  `SignAndEncrypt_3`, `UserTokenType` `UserName_1`, `UserName`, `Password` in clear again; `VariableGroups` with
  `GroupType` `Subscribe_0` / `Write_1`, `CycleTime`, node mappings `ns=1;s=Arp.Plc.Eclr/<instance>.<NAME>`).
  The same form in `projects/Default/Services/OpcUA/Modules/Client/Configs/` is read too: that is where
  `plc-opcua-client.sh` puts it, so the password never stands in a project file (**proven**).
- **Certificate checks** of the client, `InstVal` lines in the controller's `.ds`:
  `opcuaClientModuleSessionSecurityDefinitionEnabled` (True to apply the three below),
  `opcuaClientModuleApplicationAuthentication`, `opcuaClientModuleApplicationUriCheck`,
  `opcuaClientModuleCertificateHostnameCheck` (False each = take any server certificate). The log then says
  "Overriding default element value" (**proven**).
- **Service switch**: `<Feature id="OPCUA CLIENT" enable="true"/>` in
  `/opt/plcnext/config/System/Scm/Default.scm.config` (= WBM > System Services > "OPC UA Client"), then
  `sudo systemctl restart plcnext`.
- **Licence**: without the "OPC UA Client License" the log says `LicenseCheckFailed`, then `LicenseTrialStarted`;
  the client runs 4 hours counted from the start of the runtime. A project write (Write and Start) does **not**
  start them again: trial started 21:41, a write at 21:54, the client stopped at 01:41:39 with
  `ConnectionStatusChanged ... ServerState='Disconnected'`, `DisconnectPassed`, `License WARN -
  LicenseTrialStopped - Done stopping trial period` (**proven**). Then the mapped variables keep their last values
  on both sides, with nothing in the program to show it. Only `sudo systemctl restart plcnext` (or a reboot)
  starts another 4 hours.
- **Log**: `/opt/plcnext/logs/Arp.log`, logger `Arp.Services.Modules.OpcUAServer.Client.Internal.RemoteSession`;
  `grep -a`, the file has binary bytes. Lines in `opcua.md`, "Diagnosis". No status variable of the client found.
- No OPC UA client function blocks in Engineer's libraries (checked: only status enums).
- **Users** through the web interface's own calls (**seen to work**, firmware 2026.0.2, undocumented): OAuth code
  flow with PKCE at `/_auth_api/authorize`, `/_auth_api/login`, `/_auth_api/token`, then with the Bearer token
  `POST /arp_internal_rsc/jrpc/Arp/Arp/System/Um/Services/Internal/IUserManagementService/AddUser`
  `{"username","password"}` and `SetUserRoles` `{"username","roles":["DataChanger"]}`.

## Profinet (proven 2026-11-24: two AXC F 2152, firmware 2026.0.2, one controller and one device)

How to use it: `profinet.md`. The file and controller side:

- **Device side**: nothing in the project's hardware. The firmware's Profinet device function is on by default;
  the program declares the system variables `PND_S1_INPUTS`, `PND_S1_OUTPUTS` (`PND_IO_512`, 512 bytes) and
  `PND_S1_VALID_DATA_CYCLE` (BOOL) in a `VAR_EXTERNAL` block of its `Variables.var` (**proven**). Also in the
  data list: `PND_S1_PLC_RUN`, `PND_S1_OUTPUT_STATUS_GOOD`, `PND_S1_INPUT_STATUS_GOOD`, `PND_S1_DATA_LENGTH`,
  `PND_IO_DRIVEN_BY_PLC` (**seen**, untested).
- **Controller side**: a folder `Hardware/CFG_*/PN_Master/` with `Arp.Io.PnC.acf.config` and `.station` files;
  per device `AXC_F_2152/<id>.ds` (and `<id>_PN_Device.station`), `DAP/` (Interface, Port_1, Port_2) and
  `IO_512/IO_512/<id>.ds` for the module (**seen**). The device's IP address and name of station are `InstVal`
  lines in its `.ds`. Not generated: made once in the tool and kept in the base project.
- The module "IO 512" has two data items, `DI4096` (from the device) and `DQ4096` (to the device), Octetstring[512].
  A program port of type `PND_IO_512` connects to each like any port (`io`) (**proven**).
- Default update time 8 ms gives warning `PNIO0112` ("cannot be updated cyclically faster than a value of 16
  ms"): the interface's "Reduction ratio" 16 or more; 32 used (**proven**).
- **Name of station**: `target.station` writes `IP:DnsName` and `IP:ExtendedDomainName` (`[UTF-8;<hex>]`) of
  `L34_1` in the controller's `.ds`; the PLANT node is then labelled `<station> : AXC F 2152` (**proven**). It
  does **not** name the controller on the network: written that way, both controllers answered a scan as
  `axcf2152-lan1` (the firmware default), the controller's BF-C lamp was red and nothing was exchanged
  (**proven**). Assigned from Engineer (PLANT > Profinet > Online Devices, scan, "Name of station (Online)",
  pick by MAC address) it took at once and the exchange started within seconds (**proven**). Kept across a
  restart of the device: untested.
- **Address**: the controller sets the device's IP address from its project by DCP when the connection starts
  (**seen**, with the address the device already had). A different one: untested.
- Profinet RT and Modbus TCP, OPC UA and the operator page share the same Ethernet interface (**seen**).
- `pxe.sh` finds the controller's own PLANT node by itself (its label follows the station name);
  `PXE_CONTROLLER` is only needed to pick one of several. `pxproj.py --strip` also drops the ports of the
  programs of a project it built (data list roles and `VAR_CONFIG`), so a built project can be stripped to a base.
- **Several devices** (2026-11-24, B and a SCALANCE XC216): each device's DAP items (`PN_AR_VALID`, ...) are
  `OutPort` roles in `DataList.dl` with the same `<Name>`, told apart only by `SourceId` = the uuid of a `.ds`
  under that device's folder in `PN_Master/`; the device's `.ds` holds its name of station as `IP:DnsName`.
  `io` takes `"<station>/<item>"` for that (**proven**: ports of both devices linked, values live). Submodule
  Node IDs (for `RDREC`) are `PN:NodeID` in the submodule's `.ds`. Diagnosis items and records: `profinet.md`,
  "Diagnosis on the controller".
- After a `write` the program was sometimes left loaded but stopped (seen 5 times on 2026-11-24, firmware
  2026.0.2: runtime log `Plc state transition from 'Ready|Loading' to 'Stop|Warm'`, RUN lamp blinking, counters at
  0, REST values frozen) although `write: ok`. `pxe.sh coldstart` did not reach it once (Engineer had lost the
  connection); `sudo systemctl restart plcnext` started it every time. `pxe.sh write` now reads the last state
  change from the runtime log and, when it is a stop, restarts the runtime once (`program: running after the
  restart`; `PXE_AUTOSTART=0` only reports). The check needs `plc-ssh.sh` (password); without it the result is
  "state unknown". The restart path itself has not yet been exercised by the script (the normal path, **proven**).

## Structured Text (proven 2026-11-23 on a controller: the MQTT subscriber blocks)

- `ARRAY[0..n] OF BYTE` declared inline, as `VAR`, `VAR_OUTPUT` and `VAR_IN_OUT`; arrays of 4 kB in a block's
  `VAR`. The output array of one block passed to the `VAR_IN_OUT` of another: `JT(BUF := MQ.PAYLOAD, ...)`.
- `STRING`, `STRING[120]`; `LEN`, `MID`, `FIND`. `WHILE`, `FOR`, `CASE`. `UDINT`, `DINT`, `WORD`, `DWORD`,
  `TO_BYTE`, `TO_INT`, `TO_DINT`, `TO_UDINT`, `TO_REAL`, `TO_DWORD`, `SHL`, `SHR`.
- A string literal must not contain a backslash, and `$` starts an escape: "String literal contains Invalid
  escape characters".
- No direct character-to-byte conversion was found. The blocks look the character up with `FIND` in a table
  string of the characters 40..126 (no quote, no dollar, backslash replaced); position + 39 is the code.
- A variable named like a function or POU gives a warning, "named like a POU" (**proven**: `NEG`, `RS`). A variable
  named `LEN` clashes with the function `LEN` (**proven**): rename it.
- A string literal cannot hold everything JSON or HTTP needs (no `$`, no backslash, no line break).
  `FB_TXT` of `examples/clickhouse-log` writes text into a byte buffer with stand-ins: `` ` `` for `"`, `@` for `'`,
  `^` for CR LF, `|` for LF; characters missing from its table (below 40, the quotes) become spaces (**proven**:
  HTTP requests and JSON rows accepted by a ClickHouse server, `clickhouse.md`).
- Socket blocks `TCP_SOCKET`, `TCP_SEND`, `TCP_RECEIVE` of the "PLCnext Controller" library, referenced by every
  project: a plain TCP client works with them (`mqtt-subscribe.md`). `TLS_SOCKET_2` and relatives exist
  (**untested**).

## Transport

`scripts/vm.sh` reaches the machine that runs Engineer; everything else goes through its verbs (`ps`, `ui`,
`pipe`, `put`, `get`, `shot`, `gui`, `uia`). Which transport: `PXE_TRANSPORT` (`scripts/config.sh`), `local` by
default in Git Bash on Windows, `proxmox` elsewhere.

- **local**: the scripts run on the Engineer machine itself, in Git Bash (Git for Windows, Python 3). PowerShell
  is started directly with `powershell.exe`, files are copied, paths converted with `cygpath`. `ps` and `ui` are
  the same thing here: the scripts already run in the user's desktop session. **Proven** 2026-11-24 on Windows
  11, Git for Windows 2.47 (portable), Python 3.12 (embeddable): `check`, `build`, `open`, `errors`, `write`,
  `state`, `read`, `wait`, `hmi`, `tap`, `show`, `shot`, and the stdin pipe that carries passwords. Not run
  there: `plc-ssh.sh` with a real password, `pxe-login.sh`, `plc-opcua-client.sh`, `mqtt`, `fuxa`, `timer`. Seen
  on the way: `python3` on Windows can be the Store's stub (the scripts look for one that runs); PowerShell
  prints numbers with the system's thousands separator (the helpers print plain digits); a file Python writes has
  CR LF.
- **proxmox**: the Engineer machine is a Windows VM on a Proxmox host, reached through the qemu guest agent (root
  ssh by key to the host, `qm guest exec`); no password, no remote desktop (**proven**: the whole skill was worked
  out this way).
  - `ps` runs as SYSTEM, `ui` in the logged-on user's desktop session through a scheduled task that is hidden
    behind `wscript` (a visible console steals the focus and sits on top of what gets clicked).
  - The guest agent drops outputs above a few hundred kB: files are read in 240 kB pieces.
  - One `ui` round trip costs about 8 s. Put several `uia` commands into one call.
  - A command that does not end by itself blocks the next one (`mosquitto_sub.exe -W` does not end under the
    guest agent; `-C <n>` does).
  - The guest agent can be away for a while without the VM being down (**seen**: minutes after a boot, and at
    odd moments under load): `vm.sh` asks again for a minute, then ends with `vm.sh: MAY HAVE STARTED: the Engineer
    machine does not answer`, exit code 121. The agent can go quiet after it has started the command (fault 1
    below), and `vm.sh` cannot tell that from a request that never arrived. The tries within one call are safe
    (they carry the same token), but a new call has a new token and would run the command a second time: look at
    the state the command was meant to change before you send it again. (Until a review of 2026-12-25 the message
    said the command did not reach the machine and could be sent again: wrong for the case of fault 1.) The same
    holds for a call that fails in another way after the request was sent: the connection to the Proxmox host
    lost, or an answer that cannot be read. These also end with `MAY HAVE STARTED`, exit code 121. Only when the
    host refuses the call because the VM is not running or does not exist does `vm.sh` say `guest exec failed,
    nothing was started`, exit code 1. Before, every such failure ended with `guest exec failed`, exit code 1, and
    said nothing about whether the command had run.
  - Two faults in that retry and in timed-out commands, found 2026-12-25 on the VM of another skill built on
    this transport, under load, and fixed here the same day (the same transport is copied into every skill of
    this family):
    1. **A command could run twice.** The guest agent sometimes takes a command, starts it, and then stops
       answering. `vm.sh` read the silence as "not taken" and sent the same command again, so it ran a second time
       (one installer was started three times). Now every call carries its own token: the script first creates a
       file named after the token, and refuses to go on if that file is already there. A repeated request
       therefore ends with `ALREADY STARTED ... this command was not run twice, its output is lost` and exit
       code 126; the first run goes on in the guest. Applies to `ps`, `ui`, `pipe` (and through `ui` to `gui`
       and `uia`). `put` opens the file without truncating it and writes each piece at its own offset, so a
       late repeat of any piece writes the same bytes again; it stops at the first piece that fails, and at the
       end it sets the file's length (cutting what an older, longer file left behind) and compares a SHA-256 of
       the whole file in the guest with the local one. A size check alone would not do: a missing piece in the
       middle is filled with zeros and the size still comes out right. `get` checks the size of what it fetched.
    2. **A call could return the output of an earlier command, with exit code 0.** The guest agent keeps the result
       of a command that timed out, and a later command could be answered with it. Every command now prints its own
       marker as its first line, and `vm.sh` refuses an answer without it: `vm.sh: WRONG ANSWER`, exit code 125. A
       command still running when its time is up now ends with `vm.sh: TIMEOUT, the command still runs in the
       guest`, exit code 124, instead of an empty answer with exit code 1. The `ui` path had the same fault of its
       own: it used one fixed output file, so the next `ui` call could wait for and print what a timed-out one
       wrote. Each call now has its own output file, and a call that finds the previous one still running ends with
       `BUSY`, exit code 125, without starting anything. A `ui` script that hangs (a dialog, a wait that never ends)
       keeps every later `ui`, `gui` and `uia` at `BUSY`: look at the screen, and if it is truly stuck end it with
       `vm.sh stopui`, which ends the PowerShell process that runs `run\ui.ps1` (in the middle of its work; programs
       it started stay open), and the task then ends by itself. Stopping only the scheduled task is not enough: the
       task ends and `ui` is free again, but the script goes on and can still click. **Proven** live the same day: a
       `ui` script that wrote a line every 3 s went on writing after `Stop-ScheduledTask` (6 lines, 12 s later 10,
       the task already `Ready`); `vm.sh stopui` ended it (`ended: 1`, no line after that), the next `ui` call ran
       normally, and `stopui` with nothing running says `ended: 0`.
    The limits of the marker: it is the first statement of the command, so a `pipe` script that does not parse
    prints no marker and also ends with `WRONG ANSWER` (125), although it never ran (the PowerShell error follows
    the message); and a `pipe` script cannot begin with `using` or `#requires`, which must come first. `ps` and
    `ui` run the script from a file and are not affected. Exit code 125 also comes when the token file cannot be
    written (nothing ran). These codes belong to this transport: a script of your own that exits 121, 124, 125 or
    126 looks the same, so go by the message (on stdout or stderr), not the code alone.
    **Proven** 2026-12-25, offline with a stand-in for the Proxmox host, and live on the Engineer VM: a command
    that slept 20 s under an agent that waited 5 s, with a stand-in that let the first request through and then
    played the quiet agent, was refused on the retry (`ALREADY STARTED`, 126) and ran exactly once. The quiet
    agent was simulated, also in the live test, and the retry came while the first run was going on; a retry in
    the moment the first one is starting is not proven live (the token file is created with `CreateNew`, which
    only one of two requests can do). Offline only: a stand-in that lets the first request through and then
    stays quiet for every try ends with `MAY HAVE STARTED` (121) after six identical requests; a connection lost,
    no answer at all and an answer cut off each end with 121 after one request, and a VM that is not running or
    does not exist with `nothing was started` (1). A timed-out
    `ps` (124) followed by four other commands gave each of them its own output; a timed-out `ui` (124) made the
    next `ui` end with `BUSY` (125), and the one after it, once the first had ended, its own output; a 900 kB file
    went up and came back identical. Live after the review, same day: a 2.5 MB file (four pieces), then a 1.6 MB
    file over it (the rest of the longer one was cut), came back identical; an empty file over a full one and an
    empty file in a new folder both ended with 0 bytes. The first try of the four pieces met a leftover result in
    the guest agent (`skipping result from other PID ... left in QGA buffer`, from the host's own tools): `put`
    stopped at that piece with `is not complete`, exit code 1, and the try after it went through.
  - A VM that really hangs (**seen**: no answer for minutes while the host calls it running): reset it from the
    host (`qm reset <id>`), wait for the desktop session, `pxe.sh start`. What was open in Engineer is lost; the
    controller is not affected and keeps running its program. A Windows clock that stands still is not proof:
    the clock of a VM that worked on was seen 25 minutes behind.

## MQTT from the controller (works, 2026-11-23): firmware client -> Mosquitto -> FUXA

The firmware (2024.0 and later, here 2025.6.0) has an MQTT client inside its Proficloud service. No store app, no
library, no licence. It only publishes (no subscribe), QoS 0, one broker.

- **What is published: OUT ports of a program that carry the Proficloud flag.** In the declaration text:
  `TE1 : REAL { OutputPort, PROFICLOUD };` inside the program's `VAR` block (**proven**). `VAR_OUTPUT` in a program
  is an error ("'VAR_OUTPUT' is not supported for programs."), `{ OutPort }` is an error ("The pragma with the
  name 'OUTPORT' cannot be found."). `InputPort` exists by the same token (untested).
- **Payload** (**proven**): all flagged ports in one JSON message on one topic, once a second:
  `{"MessageId":"...","MessageType":"ua-data","Messages":[{"MessageType":"ua-keyframe","Payload":{"MQ_P2_ON":1,"MQ_TE1":57.50},"Timestamp":"2026-11-23T06:38:44.522Z"}]}`.
  Keys are the bare port names (no instance name), BOOL comes as 1/0, REAL with full float digits.
- **Broker settings** live in `/opt/plcnext/projects/Default/Services/ProfiCloudV3/ProfiCloudV3.config` (owner
  admin, writable over SSH). The WBM page Configuration > Proficloud writes the same values. On the `<ProfiCloud>`
  element: `enabled="true" location="Mqtt" anycloudTls="false" anycloudHost="<broker ip>" anycloudPort="1883"
  anycloudPath="" anycloudClientId="<id>" anycloudUsername="" anycloudPassword="" anycloudMqttTopic="<topic>"`,
  and `<TimeSeriesData enabled="true" ...>` (`intervalMilliseconds`, `samplingRateMilliseconds`, default 1000).
  `location` is what selects the own broker (`GermanyFrankfurt` and `ChinaShanghai` are Proficloud); a wrong value
  is ignored without a log line. Names read from the firmware (`libArp.Services.ProfiCloudV3.so`) and the WBM
  plugin, the file form **proven** by the running connection. Keep the factory file (`...config.factory` here).
- **The file is read at start only.** admin may not restart the runtime (`/etc/init.d/plcnext` is not in its sudo
  list) but may `sudo /sbin/reboot`: 2.5 minutes. `Arp.log` then says "Starting to collect and publish time series
  data." and "Successfully subscribed to all Proficloud OUT-Ports."; it says **nothing** about the broker
  connection, failed or not. Trust the broker log.
- **If the broker is not reachable at start the client does not come back by itself** (seen: 10 minutes without an
  attempt after the path was opened; a reboot connected at once).
- **Broker as it was set up**: Mosquitto 2.0.22 on the Engineer machine (service `mosquitto`, listeners
  `127.0.0.1:1883` and the machine's address on the controller's network, port 1883, anonymous, log
  `C:\agentwork\mqtt\log\mosquitto.log`), a Windows firewall rule for TCP 1883 from the controller's address only.
  With the Engineer machine in a VM, the hypervisor's firewall for that VM needs the same opening: with an inbound
  policy of DROP the connection showed as a time-out from the controller and nothing in the Windows firewall log.
- A variable can be operator page variable and port at once: `{ EHMI, OPC, OutputPort, PROFICLOUD }` (**proven**,
  16 variables; REST read and the eHMI page work as before). Newly flagged ports are published after a plain
  `write`, without a reboot (**proven**).
- **One topic per value** for viewers that cannot look inside the message (FUXA's `json` tag type reads top-level
  keys only): `scripts/win/mqtt-flatten.js` beside the broker republishes `<topic>/<NAME>`, retained, 3 decimals.
  Here it was started at boot, log `C:\agentwork\mqtt\log\flatten.log`.
- **FUXA 1.3.5** on the Engineer machine: Node.js 22 in `C:\agentwork\node`, `npm install @frangoteam/fuxa@1.3.5` in
  `C:\agentwork\fuxa\app`, data `C:\agentwork\fuxa\data`, started at boot, `uiHost: "127.0.0.1"`
  in `data\_appdata\settings.js`, page `http://127.0.0.1:1881/`. Project in with `POST /api/project`
  (`pxe.sh fuxa`), generator `scripts/pxfuxa.py` (**proven**: 16 live values and lamps).
- **Subscribing** is not in the firmware client: a client in Structured Text does it, `mqtt-subscribe.md`
  (**proven**).
- Do not edit `pxe.sh` while one of its commands runs: bash reads the file as it goes ("bar: command not found").
- Ctrl+O does nothing on Engineer's start page (no project open); the Open button of the toolbar does.

## Two programs in one project, more ST facts, REST from elsewhere (2026-12-09, virtual controller, firmware 2026.6.1)

- **Port to port between two program instances** (**proven**, both directions, REAL and BOOL): the IN port's `Role`
  goes into the `Datum` of the OUT port it reads (the same form as a connection to process data). `program.json`:
  `"links": {"F.T_SUP_IN": "M.AHU_TE2", "M.BLDG_IN": "F.BLDG_OUT"}` (IN port: OUT port); `pxproj.py` `add_ports`.
  Used to put a second program beside an existing one (a floor of rooms beside an air handling unit) without
  merging their sources. Not tried: one OUT port read by several IN ports.
- **Names are not case sensitive**: a local `rT` beside an input `RT` gives "A variable with the name 'rT' does
  already exist". A variable named like a standard function (`SEL`) gives the warning "was named like a program
  organization unit".
- **Proven to compile and run**: `DINT` with plain literals and `/`, `MOD` (calendar arithmetic: days since 1970,
  weekday, European summer time), `TO_DINT` / `TO_INT` between INT and DINT, `LN`, `SQRT`, `ABS`, `CASE` with an
  `ELSE` branch, `RTC.YEAR / MONTH / DAY` (UINT, USINT) beside `HOURS / MINUTES`, a function block with about 50
  inputs called with named arguments, 600 lines of generated ST in one program, initial values on `VAR_INPUT`.
- **Not taken**: `{ Retain }` in a declaration ("The pragma with the name 'RETAIN' cannot be found"). The form
  that works is a section `VAR RETAIN` (found later, see "A device library"); it holds over a warm start, a
  Write and Start was not tried with it. Operator values that must survive a Write and Start are saved and written back
  over REST (`examples/confroom/sets.py`). A lone `;` as an empty statement was avoided, not tried.
- A program has no local time: `RTC` is UTC. Local time, weekday and summer time were computed in ST
  (`examples/confroom/gen.py`, section clock), with a test clock input to prove month ends and the change days.
- **REST without the Engineer machine**: `https://<controller>/_pxc_api/api/variables` answers any client that
  reaches the controller (for the virtual controller also through the host's forwarded port). Reading 40 values
  takes about 30 ms, against 8-10 s per `pxe.sh read`: test scripts should talk to it directly
  (`examples/confroom/px.py`: read, set, wait). Booleans are written as `"true"` / `"false"`.
- The measured task cycle: a REAL counting `TS` per cycle against the wall clock over 30 s gave 1.0014 (task 100 ms).
- `pxhmi.chart(..., visible=...)`: the chart hides (seen: eight charts at one place, one per room, only the
  selected room's drawn). `font=` writes the chart object's font size; the axis labels on the page stayed large with 11 (no visible effect: the
  chart draws its own labels). A chart lower than about 200 px leaves little room for the plot.

## A floor beside a unit: what a second day of tests found (2026-12-10, virtual controller)

- **A plant model's feedback must behave like the signal the module supervises.** The AHU01 example's fan run
  feedback followed the coasting wheel (`NSF > 5.0`): a stop from 60 % speed took 16.5 s, longer than the motor
  module's 15 s supervision, and latched a false fan fault. It showed only when a floor program stopped the unit
  from full speed. Now `SF_FDB := SF_CMD AND NSF > 5.0` (a drive's run relay), and the FANS OFF step waits for
  the coast-down itself.
- **Model the conserved quantity, derive the measured one.** A room model that gave RH directly (people and
  airflow) kept its RH while the room warmed, so the dew point computed from RH and temperature rose with the
  room and a condensation guard never let go. The model keeps the moisture content and derives RH at the room's
  temperature (Magnus, `EXP` on REAL: compiles and runs).
- **Write and Start puts every variable back to its initial value.** (A DataLogger session's history was still on the page's chart after a download with the same
  session definition: seen once.) Operator
  values: save over REST before, write back after, read back and compare, skipping values the program itself
  overwrites in the current state (hand values that follow in Auto). `examples/confroom/sets.py`.
- **One scaled cycle time for control and model** (`TS * FF` into both) lets a test of hours run in minutes with
  the same control behaviour; a model-only fast-forward leaves the control's timers in real time. A test that
  measures a delay in real seconds sets the factor to 1. At a large factor one call gets too coarse (60 s of model
  time at x600): sub-step instead (section "Pumping stations").
- **Tests**: before waiting on a plant, check it is not stopped by a latched fault and say so; let the loops come
  to rest before measuring a valve movement (the test before leaves them moving); compare counts with the count
  before the stimulus, not with a constant (a room on an external value without a writer is already out).
- **Engineer was found closed after some hours** without a message: `pxe.sh check` before `open` in a long session.
- `pxe.sh open` of another project while test scripts talk REST to the controller disturbs nothing: a compile
  check of a second project needs no free controller.

## A device library: retain, arrays in a block, timers, start order (2026-12-10, virtual controller, firmware 2026.6.1)

- **Retained variables: `VAR RETAIN ... END_VAR`** as its own section in `Variables.var` (**proven**): in a
  program, also with `{ EHMI }` and an initial value, and inside a function block. Test: values set, Stop and warm
  start from the cockpit (`pxe.sh warmstart`): the retained ones kept their value, a plain variable beside them was
  back at its initial value. A block's `VAR_OUTPUT` cannot sit in that section: keep a retained copy and put it
  back in the first cycle (a flag that is NOT retained tells the first cycle). Not tried: a power cycle, a restart
  of the runtime, what a Write and Start does to retained values.
- The cockpit's Start button is a warm start (`Online.WarmStart`); `pxe.sh coldstart` presses the same button,
  its name is from its first use. `AID_Stop` stops the program; REST still answers while it is stopped.
- **`Out` is a legal pin name** (**proven**: `VAR_OUTPUT Out : REAL;`, 0 errors, 0 warnings, read as `fb.Out`).
  The earlier advice to avoid it was never seen to fail.
- **Arrays inside a function block** (**proven**): `ARRAY[1..20] OF REAL` in `VAR` and in `VAR RETAIN`, indexed by
  an `INT` input (`zA[MaxStarts]`), `FOR` loops over it. No initial value was given to the array (set in the first
  cycle); `FOR ... BY -1` was avoided, not tried.
- **A counted on-delay is one cycle early when it counts first and compares after** (`t := t + TS; IF t >= D`): the
  first cycle of the condition already counts. Compare against `D + TS`, or compare before counting. A test over
  REST cannot see one cycle: put a stopwatch in the program (cycles from the cycle the condition appears to the
  cycle the output appears, armed by the test) and assert `delay .. delay + 2 cycles`.
- **Call the plant model before the devices it feeds.** Called after them, its healthy signals (overload relay,
  level switch) are FALSE in the first cycle and every latching block trips at each start. Tests that reset before
  they begin never see it: look at the page right after a download.
- **One DataLogger session per chart.** A chart draws every pen of its session; several devices in one session and
  "the others in white" paints white curves over the one shown (a set value line at the same number vanished).
  `program.json` `datalogger` takes a list of sessions.
- **`pxe.sh write` can give up before a slow (virtual) controller reports the new project**: exit 1 with the
  state printed, the download itself went through, the name appeared 36 s later (3 of 3 with a 380 kB project).
  Poll `pxe.sh state` for the project name before calling it failed.
- **SSH to the virtual controller did not answer** from the Engineer machine (port 22 timed out), so
  `pxe.sh write`'s "is the program running" check and a runtime restart over SSH are not available there.
- `pxe.sh hmi` reloads the start page: after a tap that switches pages or tabs take the picture with `pxe.sh shot`.
- `pxe.sh build` of another project overwrites `~/.plcnext-engineer/page-size`, which `tap` scales by: write the
  size of the page on the controller back before tapping.
- **Operator commands into a function block: `VAR_IN_OUT`** (**proven**, BOOL, INT, REAL): the block clears its
  own pulses (`OpStart := FALSE`) and writes back what must follow (`OpOut := Out` outside Man for a bumpless
  switch). The caller connects program variables; if they must survive a restart the caller declares them in
  `VAR RETAIN`. Buttons and resets act on their rising edge inside the block: a held start never starts again.
- **A limited parameter is shown, never silently corrected**: an output (`ParLim`) and a status bit when a block
  had to limit a parameter (a history size, limits out of order, a time below one cycle).
- **A value that comes from another program or from outside is never taken as a plain number**: give the link a
  beat (the sender counts a variable up every cycle; no change for a time = bad) and each value a range; "bad"
  must act: no alarm release, no reset, "no value" on the page instead of the last number (`examples/confroom`:
  `HB_IN`, `AHU_BAD`, the external values' `<NAME>_N` beat).
- A variable named `SEL` (a standard function) gives a warning; `SELR`, `FSEL` do not.

## Device library, second part: speed-controlled motor, positioning valve, totaliser (2026-12-11, virtual controller, firmware 2026.6.1)

Example `examples/devlib` (blocks `LibMotorVsd`, `LibValvePos`, `LibTotal`; tests S1..S7, Z1..Z6, Q1..Q6, D5, RST5).

- **A total is not one REAL.** A REAL has 24 bits: past 2 000 000 units its step is 0.25, and an addition of 0.03
  per cycle is lost every cycle. Keep the whole units in a `DINT` and the remainder below one unit in a `REAL`
  (`0 <= r < 1`); add to the remainder, carry whole units into the DINT each cycle (**proven**, test Q6: 0.3 per s
  counted right at 2 200 000 units). Show `TO_REAL(whole) + remainder` on the page and give the whole units as
  their own DINT output for whoever needs them exact. Both parts in `VAR RETAIN` (kept over a warm start, RST5).
- **`TO_DINT` of a REAL: do not rely on the rounding direction.** Make the floor explicit:
  `k := TO_DINT(r); IF TO_REAL(k) > r THEN k := k - 1; END_IF;`. Works whichever way the tool rounds.
- **A roll-over takes whole turns** (`k := whole / roll; rolls := rolls + k; whole := whole - k * roll;`), not one
  subtraction per cycle: an operator who sets the roll-over below the present total otherwise gets one roll
  counted per cycle until it fits.
- **Pulses owed, not pulses computed**: a pulse output of one cycle TRUE and one FALSE gives at most one pulse per
  two cycles. Count what is owed, give it out over the next cycles, cap the debt (50 here) and show the cap as a
  limited parameter (`ParLim`): the pulse quantity is too small for the flow.
- **A speed-controlled motor is the motor block plus a ramp**, not a new state logic: the same modes, interlocks,
  first-out, start limit and reset rules; the speed reference ramps, `RampStop` chooses "ramp down, then off" or
  "off at once", and a safety trip always drops everything at once (S2). Speed limits out of order (max below
  min) act as the minimum and are shown.
- **A positioning valve's fault is reset only at its fail position** (feedback there): a reset with the valve
  still away would send it straight back into the same deviation (Z3).
- **The same pin names as the same library on another platform** (the TIA Portal one in the `tia-portal-skill`
  repository, `examples/devlib`): rename in the block
  whose names differ, one block at a time. A global search and replace over the sources broke nothing here only
  because it was not done: `OpSp` is the speed set value in one block and the set point of the PID in another.
- **Tests poll over REST directly** (`px.py`, about 50 ms a read): `pxe.sh read` / `set` take seconds each and are
  for single looks. A test that needs the driver (`pxe.sh warmstart` in a restart test) takes its path from an
  environment variable with the example's own place as default: a copy of the example in a work folder elsewhere
  otherwise fails with file not found after it has already staged the test.
- **After a test set a motor may refuse a hand start**: the start limit's history is retained and the tests
  filled it. `StartInh` and the wait time on the faceplate say so; it is not a fault. For a picture, set
  `MaxStarts` 0 and put it back.
- **A generator that takes the controller's address from the environment** (`PLC_HOST`) writes it into
  `program.json`: regenerate without it (`env -u PLC_HOST python3 gen.py`) before the folder is shared. Both ways
  bite: run before `PLC_HOST` was set, it writes the factory default 192.168.1.10 and the next build and write go
  there (**seen** in `examples/pumpstn`, caught before the write). Let the generator print the target address on
  every run, and set the environment before generating.
- **Small REAL steps on the page**: `button(step=...)` steps whole numbers only; for a parameter like a cut-off
  of 0.5 give a row of fixed-value buttons (`write=(var, "0.5")`).
- **A device list that grows**: compute the row pitch from the card height and the number of devices and drop the
  second text line below a pitch of 44 px (15 rows fit a 520 px card at 31 px); `assert` that the last row is
  inside the card so the generator stops instead of drawing over the next card.
- Pictures of a faceplate: select the device by writing the selection variable over REST (`M.FSEL`, `M.FTAB`),
  then `pxe.sh shot` and crop the browser window; `pxe.sh hmi` again is not needed between pictures.

## Pumping stations: time-warp, nested blocks, many page variables (2026-12-11, virtual controller, firmware 2026.6.1)

Example `examples/pumpstn` (a station type with three pumps and its plant model, instantiated three times; 17 tests
over REST).

- **Time-warp by sub-stepping** (**proven** at x600): plant models, every block and the model clock are called
  `NSUB` times per 100 ms task cycle with `TS = 0.1 * WARP / NSUB`. At x600: 60 sub-steps of 1.0 s per cycle, 27
  block instances, 18060 model seconds in 30 s of wall time: the pace held. `NSUB = (WARP + 9) / 10` keeps every
  warp at 1 s per call or less (a plain `WARP / 10` gives 1.5 s at x15). The tests ran at x1..x10 and at multiples
  of 10; between them only the step was read back (x15: 2 calls of 0.75 s), **untested** otherwise. How to
  write it: `SKILL.md`, "Structured Text, as this tool takes it".
- **Function blocks inside function blocks** (**proven**): library blocks as `VAR` instances of another block
  (`LibMotorVsd`, `LibMotor` and two `LibTotal` inside `FB_PUMP`; three `LibTotal` inside `FB_STATION`), their
  outputs read as `zVsd.RunCmd`. An instance called only inside an `IF` branch (`IF Vsd THEN zVsd(...); ELSE
  zMot(...); END_IF;`): the one not called keeps its state, nothing else happens.
- **More Structured Text** (**proven**: 0 errors at the first build, ran): arrays of `BOOL`, `INT`, `DINT`, `REAL`
  in `VAR` (also `ARRAY[0..23] OF REAL`, `ARRAY[1..105] OF BOOL` in a program) and of `BOOL`, `DINT`, `REAL` in a
  block's `VAR RETAIN` (compiled and ran; retention of the BOOL and DINT arrays over a restart **untested**).
  `WHILE` inside a block, `MIN` / `MAX` on `INT` and nested on `REAL` (`MIN(100.0, MAX(NMin, PidOut))`), `TO_REAL`
  of an `INT`, a `DINT` literal of 2147483647, one-line `IF x THEN y; END_IF;`, `CASE` on an `INT` output with
  statements on the label's line (`0:  PwrCond := 1;`). Pin names `State`, `Mode`, `Busy`, `Ready`, `Force`,
  `Storm`, `Hold`, `Flush`, `Phase`, `Slope`, `Head`, `Supply`, `Lead` compile as block pins.
- **Sizes that work** (**proven**): 2151 `{ EHMI }` variables and about 3700 lines of generated ST in one program;
  pages of about 800 objects (990 on a page with three pictures side by side).
- **A "frozen signal" check must pause where the plant itself holds the value still** (a level at a weir crest or
  an overflow, a valve at its end stop, a temperature at saturation). The frozen-transmitter check (less than 5 mm
  change in 10 min with a pump at full speed) fired during a storm: the weir held the level still with every pump
  at full speed, and the overflow volume was then logged as invalid. Found by the storm test, fixed by pausing the
  check while the overflow sensor is on. Test such a check with the plant at that limit.
- **A demand figure built from what the machines deliver needs the storage term** (compressed air station, three
  compressors on one receiver; **proven** by its step test). Demand = delivery of the loaded machines read too
  high while the receivers refilled after a step up (one machine too many was added, then minutes above the band)
  and could not rise above the capacity of the row in force. Corrected by what the volume stores, demand =
  delivery - 1000 x V x dp/dt / p0 (l/s, V m3, kPa/s, p0 101.3 kPa), the pressure stayed in the band on every
  step. The same holds for any "supply = demand" estimate over a buffer (a tank level, a thermal store).
- **A mains failure in the plant model is no device fault**: give a motor block the supply as a process interlock
  (stops, no latch, runs again by itself). Without it the running dryer latched "feedback lost" and the standby
  "no feedback after start" during a simulated outage, and a later duty fault found no standby available.

## Compressed air station: selection on the demand, energy against a baseline (2026-12-11, virtual controller, firmware 2026.6.1)

`examples/compair`: three compressors (two fixed, one variable speed trimming) under one master, dryers, leak and
energy monitoring, and a second copy of the plant under a plain cascade for comparison.

- **A combination chosen from the demand hunts when the demand's mean sits between an up and a down point**
  (**proven**). With 5..7 l/s between them, a noisy evening demand made the master swap two machines every 10..20
  min for hours, each swap leaving one machine running unloaded (20 kWh in 3.5 h). A demand estimate also rides
  the switching transient (a machine starting, another running on, the receivers refilling) for about a minute.
  What held: no decision on the demand for 60 s after a change; up on the demand only with the trim machine at 95 %
  or more; up / down timers that count down again instead of resetting on a brief crossing (the decision follows
  the mean, a real step still switches after the delay); a wider down margin. Find it with a steady probe (a fixed
  demand between the points, count the changes in an hour), not only with a day test.
- **A down point below the row's own low end makes a dead zone** (**proven**, a step test failed on it): there the
  trim machine sits at its minimum and the pressure only creeps up until a "too high" rule steps down. Keep the
  down point at least at base + trim minimum.
- **Leave near-duplicate combinations out**: with a twin of the small machine, two small ones made 170 l/s against
  the large one's 165; as a row of its own, "next higher base" swapped one machine for two to gain 5 l/s. A
  combination that an available one with fewer machines matches within 10 l/s is not a row; it comes back when the
  smaller one is unavailable.
- **Do the arithmetic before chasing an energy target against a baseline**: the baseline's trim machine held its
  own set value only 27 kPa above the master; at 0.065 % per kPa that is 1.75 %, and the lower pressure also cuts
  the leak flow, which lowers the delivered m3 as well, so specific power (kWh per m3) improved 1.3 % while kWh fell
  2.3 %. A "3 % better" target was out of reach with the plant's own numbers.
- **Page `fill_by` takes an expression with subtraction** (**proven** live): `("M.TRL1 - M.M_Sp", [(-1000, orange),
  (-20, blue)])` colours a bar against a moving set value. Fixed thresholds against a fixed band showed a healthy
  pressure orange once the set value moved.
- **Tests**: a test that holds the production input must wait for the production set value after a download (the
  program starts at its initial values, here the night set value, then ramps); a run-on begun while a test settles
  counts in the next part unless the part waits for the machine to stop; end a long run on elapsed model time as
  well as on the clock (one day run missed its clock condition and ran 3.7 model days); set a stimulus that acts
  through a square law (a filter's drop with the flow) from the measured response, not from one flow reading.

## Energy management and EV charging: arrays into blocks, runtime exceptions, tests that must move a value (2026-12-12, virtual controller, firmware 2026.6.1)

`examples/energy-ev`: twelve chargers of one type, dynamic load management per phase, peak limit with a shedding
ladder, spot price (bridge or profile), EV scheduler, PV surplus, metering; 19 POUs, about 3000 lines of generated
ST, 1569 `{ EHMI }` variables, 350 kB project.

- **`AND` / `OR` do not short-circuit** (**proven**, the hard way): `IF j > 0 AND offS[j] >= x THEN` evaluates
  `offS[0]` when `j` is 0. It compiles with 0 errors, 0 warnings; at run time the task throws, the cockpit's FAIL
  lamp goes red, RUN stays green and every variable stands still (REST keeps answering with frozen values, so a
  test only sees "the clock does not move"). Put the index inside the IF: `IF j > 0 THEN ok := offS[j] >= x;
  END_IF;`. Grep a block for `> 0 AND .*\[` before the first write.
- **Where the exception is**: Cockpit > Notifications, the row `Arp.Plc.Esm.Exception` (sender ESM); double-click
  it and the text below names the exception, the program, the task and the block (`IndexOutOfRangeException ...
  at .FB_PEAK.__Process`). `pxe.sh click` on "Notifications", `vm.sh gui "dclick x y"` on the row, then `shot`.
  Engineer's Online Log also shows it, as `MSG_ONL0156 Array index out of range.` followed by `MSG_ONL0153 A
  runtime exception occurred on the device.` (the same code MSG_ONL0156 also appears with harmless text after a
  write: read the description). After a write, check that the model clock moves before starting a test.
- **Arrays into a block by `VAR_IN_OUT`** (**proven**): `ARRAY[1..16] OF BOOL / INT / DINT / REAL` and
  `ARRAY[1..768] OF REAL`, `ARRAY[0..47]`, from program variables into a block, and from a block's own `VAR`
  arrays into an inner block's `VAR_IN_OUT` (the load management hands its working copies to the water-fill
  block). The program declares the arrays once; no copy per call. 22 array pins on one block compile.
- **More ST** (**proven**, compiled and ran): `SIN`, `LIMIT`, `SEL(cond, a, b)` as a function in an expression,
  `MIN` / `MAX` nested, `DINT` `MOD` / `/` for a calendar, a Park-Miller random generator in `DINT` with Schrage's
  method (no overflow), `WHILE` with an iteration cap, `CASE` with one branch per charger (12 branches of 60 lines).
- **A variable named `TP`** gives the warning "named like a program organization unit" (`TP` is the pulse timer).
  The skill's `FB_MQTT_SUB` has one (its transmit position); in a copy rename it (`TXPOS`, 14 places).
- **One control cycle per model second at every warp**: the plant and the blocks run `NSUB` sub-steps per task
  cycle, and the load management runs only in the sub-step where the model second rolls over (`TICK`). Its 1 s
  loop stays a 1 s loop at x60 (12 chargers, x120 = 24 sub-steps per 100 ms cycle, CPU load stayed in single
  digits). A platform that scales one tick by the warp turns the same loop into a 6 s loop at x60.
- **Latch the evidence**: delays are judged on model-second stamps the program writes at the moment (plug-in,
  offer at its maximum, comms declared lost, meter declared bad, dynamic again, a test step applied, each shed and
  restore of the ladder with its time). A REST poll only samples. A delay counted from a heartbeat that moves once
  a second is 9..10 s after the cut for a 10 s timeout: the test bound starts at the last beat, not at the cut.
- **A check must move a value**: each test first shows the stimulus acted (the main above the set value after a
  step, an energy above 0, a car paused, the class selector giving different cars a pause) before it judges the
  reaction.
- **State carried from one test part to the next** (**seen**): a "scarcity episode" (charged minutes counted for
  fair rotation) outlived the unplugging of every car, so the next part's first car carried 10 s of "charged
  minutes" and was paused first. Fixed in the logic (no candidate left ends the episode at once), not in the test.
- **A plant model can make a requirement unreachable**: with the task's car (2 s dead time, 3 s first-order
  lag), the main cannot come within 1 A of the set value 10 s after a 29 A step whatever the control does (1 s
  tick + 2 s + 3 x ln 29 = 13 s; measured 11 s). Work the model's own response out before calling a test failed,
  and say so in the result.
- **Keep a test off a rounding edge** (**seen**): a budget of exactly 28 A for two cars (14 A each, rounded down to
  whole amperes) came out as 27.99 A on the next build, because a lagging car model approaches its 6 A
  failsafe current and never reaches it: 13 A each, test failed after passing once. Pick the stimulus so the
  expected share has margin on both sides (29 A -> 14.5 -> 14 A).
- **Time a reaction from where its input crossed the level, not from the write** (**seen**): the model's cloud has
  a 30 s filter, so the PV surplus fell below the 3.5 kW stop level about 20 s after `S_CLOUD` was written; the
  "ends after 10 min" check timed from the write read 623 s. Time it from the first sample below the level.
- **Check the scenario's other consumers of the same input** (**seen**): a PV test at 13:00 on an odd model day
  fell into the price profile's cheap hour; the hot water heaters (price-driven, +18 kW) started and took the
  surplus away. Choose the day / hour so only the block under test reacts.
- **Subagents beside the bench** wrote the spot price / scheduler, the metering / KPI / session log and the
  four pages offline (each with a Python reference model or a preview render); every block compiled 0 / 0 at the
  first full build. Give them the pins of the caller (names, types, call order, Tick and TS conventions) in the
  subagent's prompt; keep the one caller on the controller.

## Housing yard: native code generation limit, an offline ST runner, clock sets (2026-12-16, virtual controller, firmware 2026.6.1)

`examples/yard`: 24 car heating outlets of one type, a feeder group limit, snow zones, lighting on an astronomical
clock, garage, sauna, laundry, a site budget; 17 POUs, about 3900 lines of generated ST in `MAIN`, 1786 `{ EHMI }`
variables, three pages of up to 900 objects.

- **`open` says 0 errors, `write` fails at native code generation** (**seen**, three writes): `write: controller
  does not report <name>`, the old project stays; the reason is only in the Error List after the write
  (`pxe.sh errors`): `E1001: [MAIN].MAIN.__Process() IL_182CD : critical internal error` and `CILC0001 Error
  during generating native code`. The IL offset moved with the code before it (by the bytes removed), so it was a
  statement, not a size limit. The cause: one assignment summing 50 `SEL(x, 0, 1)` terms (an alarm count). Written
  as 50 lines `IF x THEN n := n + 1; END_IF;` it built and ran. Splitting a 24-branch `CASE` into `IF`s and moving
  23 shared pins into one array (both done first) did not cure it. Rule: no expression with more than about ten
  function calls; after a failed `write` read `pxe.sh errors`.
- **More ST proven** (compiled and ran): `ACOS`, `ASIN`, `EXP`, `COS` on REAL; `CASE` label lists (`2, 3:`);
  `FOR k := -1 TO 1`; a selection sort over `ARRAY[1..64] OF INT` once per model second; an `ARRAY[1..23] OF REAL`
  of shared parameters into 24 instances by `VAR_IN_OUT`; `CASE` nested in `CASE`; `VAR RETAIN` arrays of DINT in
  a block (billing per month).
- **A pin named `TOn`** gives "named like a program organization unit" (`TON`): names are not case sensitive.
  Stamps as `TOnS` / `TOffS`.
- **Run the program's ST offline first** (`examples/yard/offline/stsim.py`): it translates every POU of `src/` into
  Python and runs it at about 3000 model seconds per second; the example's tests run unchanged against it
  (`YARD_BENCH=sim`). AND / OR without short-circuit, bounds-checked arrays, INT / DINT overflow and names that
  differ only in case are errors there, as on the controller. All 16 tests passed there before the first build; it
  found five logic faults and eight test faults. REAL is a 64 bit float there: sums that rely on 32 bit REAL
  are not caught (keep them as whole units plus a remainder anyway). It proves the logic, not the tool: the
  native code generation fault above passed it.
- **A clock set back** makes stored stamps lie in the future: "starts in the last 10 s" counted every old start
  as recent and nothing was granted for hours. An age from a stamp ahead of now is old. Day memories ("today's
  departure already replaced") must be cleared by the clock's "set" pulse.
- **Model clock in standard time, wall clock derived**: timers and stamps on standard time (never jumps), schedules
  and the astronomical clock on the wall clock with European summer time; checked against Python's calendar for
  leap days, year ends and both change days.
- **Astronomical clock** with the simplified formulas (declination, equation of time, -0.833 deg): within 6.3 min of
  the NOAA solar calculator over 30 days of March / April at 60 N; 21 December 09:24 / 15:13.

## PID auto-tuner: binding, warnings, page trend (2026-12-23, virtual controller, firmware 2026.6.1)

`examples/pidtune`. Proven on the controller unless marked.

- Pin names `Sel` and `Abort` compile with a warning only ("The variable 'SEL' was named like a program
  organization unit that does already exist"; "identifier 'Abort' is ambiguous ... enumeration value"). Renamed
  `Drive` and `Cancel`; the warnings went away.
- `RTC` declared in `VAR` instead of `VAR_EXTERNAL`: no error, no warning, every field reads 0 (log stamped
  00.00 00:00). In `VAR_EXTERNAL` it reads the controller clock, which is UTC.
- A tuner sub-stepped with plant and PID at `WARP` 10 (0.1 s steps) gave the same `Ku`, `Tu` as at x1 offline to
  3 digits (model A: 6.70, 47.8 s).
- A page trend as dots (coloured `grow` column plus a mask column per point, 120 points): with columns at
  fractional x positions and masks exactly as wide as the columns the browser leaves a thin line from every dot
  to the axis. Whole-pixel columns and masks 1 px wider on each side remove it (checked in the browser).
- `pxe.sh write` once printed `write: ok` and exited 1 while the program ran (checked over REST): the exit code
  alone is not the verdict.
- A virtual controller's REST interface was reachable through its host's forwarded port when its own network was
  not routed to the workstation; the test bench only needed `PXC_URL`.
- Seen offline only (the offline runner): an array output of a block cannot be indexed from outside
  (`fb.PE[i]`); a comment spanning lines inside a declaration block is refused.
- A PI with a 0.5 K dead zone stays up to 0.5 K away from its set value: settle checks need dead zone plus margin.


## NaN, warm start, fault tests from another build (2026-12-25, virtual controller, firmware 2026.6.1)

`examples/pumpstn`, tests `faults.py` F1..F21. Proven on the controller unless marked.

- **A NaN makes `>=` and `<=` TRUE**: they are evaluated as `NOT <` and `NOT >`. `<`, `>`, `=` give FALSE, `<>` TRUE.
  So the range check `(x >= -1.0E30) AND (x <= 1.0E30)` lets a NaN through (it did, on the controller, while it
  passed in an offline runner with IEEE rules). Use strict comparisons: `(x > -1.0E30) AND (x < 1.0E30)` is FALSE
  for NaN and for +-infinity. `LIMIT`, `MAX`, `MIN`, `ABS` and `x - x` return NaN; `ABS(x) < 1.0E30` is FALSE.
- A NaN does **not** stop the program: `SQRT` of a negative number gives NaN, comparisons and `TO_DINT` (gives 0)
  go on, the controller keeps running (the TwinCAT runtime stops on the first comparison). The NaN spreads instead:
  it stayed in a first-order filter and a regression for good, until the next download.
- The REST interface refuses to write NaN (`TypeMismatch`), and the page cannot enter one: to test a NaN, make it
  in the program (`SQRT` of a variable set to -1, behind a test switch).
- `pxe.sh warmstart` keeps `VAR RETAIN` of blocks and of the program; an output cannot be retained, so a retained
  working copy is kept and the output written from it every call. A model clock and an event in progress survived
  this way (F15).
- The offline runner (`examples/pumpstn/offline/stsim.py`) now evaluates the comparisons `>=` and `<=` as the
  controller does; with that it reproduced the controller's NaN failure. A NaN also goes through `MIN`, `MAX` and
  `LIMIT` there, `TO_DINT` / `TO_INT` of a NaN give 0, and a REAL division by zero gives infinity (IEEE; the last one
  not checked on the controller). Its REAL is 64-bit: 1E38 x 10 overflows to infinity in the 32-bit REAL of the controller, offline it stays a number.
- A guard needs every REAL parameter a client can write, not a list kept by hand: the pump station's generator takes
  them from the blocks' pin tables (100 per station), the test F21 writes NaN, +-infinity and 3E38 into each in turn.
  A field signal that is no number keeps its last number (current, speed, power, pressure): a 0 in its place read as
  a pump running dry and stopped a healthy pump. It also takes a comment over several lines in a declaration,
  `STRING[n]` and string literals, and refuses a declaration outside a `VAR` section (the tool reports that as
  "Invalid variable declaration").

## Block memory over OPC UA, number guards in a library (2026-12-26, virtual controller, firmware 2026.6.1)

`examples/devlib`, tests A4B, A4C, A4N, A4D. Proven on the controller unless marked.

- **OPC UA visibility "All" publishes the inside of function blocks**, readable and writable for a user with write
  rights: `Arp.Plc.Eclr/M.fbTA1.zF` (a filter's memory), `M.fbLIC01.zI` (a PID integral), user access level 3. REST
  serves only `{ EHMI }` variables (`M.fbTA1.zF`: `NotExists`). With "Marked" only flagged variables show.
- **An OPC UA client can write a NaN**, REST cannot (`TypeMismatch`). A NaN written into the filter memory of the
  analog block made its value NaN for good, `Bad` stayed FALSE; the controller ran on. Writes of +infinity and 3E38
  into 672 memory variables did not stop it either.
- **An input of a function block cannot be written inside the block**: "Assignments to read-only variables are not
  valid" (77 errors for guards that put the last good number back into the input pins). Work with a copy of the
  pin; in-out pins and outputs can be written.
- On the virtual controller the OPC UA server is off by default (feature `OPCUA` in
  `/opt/plcnext/config/System/Scm/Default.scm.config`, then `systemctl restart plcnext` in the container), and its
  firewall drops port 4840 (`nft` chain `plcnext_basic_filter`: `tcp dport 4840 drop comment "OPC UA"`); the host
  maps only the web ports (8080 / 8443) to the bridge address, port 4840 answers on the field address.
- A NaN in the first call after a warm start: the analog block as it was, with its debounce comparing `Raw < BadLo`
  (FALSE for NaN), never became bad; with the strict check `NOT ((Raw > -1.1E12) AND (Raw < 1.1E12))` and "bad in
  the first call at once" the pump interlocked on it got no run command in that call (first-call capture in MAIN).
- In the offline runner the blocks as they were raised a DINT overflow on `TO_DINT` of a totaliser remainder of
  1E39 (from an infinite flow); on the controller the same writes gave no stop (not traced further).

- **A reading of the blocks found what the tests could not**: three signals (a totaliser's flow, a drive's speed feedback,
  a valve's position feedback) had been guarded like parameters, so a NaN there was replaced by the last number
  (the total went on counting, the drive stayed at speed). The signal tests did not show it because MAIN's own
  parameter guard put the number back before the call. A guard that keeps the last good value belongs on settings
  only; on a measurement it hides the fault. Also found: `TO_DINT` / `TO_INT` of large but valid numbers (a flow of
  1E11 per cycle, a pulse quantity of 1E-12, 1E7 set hours, a gain of 5000 shown x 10 as INT) and a cycle time of
  0 or below. Offline runner and controller (build `DEVLIB_061028`).
- **A guard can make a fault of its own, and a guard in the caller can hide the block's.** A second reading found:
  a fixed bound of 1E6 on the totaliser's pulse remainder, which legitimately grows up to `PulseQty`, stopped every
  pulse above `PulseQty` 1E6; a thrown-away position or speed reference set to 0 drove a fail-open valve shut and a
  running drive below its minimum speed (repaired: from the feedback); and the parameter test never reached the
  blocks, because MAIN put the last good number back before the call (the old blocks passed it). Check every bound
  against the largest legitimate value of its variable, restart a thrown-away reference from the feedback, and
  put the bad value where only the block can catch it (here a hook between MAIN's guard and the call). A replaced
  parameter now sets `ParLim`; every last-good copy starts at its pin's default; an alarm limit parked at 1E30 to
  switch the alarm off is a right value (it was thrown away as no number). Build `DEVLIB_105048`.
- **Engineer can lose its connection at the Stop of a warm start** (virtual controller, twice in one day): Start
  then does nothing and the program stays stopped. `pxe.sh warmstart` reconnects after the Stop.
