#!/usr/bin/env python3
"""Scenes for the page pictures (over REST, like the tests):
    python3 scene.py morning   Monday 14 December 06:20, -12 degC, snowing: places heating, ramp and entrance melting,
                               garage zone 1 at stage 1, one car away, two EV points plugged
    python3 scene.py evening   Tuesday 15 December 17:55: the sauna heating for its 18:00 slot, the laundry in use
    python3 scene.py base      back to the tests' still state"""
import sys
import tests as T

if __name__ == "__main__":
    what = sys.argv[1]
    T.base()
    if what == "morning":
        T.wr(WX_TOUT=-12.0, WX_FALL=1.5, WX_CLOUD=0.9, P07_PLUG=False, P15_PLUG=False, EV2_PLUG=True, EV3_PLUG=True)
        T.set_clock(2026, 12, 14, 5, 20)
        T.wr(WARP=60)
        T.Test("scene", "").run_to(T.wall_of(2026, 12, 14, 6, 18), 120)
        T.wr(Z1_COH=35.0, WARP=1)
    elif what == "evening":
        T.wr(WX_TOUT=-6.0, WX_CLOUD=0.5)
        T.set_clock(2026, 12, 15, 16, 0)
        T.B.sleep(1)
        T.wr(LA_TAG=303, LA_TAGN=T.r1("LA_TAGN") + 1)
        T.B.sleep(1)
        T.wr(LA_START1=True, LA_START3=True, WARP=60)
        T.Test("scene", "").run_to(T.wall_of(2026, 12, 15, 17, 55), 200)
        T.wr(LA_START2=True, WARP=1)
    print(T.rd("CLK_H", "CLK_MI", "OUT_NHEAT", "SN_RAMP_STEP", "SA_STEP", "SA_T", "LA_STEP"))
