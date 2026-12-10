# Example prompt: a Profinet MRP ring with diagnosis pages on the controller

What a user with the public PLCnext Engineer skill installed would type to get this example: two controllers and
a managed switch in one MRP ring (the switch is the manager), the pump sequence running on A, and a Network page
that A's own program fills: the ring state from the manager's ports, a card per station, the switch's diagnosis
decoded to text, an event list, a latched ring warning on the Pump page, and a third-party Profinet device added
from its GSDML.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, two AXC F 2152, a SCALANCE XC216
switch (firmware V4.4) and a Raspberry Pi running the p-net sample app. The example was built interactively over
several sessions, on top of the pump sequence example; the prompt as written has not been re-run from scratch.

## Short

```text
Put my two PLCnext controllers and my managed switch into a Profinet MRP ring, the switch as ring manager. Add a
Network page on controller A that shows whether the ring is closed, the Profinet state of every device and the
switch's diagnosis in plain words, and warn on the pump page when the ring opens without stopping the pump.
```

## Full

```text
Extend the pump sequence project on controller A with the PLCnext Engineer skill: an MRP ring A - B - switch,
the switch as MRP manager (ring ports 1 and 2), A and B as clients. B stays the Profinet device it is.

- Ring state read by A's program, not by a guess: the manager's two ring ports by record read (forwarding /
  blocked / no link). Ring closed = one port blocked; open = both forwarding. Count the openings, keep the last
  five ring and link changes with their age.
- A card per station: A's own Profinet system state (bus fault, system fault, diagnosis available, maintenance),
  and per device its AR, diagnosis and application state; B's heartbeat.
- The switch's diagnosis read through its DAP and decoded to text: channel error type, extended type, subslot,
  and for a refused parameter the record and offset.
- On the Pump page a latched ring warning: amber "Ring open, pump runs on", then "Ring was open, closed again"
  until Ack. The pump is not stopped by an open ring. A REST-only test input that forces the ring state open.
- A third-party device from its GSDML (a Raspberry Pi with the p-net sample app, 8 bits each way and an echo
  module with a float and an integer) on a non-ring port of the switch, shown on its own card.
- The Network page draws the ring with its three cables, the state in words, the manager's ports, the event list
  and the cards.

Tell me what has to be done by hand in Engineer and on the switch, and in what order to cable it. Tests: pull one
ring cable with the pump running (it keeps running, no AR lost, ring closes again), pull both of B's cables
(forced stop), restart B's runtime (forced stop naming the lost link, Reset to idle), the ring warning with the
test input, the switch's diagnosis with and without a fault, the p-net device's values both ways.
```

## What the builder added by hand or found out that the prompt alone would not produce

- A's base project was made by hand in Engineer and is not included (it holds the switch's GSDML, vendor data):
  switch imported and added with role Manager, ring ports, update time and monitor factor, the p-net device from
  its GSDML with its modules. The program reads records by the Node IDs Engineer gave the submodules there: look
  them up in your own base and change them if they differ.
- The switch first reported a refused parameter (MRP record 0x8052); the fix was MRP instances 2..4 in domain
  UUIDs of their own. The diagnosis decoding found it, the prompt did not foresee it.
- Naming B, the switch and the p-net device on the network: by hand, once each. The switch refused it until its
  DCP server was set writable on its CLI (see the SCALANCE skill).
- Cabling: a line first, write both, check the manager, close the ring last.
- The direct ring state record (0x8050) is refused by this switch; diagnosis alarms were not used because they
  switch the controller's automatic alarm acknowledgement off for all devices.
- Not tested: the page's open state with a real pulled cable (the cable tests ran before the program read the
  ports; the page was proven with the test input), which cable is drawn broken on a real break, a forced stop
  named "link lost" after a pulled cable, a switch power cycle, a longer ring, a controller as manager.

## What you need

- Two PLCnext controllers (AXC F 2152 in the example) running the pump sequence example, a managed switch that
  can be MRP manager with its GSDML (SCALANCE XC216 in the example), ring cables.
- Optional: a Raspberry Pi with the open-source p-net sample app and its GSDML, as the third-party device.
- PLCnext Engineer on a Windows machine the agent can drive, with a network adapter on the ring network. CLI
  access to the switch. Python 3 on the machine the agent runs on.
