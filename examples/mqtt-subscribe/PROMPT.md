# Example prompt: values from an MQTT broker into the program

What a user with the public PLCnext Engineer skill installed would type to get this example: the controller
subscribes to one topic and takes numbers out of a JSON message (here the uplinks of a LoRaWAN sensor as a
ChirpStack-format network server publishes them), with a small MQTT client written in Structured Text on the
socket blocks.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, an AXC F 2152. The example was
built interactively over several sessions; this program was only generated, its two blocks ran on a controller
in another project, and the prompt as written has not been re-run from scratch.

## Short

```text
My LoRaWAN network server publishes sensor uplinks as JSON to an MQTT broker. Get the temperature and humidity of
one device into my PLCnext program. The controller's own MQTT client only publishes, so subscribe from the
program itself; no app, no library to buy.
```

## Full

```text
Subscribe to MQTT from a PLC program on my PLCnext controller, with the PLCnext Engineer skill.

- Broker at <broker address>, plain TCP 1883, no login. Topic
  application/<application id>/device/<device EUI>/event/up. Messages are about 700 bytes of JSON; the decoded
  values are under "object".
- Write a small MQTT 3.1.1 client as a function block on the controller's TCP socket blocks: connect, subscribe,
  keep-alive ping, reconnect on its own. A unique client id.
- A second block that finds one number in a JSON payload by its key.
- The program gives TEMP, HUM, the frame counter, the minutes since the last good message, VALID, and the
  connection's state, error and counters.

Prove it: subscribed at the first start, an uplink arrives and gives the same values as the device shows
elsewhere; leave it overnight and tell me how many messages came in and whether it ever reconnected.
```

## What the builder added by hand or found out that the prompt alone would not produce

- The two blocks ran on a controller in another project: subscribed at the first start, then 8 hours overnight,
  49 uplinks, no reconnect, the values equal to the same device read over Modbus TCP each time. This MAIN was
  only generated, not opened in Engineer nor run.
- Uplinks are not retained: after a restart the values stay 0 and VALID FALSE until the device sends again.
- No TLS, no login, QoS 0: for a broker inside the plant network only. A broker with login needs more work in the
  block.
- The comparison against the device's Modbus TCP registers needed that second path to the device; without one,
  compare with the network server's own console.

## What you need

- An AXC F 2152 (firmware 2026.0 or newer), an MQTT broker reachable from it on 1883 without login, and a source
  that publishes JSON (a LoRaWAN network server with a ChirpStack-format broker in the example).
- PLCnext Engineer on a Windows machine the agent can drive. Python 3 on the machine the agent runs on.
