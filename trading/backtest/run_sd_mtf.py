import itertools, os, pandas as pd, numpy as np
from bt import load_m1, resample, Sim, stats, by_year
from sd_mtf import sd_mtf
m1 = load_m1()
TF = {"H4": (resample(m1, "4h"), 240), "D1": (resample(m1, "1D"), 1440), "H1": (resample(m1, "1h"), 60)}
LT = {"M15": (resample(m1, "15min"), 15), "M5": (resample(m1, "5min"), 5)}
d1 = TF["D1"][0]; d1 = d1[d1.index.weekday < 5]
sim = Sim(m1); IS_END = pd.Timestamp("2025-01-01")
rows = []
combos = [("D1", "M15"), ("H4", "M15"), ("H4", "M5"), ("H1", "M5")]
for (h, l), mode, k, rr, trend in itertools.product(combos, ("limit", "confirm"), (1.5, 2.0), (2.0, 3.0), (True, False)):
    if mode == "limit" and l == "M5":
        continue  # limit tak bergantung pada LTF
    htf, hm = TF[h]; ltf, lm = LT[l]
    od = sd_mtf(htf, ltf, d1, hm, lm, k=k, mode=mode, rr=rr, trend=trend, life=60 if h != "D1" else 20)
    tr = sim.run(od, one_at_a_time=False)
    if len(tr) < 15:
        continue
    a, b, s = stats(tr[tr.t < IS_END]), stats(tr[tr.t >= IS_END]), stats(tr)
    rows.append(dict(htf=h, ltf=l if mode == "confirm" else "-", mode=mode, k=k, rr=rr, trend=trend, n=s["n"], per_mth=s["per_mth"],
                     win=s["win"], pf=s["pf"], expR=s["expR"], totR=s["totR"], dd=s["maxDD_R"], is_exp=a.get("expR"), oos_exp=b.get("expR")))
    print(rows[-1], flush=True)
df = pd.DataFrame(rows)
df.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "sd_mtf_grid.csv"), index=False)
print("konfigurasi", len(df), "untung IS", (df.is_exp > 0).mean().round(2), "OOS", (df.oos_exp > 0).mean().round(2),
      "kedua-dua", ((df.is_exp > 0) & (df.oos_exp > 0)).mean().round(2))
pd.set_option("display.width", 220)
print(df.groupby(["htf", "mode", "trend"])[["expR", "is_exp", "oos_exp"]].median().round(3))
print(df.sort_values("expR", ascending=False).head(12).to_string())
