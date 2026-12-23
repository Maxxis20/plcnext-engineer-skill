#!/usr/bin/env python3
"""replot.py : draw the T6 and T13 pictures again from the traces stored in results/<bench>/*.json, no test run.
The tests draw them the same way (tests.t6_picture, tests_dh.t13_picture)."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
import tests, tests_dh                                # noqa: E402

for bench in ("sim", "rest"):
    d = json.load(open(os.path.join(HERE, "results", bench, "T6.json")))["data"]
    print(tests.t6_picture(os.path.join(HERE, "img", "T6-before-after-%s.png" % bench), d, d["tune"]))
    d = json.load(open(os.path.join(HERE, "results", bench, "T13.json")))["data"]
    print(tests_dh.t13_picture(os.path.join(HERE, "img", "T13-dh-%s.png" % bench), d["rows"], d["traces"]))
