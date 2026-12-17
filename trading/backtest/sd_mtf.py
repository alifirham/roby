"""Supply & demand multi-timeframe.
HTF (H4/D1): zon = candle base sebelum impuls (badan >= k x ATR HTF, tutup di luar julat base).
  Demand: proksimal = max(open,close) base, distal = low base. Supply: sebaliknya.
  Zon fresh: hanya sentuhan pertama. Batal jika harga tutup (LTF) melepasi distal. Hayat 'life' bar HTF.
LTF (M15/M5) entry:
  'limit'   : limit order di proksimal, SL distal - buffer.
  'confirm' : selepas harga sentuh zon, tunggu LTF tutup di atas tertinggi 'bos' bar LTF sebelumnya (BOS) dalam
              'win' jam; masuk bar seterusnya; SL = terendah sejak sentuh - buffer (terpakai jika zon tak pecah).
"""
import numpy as np, pandas as pd
from bt import atr, ema


def zones(htf, k=2.0, life=60):
    a = atr(htf, 14).shift(1).values
    o, h, l, c = (htf[x].values for x in ("open", "high", "low", "close"))
    out = []
    for i in range(20, len(htf)):
        body = c[i] - o[i]
        if abs(body) < k * a[i]:
            continue
        b = i - 1
        if body > 0 and c[i] > h[b]:
            out.append(dict(side=1, prox=max(o[b], c[b]), dist=l[b], born=htf.index[i], i=i, atr=a[i]))
        elif body < 0 and c[i] < l[b]:
            out.append(dict(side=-1, prox=min(o[b], c[b]), dist=h[b], born=htf.index[i], i=i, atr=a[i]))
    return out


def sd_mtf(htf, ltf, d1, htf_minutes, ltf_minutes, k=2.0, life=60, mode="confirm", bos=8, win=24, rr=3.0,
           buf=0.1, trend=True, hold_h=120):
    zs = zones(htf, k, life)
    if trend:
        e = ema(d1["close"], 200)
        up = (d1["close"] > e).shift(1)
        dn = (d1["close"] < e).shift(1)
    L = ltf.index.values
    lo, hi, cl = ltf.low.values, ltf.high.values, ltf.close.values
    rh = pd.Series(hi).rolling(bos).max().shift(1).values
    rl = pd.Series(lo).rolling(bos).min().shift(1).values
    orders = []
    for z in zs:
        s = z["side"]
        start = z["born"] + pd.Timedelta(minutes=htf_minutes)       # selepas candle impuls tutup
        end = start + pd.Timedelta(minutes=htf_minutes * life)
        if trend:
            day = z["born"].normalize()
            if day not in up.index:
                continue
            if (s > 0 and not up.get(day, False)) or (s < 0 and not dn.get(day, False)):
                continue
        risk_zone = abs(z["prox"] - z["dist"]) + buf * z["atr"]
        if risk_zone < 0.2 * z["atr"] or risk_zone > 2.0 * z["atr"]:
            continue
        i0, i1 = np.searchsorted(L, np.datetime64(start)), np.searchsorted(L, np.datetime64(end))
        if i1 - i0 < 2:
            continue
        sl_z = z["dist"] - s * buf * z["atr"]
        if mode == "limit":
            tp = z["prox"] + s * rr * risk_zone
            orders.append(dict(t=start, side=s, entry=z["prox"], sl=sl_z, tp=tp, expire=end,
                               exit_by=end + pd.Timedelta(hours=hold_h), tag="SDL"))
            continue
        # cari sentuhan pertama
        touch = np.nonzero(lo[i0:i1] <= z["prox"])[0] if s > 0 else np.nonzero(hi[i0:i1] >= z["prox"])[0]
        if not len(touch):
            continue
        j = i0 + touch[0]
        jw = min(i1, j + int(win * 60 / ltf_minutes))
        ext = lo[j] if s > 0 else hi[j]
        for q in range(j, jw):
            # zon pecah: tutup melepasi distal
            if (s > 0 and cl[q] < z["dist"]) or (s < 0 and cl[q] > z["dist"]):
                break
            ext = min(ext, lo[q]) if s > 0 else max(ext, hi[q])
            if q > j and ((s > 0 and cl[q] > rh[q]) or (s < 0 and cl[q] < rl[q])):
                ref = cl[q]
                sl = ext - s * buf * z["atr"]
                r = abs(ref - sl)
                if r <= 0 or r > 2.5 * z["atr"]:
                    break
                tp = ref + s * rr * r
                t = pd.Timestamp(L[q]) + pd.Timedelta(minutes=ltf_minutes)
                orders.append(dict(t=t, side=s, sl=sl, tp=tp, exit_by=t + pd.Timedelta(hours=hold_h), tag="SDC"))
                break
    orders.sort(key=lambda o: o["t"])
    return orders
