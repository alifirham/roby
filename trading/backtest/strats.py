"""Calon teknik. Setiap fungsi pulangkan senarai order untuk Sim.run(). Masa = UTC."""
import numpy as np, pandas as pd
from bt import atr, ema, rsi


def _day_end(ts, hour):
    d = ts.normalize() + pd.Timedelta(hours=hour)
    return d if d > ts else d + pd.Timedelta(days=1)


# ---------------------------------------------------------------- A. Breakout julat Asia
def asia_breakout(m5, r_start=0, r_end=7, cutoff=13, close_h=20, rr=2.0, sl_mode="mid",
                  min_w_atr=0.3, max_w_atr=1.5, trend_n=0, daily=None, both=False):
    """Julat r_start..r_end UTC. Close M5 pertama di luar julat sebelum cutoff -> masuk bar seterusnya.
    sl_mode: 'mid' (tengah julat) atau 'opp' (sisi bertentangan). Tapis lebar julat ikut ATR harian."""
    orders = []
    datr = atr(daily, 14).shift(1)
    dema = ema(daily["close"], trend_n).shift(1) if trend_n else None
    for day, g in m5.groupby(m5.index.normalize()):
        if day.weekday() >= 5 or day not in datr.index or np.isnan(datr.get(day, np.nan)):
            continue
        rng = g[(g.index.hour >= r_start) & (g.index.hour < r_end)]
        if len(rng) < (r_end - r_start) * 10:
            continue
        hi, lo = rng["high"].max(), rng["low"].min()
        w = hi - lo
        a = datr[day]
        if not (min_w_atr * a <= w <= max_w_atr * a):
            continue
        after = g[(g.index.hour >= r_end) & (g.index.hour < cutoff)]
        taken = set()
        for ts, row in after.iterrows():
            side = 1 if row["close"] > hi else (-1 if row["close"] < lo else 0)
            if side == 0 or side in taken:
                continue
            if dema is not None and day in dema.index:
                if (side > 0) != (daily["close"].shift(1)[day] > dema[day]):
                    continue
            nxt = ts + pd.Timedelta(minutes=5)
            ref = row["close"]
            sl = (hi + lo) / 2 if sl_mode == "mid" else (lo if side > 0 else hi)
            risk = abs(ref - sl)
            tp = ref + side * rr * risk
            orders.append(dict(t=nxt, side=side, sl=sl, tp=tp, exit_by=day + pd.Timedelta(hours=close_h), tag="AB"))
            taken.add(side)
            if not both:
                break
    return orders


# ---------------------------------------------------------------- B. Trend + pullback
def trend_pullback(m15, h1, fast=50, slow=200, rsi_n=14, rsi_lo=40, rsi_hi=60, sl_atr=1.5, rr=2.0,
                   sess=(7, 20), max_hold_h=24, swing=0):
    """Trend H1 (EMA fast vs slow + harga di atas EMA slow). M15: RSI turun bawah rsi_lo lalu naik semula -> buy."""
    ef, es = ema(h1["close"], fast), ema(h1["close"], slow)
    up = ((ef > es) & (h1["close"] > es)).shift(1)   # guna bar H1 yang dah tutup
    dn = ((ef < es) & (h1["close"] < es)).shift(1)
    up = up.reindex(m15.index, method="ffill").fillna(False)
    dn = dn.reindex(m15.index, method="ffill").fillna(False)
    r = rsi(m15["close"], rsi_n)
    a = atr(m15, 14)
    cross_up = (r.shift(1) < rsi_lo) & (r >= rsi_lo)
    cross_dn = (r.shift(1) > rsi_hi) & (r <= rsi_hi)
    hh = m15["high"].rolling(swing).max() if swing else None
    ll = m15["low"].rolling(swing).min() if swing else None
    orders = []
    for ts in m15.index[(cross_up & up) | (cross_dn & dn)]:
        if not (sess[0] <= ts.hour < sess[1]) or ts.weekday() >= 5:
            continue
        side = 1 if cross_up[ts] else -1
        c = m15.at[ts, "close"]
        if swing:
            sl = ll[ts] - 0.3 * a[ts] if side > 0 else hh[ts] + 0.3 * a[ts]
            if abs(c - sl) > 3 * a[ts] or abs(c - sl) < 0.5 * a[ts]:
                sl = c - side * sl_atr * a[ts]
        else:
            sl = c - side * sl_atr * a[ts]
        tp = c + side * rr * abs(c - sl)
        orders.append(dict(t=ts + pd.Timedelta(minutes=15), side=side, sl=sl, tp=tp,
                           exit_by=ts + pd.Timedelta(hours=max_hold_h), tag="TP"))
    return orders


# ---------------------------------------------------------------- C. Zon supply/demand
def sd_zones(tf, h1=None, k_imp=2.0, valid_bars=96, rr=2.0, buf_atr=0.2, trend=True, fast=50, slow=200,
             max_hold_h=24, sess=(1, 20), bar_min=15):
    """Impuls = candle badan >= k_imp*ATR. Zon = candle sebelum impuls (base).
    Demand: [low base, max(open,close) base]. Supply: [min(open,close) base, high base].
    Sentuhan pertama sahaja, limit order di tepi proksimal, SL di tepi distal +- buffer."""
    a = atr(tf, 14)
    body = (tf["close"] - tf["open"])
    if trend and h1 is not None:
        ef, es = ema(h1["close"], fast), ema(h1["close"], slow)
        upt = (ef > es).shift(1).reindex(tf.index, method="ffill").fillna(False)
    o, h, l, c = tf["open"].values, tf["high"].values, tf["low"].values, tf["close"].values
    idx = tf.index
    A = a.values
    B = body.values
    orders = []
    for i in range(20, len(tf) - 2):
        if abs(B[i]) < k_imp * A[i - 1]:
            continue
        side = 1 if B[i] > 0 else -1
        if trend and h1 is not None and bool(upt.iloc[i]) != (side > 0):
            continue
        b = i - 1
        if side > 0:
            prox, dist = max(o[b], c[b]), l[b]
            sl = dist - buf_atr * A[i]
        else:
            prox, dist = min(o[b], c[b]), h[b]
            sl = dist + buf_atr * A[i]
        risk = abs(prox - sl)
        if risk <= 0.2 * A[i] or risk > 2.5 * A[i]:
            continue
        t_start = idx[i] + pd.Timedelta(minutes=bar_min)  # bar selepas impuls
        if not (sess[0] <= idx[i].hour < sess[1]) or idx[i].weekday() >= 5:
            continue
        tp = prox + side * rr * risk
        expire = idx[min(i + valid_bars, len(idx) - 1)]
        orders.append(dict(t=t_start, side=side, entry=prox, sl=sl, tp=tp, expire=expire,
                           exit_by=expire + pd.Timedelta(hours=max_hold_h), tag="SD"))
    return orders


# ---------------------------------------------------------------- D. Donchian trend
def donchian(h1, n=55, sl_atr=2.0, rr=3.0, max_hold_h=240, longs=True, shorts=True):
    a = atr(h1, 14)
    hh = h1["high"].rolling(n).max().shift(1)
    ll = h1["low"].rolling(n).min().shift(1)
    orders = []
    for ts in h1.index[n + 1:]:
        c = h1.at[ts, "close"]
        side = 1 if (longs and c > hh[ts]) else (-1 if (shorts and c < ll[ts]) else 0)
        if not side:
            continue
        sl = c - side * sl_atr * a[ts]
        tp = c + side * rr * sl_atr * a[ts]
        orders.append(dict(t=ts + pd.Timedelta(hours=1), side=side, sl=sl, tp=tp,
                           exit_by=ts + pd.Timedelta(hours=max_hold_h), tag="DC"))
    return orders


# ---------------------------------------------------------------- E. Breakout trend dengan penapis D1 + trailing
def trend_breakout(tf, d1, n=40, sl_atr=2.0, rr=None, trail_atr=None, ema_n=100, filt="ema",
                   max_hold_h=24 * 15, bar_h=1, cooldown=0):
    """Long bila close TF > tertinggi n bar & D1 dalam trend naik (close D1 semalam > EMA ema_n).
    Short sebaliknya. SL = sl_atr*ATR(TF). Keluar: TP rr*risk (jika rr) dan/atau trailing trail_atr*ATR."""
    a = atr(tf, 14)
    hh = tf["high"].rolling(n).max().shift(1)
    ll = tf["low"].rolling(n).min().shift(1)
    dc = d1["close"]
    if filt == "ema":
        e = ema(dc, ema_n)
        up_d, dn_d = (dc > e), (dc < e)
    elif filt == "slope":
        e = ema(dc, ema_n)
        up_d, dn_d = (dc > e) & (e > e.shift(5)), (dc < e) & (e < e.shift(5))
    else:
        up_d = dn_d = pd.Series(True, index=d1.index)
    # D1 bar label = tarikh; hanya guna hari yang SUDAH tutup -> shift(1) lalu ffill ke TF
    up = up_d.shift(1).reindex(tf.index.normalize()).fillna(False).values
    dn = dn_d.shift(1).reindex(tf.index.normalize()).fillna(False).values
    c = tf["close"].values
    H, L, A = hh.values, ll.values, a.values
    orders = []
    last = -10**9
    for i in range(n + 1, len(tf)):
        side = 1 if (c[i] > H[i] and up[i]) else (-1 if (c[i] < L[i] and dn[i]) else 0)
        if not side or i - last < cooldown:
            continue
        ts = tf.index[i]
        if ts.weekday() >= 5:
            continue
        dist = sl_atr * A[i]
        sl = c[i] - side * dist
        tp = c[i] + side * rr * dist if rr else None
        od = dict(t=ts + pd.Timedelta(hours=bar_h), side=side, sl=sl, tp=tp,
                  exit_by=ts + pd.Timedelta(hours=max_hold_h), tag="TB")
        if trail_atr:
            od["trail"] = trail_atr * A[i]
        orders.append(od)
        last = i
    return orders
