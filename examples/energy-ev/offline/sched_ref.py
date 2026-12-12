#!/usr/bin/env python3
"""Reference model of FB_SPOT (price array, rank, signal) and FB_SCHED (EV plan), offline.

Mirrors the rules of src/FB_SPOT and src/FB_SCHED so the ST can be hand-traced against it.
Run: python3 offline/sched_ref.py   (asserts task tests 10 / 11 and prints the signal over two profile days)
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = json.load(open(os.path.join(HERE, "..", "site.json")))["price"]


# ---------------------------------------------------------------- FB_SPOT
def profile_array(day, prof_day, tom_missing=False):
    """Pr / Kn for model day `day` in profile mode: ProfDay has today/tomorrow, then they alternate."""
    k = day - prof_day
    even = (k % 2) == 0  # Python % is non-negative, the ST uses ((k MOD 2) + 2) MOD 2
    a, b = (SITE["today"], SITE["tomorrow"]) if even else (SITE["tomorrow"], SITE["today"])
    pr = list(a) + list(b)
    kn = [True] * 24 + [not tom_missing] * 24
    return pr, kn


class Spot:
    def __init__(self, cheap_rank=6, cheap_leave=8, exp_rank=19, exp_leave=17, min_spread=3.0, alm_tom_h=18):
        self.cr, self.cl, self.er, self.el = cheap_rank, cheap_leave, exp_rank, exp_leave
        self.ms, self.ah = min_spread, alm_tom_h
        self.sig = 0

    def tick(self, pr, kn, hour, src_ok=True, force_invalid=False):
        plaus = all((-50.0 <= pr[h] <= 400.0) for h in range(48) if kn[h])
        valid = src_ok and kn[hour] and not force_invalid and plaus
        pnow = pr[hour] if kn[hour] else 0.0
        win = [pr[h] for h in range(hour, hour + 24) if kn[h]]
        nwin = len(win)
        rank = 1 + sum(1 for p in win if p < pnow) if kn[hour] else 0
        spread = (max(win) - min(win)) if win else 0.0
        miss = 24 - nwin
        er, el = self.er - miss, self.el - miss
        tom_all = all(kn[24:48])
        alm_tom = hour >= self.ah and not tom_all
        if not valid or alm_tom:
            s = 0
        elif pnow <= 0.0:
            s = 1
        elif spread < self.ms:
            s = 0
        else:
            s = self.sig
            if s == 1 and rank > self.cl:
                s = 0
            elif s == 2 and rank < el:
                s = 0
            if s == 0:
                if rank <= self.cr:
                    s = 1
                elif rank >= er:
                    s = 2
        self.sig = s
        return dict(valid=valid, pnow=pnow, rank=rank, spread=spread, signal=s, alm_tom=alm_tom, nwin=nwin)


# ---------------------------------------------------------------- FB_SCHED
def plan(cars, now_s, pr, kn, bld_fc, limit_kw=120.0, cap_margin=0.05, p3=11.0, p1=3.7):
    """cars: list of dict(dep, req, sess, phk, single, cls, plug). Returns per car (mode, risk, plan[48], cost)."""
    base = (now_s // 86400) * 86400
    now_rel = now_s - base
    h_now = now_rel // 3600
    frac0 = (3600 - now_rel % 3600) / 3600.0
    cap = [0.0] * 48
    for h in range(h_now, 48):
        c = max(0.0, limit_kw * (1.0 - cap_margin) - bld_fc[h])
        cap[h] = c * (frac0 if h == h_now else 1.0)
    out = [dict(mode=0, risk=False, plan=[0.0] * 48, cost=0.0) for _ in cars]
    order = sorted([i for i, c in enumerate(cars) if c["plug"] and c["dep"] >= 0 and c["req"] > 0],
                   key=lambda i: (cars[i]["dep"], i))
    for i, c in enumerate(cars):
        if not c["plug"]:
            continue
        if c["req"] > 0 and c["sess"] >= c["req"] - 0.05:
            out[i]["mode"] = 5
        elif i not in order:
            out[i]["mode"] = 4 if c["cls"] == 3 else 1
    for i in order:
        c, o = cars[i], out[i]
        if o["mode"] == 5:
            continue
        rem = c["req"] - c["sess"]
        pw = p1 if (c["phk"] and c["single"]) else p3
        d_rel = c["dep"] - base
        if d_rel <= now_rel:  # departure passed, car still here: at risk, at once
            need, beyond = rem, 0.0
        else:
            need, beyond = choose(c, o, rem, pw, d_rel, now_rel, h_now, cap, pr, kn)
        if need > beyond + 1e-3:
            # at risk: at once from now, its energy taken from the capacity
            o["mode"], o["risk"], o["cost"] = 3, True, 0.0
            o["plan"] = [0.0] * 48
            need = rem
            for h in range(h_now, 48):
                f = frac0 if h == h_now else 1.0
                take = min(pw * f, need)
                o["plan"][h] = take
                cap[h] = max(0.0, cap[h] - take)
                need -= take
                if need <= 1e-6:
                    break
        else:
            o["mode"] = 2
            for h in range(48):
                cap[h] = max(0.0, cap[h] - o["plan"][h])
    return out


def choose(c, o, rem, pw, d_rel, now_rel, h_now, cap, pr, kn):
    """cheapest known hours first, then unknown ones earliest first; returns (kWh not placed, kWh beyond index 47)."""
    h_end = min((d_rel - 1) // 3600, 47)
    e = [0.0] * 48
    for h in range(h_now, h_end + 1):
        f = (min(d_rel, (h + 1) * 3600) - max(now_rel, h * 3600)) / 3600.0
        e[h] = min(pw * f, cap[h])
    beyond = pw * max(0, d_rel - 48 * 3600) / 3600.0
    chosen = [False] * 48
    need = rem
    while need > 1e-6:
        best = -1
        for h in range(h_now, h_end + 1):  # cheapest known (equal: earlier)
            if not chosen[h] and kn[h] and e[h] > 1e-4 and (best < 0 or pr[h] < pr[best]):
                best = h
        if best < 0:
            for h in range(h_now, h_end + 1):  # then unknown, earliest first
                if not chosen[h] and not kn[h] and e[h] > 1e-4:
                    best = h
                    break
        if best < 0:
            break
        chosen[best] = True
        take = min(e[best], need)
        o["plan"][best] = take
        if kn[best]:
            o["cost"] += take * pr[best]
        need -= take
    return need, beyond


def bld_weekday():
    """forecast building kW (weekday: 25 night, 90 08..17, +30 kitchen 11..13), both days."""
    f = []
    for h in range(48):
        hh = h % 24
        v = 90.0 if 8 <= hh < 17 else 25.0
        if 11 <= hh < 13:
            v += 30.0
        f.append(v)
    return f


def car(dep, req, sess=0.0, cls=2, phk=False, single=False):
    return dict(dep=dep, req=req, sess=sess, cls=cls, phk=phk, single=single, plug=True)


def main():
    pd = 0  # profile day = model day 0
    pr, kn = profile_array(0, pd)
    bld = bld_weekday()
    now = 18 * 3600
    dep = 86400 + 7 * 3600

    # test 10, 22 kWh
    r = plan([car(dep, 22.0)], now, pr, kn, bld)[0]
    p = {h: round(v, 3) for h, v in enumerate(r["plan"]) if v > 0}
    print("T10 22 kWh:", r["mode"], p, "cost %.2f c" % r["cost"])
    assert r["mode"] == 2 and p == {26: 11.0, 27: 11.0}
    # test 10, 30 kWh
    r = plan([car(dep, 30.0)], now, pr, kn, bld)[0]
    p = {h: round(v, 3) for h, v in enumerate(r["plan"]) if v > 0}
    print("T10 30 kWh:", r["mode"], p, "cost %.2f c" % r["cost"])
    assert r["mode"] == 2 and p == {26: 11.0, 27: 11.0, 28: 8.0} and abs(r["cost"] - 71.4) < 1e-6
    # hourly replan at 02:00 tomorrow with 0 delivered, at 03:00 with 11 delivered
    pr1, kn1 = profile_array(1, pd)
    r = plan([car(7 * 3600 + 86400, 30.0)], 86400 + 2 * 3600, pr1, kn1, bld)[0]
    print("T10 replan 02:00 (day 1, index 2..):", {h: round(v, 3) for h, v in enumerate(r["plan"]) if v > 0})
    r = plan([car(7 * 3600 + 86400, 30.0, sess=11.0)], 86400 + 3 * 3600, pr1, kn1, bld)[0]
    print("T10 replan 03:00, 11 kWh in:", {h: round(v, 3) for h, v in enumerate(r["plan"]) if v > 0})
    # test 11: 40 kWh in 3 h
    r = plan([car(now + 3 * 3600, 40.0)], now, pr, kn, bld)[0]
    print("T11 40 kWh in 3 h:", r["mode"], r["risk"], {h: round(v, 3) for h, v in enumerate(r["plan"]) if v > 0})
    assert r["mode"] == 3 and r["risk"]
    # 12 cars, same departure: the capacity spreads them (cap at night 114 - 25 = 89 kW -> 8 cars per hour)
    rs = plan([car(dep, 22.0) for _ in range(12)], now, pr, kn, bld)
    tot = [sum(o["plan"][h] for o in rs) for h in range(48)]
    print("12 cars x 22 kWh, kWh by hour:", {h: round(v, 2) for h, v in enumerate(tot) if v > 0},
          "risk:", sum(o["risk"] for o in rs))
    assert max(tot) <= 89.0 + 1e-6
    # single-phase car learnt: 3.7 kW
    r = plan([car(dep, 22.0, phk=True, single=True)], now, pr, kn, bld)[0]
    print("single-phase 22 kWh:", r["mode"], {h: round(v, 2) for h, v in enumerate(r["plan"]) if v > 0},
          "cost %.2f" % r["cost"])
    # tomorrow unknown: unknown hours only after the known ones
    pr2, kn2 = profile_array(0, pd, tom_missing=True)
    r = plan([car(dep, 30.0)], now, pr2, kn2, bld)[0]
    print("tomorrow unknown, 30 kWh:", r["mode"], {h: round(v, 2) for h, v in enumerate(r["plan"]) if v > 0})

    # signal over two profile days (day 0 = ProfDay, then day 1), shift at midnight
    sp = Spot()
    print("\nhour  day0: price rank sig | day1: price rank sig")
    rows = {}
    for day in (0, 1):
        prd, knd = profile_array(day, pd)
        for hr in range(24):
            s = sp.tick(prd, knd, hr)
            rows.setdefault(hr, []).append((s["pnow"], s["rank"], s["signal"], s["spread"]))
    for hr in range(24):
        a, b = rows[hr]
        print("%02d   %6.1f %3d %2d | %6.1f %3d %2d" % (hr, a[0], a[1], a[2], b[0], b[1], b[2]))
    # tomorrow missing: alarm at 18:00
    sp = Spot()
    prm, knm = profile_array(0, pd, tom_missing=True)
    for hr in (16, 17, 18, 23):
        s = sp.tick(prm, knm, hr)
        print("tomorrow missing, %02d:00: rank %d of %d known, signal %d, alarm %s"
              % (hr, s["rank"], s["nwin"], s["signal"], s["alm_tom"]))
    s = Spot().tick(pr, kn, 18, force_invalid=True)
    print("invalid: signal", s["signal"], "valid", s["valid"])


if __name__ == "__main__":
    main()
