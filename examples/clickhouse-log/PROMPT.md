# Example prompt: values from the controller into ClickHouse, over HTTP

What a user with the public PLCnext Engineer skill installed would type to get this example: a small ClickHouse
client in Structured Text on the controller's socket blocks (text into bytes, batched inserts, a query read
back), a program that stores one value a second and counts its rows once a minute, the table and a Grafana
dashboard.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, an AXC F 2152. The example was
built interactively over several sessions, as part of the pump sequence example, and cut out of it; the prompt as
written has not been re-run from scratch.

## Short

```text
Log values from my PLCnext controller into a ClickHouse server on the same network, over its HTTP interface,
straight from the PLC program: no gateway, no app. One value a second for a start, batched inserts, and read the
row count back into the program so I can see it works. Keep the password out of the sources.
```

## Full

```text
Write a ClickHouse client for my PLCnext controller with the PLCnext Engineer skill, in Structured Text on the
TCP socket blocks of the controller library: no app, no extra licence.

- Server: plain HTTP on port 8123 at <server address> (the controller has no DNS, so an address). Table
  plc.samples (time stamp, tag, value, plus how old the sample was when sent); give me the CREATE TABLE.
- Two function blocks I can copy into other projects: one turns text into bytes, one collects samples with their
  time stamp, sends them as one INSERT every few seconds, and runs a SELECT and gives the number back.
- A demo program: a counting value RAMP stored once a second; once a minute count its rows in the table.
- Diagnostics as variables: state, rows sent, errors, last HTTP code, dropped rows, age of the batch.
- The controller gets its own user that can only insert and select in that database, only from the controller's
  address; a separate read-only user for Grafana. Never the default user.
- The password must not be in the sources: put it in at build time from an environment variable, and tell me
  where it ends up in clear.

Test: rows arrive, one per second with no gaps over a few minutes (rows = span + 1), the HTTP code is 200, the
row count comes back. Pull the network or stop the server and show me the error counters and that it recovers.
Give me curl commands to check the rows as the read-only user, and a Grafana dashboard.
```

## What the builder added by hand or found out that the prompt alone would not produce

- The blocks were proven inside the pump sequence example (ten values a second, no gaps, no dropped rows after a
  fix described there); this small project was only built, not run on its own.
- The setup statements for the server (users, grants, the XML variant) were written out for the README from the
  bench's setup and were not run as they stand.
- The password's characters are limited: printable from `(` to `~`, and no `'`, `$`, `\`, because the
  text-to-bytes block and an ST string literal cannot carry the others.
- The build-time token `%%ENV:<NAME>%%` and the warning that the built project file then holds the password in
  clear came from the skill, not from the prompt.
- The Grafana dashboard is the pump sequence's; its data source is named by a fixed uid you may need to change.

## What you need

- PLCnext Engineer on a Windows machine the agent can drive, and an AXC F 2152 (or the virtual controller).
- A ClickHouse server reachable from the controller on port 8123, with an admin user to create the database and
  users. Grafana with the ClickHouse data source plugin, if you want the dashboard.
- A secret manager or at least an environment variable for the password at build time.
