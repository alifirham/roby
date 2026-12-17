"""Backtest kecil untuk XAUUSD. Signal pada TF tinggi, pelaksanaan disemak pada bar M1.
Harga = bid. Beli masuk pada ask (bid+spread), keluar pada bid. Jual masuk bid, keluar ask.
Semua hasil dalam unit R (1R = jarak SL), jadi saiz lot tak penting untuk statistik.
"""
import glob, numpy as np, pandas as pd

import os
S = os.environ.get("XAU_DATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
SLIP = 0.05          # slippage tambahan setiap sisi (USD/oz)
EXTRA_SPREAD = 0.10  # broker retail biasanya lebih lebar dari Dukascopy


def load_m1():
    p = f"{S}/m1_all.pkl"
    try:
        return pd.read_pickle(p)
    except Exception:
        pass
    fs = sorted(glob.glob(f"{S}/m1/XAUUSD_*_w*.csv"))
    df = pd.concat([pd.read_csv(f, parse_dates=["timestamp"], index_col="timestamp") for f in fs])
    df = df[~df.index.duplicated()].sort_index()
    df.to_pickle(p)
    return df


def resample(m1, rule):
    o = m1["open"].resample(rule).first()
    h = m1["high"].resample(rule).max()
    l = m1["low"].resample(rule).min()
    c = m1["close"].resample(rule).last()
    sp = m1["spread"].resample(rule).mean()
    df = pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "spread": sp}).dropna()
    return df


def atr(df, n=14):
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def rsi(s, n=14):
    d = s.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


class Sim:
    """Simulasi dagangan pada M1. order: dict(t, side, entry(None=market), sl, tp, expire, exit_by, be_at)"""

    def __init__(self, m1):
        self.t = m1.index.values
        self.o = m1["open"].values
        self.h = m1["high"].values
        self.l = m1["low"].values
        self.c = m1["close"].values
        self.sp = m1["spread"].values + EXTRA_SPREAD

    def run(self, orders, one_at_a_time=True):
        res = []
        busy_until = np.datetime64("1970-01-01")
        for od in orders:
            t0 = np.datetime64(od["t"])
            if one_at_a_time and t0 < busy_until:
                continue
            i = np.searchsorted(self.t, t0)
            if i >= len(self.t):
                continue
            side = od["side"]
            sl, tp = od["sl"], od["tp"]
            exit_by = np.datetime64(od["exit_by"])
            j_end = np.searchsorted(self.t, exit_by)
            if j_end <= i:
                continue
            # --- masuk
            if od.get("entry") is None:
                if side > 0:
                    px = self.o[i] + self.sp[i] + SLIP
                else:
                    px = self.o[i] - SLIP
                j = i
            else:
                lim = od["entry"]
                expire = np.searchsorted(self.t, np.datetime64(od["expire"]))
                expire = min(expire, j_end)
                if side > 0:  # buy limit: ask <= lim  -> bid low <= lim - spread
                    hit = np.nonzero(self.l[i:expire] + self.sp[i:expire] <= lim)[0]
                else:
                    hit = np.nonzero(self.h[i:expire] >= lim)[0]
                if len(hit) == 0:
                    continue
                j = i + hit[0]
                # jika bar yang sama melepasi SL juga -> anggap kalah (konservatif)
                px = lim
            risk = (px - sl) if side > 0 else (sl - px)
            if risk <= 0:
                continue
            be_at = od.get("be_at")  # R di mana SL ke breakeven
            trail = od.get("trail")  # jarak trailing stop (harga), dikira dari harga terbaik
            if tp is None:
                tp = np.inf if side > 0 else -np.inf
            cur_sl = sl
            k = j
            exit_px = None
            reason = "time"
            # imbas bar M1 satu-satu (cukup laju untuk ribuan trade)
            hh, ll, sp = self.h, self.l, self.sp
            while k < j_end:
                if side > 0:
                    if ll[k] <= cur_sl:
                        exit_px = min(cur_sl, self.o[k]) - SLIP if k > j else cur_sl - SLIP
                        reason = "sl"; break
                    if hh[k] >= tp:
                        exit_px = tp; reason = "tp"; break
                    if be_at is not None and cur_sl < px and hh[k] >= px + be_at * risk:
                        cur_sl = px + 0.1 * risk
                    if trail:
                        cur_sl = max(cur_sl, hh[k] - trail)
                else:
                    if hh[k] + sp[k] >= cur_sl:
                        exit_px = max(cur_sl, self.o[k] + sp[k]) + SLIP if k > j else cur_sl + SLIP
                        reason = "sl"; break
                    if ll[k] + sp[k] <= tp:
                        exit_px = tp; reason = "tp"; break
                    if be_at is not None and cur_sl > px and ll[k] + sp[k] <= px - be_at * risk:
                        cur_sl = px - 0.1 * risk
                    if trail:
                        cur_sl = min(cur_sl, ll[k] + sp[k] + trail)
                k += 1
            if exit_px is None:
                k = min(j_end, len(self.t) - 1)
                exit_px = self.o[k] if side > 0 else self.o[k] + self.sp[k]
                exit_px = exit_px - SLIP if side > 0 else exit_px + SLIP
            r = ((exit_px - px) if side > 0 else (px - exit_px)) / risk
            busy_until = self.t[min(k, len(self.t) - 1)]
            res.append(dict(t=pd.Timestamp(self.t[j]), side=side, entry=px, sl=sl, tp=tp, risk=risk,
                            exit=exit_px, exit_t=pd.Timestamp(self.t[min(k, len(self.t) - 1)]), r=r, reason=reason, tag=od.get("tag", "")))
        return pd.DataFrame(res)


def stats(tr, label=""):
    if tr is None or len(tr) == 0:
        return dict(label=label, n=0)
    r = tr["r"].values
    eq = np.cumsum(r)
    dd = (np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq).max()
    gp, gl = r[r > 0].sum(), -r[r < 0].sum()
    yrs = (tr["t"].iloc[-1] - tr["t"].iloc[0]).days / 365.25 or 1
    # streak kalah
    ls = m = 0
    for x in r:
        m = m + 1 if x < 0 else 0
        ls = max(ls, m)
    return dict(label=label, n=len(r), per_mth=round(len(r) / yrs / 12, 1), win=round((r > 0).mean() * 100, 1),
                pf=round(gp / gl, 2) if gl else np.inf, expR=round(r.mean(), 3), totR=round(r.sum(), 1),
                maxDD_R=round(dd, 1), lose_streak=ls)


def by_year(tr):
    return {y: round(g["r"].sum(), 1) for y, g in tr.groupby(tr["t"].dt.year)}
