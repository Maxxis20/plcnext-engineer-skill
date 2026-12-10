#!/usr/bin/env python3
"""Requirement 2.9 around real downloads: operator values (room and floor) survive a Write and Start through sets.py,
also when the download adds a ninth room. Not part of test.py: it rebuilds and writes the project twice (about
20 min) and puts the eight-room floor back at the end.
    PLC_HOST=... PLC_SECRET=... PXC_URL=https://<controller> python3 deploy_keep.py  > results/deploy-keep.txt"""
import copy, json, os, subprocess, sys, time
import px

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, "../../scripts/pxe.sh")
SETS = os.path.join(HERE, "results", "sets-deploy.json")
ok = True


def say(s):
    print(time.strftime("%H:%M:%S ") + " " + s, flush=True)


def check(what, cond, seen=None):
    global ok
    ok = ok and bool(cond)
    say("%s  %s%s" % ("PASS" if cond else "FAIL", what, "" if seen is None else "  [%s]" % (seen,)))


def sh(*a):
    r = subprocess.run(a, cwd=HERE, capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
    say("      %s -> exit %d  %s" % (" ".join(os.path.basename(x) for x in a), r.returncode, tail[0][:150]))
    return r.returncode == 0


def project():
    r = subprocess.run([P, "state"], cwd=HERE, capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if line.startswith("Project name:"):
            return line.split(":", 1)[1].strip()
    return ""


def deploy(what):
    was = project()
    good = sh("python3", "gen.py") and sh(P, "build", ".") and sh(P, "open", "CONFROOM.plcnx2")
    if good and not sh(P, "write"):
        # the tool waits about 90 s for the controller to report the new project; a download of this size can take
        # longer. Look for five more minutes before calling it failed.
        t0, now = time.time(), was
        while time.time() - t0 < 300 and now in ("", was):
            time.sleep(15)
            now = project()
        good = now not in ("", was)
        say("      write: the tool's wait ended early; the controller reports %s %.0f s later" % (now or "nothing", time.time() - t0))
    check("%s: generated, built, opened, Write and Start" % what, good)
    if not good:
        raise SystemExit(1)
    t0 = time.time()
    while True:                                       # the page variables answer again
        try:
            px.read("F.CR101_CO2_SP")
            break
        except Exception:
            if time.time() - t0 > 240:
                raise
            time.sleep(5)


def first_minute(names):
    """right after a download: no valve at a fault position, no step from an empty memory (requirement 4.2)"""
    t0, prev, worst, flt, seen_max = time.time(), None, 0.0, set(), 0.0
    while time.time() - t0 < 45:
        ta = time.time()
        d = px.read(*["F.%s_%s" % (n, k) for n in names for k in ("HV", "CV", "TFLT")])
        cur = {k: float(v) for k, v in d.items() if not k.endswith("TFLT")}
        flt |= {k.split(".")[1].split("_")[0] for k, v in d.items() if k.endswith("TFLT") and v}
        if prev:
            dt = max(0.3, ta - tp)
            worst = max(worst, max(abs(cur[k] - prev[k]) for k in cur) / dt)
        seen_max = max(seen_max, max(cur.values()))
        prev, tp = cur, ta
        time.sleep(0.5)
    ext = {r["name"] for r in json.load(open(os.path.join(HERE, "rooms.json")))["rooms"] if r.get("bindings")}
    check("first 45 s after the download: no room with its own sensor at the fault position (in fault: %s, bound outside: %s)"
          % (sorted(flt) or "none", sorted(ext)), flt <= ext)
    check("no valve stepped: largest change %.1f %%/s (the loops' pace is 2 %%/s; highest valve %.0f %%)" % (worst, seen_max), worst <= 2.6)


WATCH = {"F.CR101_CO2_SP": 750.0, "F.CR108_H_OCC": 22.0, "F.CR104_OVR": 2, "F.T_CHW": 14.0, "F.SEN_ALM_D": 45.0}


def seen():
    d = px.read(*WATCH)
    return [d[k] for k in WATCH]


def main():
    rooms_path = os.path.join(HERE, "rooms.json")
    text8 = open(rooms_path).read()
    say("=== deploy-keep: requirement 2.9 around two real downloads (eight rooms -> nine rooms -> eight rooms)")
    try:
        px.read("F.CR109_OVR")
        say("      the controller still has a ninth room (a stopped run): the eight-room floor first")
        deploy("eight rooms")
    except KeyError:
        pass
    first = seen()
    px.put(WATCH)
    time.sleep(1)
    check("before: CR101 CO2 set value 750, CR108 heating set value 22.0, CR104 forced to standby, chilled water "
          "14.0, sensor alarm delay 45 (were %s)" % first, seen() == list(WATCH.values()), seen())
    check("sets.py save", sh("python3", "sets.py", "save", SETS))
    try:
        d = json.loads(text8)
        r1 = d["rooms"][0]
        r9 = copy.deepcopy(d["rooms"][-1])
        x, y, w, h = r1["plan"]
        r1["plan"] = [x, y, w - 140, h]               # room for a ninth tile on the north side
        r9.update(name="CR109", label="Tarn", plan=[x + w - 140, y, 140, h], bindings={})
        d["rooms"].append(r9)
        json.dump(d, open(rooms_path, "w"), indent=1)
        deploy("nine rooms (CR109 added in rooms.json)")
        first_minute([r["name"] for r in d["rooms"]])
        after = seen()
        check("after Write and Start the controller has the initial values again", after == first, after)
        check("the ninth room is there and in Auto", px.read("F.CR109_OVR")["F.CR109_OVR"] == 0)
        check("sets.py restore", sh("python3", "sets.py", "restore", SETS))
        time.sleep(1)
        check("the five values are back on the nine-room floor", seen() == list(WATCH.values()), seen())
        q = px.read("F.CR109_QMAX", "F.CR109_H_OCC")
        check("the ninth room keeps its own defaults (airflow maximum %s l/s, heating set value 21.0)" % r9["q_max"],
              q["F.CR109_QMAX"] == r9["q_max"] and q["F.CR109_H_OCC"] == 21.0, q)
    finally:
        open(rooms_path, "w").write(text8)
    px.put(dict(zip(WATCH, first)))                   # the operator values of before, then the eight-room floor back
    sh("python3", "sets.py", "save", SETS)
    deploy("back to eight rooms")
    check("sets.py restore (a room that is gone is skipped)", sh("python3", "sets.py", "restore", SETS))
    time.sleep(1)
    check("the values of before the test are back", seen() == first, seen())
    try:
        px.read("F.CR109_OVR")
        check("CR109 is gone", False)
    except KeyError:
        check("CR109 is gone", True)
    say("=== deploy-keep: %s" % ("PASSED" if ok else "FAILED"))
    sys.exit(0 if ok else 1)


main()
