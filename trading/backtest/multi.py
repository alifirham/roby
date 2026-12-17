"""Uji teknik H4 yang SAMA (tiada ubah parameter) pada simbol lain, guna data MT5 export H1/H4
(repo GitHub SoberCTrader/*). Waktu = waktu server broker. Tiada spread dalam data -> guna spread biasa."""
import glob, gzip, os, numpy as np, pandas as pd, bt
from bt import Sim, stats, by_year, S, resample
from strats import trend_breakout

SYMS = {  # fail, spread biasa (harga)
    "XAUUSD": ("XAUUSD_h4_20140711-20261105", 0.35),
    "XAGUSD": ("XAGUSD_h1_20190424-20261130", 0.030),
    "GBPJPY": ("GBPJPY_h1_20190523-20261130", 0.030),
    "EURJPY": ("EURJPY_h1_20190523-20261130", 0.025),
    "GBPUSD": ("GBPUSD_h1_20190523-20261127", 0.00015),
    "NAS100": ("USTEC_h1_20190422-20261130", 1.5),
}
P = dict(n=40, sl_atr=2.0, rr=3, ema_n=200)


def load(sym):
    f, spread = SYMS[sym]
    df = pd.read_csv(os.path.join(S, "sct", f + ".csv.gz"), header=None,
                     names=["d", "tm", "open", "high", "low", "close", "vol"])
    df.index = pd.to_datetime(df.d + " " + df.tm)
    df = df[~df.index.duplicated()].sort_index()[["open", "high", "low", "close"]]
    df["spread"] = spread
    return df, spread


def run(sym, start=None):
    bars, spread = load(sym)
    if start:
        bars = bars[bars.index >= start]
    bt.EXTRA_SPREAD = 0.0
    bt.SLIP = 0.3 * spread
    h4 = resample(bars, "4h")
    d1 = resample(bars, "1D"); d1 = d1[d1.index.weekday < 5]
    tr = Sim(bars).run(trend_breakout(h4, d1, bar_h=4, **P))
    bt.EXTRA_SPREAD, bt.SLIP = 0.10, 0.05
    tr["sym"] = sym
    return tr
