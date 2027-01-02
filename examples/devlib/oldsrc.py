#!/usr/bin/env python3
"""Blocks of an earlier commit for the offline rows and prices (l5rows.py, l5price.py, l5grid.py, l5false.py,
release.py): LibPid and LibAnalog of src/ as they were in that commit, from git history into a temporary folder.

2.0.0 is in both histories: as commit f804de9 of the public repository and as 1dd17159 of the source repository it
was exported from (the same bytes of LibPid and LibAnalog). The candidates these scripts compare with (L1 18c8f9a6,
tau 1 s 263ac2d1, 78ada447, ebd6589f, the dropped rule 40a21889, filter form F3 78c860de) were tried in the source
repository and never published: in a clone of the public repository they are not found, get() gives None, and the
scripts skip them with a printed reason. A record made with them names them in its head."""
import os
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PUB = "1dd17159"                          # 2.0.0 as the source repository names it
ALIAS = {PUB: ("f804de9", PUB)}           # the public commit first
_DONE = {}


def have(rev):
    """the commit id under which rev (or 2.0.0 under either name) is in this history, else None"""
    for r in ALIAS.get(rev, (rev,)):
        if subprocess.run(["git", "cat-file", "-e", r + "^{commit}"], cwd=HERE,
                          capture_output=True).returncode == 0:
            return r
    return None


def get(rev, pous=("LibPid", "LibAnalog")):
    """a folder with the blocks pous of commit rev (src/<pou>/Code.st and Variables.var), or None if the commit is
    not in this history"""
    key = (rev, tuple(pous))
    if key in _DONE:
        return _DONE[key]
    r = have(rev)
    d = None
    if r:
        d = tempfile.mkdtemp(prefix="devlib-%s-" % rev)
        for pou in pous:
            os.makedirs(os.path.join(d, pou))
            for f in ("Code.st", "Variables.var"):
                b = subprocess.run(["git", "-C", HERE, "show", "%s:./src/%s/%s" % (r, pou, f)], check=True,
                                   capture_output=True).stdout
                open(os.path.join(d, pou, f), "wb").write(b)
    _DONE[key] = d
    return d


def pub(pous=("LibPid", "LibAnalog")):
    """the blocks published as 2.0.0; stops with a reason when neither commit is in this history"""
    d = get(PUB, pous)
    if d is None:
        raise SystemExit("2.0.0 is not in this history (public commit f804de9): run this in a full clone of the "
                         "public repository, not an archive or a shallow clone")
    return d


def missing(rev, what):
    """the printed reason for a skipped candidate"""
    return "%s (commit %s) is not in this history (it was never published): skipped" % (what, rev)
