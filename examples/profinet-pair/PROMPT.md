# Example prompt: two controllers exchange 16 bytes each way over Profinet

What a user with the public PLCnext Engineer skill installed would type to get this example: controller A is the
Profinet controller, controller B a Profinet device; B reads three values from a Modbus TCP server and sends them
to A with a counter and a status bit, A sends its counter and a set value back, and both sides see whether the
other is alive.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, two AXC F 2152. The example was
built interactively over several sessions; this pair was only generated, the same pattern ran on two controllers
in an earlier project, and the prompt as written has not been re-run from scratch.

## Short

```text
I have two PLCnext controllers. Make one a Profinet controller and the other a Profinet device, and send a few
values each way: B forwards three values it reads from a Modbus TCP sensor, A sends back a set value. Both sides
must see whether the other is alive. Tell me what I have to click by hand.
```

## Full

```text
Connect two PLCnext controllers over Profinet with the PLCnext Engineer skill: A at <controller A address> as
Profinet controller, B at <controller B address> as a Profinet device with station name plc-b.

- B: reads temperature x 10, humidity x 10 and battery mV from a Modbus TCP server at <server address> with the
  firmware's Modbus TCP client. It runs as a Profinet device with the controller's own device interface (IO 512
  module), no extra hardware in its project.
- 16 bytes each way, big endian, a byte map written as a comment at the top of both programs. B -> A: the three
  values, B's counter, a status byte (bit 0: Modbus server answers), A's counter sent back. A -> B: A's counter
  and a temperature set value.
- A: B_ALIVE TRUE while B's counter moves; B_ECHO follows A's counter. B: PN_VALID from the device's valid data
  cycle, and B takes nothing from A without it.
- B gets a small page: the three values, a lamp for the Modbus server, a lamp for Profinet, A's data.

Write B first, then A. Tell me exactly what has to be done by hand in Engineer (device list, station name on the
network) and why. Prove it: within seconds of the start A sees B's values and its counter echoed back.
```

## What the builder added by hand or found out that the prompt alone would not produce

- This pair was only generated. The same pattern ran on two controllers earlier: 16 bytes each way, the echo
  back at A within a second of the start.
- A's base project was made by hand in Engineer: B added to the Profinet device list as the newest AXC F 2152
  device revision (it brings the IO 512 module), B's address and station name set there, the interface's
  reduction ratio raised to 32 (the default gives warning PNIO0112). Then stripped into a base for the generator.
- Naming B on the network is a separate step, by hand, with A's project online: Online Devices, scan, pick B by
  its MAC address. The station name in B's own project does not do it; both controllers answered the scan
  with the same default name before.
- Keep B's address in A's project equal to B's own: A sets it when the exchange starts, and B can become
  unreachable at its old address.
- The Modbus TCP client service is switched on in B's web interface once. Without a server the Profinet part
  should still work with the status bit at 0: not tested.

## What you need

- Two PLCnext controllers (AXC F 2152 in the example) on one network, and a Modbus TCP server for B to read (any
  device or a simulator; optional).
- PLCnext Engineer on a Windows machine the agent can drive, with a network adapter on the controllers' network
  (for the Profinet scan and naming). Python 3 on the machine the agent runs on.
