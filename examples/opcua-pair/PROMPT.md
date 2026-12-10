# Example prompt: two controllers share values over OPC UA

What a user with the public PLCnext Engineer skill installed would type to get this example: controller A serves
three flagged variables over OPC UA, controller B's firmware OPC UA client (configured, not programmed) reads one
of them and writes two values back every 500 ms, and A watches a counter to know the link is alive.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, two AXC F 2152. The example was
built interactively over several sessions; this pair was only generated, the same pattern ran on two controllers
in an earlier project, and the prompt as written has not been re-run from scratch.

## Short

```text
I have two PLCnext controllers on the same network. Let B read a temperature from A and write a value back into
A over OPC UA, using the controllers' built-in OPC UA server and client rather than code, and give A a flag that
says the link is alive. Keep passwords out of the project files.
```

## Full

```text
Connect two PLCnext controllers over OPC UA with the PLCnext Engineer skill, A at <controller A address> as the
server, B at <controller B address> as the client.

- A: a program with TEMP (a value that moves, say 20..24 degC), REMOTE_VALUE and REMOTE_BEAT. Only flagged
  variables visible over OPC UA. LINK_OK TRUE while REMOTE_BEAT changed within the last 5 s.
- B: the firmware's OPC UA client, configured, not programmed: every 500 ms read A's TEMP into A_TEMP, write
  B's TO_A_VALUE (A_TEMP + 100) and a counter into A's REMOTE_VALUE and REMOTE_BEAT.
- B logs in to A as its own user with a role that may read and write, not as admin. The password comes from my
  secret manager or an environment variable and must not end up in the project file or the repository.
- Bench only: B may trust A's certificate without a trust store entry; tell me how to do it properly.

Write both, tell me what I have to do by hand in the web interfaces, then prove the link: B's value follows A's,
A's REMOTE_VALUE is it + 100, LINK_OK TRUE, and LINK_OK goes FALSE when B stops writing.
```

## What the builder added by hand or found out that the prompt alone would not produce

- This pair was only generated. The same pattern ran on two controllers earlier: four values read every 500 ms,
  two REALs and a counter written back, seen on both sides.
- By hand in A's web interface: a user for B with the role DataChanger (the server takes no anonymous client).
  By hand in B's web interface: the OPC UA client service switched on, once per controller.
- Without the vendor's client licence the client runs 4 hours from the start of B's runtime; a new write does not
  restart the clock, a runtime restart does. Enough for a bench, not for a plant.
- With the password kept out of the project the client's connection is not in the project file: a script puts
  the configuration file on B through stdin and restarts its runtime. The file survives later writes.
- When the link stops the copied values keep their last state on both sides; only the counter tells.

## What you need

- Two PLCnext controllers (AXC F 2152 in the example) on one network, admin access to both web interfaces.
- PLCnext Engineer on a Windows machine the agent can drive, with SSH to B (the client script uses it); Python 3
  on the machine the agent runs on.
- The vendor's OPC UA client licence on B for anything longer than a 4 hour trial.
- A secret manager or environment variables for B's OPC UA password and B's admin password.
