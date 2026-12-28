#!/usr/bin/env python3
"""Screenshots of the page on the controller, each state driven over REST (bench rest):
plant page with a test running (TUNE marker), pop-up idle, start question, Relay with the trend, Result with the
proposal, after Apply (Undo), an abort, the log. Writes img/controller/*.png.
    PIDTUNE_BENCH=rest PXC_URL=... PLC_HOST=... python3 shots.py"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bench as BM
import hmi

B = BM.bench()
OUT = os.path.join(HERE, "img", "controller")
os.makedirs(OUT, exist_ok=True)
PXE = os.path.join(HERE, "..", "..", "scripts", "pxe.sh")
first = [True]


def shot(name):
    B.write(WARP=1)                                   # hold the picture still while it is taken
    B.run(0.5)
    path = os.path.join(OUT, name + ".png")
    subprocess.run([PXE, "hmi" if first[0] else "shot", path], check=True, stdout=subprocess.DEVNULL)
    first[0] = False
    crop(path)
    B.write(WARP=B.warp)
    print("shot", path)


def crop(path):
    """the page only: the browser's content rectangle that pxe.sh hmi recorded, the page scaled to fit it and centred
    (no tool window, no message list, no task bar in the picture)"""
    from PIL import Image
    home = os.path.expanduser("~/.plcnext-engineer")
    rx, ry, rw, rh = map(float, open(os.path.join(home, "web-rect")).read().split())
    pw, ph = map(float, open(os.path.join(home, "page-size")).read().split())
    k = min(rw / pw, rh / ph)
    x0, y0 = rx + (rw - pw * k) / 2, ry + (rh - ph * k) / 2
    im = Image.open(path)
    im.crop((round(x0), round(y0), round(x0 + pw * k), round(y0 + ph * k))).save(path)


def wait(cond, names, s=1800):
    ok, v = B.until(cond, names, s)
    if not ok:
        sys.exit("shots: state not reached: %s" % v)


B.write(A_CMD=2, B_CMD=2, R_CMD=2)
B.run(30)
B.write(B_CMD=1)
wait(lambda v: v["B_STEP"] == 3 and v["B_CYC"] >= 1, ["B_STEP", "B_CYC"])
shot("1-plant-page-tune-marker")
wait(lambda v: v["B_STEP"] in (4, 9), ["B_STEP"])
B.write(B_CMD=3)
B.run(30)
subprocess.run([PXE, "tap"] + [str(c) for c in hmi.info_xy(1)], check=True, stdout=subprocess.DEVNULL)   # loop A's page
B.run(2)
shot("2-popup-idle")
B.write(QA_ASK=True)
B.run(1)
shot("3-popup-start-question")
B.write(QA_CMD=1)
wait(lambda v: v["A_STEP"] == 3 and v["A_CYC"] >= 3, ["A_STEP", "A_CYC"])
shot("4-popup-relay-trend")
wait(lambda v: v["A_STEP"] in (4, 9), ["A_STEP"])
B.run(2)
shot("5-popup-result-proposal")
B.write(QA_CMD=3)
B.run(2)
shot("6-popup-applied-undo")
B.write(QA_CMD=1)
wait(lambda v: v["A_STEP"] == 3 and v["A_CYC"] >= 1, ["A_STEP", "A_CYC"])
B.write(QA_CMD=2)
B.run(2)
shot("7-popup-aborted")
B.write(QA_CMD=2)
B.run(1)
B.write(QA_CMD=4)                                  # Undo: loop A back to its first tuning
B.run(1)
subprocess.run([PXE, "tap"] + [str(c) for c in hmi.CLOSE_XY], check=True, stdout=subprocess.DEVNULL)    # back to Loops
B.run(2)
shot("8-plant-page-log")
