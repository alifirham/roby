import itertools, os, time, pandas as pd, numpy as np
from bt import load_m1, resample, Sim, stats, atr
from scalp import *
m1 = load_m1(); m5 = resample(m1, "5min"); h1 = resample(m1, "1h"); d1 = resample(m1, "1D"); d1 = d1[d1.index.weekday < 5]
datr = atr(d1, 14).shift(1)
sim = Sim(m1); IS = pd.Timestamp("2025-01-01")
days = m1.index.normalize().nunique()
G = []
for rm, rr, slm, w in itertools.product((15, 30), (1.0, 2.0), ("opp", "mid"), (("LDN",), ("NY",), ("LDN", "NY"))):
    G.append((f"ORB rng{rm} rr{rr} {slm} {'+'.join(w)}", lambda rm=rm, rr=rr, slm=slm, w=w: orb(m1, rm, rr, slm, which=w)))
for n, rr, s, sw in itertools.product((20,), (1.0, 1.5, 2.5), ((7, 20), (12, 20)), (0, 1)):
    G.append((f"EMA pullback rr{rr} sess{s} swing{sw}", lambda n=n, rr=rr, s=s, sw=sw: ema_pullback(m5, h1, n, rr, sess=s, swing=sw)))
for lo, rr, sl in itertools.product((5, 10), (0.7, 1.0, 1.5), (1.0, 2.0)):
    G.append((f"RSI2 lo{lo} rr{rr} sl{sl}", lambda lo=lo, rr=rr, sl=sl: rsi2(m5, h1, lo, rr, sl)))
for k, rr, s in itertools.product((2.0, 2.5), (0.7, 1.0, 1.5), ((0, 6), (20, 24))):
    G.append((f"BB fade k{k} rr{rr} sess{s}", lambda k=k, rr=rr, s=s: bb_fade(m5, 20, k, rr, sess=s)))
for n, rr, tr in itertools.product((12, 24, 48), (1.5, 2.5, None), (None, 2.0)):
    if rr is None and tr is None: continue
    G.append((f"M5 breakout n{n} rr{rr} trail{tr}", lambda n=n, rr=rr, tr=tr: m5_breakout(m5, h1, n, rr, trail_atr=tr)))
for k, rr, tr in itertools.product((1.5, 2.0, 3.0), (1.0, 2.0), (True, False)):
    G.append((f"Momentum candle k{k} rr{rr} trend{tr}", lambda k=k, rr=rr, tr=tr: momo(m5, h1, k, rr, trend=tr)))
rows = []
for name, fn in G:
    t0 = time.time()
    tr = sim.run(fn(), one_at_a_time=True)
    if len(tr) < 50:
        continue
    a, b, s = stats(tr[tr.t < IS]), stats(tr[tr.t >= IS]), stats(tr)
    rows.append(dict(name=name, fam=name.split(" rr")[0].split(" rng")[0].split(" lo")[0].split(" k")[0].split(" n")[0],
                     n=s["n"], per_day=round(s["n"] / days, 2), win=s["win"], pf=s["pf"], expR=s["expR"], totR=s["totR"],
                     dd=s["maxDD_R"], is_exp=a.get("expR"), oos_exp=b.get("expR"), cost_R=round(np.median(0.55 / tr.risk), 3)))
    print(rows[-1], round(time.time() - t0, 1), "s", flush=True)
df = pd.DataFrame(rows)
df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "scalp_grid.csv"), index=False)
