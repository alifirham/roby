"""Calon teknik scalping XAUUSD (M1/M5). Semua masa UTC. Pulang order untuk Sim.run(one_at_a_time=True)."""
import numpy as np, pandas as pd
from bt import atr, ema, rsi


def _sess_mask(idx, h0, h1):
    h = idx.hour
    return (h >= h0) & (h < h1) if h0 < h1 else ((h >= h0) | (h < h1))


def _trend_h1(m5, h1, fast=50, slow=200):
    ef, es = ema(h1.close, fast), ema(h1.close, slow)
    up = ((ef > es) & (h1.close > ef)).shift(1).reindex(m5.index, method="ffill").fillna(False).values
    dn = ((ef < es) & (h1.close < ef)).shift(1).reindex(m5.index, method="ffill").fillna(False).values
    return up, dn


def _mk(ts, side, ref, sl, rr, hold_min, step, tag, trail=None):
    risk = abs(ref - sl)
    od = dict(t=ts + pd.Timedelta(minutes=step), side=side, sl=sl, tp=ref + side * rr * risk if rr else None,
              exit_by=ts + pd.Timedelta(minutes=step + hold_min), tag=tag)
    if trail:
        od["trail"] = trail
    return od


# A. Opening range breakout (London 08:00 London, NY 09:30 New York; ikut DST)
def orb(m1, rng_min=15, rr=1.5, sl_mode="opp", hold_min=180, which=("LDN", "NY"), max_w_atr=1.0, daily_atr=None):
    out = []
    days = pd.Index(m1.index.normalize().unique())
    for d in days:
        if d.weekday() >= 5:
            continue
        for w in which:
            tz, hh, mm = ("Europe/London", 8, 0) if w == "LDN" else ("America/New_York", 9, 30)
            loc = pd.Timestamp(d.year, d.month, d.day, hh, mm, tz=tz).tz_convert("UTC").tz_localize(None)
            r = m1.loc[loc:loc + pd.Timedelta(minutes=rng_min) - pd.Timedelta(seconds=1)]
            if len(r) < rng_min * 0.7:
                continue
            hi, lo = r.high.max(), r.low.min()
            if daily_atr is not None:
                a = daily_atr.asof(d)
                if not np.isnan(a) and hi - lo > max_w_atr * a * 0.25:
                    continue
            after = m1.loc[loc + pd.Timedelta(minutes=rng_min):loc + pd.Timedelta(minutes=rng_min + 90)]
            c = after.close.values
            iu = np.argmax(c > hi) if (c > hi).any() else None
            idn = np.argmax(c < lo) if (c < lo).any() else None
            if iu is None and idn is None:
                continue
            side = 1 if (idn is None or (iu is not None and iu < idn)) else -1
            k = iu if side > 0 else idn
            ts, ref = after.index[k], c[k]
            sl = (lo if side > 0 else hi) if sl_mode == "opp" else (hi + lo) / 2
            if abs(ref - sl) < 0.8:
                continue
            out.append(_mk(ts, side, ref, sl, rr, hold_min, 1, "ORB" + w))
    return out


# B. Pullback ke EMA dalam trend (M5 + H1)
def ema_pullback(m5, h1, n=20, rr=1.5, sl_atr=1.2, hold_min=120, sess=(7, 20), swing=0):
    up, dn = _trend_h1(m5, h1)
    e = ema(m5.close, n).values; e2 = ema(m5.close, 50).values
    a = atr(m5, 14).values
    o, h, l, c = m5.open.values, m5.high.values, m5.low.values, m5.close.values
    sm = _sess_mask(m5.index, *sess)
    ll = pd.Series(l).rolling(5).min().values; hh = pd.Series(h).rolling(5).max().values
    out = []
    for i in range(60, len(m5) - 1):
        if not sm[i]:
            continue
        if up[i] and e[i] > e2[i] and l[i] <= e[i] and c[i] > e[i] and c[i] > o[i]:
            sl = (ll[i] - 0.2 * a[i]) if swing else c[i] - sl_atr * a[i]
            out.append(_mk(m5.index[i], 1, c[i], sl, rr, hold_min, 5, "EPB"))
        elif dn[i] and e[i] < e2[i] and h[i] >= e[i] and c[i] < e[i] and c[i] < o[i]:
            sl = (hh[i] + 0.2 * a[i]) if swing else c[i] + sl_atr * a[i]
            out.append(_mk(m5.index[i], -1, c[i], sl, rr, hold_min, 5, "EPB"))
    return out


# C. RSI(2) mean reversion ikut trend H1
def rsi2(m5, h1, lo=10, rr=1.0, sl_atr=1.5, hold_min=60, sess=(7, 20)):
    up, dn = _trend_h1(m5, h1)
    r = rsi(m5.close, 2).values; a = atr(m5, 14).values; c = m5.close.values
    sm = _sess_mask(m5.index, *sess)
    out = []
    for i in range(60, len(m5) - 1):
        if not sm[i]:
            continue
        if up[i] and r[i] < lo:
            out.append(_mk(m5.index[i], 1, c[i], c[i] - sl_atr * a[i], rr, hold_min, 5, "RSI2"))
        elif dn[i] and r[i] > 100 - lo:
            out.append(_mk(m5.index[i], -1, c[i], c[i] + sl_atr * a[i], rr, hold_min, 5, "RSI2"))
    return out


# D. Bollinger fade (julat), sesi Asia
def bb_fade(m5, n=20, k=2.0, rr=1.0, sl_atr=1.0, hold_min=60, sess=(0, 6)):
    mid = m5.close.rolling(n).mean(); sd = m5.close.rolling(n).std()
    up_b, lo_b = (mid + k * sd).values, (mid - k * sd).values
    a = atr(m5, 14).values; o, h, l, c = (m5[x].values for x in ("open", "high", "low", "close"))
    sm = _sess_mask(m5.index, *sess)
    out = []
    for i in range(n + 1, len(m5) - 1):
        if not sm[i]:
            continue
        if l[i] < lo_b[i] and c[i] > lo_b[i]:
            out.append(_mk(m5.index[i], 1, c[i], l[i] - sl_atr * a[i], rr, hold_min, 5, "BBF"))
        elif h[i] > up_b[i] and c[i] < up_b[i]:
            out.append(_mk(m5.index[i], -1, c[i], h[i] + sl_atr * a[i], rr, hold_min, 5, "BBF"))
    return out


# E. Breakout Donchian M5 ikut trend H1
def m5_breakout(m5, h1, n=24, rr=2.0, sl_atr=1.5, hold_min=240, sess=(7, 20), trail_atr=None):
    up, dn = _trend_h1(m5, h1)
    hh = m5.high.rolling(n).max().shift(1).values; ll = m5.low.rolling(n).min().shift(1).values
    a = atr(m5, 14).values; c = m5.close.values
    sm = _sess_mask(m5.index, *sess)
    out = []
    for i in range(n + 60, len(m5) - 1):
        if not sm[i]:
            continue
        if up[i] and c[i] > hh[i]:
            out.append(_mk(m5.index[i], 1, c[i], c[i] - sl_atr * a[i], rr, hold_min, 5, "M5B", trail_atr and trail_atr * a[i]))
        elif dn[i] and c[i] < ll[i]:
            out.append(_mk(m5.index[i], -1, c[i], c[i] + sl_atr * a[i], rr, hold_min, 5, "M5B", trail_atr and trail_atr * a[i]))
    return out


# F. Momentum candle (badan besar) ikut trend
def momo(m5, h1, k=2.0, rr=1.5, hold_min=60, sess=(7, 20), trend=True):
    up, dn = _trend_h1(m5, h1)
    a = atr(m5, 14).shift(1).values; o, h, l, c = (m5[x].values for x in ("open", "high", "low", "close"))
    sm = _sess_mask(m5.index, *sess)
    out = []
    for i in range(60, len(m5) - 1):
        if not sm[i] or abs(c[i] - o[i]) < k * a[i]:
            continue
        s = 1 if c[i] > o[i] else -1
        if trend and not ((s > 0 and up[i]) or (s < 0 and dn[i])):
            continue
        sl = (o[i] + c[i]) / 2
        out.append(_mk(m5.index[i], s, c[i], sl, rr, hold_min, 5, "MOMO"))
    return out


# G. High/low semalam (PDH/PDL): breakout atau fade, sekali sehari setiap sisi
def pdhl(m5, d1, mode="break", rr=1.5, sl_atr=1.0, hold_min=240, sess=(7, 20)):
    a = atr(m5, 14).values
    ph = d1.high.shift(1).reindex(m5.index.normalize()).values
    pl = d1.low.shift(1).reindex(m5.index.normalize()).values
    o, h, l, c = (m5[x].values for x in ("open", "high", "low", "close"))
    sm = _sess_mask(m5.index, *sess)
    day = m5.index.normalize().values
    out = []; done = set()
    for i in range(20, len(m5) - 1):
        if not sm[i] or np.isnan(ph[i]):
            continue
        key_u, key_d = (day[i], 1), (day[i], -1)
        if mode == "break":
            if key_u not in done and c[i] > ph[i]:
                out.append(_mk(m5.index[i], 1, c[i], c[i] - sl_atr * a[i], rr, hold_min, 5, "PDHB")); done.add(key_u)
            elif key_d not in done and c[i] < pl[i]:
                out.append(_mk(m5.index[i], -1, c[i], c[i] + sl_atr * a[i], rr, hold_min, 5, "PDLB")); done.add(key_d)
        else:  # fade: cucuk melepasi paras tapi tutup balik ke dalam
            if key_d not in done and h[i] > ph[i] and c[i] < ph[i]:
                out.append(_mk(m5.index[i], -1, c[i], h[i] + 0.3 * a[i], rr, hold_min, 5, "PDHF")); done.add(key_d)
            elif key_u not in done and l[i] < pl[i] and c[i] > pl[i]:
                out.append(_mk(m5.index[i], 1, c[i], l[i] - 0.3 * a[i], rr, hold_min, 5, "PDLF")); done.add(key_u)
    return out
