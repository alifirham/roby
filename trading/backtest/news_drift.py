"""Ujian drift news (jam/hari, bukan minit): sebelum news, dan selepas kejutan besar.
Pulangan diukur dalam unit ATR harian supaya boleh banding antara tahun. t-stat > 2 = mungkin bukan nasib."""
import numpy as np, pandas as pd
from bt import load_m1, resample, atr
from news import load_events

m1 = load_m1()
ev = load_events(); ev = ev[(ev.t >= m1.index[0] + pd.Timedelta(days=3)) & (ev.t <= m1.index[-1] - pd.Timedelta(days=8))]
close = m1["close"]
d1 = resample(m1, "1D"); d1 = d1[d1.index.weekday < 5]
datr = atr(d1, 14).shift(1)


def px(t):
    i = close.index.searchsorted(t)  # harga pertama pada/selepas t
    return close.iloc[min(i, len(close) - 1)]


def unit(t):
    return datr.asof(t.normalize())


def tstat(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    return len(x), x.mean(), x.mean() / x.std(ddof=1) * np.sqrt(len(x)), (x > 0).mean() * 100

# drift purata emas (long) untuk tempoh yang sama, sebagai garis asas
rng = np.random.default_rng(0)
rand_t = pd.to_datetime(rng.choice(close.index[(close.index > ev.t.min()) & (close.index < ev.t.max())], 3000))


def baseline(h_from, h_to):
    v = [(px(t + pd.Timedelta(hours=h_to)) - px(t + pd.Timedelta(hours=h_from))) / unit(t) for t in rand_t]
    return np.nanmean(v)

print("=== 1. Drift SEBELUM news (BUY emas, keluar 1 minit sebelum news) ===")
for g in (["FOMC"], ["CPI"], ["NFP"], ["FOMC", "CPI", "NFP"]):
    e = ev[ev.group.isin(g)]
    for hb in (24, 4):
        r = [(px(t - pd.Timedelta(minutes=1)) - px(t - pd.Timedelta(hours=hb))) / unit(t) for t in e.t]
        n, m, ts, w = tstat(r)
        print(f"{'+'.join(g):15s} {hb:2d}j sebelum: n {n:3d}  purata {m:+.3f} ATR  t {ts:+.2f}  naik {w:.0f}%   (biasa {baseline(0, hb):+.3f})")

print("\n=== 2. Drift SELEPAS kejutan besar (arah ikut kejutan, masuk T+15 minit) ===")
ev2 = ev[ev.surprise.notna() & (ev.surprise != 0)].copy()
ev2["mag"] = (ev2.actual - ev2.forecast).abs()
ev2["big"] = ev2.groupby("group").mag.transform(lambda s: s >= s.quantile(0.5))
for lab, e in (("Semua kejutan", ev2), ("Kejutan besar (separuh atas)", ev2[ev2.big]),
               ("NFP/CPI/FOMC besar", ev2[ev2.big & ev2.group.isin(["NFP", "CPI", "FOMC"])])):
    for hd in (4, 24, 72, 120):
        side = -e.surprise.values
        r = [s * (px(t + pd.Timedelta(hours=hd)) - px(t + pd.Timedelta(minutes=15))) / unit(t) for t, s in zip(e.t, side)]
        n, m, ts, w = tstat(r)
        print(f"{lab:30s} pegang {hd:3d}j: n {n:3d} purata {m:+.3f} ATR  t {ts:+.2f}  betul {w:.0f}%")

print("\n=== 3. Ikut reaksi 4 jam pertama, pegang beberapa hari ===")
e = ev[ev.group.isin(["NFP", "CPI", "FOMC", "PCE", "PPI", "Retail"])]
for hd in (24, 72, 120):
    r = []
    for t in e.t:
        re = px(t + pd.Timedelta(hours=4)) - px(t - pd.Timedelta(minutes=1))
        s = np.sign(re)
        r.append(s * (px(t + pd.Timedelta(hours=4 + hd)) - px(t + pd.Timedelta(hours=4))) / unit(t))
    n, m, ts, w = tstat(r)
    print(f"ikut reaksi, pegang {hd:3d}j: n {n} purata {m:+.3f} ATR  t {ts:+.2f}  betul {w:.0f}%")
    r2 = [-x for x in r]
    n, m, ts, w = tstat(r2)
    print(f"lawan reaksi, pegang {hd:3d}j: n {n} purata {m:+.3f} ATR  t {ts:+.2f}")

print("\n=== 4. Semakan: buang kesan trend naik emas (pulangan - drift biasa) ===")
for lab, e in (("Semua kejutan", ev2), ("Kejutan besar", ev2[ev2.big])):
    side = -e.surprise.values
    print(f"{lab}: SELL emas {np.mean(side < 0) * 100:.0f}% / BUY {np.mean(side > 0) * 100:.0f}%")
    for hd in (72, 120):
        b = baseline(0.25, hd)
        r = [s * ((px(t + pd.Timedelta(hours=hd)) - px(t + pd.Timedelta(minutes=15))) / unit(t) - b) for t, s in zip(e.t, side)]
        n, m, ts, w = tstat(r)
        print(f"   pegang {hd}j, selepas buang drift ({b:+.3f}): purata {m:+.3f} ATR  t {ts:+.2f}")
    for yr, g in e.groupby(e.t.dt.year):
        s = -g.surprise.values
        r = [x * (px(t + pd.Timedelta(hours=120)) - px(t + pd.Timedelta(minutes=15))) / unit(t) for t, x in zip(g.t, s)]
        print(f"   {yr}: n {len(r)} purata {np.nanmean(r):+.3f} ATR")
