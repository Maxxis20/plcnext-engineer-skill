#!/usr/bin/env python3
"""The tests' view of the controller: the same verbs over the page REST interface (px.py) or offline against the
example's own Structured Text (offline/stsim.py).

    YARD_BENCH=rest  PXC_URL=https://<controller>   (default)
    YARD_BENCH=sim                                   the sources in src/, run here; 'wall' seconds are task cycles
read(*names) -> {name: value}, write(**kv), sleep(wall_s), and model time helpers built on CLK_WALL."""
import os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
MODE = os.environ.get("YARD_BENCH", "rest")


class Rest:
    name = "controller"

    def __init__(self):
        sys.path.insert(0, HERE)
        import px
        self.px = px

    def read(self, *names):
        d = self.px.read(*["M." + n for n in names])
        low = {k.split(".", 1)[-1].lower(): v for k, v in d.items()}
        return {n: low.get(n.lower()) for n in names}

    def write(self, **kv):
        items = list(kv.items())
        for i in range(0, len(items), 30):
            self.px.put({"M." + k: v for k, v in items[i:i + 30]})

    def sleep(self, s):
        time.sleep(s)


class Sim:
    name = "offline (stsim)"

    def __init__(self):
        sys.path.insert(0, os.path.join(HERE, "offline"))
        from stsim import load
        self.p = load(os.path.join(HERE, "src"))
        self.p.run()

    def read(self, *names):
        return {n: self.p.v(n) for n in names}

    def write(self, **kv):
        for k, v in kv.items():
            cur = self.p.v(k)
            if isinstance(cur, bool):
                v = v in (True, 1, "true", "TRUE")
            elif isinstance(cur, float):
                v = float(v)
            else:
                v = int(v)
            setattr(self.p, k.lower(), v)

    def sleep(self, s):
        for _ in range(max(1, int(round(s * 10)))):
            self.p.run()


def bench():
    return Sim() if MODE == "sim" else Rest()
