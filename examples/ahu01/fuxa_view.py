#!/usr/bin/env python3
"""FUXA view of AHU01, fed over MQTT: controller firmware client -> Mosquitto -> mqtt-flatten.js -> FUXA. Read only.

    python3 fuxa_view.py            # writes AHU01.fuxa.json beside this file
    pxe.sh fuxa AHU01.fuxa.json     # loads it into the FUXA on the Engineer machine and shows it

Every value is one of the ports flagged { OutputPort, PROFICLOUD } in src/MAIN/Variables.var (AHU_*). The
controller's MQTT client was already set to the topic plcnext/dh (from the district heating example); it was kept
to avoid a reboot of the controller, so the topics are plcnext/dh/AHU_<NAME>.
"""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from pxfuxa import Fuxa

T = "plcnext/dh/AHU_"
GREY, BLUE, RED, GREEN, AMBER, INK = "#5f6368", "#0b57d0", "#d93025", "#34a853", "#f9ab00", "#202124"
WARM, COLD = "#fce6d6", "#e1eefb"
f = Fuxa("AHU01 over MQTT", width=1180, height=620, title="AHU01 air handling unit: AXC F 2152 over MQTT (read only)")
t = {n: f.tag(n, T + n) for n in "TE00 TE2 SP TE1 TE7 ROOM PE1 PE2 SF EF SC3 TV1 TV2 STEP STATE STAGE NA NB NC "
                                 "TRIP SF_RUN EF_RUN P1_RUN DMP_OPEN".split()}


def num(x, y, label, tag, unit, colour=BLUE, digits=1):
    f.text(x, y, label, 12, fill=GREY)
    f.value(x, y + 26, t[tag], digits=digits, size=20, fill=colour)
    f.text(x + 92, y + 26, unit, 12, fill=GREY)


# the unit: extract duct on top (to the left), supply duct below (to the right), rotor across both
f.box(20, 20, 760, 400, fill="#ffffff")
f.text(36, 46, "Air handling unit", 14, weight="bold")
f.box(50, 90, 700, 70, fill=WARM, stroke="#d9dee3", radius=0)
f.box(50, 260, 700, 70, fill=COLD, stroke="#d9dee3", radius=0)
f.polygon([(50, 105), (34, 125), (50, 145)], fill="#e0702a")
f.polygon([(750, 275), (766, 295), (750, 315)], fill="#3d8bd8")
f.text(56, 82, "Exhaust air", 12, fill=GREY); f.text(744, 180, "Extract air from the zone", 12, fill=GREY, anchor="end")
f.text(56, 352, "Outdoor air", 12, fill=GREY); f.text(744, 252, "Supply air to the zone", 12, fill=GREY, anchor="end")
f.box(300, 76, 46, 268, fill="#f3f7fb", stroke="#263340", radius=18, width=2)
f.text(323, 214, "SC3", 12, weight="bold", anchor="middle")
f.value(323, 236, t["SC3"], digits=0, size=16, fill=BLUE, anchor="middle")
f.text(323, 254, "%", 11, fill=GREY, anchor="middle")
# dampers (lamp = both open)
for y in (90, 260):
    f.box(80, y, 16, 70, fill="#ffffff", stroke="#263340", radius=2, width=2)
f.lamp(70, 395, t["DMP_OPEN"], on=GREEN); f.text(86, 400, "both dampers open", 12)
# fans
f.circle(180, 125, 26, fill="#ffffff", stroke="#263340", width=2); f.lamp(180, 125, t["EF_RUN"], on=GREEN, r=14)
f.text(180, 70, "PF01", 12, weight="bold", anchor="middle")
f.value(160, 186, t["EF"], digits=0, size=16); f.text(196, 186, "%", 11, fill=GREY)
f.circle(600, 295, 26, fill="#ffffff", stroke="#263340", width=2); f.lamp(600, 295, t["SF_RUN"], on=GREEN, r=14)
f.text(600, 350, "TF01", 12, weight="bold", anchor="middle")
f.value(580, 372, t["SF"], digits=0, size=16); f.text(616, 372, "%", 11, fill=GREY)
# coils
f.box(400, 266, 30, 58, fill="#ffffff", stroke="#e0702a", radius=0, width=2); f.line(402, 322, 428, 268, stroke="#e0702a")
f.box(470, 266, 30, 58, fill="#ffffff", stroke="#3d8bd8", radius=0, width=2); f.line(472, 322, 498, 268, stroke="#3d8bd8")
f.text(415, 350, "TV1", 12, weight="bold", anchor="middle"); f.value(400, 372, t["TV1"], digits=0, size=16)
f.text(485, 350, "TV2", 12, weight="bold", anchor="middle"); f.value(470, 372, t["TV2"], digits=0, size=16)
f.lamp(415, 398, t["P1_RUN"], on=GREEN, r=8); f.text(428, 403, "P1", 12)
# values at the ducts
num(660, 196, "TE2 supply", "TE2", "degC")
num(520, 196, "set value", "SP", "degC", GREY)
num(660, 26, "TE7 extract", "TE7", "degC")
num(530, 26, "PE2 extract", "PE2", "Pa", digits=0)
num(400, 26, "PE1 supply", "PE1", "Pa", digits=0)

# state
f.box(800, 20, 360, 400, fill="#ffffff")
f.text(816, 46, "Unit", 14, weight="bold")
f.text(816, 80, "State (0 stopped, 1 starting, 2 running, 3 stopping, 4 tripped, 5 fault stop)", 11, fill=GREY)
f.lamp(830, 108, t["STATE"], ranges=[(0, 0, "#bdc1c6"), (1, 1, AMBER), (2, 2, GREEN), (3, 3, AMBER), (4, 4, RED), (5, 5, RED)])
f.value(850, 115, t["STATE"], digits=0, size=20, fill=INK)
f.text(816, 150, "Step (0 idle .. 6 run, 7 - 8 stopping)", 11, fill=GREY)
f.value(816, 176, t["STEP"], digits=0, size=20, fill=INK)
f.text(816, 210, "Temperature stage (1 rotor, 2 warm coil, 3 heating coil, 4 rotor cools, 5 cooling, 9 pre-heat)", 10, fill=GREY)
f.value(816, 236, t["STAGE"], digits=0, size=20, fill=INK)
f.lamp(826, 276, t["TRIP"], on=RED); f.text(844, 281, "Trip (class A)", 12)
f.text(816, 318, "Active alarms   A          B          C", 12, fill=GREY)
f.value(816, 346, t["NA"], digits=0, size=20, fill=RED)
f.value(900, 346, t["NB"], digits=0, size=20, fill=AMBER)
f.value(980, 346, t["NC"], digits=0, size=20, fill=BLUE)

# outdoor, room, coil
f.box(20, 440, 1140, 160, fill="#ffffff")
f.text(36, 466, "Outdoor, zone, heating coil", 14, weight="bold")
num(36, 500, "TE00 outdoor", "TE00", "degC")
num(236, 500, "Room mean", "ROOM", "degC")
num(436, 500, "TE1 coil return water", "TE1", "degC", RED)
f.text(636, 520, "AXC F 2152 firmware MQTT client -> Mosquitto -> one topic per value -> FUXA (read only)", 12, fill=GREY)
f.text(636, 544, "Topic plcnext/dh/AHU_<name>, one message a second", 12, fill=GREY)

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "AHU01.fuxa.json")
f.save(out); print(out, f.stats())
