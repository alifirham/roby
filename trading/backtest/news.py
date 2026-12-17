"""Kajian news USD high-impact terhadap XAUUSD (M1). Kalendar: ForexFactory (repo ehsanrs2/forexfactory-scraper)."""
import os, re, numpy as np, pandas as pd
from bt import S

GROUPS = {  # nama kumpulan: (corak nama event, tanda: +1 = angka lebih tinggi bagus untuk USD)
    "NFP": (r"^Non-Farm Employment Change$", 1),
    "CPI": (r"^Core CPI m/m$", 1),
    "FOMC": (r"^Federal Funds Rate$", 1),
    "PPI": (r"^Core PPI m/m$", 1),
    "Retail": (r"^Core Retail Sales m/m$", 1),
    "PCE": (r"^Core PCE Price Index m/m$", 1),
    "ISM_Serv": (r"^ISM Services PMI$", 1),
    "ISM_Manu": (r"^ISM Manufacturing PMI$", 1),
    "JOLTS": (r"^JOLTS Job Openings$", 1),
    "ADP": (r"^ADP Non-Farm Employment Change$", 1),
    "Claims": (r"^Unemployment Claims$", -1),
    "GDP": (r"^(Advance|Prelim) GDP q/q$", 1),
}


def num(x):
    if not isinstance(x, str):
        return np.nan
    m = re.match(r"^\s*(-?[\d.]+)\s*([KMBT%]?)", x)
    if not m:
        return np.nan
    v = float(m.group(1))
    return v * {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}.get(m.group(2), 1)


def load_events(path=None):
    path = path or os.path.join(S, "news.csv")
    d = pd.read_csv(path)
    d["t"] = pd.to_datetime(d["DateTime"], utc=True).dt.tz_convert(None)
    d = d[d.Currency == "USD"]
    out = []
    for g, (pat, sgn) in GROUPS.items():
        e = d[d.Event.str.contains(pat, regex=True)].copy()
        e["group"] = g
        e["usd_sign"] = sgn
        out.append(e)
    e = pd.concat(out)
    e["actual"], e["forecast"] = e.Actual.map(num), e.Forecast.map(num)
    # kejutan: +1 = data bagus untuk USD (biasanya emas turun), -1 = buruk untuk USD
    e["surprise"] = np.sign(e.actual - e.forecast) * e.usd_sign
    # beberapa event pada minit yang sama (cth. NFP + Unemployment) -> simpan satu baris ikut keutamaan
    e = e.sort_values(["t"], kind="stable").drop_duplicates("t", keep="first")
    return e[["t", "group", "Event", "actual", "forecast", "surprise"]].reset_index(drop=True)


# ------------------------------------------------------------------ strategi news (pulang order untuk Sim.run)
def _m1_slice(m1, t0, t1):
    return m1.loc[t0:t1 - pd.Timedelta(seconds=1)]


def news_orders(m1, ev, kind, wait=5, rr=1.5, hold=120, conf=True, k=2.0, groups=None):
    """kind:
    'surprise' : arah ikut kejutan data (USD kuat -> SELL emas). Masuk selepas 'wait' minit.
                 conf=True: candle pertama mesti searah. SL = hujung bertentangan julat 'wait' minit.
    'breakout' : tunggu julat 'wait' minit, masuk bila harga pecah julat (dalam 60 minit). SL sisi lain.
    'momentum' : ikut arah 'wait' minit pertama, masuk pada T+wait. SL = julat.
    'fade'     : jika gerakan 'wait' minit > k x julat 1 jam sebelum news, lawan arah. SL = hujung + 20%.
    """
    od = []
    for e in ev.itertuples():
        if groups and e.group not in groups:
            continue
        T = e.t
        w = _m1_slice(m1, T, T + pd.Timedelta(minutes=wait))
        pre = _m1_slice(m1, T - pd.Timedelta(minutes=60), T)
        if len(w) < max(2, wait * 0.6) or len(pre) < 30:
            continue
        hi, lo, o0, cl = w.high.max(), w.low.min(), w.open.iloc[0], w.close.iloc[-1]
        move = cl - o0
        exit_by = T + pd.Timedelta(minutes=wait + hold)
        if kind in ("surprise", "momentum"):
            if kind == "surprise":
                if not e.surprise or np.isnan(e.surprise):
                    continue
                side = -int(e.surprise)
                if conf and np.sign(move) != side:
                    continue
            else:
                side = int(np.sign(move))
                if side == 0:
                    continue
            ref = cl
            sl = lo if side > 0 else hi
            if abs(ref - sl) < 1.0:
                continue
            tp = ref + side * rr * abs(ref - sl)
            od.append(dict(t=T + pd.Timedelta(minutes=wait), side=side, sl=sl, tp=tp, exit_by=exit_by, tag=e.group))
        elif kind == "breakout":
            after = _m1_slice(m1, T + pd.Timedelta(minutes=wait), T + pd.Timedelta(minutes=wait + 60))
            up = after.index[after.close > hi]
            dn = after.index[after.close < lo]
            tu = up[0] if len(up) else None
            td = dn[0] if len(dn) else None
            if tu is None and td is None:
                continue
            side = 1 if (td is None or (tu is not None and tu < td)) else -1
            tt = tu if side > 0 else td
            ref = after.at[tt, "close"]
            sl = lo if side > 0 else hi
            tp = ref + side * rr * abs(ref - sl)
            od.append(dict(t=tt + pd.Timedelta(minutes=1), side=side, sl=sl, tp=tp, exit_by=exit_by, tag=e.group))
        elif kind == "fade":
            prer = pre.high.max() - pre.low.min()
            if abs(move) < k * prer:
                continue
            side = -int(np.sign(move))
            ext = hi if side < 0 else lo
            sl = ext - side * 0.2 * (hi - lo)
            ref = cl
            tp = ref + side * rr * abs(ref - sl)
            od.append(dict(t=T + pd.Timedelta(minutes=wait), side=side, sl=sl, tp=tp, exit_by=exit_by, tag=e.group))
    return od
