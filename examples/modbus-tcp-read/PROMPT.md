# Example prompt: values from a Modbus TCP server

What a user with the public PLCnext Engineer skill installed would type to get this example: the controller's
own Modbus TCP client reads three input registers of a server (a float in two registers and a scaled value),
and a page shows the values, the raw registers and the client's status.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, an AXC F 2152. The example was
built interactively over several sessions alongside the other Modbus examples; it was only generated, not opened
in Engineer nor run, and the prompt as written has not been re-run from scratch.

## Short

```text
My PLCnext controller should read a few input registers from a Modbus TCP device on the network: a float in
registers 0-1 and a value x 10 in register 100. Use the controller's built-in Modbus TCP client, not code, and
give me a page with the values and whether the connection is up.
```

## Full

```text
Read a Modbus TCP server from my PLCnext controller with the PLCnext Engineer skill, using the firmware's own
Modbus TCP client (configured in the project, no protocol code in the program).

- Server at <device address>, unit 1, port 502. Input registers (FC 04): a REAL in registers 0 and 1, high word
  first; a value x 10 in register 100.
- The program combines the two words into the float and scales the other value.
- Link the client's status items (state, lost connections, exception count) to program variables.
- A page served by the controller: both values large, the three raw registers, a lamp for the connection, the
  two counters.

Write it and show me the values against what the device shows. If the float is nonsense, try the other word
order and tell me which one it is.
```

## What the builder added by hand or found out that the prompt alone would not produce

- This project was generated but not opened, compiled or run. The same pattern (client registers, word ports,
  float conversion, status items) ran on a controller against a real server in another example.
- The client needs a base project that already holds a Modbus TCP Client with one Generic Modbus TCP Server,
  made once by hand in Engineer; the generator then fills in address, unit and registers.
- The Modbus TCP client service must be switched on in the controller's web interface once per controller.
- Word order of a float differs by device; the prompt has to leave room for trying both.

## What you need

- An AXC F 2152 (firmware 2026.0 or newer) and a Modbus TCP server on its network (any device or a simulator).
- PLCnext Engineer on a Windows machine the agent can drive. Python 3 on the machine the agent runs on.
