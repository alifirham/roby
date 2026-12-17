import itertools, os, pandas as pd, numpy as np, bt
from bt import load_m1, resample, Sim, stats
from scalp import *
m1 = load_m1(); m5 = resample(m1, "5min"); m15 = resample(m1, "15min"); h1 = resample(m1, "1h")
d1 = resample(m1, "1D"); d1 = d1[d1.index.weekday < 5]
days = m1.index.normalize().nunique(); IS = pd.Timestamp("2025-01-01")
m1z = m1.copy(); m1z["spread"] = 0.0
G = [
 ("EMA pullback M5", lambda: ema_pullback(m5, h1, 20, 1.5)),
 ("EMA pullback M15", lambda: [dict(o, t=o["t"] + pd.Timedelta(minutes=10)) for o in ema_pullback(m15, h1, 20, 1.5, hold_min=480)]),
 ("RSI2 M5", lambda: rsi2(m5, h1, 10, 1.0, 1.5)),
 ("RSI2 M15", lambda: [dict(o, t=o["t"] + pd.Timedelta(minutes=10)) for o in rsi2(m15, h1, 10, 1.0, 1.5, hold_min=240)]),
 ("M5 breakout", lambda: m5_breakout(m5, h1, 24, 2.5)),
 ("M15 breakout", lambda: [dict(o, t=o["t"] + pd.Timedelta(minutes=10)) for o in m5_breakout(m15, h1, 24, 2.5, hold_min=720)]),
 ("BB fade Asia M5", lambda: bb_fade(m5, 20, 2.0, 1.0)),
 ("ORB NY 30m", lambda: orb(m1, 30, 1.0, "opp", which=("NY",))),
 ("PDH/PDL breakout", lambda: pdhl(m5, d1, "break", 2.0)),
 ("PDH/PDL fade", lambda: pdhl(m5, d1, "fade", 1.5)),
 ("PDH/PDL fade rr2.5", lambda: pdhl(m5, d1, "fade", 2.5)),
]
for name, fn in G:
    od = fn()
    res = {}
    for lab, data, es, sl in (("tanpa kos", m1z, 0.0, 0.0), ("ECN ~0.15", m1z, 0.15, 0.03), ("biasa", m1, 0.10, 0.05)):
        bt.EXTRA_SPREAD, bt.SLIP = es, sl
        tr = Sim(data).run(od, one_at_a_time=True)
        res[lab] = (round(tr.r.mean(), 3), round(tr.r[tr.t < IS].mean(), 3), round(tr.r[tr.t >= IS].mean(), 3))
    print(f"{name:20s} {len(tr)/days:4.2f}/hari | " + " | ".join(f"{k}: {v[0]:+.3f} (IS {v[1]:+.3f} OOS {v[2]:+.3f})" for k, v in res.items()), flush=True)
