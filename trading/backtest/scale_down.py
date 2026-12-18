"""Teknik H4 yang menjadi, dikecilkan timeframe (parameter lain kekal)."""
import itertools, os, pandas as pd, numpy as np, bt
from bt import load_m1, resample, Sim, stats, atr, ema
from sd_mtf import sd_mtf

def breakout_tf(tf, filt, bar_min, n=40, sl_atr=2.0, rr=3.0, ema_n=200, hold_bars=90):
    """Breakout n bar pada tf, penapis: close bar filt yang sudah tutup vs EMA ema_n."""
    a = atr(tf, 14).values
    hh = tf.high.rolling(n).max().shift(1).values; ll = tf.low.rolling(n).min().shift(1).values
    e = ema(filt.close, ema_n)
    up = (filt.close > e).shift(1).reindex(tf.index, method="ffill").fillna(False).values
    dn = (filt.close < e).shift(1).reindex(tf.index, method="ffill").fillna(False).values
    c = tf.close.values; out = []
    for i in range(n + 1, len(tf)):
        s = 1 if (c[i] > hh[i] and up[i]) else (-1 if (c[i] < ll[i] and dn[i]) else 0)
        if not s: continue
        ts = tf.index[i]; d = sl_atr * a[i]
        out.append(dict(t=ts + pd.Timedelta(minutes=bar_min), side=s, sl=c[i] - s * d, tp=c[i] + s * rr * d,
                        exit_by=ts + pd.Timedelta(minutes=bar_min * hold_bars), tag="BO"))
    return out

m1 = load_m1()
R = {k: resample(m1, v) for k, v in dict(M1="1min", M5="5min", M15="15min", M30="30min", H1="1h", H4="4h", D1="1D").items()}
R["D1"] = R["D1"][R["D1"].index.weekday < 5]
MIN = dict(M1=1, M5=5, M15=15, M30=30, H1=60, H4=240, D1=1440)
days = m1.index.normalize().nunique(); IS = pd.Timestamp("2025-01-01")
sim = Sim(m1)

def show(name, od, one=True):
    tr = sim.run(od, one_at_a_time=one)
    if len(tr) < 20: print(f"{name:42s} trade terlalu sikit"); return
    a, b, s = tr.r[tr.t < IS].mean(), tr.r[tr.t >= IS].mean(), stats(tr)
    cost = np.median(0.55 / tr.risk)
    print(f"{name:42s} {len(tr)/days:5.2f}/hari  menang {s['win']:4.1f}%  PF {s['pf']:.2f}  purata {s['expR']:+.3f}R  IS {a:+.3f}  OOS {b:+.3f}  kos {cost:.2f}R  jumlah {s['totR']:+.0f}R", flush=True)

print("=== Teknik A: breakout 40 bar, SL 2 ATR, TP 3R ===")
for tf, ft in (("H4","D1"),("H1","D1"),("H1","H4"),("M30","H4"),("M15","D1"),("M15","H1"),("M5","H1"),("M5","M15"),("M1","M5")):
    show(f"A {tf} + penapis EMA200 {ft}", breakout_tf(R[tf], R[ft], MIN[tf]))

print("\n=== Teknik B: zon S/D + BOS + trend D1 ===")
for h, l in (("H4","M15"),("H1","M5"),("H1","M15"),("M30","M5"),("M15","M1"),("M15","M5")):
    od = sd_mtf(R[h], R[l], R["D1"], MIN[h], MIN[l], k=1.5, rr=3.0, bos=8, win=max(2, MIN[h]*6//60), trend=True,
                life=60, hold_h=max(4, MIN[h]*30//60))
    show(f"B zon {h} -> BOS {l}", od, one=False)
