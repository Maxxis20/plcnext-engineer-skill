#!/usr/bin/env python3
"""Keep the operators' set values across a deploy. A Write and Start puts every variable back to its initial
value, and this tool version takes no retain flag from a generated source, so:
    PXC_URL=https://<controller> python3 sets.py save [file]       before the deploy (default sets.json)
    PXC_URL=...                  python3 sets.py restore [file]    after it
Saved per room: the values named in gen.KEEP (set values, offset, mode override, airflow limits, valves by hand).
Saved for the floor: FLOOR (schedule override and times, reset switch and steps, off-delay, chilled water
temperature, alarm limits and delays). A running override starts its time again at the restore.
A room that is new in rooms.json keeps its defaults; a room that is gone is skipped."""
import json, os, sys
import px, gen

HERE = os.path.dirname(os.path.abspath(__file__))


FLOOR = ["SCH_OVR", "SCH_ON", "SCH_OFF", "RST_EN", "RST_T", "RST_UPS", "RST_DNS", "PIR_HOLD", "T_CHW", "CO2_ALM",
         "CO2_ALM_D", "TEMP_ALM_D", "SEN_ALM_D", "VAV_ALM_D"]


def names(rooms):
    return ["F." + s for s in FLOOR] + ["F.%s_%s" % (r, s) for r in rooms for s in gen.KEEP]


def main():
    cmd = sys.argv[1]
    path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "sets.json")
    rooms = [r["name"] for r in json.load(open(os.path.join(HERE, "rooms.json")))["rooms"]]
    if cmd == "save":
        have = []
        for r in rooms:                              # only the rooms the controller has now
            try:
                px.read("F.%s_OVR" % r)
                have.append(r)
            except KeyError:
                pass
        d = px.read(*names(have))
        json.dump(d, open(path, "w"), indent=1)
        print("saved %d values (%d of the floor, %d rooms) to %s" % (len(d), len(FLOOR), len(have), os.path.relpath(path)))
    elif cmd == "restore":
        d = json.load(open(path))
        ok = {}
        for k, v in d.items():
            if k.split(".")[1].split("_")[0] in rooms or k.split(".")[1] in FLOOR:
                ok[k] = v
        keys = list(ok)
        for i in range(0, len(keys), 40):
            px.put({k: ok[k] for k in keys[i:i + 40]})
        back = px.read(*keys)
        auto = {k for k in keys if k.endswith(("_HVM", "_CVM")) and not ok.get(k + "_EN")}   # in automatic these follow their valves
        bad = [k for k in keys if k not in auto and (back[k] != ok[k] if isinstance(ok[k], bool) else abs(float(back[k]) - float(ok[k])) > 1e-3)]
        print("restored %d values%s" % (len(keys), "" if not bad else "; NOT taken: " + ", ".join(bad)))
        sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
