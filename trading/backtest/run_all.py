"""Ulang semua ujian dalam README: perbandingan teknik, grid IS/OOS, set akhir, stress test, Monte Carlo, graf.
Guna: python3 run_all.py   (data dari ./data, atau set XAU_DATA)"""
import itertools, os, numpy as np, pandas as pd, bt
from bt import load_m1, resample, Sim, stats, by_year
from strats import asia_breakout, trend_pullback, sd_zones, donchian, trend_breakout

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
os.makedirs(OUT, exist_ok=True)
IS_END = pd.Timestamp("2025-01-01")
FINAL = dict(n=40, sl_atr=2.0, rr=3, ema_n=200, bar_h=4)

m1 = load_m1()
m5, m15, h1, h4, d1 = (resample(m1, r) for r in ("5min", "15min", "1h", "4h", "1D"))
d1 = d1[d1.index.weekday < 5]
sim = Sim(m1)
print("data", m1.index[0], "->", m1.index[-1])

# 1. Perbandingan teknik
cands = {
    "A Breakout julat Asia (M5)": asia_breakout(m5, daily=d1),
    "B Trend + pullback RSI (M15)": trend_pullback(m15, h1),
    "C Zon supply/demand (M15, ikut trend H1)": sd_zones(m15, h1),
    "C Zon supply/demand (M5, ikut trend H1)": sd_zones(m5, h1, bar_min=5, valid_bars=288),
    "D Donchian H1 (tanpa penapis)": donchian(h1),
    "E Breakout trend H4 + EMA200 D1 (DIPILIH)": trend_breakout(h4, d1, **FINAL),
}
rows = []
for k, od in cands.items():
    tr = sim.run(od)
    s = stats(tr, k); s.update({str(y): v for y, v in by_year(tr).items()})
    rows.append(s)
cmp_ = pd.DataFrame(rows); cmp_.to_csv(f"{OUT}/perbandingan_teknik.csv", index=False)
print(cmp_.to_string())

# 2. Grid IS (2023-2024) vs OOS (2025-2026)
rows = []
for n, sl, rr, en in itertools.product((20, 40, 80), (1.5, 2.5, 3.5), (2, 3), (50, 100, 200)):
    tr = sim.run(trend_breakout(h4, d1, n=n, sl_atr=sl, rr=rr, ema_n=en, bar_h=4))
    a, b = stats(tr[tr.t < IS_END]), stats(tr[tr.t >= IS_END])
    rows.append(dict(n=n, sl_atr=sl, rr=rr, ema=en, trades=len(tr), is_pf=a.get("pf"), is_expR=a.get("expR"),
                     oos_pf=b.get("pf"), oos_expR=b.get("expR")))
g = pd.DataFrame(rows); g.to_csv(f"{OUT}/grid_is_oos.csv", index=False)
print("grid: IS untung %.0f%%, OOS untung %.0f%%" % ((g.is_pf > 1).mean() * 100, (g.oos_pf > 1).mean() * 100))

# 3. Set akhir + stress test
tr = sim.run(trend_breakout(h4, d1, **FINAL))
tr.to_csv(f"{OUT}/trades_set_akhir.csv", index=False)
print("AKHIR", stats(tr), by_year(tr))
for es, sl in ((0.5, 0.1), (1.0, 0.3), (2.0, 0.5)):
    bt.EXTRA_SPREAD, bt.SLIP = es, sl
    print(f"stress spread+{es} slip {sl}", stats(Sim(m1).run(trend_breakout(h4, d1, **FINAL))))
bt.EXTRA_SPREAD, bt.SLIP = 0.10, 0.05

r = tr.r.values
rng = np.random.default_rng(1)
dds = []
for _ in range(5000):
    eq = np.cumsum(rng.permutation(r)); dds.append((np.maximum.accumulate(np.r_[0, eq])[1:] - eq).max())
print("Monte Carlo maxDD (R): median %.1f p95 %.1f p99 %.1f" % tuple(np.percentile(dds, [50, 95, 99])))

# 4. Graf ekuiti (R terkumpul)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
eq = np.cumsum(r)
ax.plot(tr.t, eq, color="#257de0", lw=2)
ax.axhline(0, color="#999999", lw=1)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color("#cccccc")
ax.tick_params(colors="#666666", labelsize=9)
ax.grid(axis="y", color="#eeeeee", lw=1)
ax.set_ylabel("Untung terkumpul (R)", color="#666666", fontsize=9)
ax.set_title("XAUUSD · Breakout trend H4 + EMA200 D1 · %d trade, Jan 2023 – Dis 2026 (kos spread sebenar)" % len(r),
             color="#191919", fontsize=10, loc="left")
ax.annotate("%.1fR" % eq[-1], (tr.t.iloc[-1], eq[-1]), xytext=(6, 0), textcoords="offset points",
            color="#191919", fontsize=9, va="center")
ax.axvline(IS_END, color="#999999", lw=1, ls="--")
ax.text(IS_END, eq.max() * 0.95, "  out-of-sample →", color="#666666", fontsize=8)
fig.tight_layout(); fig.savefig(f"{OUT}/ekuiti.png"); print("graf ->", f"{OUT}/ekuiti.png")
