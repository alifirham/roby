"""Support/resistance multi-timeframe.
HTF: paras = swing high/low (fractal: lebih tinggi/rendah daripada f bar kiri & kanan), sah selepas f bar kanan tutup.
Paras jadi SUPPORT bila harga sudah berada > away*ATR di atasnya, kemudian turun menyentuhnya (dalam tol*ATR).
Jadi RESISTANCE sebaliknya (termasuk paras yang 'flip' selepas breakout). Sentuhan pertama sahaja.
LTF: selepas sentuh, tunggu BOS (tutup melepasi tertinggi/terendah 'bos' bar). Batal jika tutup melepasi paras +- brk*ATR.
SL = hujung sejak sentuh - buf*ATR. TP = rr x risiko. Penapis trend EMA200 D1 (pilihan)."""
import numpy as np, pandas as pd
from bt import atr, ema


def swings(htf, f=3):
    h, l = htf.high.values, htf.low.values
    out = []
    for i in range(f, len(htf) - f):
        if h[i] == h[i - f:i + f + 1].max():
            out.append((i, h[i]))
        if l[i] == l[i - f:i + f + 1].min():
            out.append((i, l[i]))
    return out


def snr_mtf(htf, ltf, d1, htf_min, ltf_min, f=3, life=90, away=1.0, tol=0.1, brk=0.5, bos=8, win=24,
            rr=3.0, buf=0.1, trend=True, hold_h=120):
    A = atr(htf, 14).values
    if trend:
        e = ema(d1["close"], 200)
        up = (d1["close"] > e).shift(1); dn = (d1["close"] < e).shift(1)
    L = ltf.index.values
    lo, hi, cl = ltf.low.values, ltf.high.values, ltf.close.values
    rh = pd.Series(hi).rolling(bos).max().shift(1).values
    rl = pd.Series(lo).rolling(bos).min().shift(1).values
    orders = []
    for i, lvl in swings(htf, f):
        a = A[i]
        start = htf.index[i] + pd.Timedelta(minutes=htf_min * (f + 1))  # fractal disahkan
        end = start + pd.Timedelta(minutes=htf_min * life)
        i0, i1 = np.searchsorted(L, np.datetime64(start)), np.searchsorted(L, np.datetime64(end))
        if i1 - i0 < 10:
            continue
        # tentukan arah: perlu 'away' dulu, kemudian sentuh
        armed = 0
        q = i0
        while q < i1:
            if armed == 0:
                if lo[q] > lvl + away * a:
                    armed = 1      # harga di atas -> paras jadi support
                elif hi[q] < lvl - away * a:
                    armed = -1     # harga di bawah -> resistance
                q += 1
                continue
            touched = (armed > 0 and lo[q] <= lvl + tol * a) or (armed < 0 and hi[q] >= lvl - tol * a)
            if not touched:
                q += 1
                continue
            s = armed
            ok = True
            if trend:
                day = pd.Timestamp(L[q]).normalize()
                ok = bool(up.get(day, False)) if s > 0 else bool(dn.get(day, False))
            if not ok:
                break
            ext = lo[q] if s > 0 else hi[q]
            jw = min(i1, q + int(win * 60 / ltf_min))
            for p in range(q, jw):
                if (s > 0 and cl[p] < lvl - brk * a) or (s < 0 and cl[p] > lvl + brk * a):
                    break
                ext = min(ext, lo[p]) if s > 0 else max(ext, hi[p])
                if p > q and ((s > 0 and cl[p] > rh[p]) or (s < 0 and cl[p] < rl[p])):
                    ref = cl[p]
                    sl = ext - s * buf * a
                    r = abs(ref - sl)
                    if 0 < r <= 2.5 * a:
                        t = pd.Timestamp(L[p]) + pd.Timedelta(minutes=ltf_min)
                        orders.append(dict(t=t, side=s, sl=sl, tp=ref + s * rr * r,
                                           exit_by=t + pd.Timedelta(hours=hold_h), tag="SNR"))
                    break
            break  # sentuhan pertama sahaja
    orders.sort(key=lambda o: o["t"])
    return orders
