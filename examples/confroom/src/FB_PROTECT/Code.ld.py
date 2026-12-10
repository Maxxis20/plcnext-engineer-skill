"""Protection chain of AHU01 as one ladder sheet: causes, reset-dominant latches, trip and freeze group.
A latch is set by its cause and reset by RESET only while the cause is gone (a reset with the cause present
does nothing)."""

LATCHES = [("C_FRZ", "FRZ_L"), ("C_FIRE", "FIRE_L"), ("C_STOP", "STOP_L"), ("C_P1", "P1_L"),
           ("C_HNP", "HNP_L"), ("C_HNT", "HNT_L"), ("C_SFIRE", "SFIRE_L"), ("C_EFIRE", "EFIRE_L")]


def code(d):
    d.network("Limits")
    d.out("TE1_LOW", d.fn("LE", "TE1", "FREEZE_SP"))
    d.out("TE2_LOW", d.fn("LE", "TE2", "FREEZE_SP"))
    d.out("TE2_HOT", d.fn("GE", "TE2", "FIRE_T_SUP"))
    d.out("TE7_HOT", d.fn("GE", "TE7", "FIRE_T_EXT"))
    # causes
    d.rung(d.par("TE1_LOW", "BAD_TE1", ["RUN", d.par("TE2_LOW", "BAD_TE2")]), coils=["C_FRZ"])
    d.rung("/FA01", coils=["C_FIRE"])
    d.rung("/SB01", coils=["C_STOP"])
    d.rung("P1_FAULT", coils=["C_P1"])
    d.rung("HN_PRES", coils=["C_HNP"])
    d.rung("HN_TEMP", coils=["C_HNT"])
    d.rung("TE2_HOT", coils=["C_SFIRE"])
    d.rung("TE7_HOT", coils=["C_EFIRE"])
    # latches
    for cause, latch in LATCHES:
        d.rung(cause, coils=["S:" + latch])
        d.rung("RESET", "/" + cause, coils=["R:" + latch])
    d.rung(d.par(*[l for _, l in LATCHES]), coils=["TRIP"])
    d.rung(d.par("FRZ_L", "P1_L"), coils=["FREEZE_GRP"])
