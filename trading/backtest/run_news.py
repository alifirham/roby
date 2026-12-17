import itertools, os, pandas as pd, numpy as np, bt
from bt import load_m1, Sim, stats
from news import load_events, news_orders
m1 = load_m1(); ev = load_events()
ev = ev[(ev.t >= m1.index[0]) & (ev.t <= m1.index[-1])]
sim = Sim(m1)
IS_END = pd.Timestamp("2025-01-01")
TIER1 = ["NFP", "CPI", "FOMC", "PCE", "PPI", "Retail", "ISM_Serv", "ISM_Manu", "JOLTS", "ADP", "GDP"]
rows = []
for kind, wait, rr, hold, grp in itertools.product(("surprise", "momentum", "breakout", "fade"), (1, 5, 15), (1.0, 1.5, 2.5),
                                                  (60, 240), ("TIER1", "NFP+CPI+FOMC", "Claims")):
    g = {"TIER1": TIER1, "NFP+CPI+FOMC": ["NFP", "CPI", "FOMC"], "Claims": ["Claims"]}[grp]
    tr = sim.run(news_orders(m1, ev, kind, wait=wait, rr=rr, hold=hold, groups=g), one_at_a_time=False)
    if len(tr) < 15:
        continue
    a, b = stats(tr[tr.t < IS_END]), stats(tr[tr.t >= IS_END])
    s = stats(tr)
    rows.append(dict(kind=kind, wait=wait, rr=rr, hold=hold, grp=grp, n=s["n"], win=s["win"], pf=s["pf"], expR=s["expR"],
                     totR=s["totR"], dd=s["maxDD_R"], is_exp=a.get("expR"), oos_exp=b.get("expR"), oos_n=b.get("n")))
df = pd.DataFrame(rows)
df.to_csv(os.path.join(os.path.dirname(__file__), "..", "results", "news_grid.csv"), index=False)
pd.set_option("display.width", 220); pd.set_option("display.max_rows", 100)
print("konfigurasi:", len(df), " untung IS:", (df.is_exp > 0).mean().round(2), " untung OOS:", (df.oos_exp > 0).mean().round(2),
      " kedua-dua:", ((df.is_exp > 0) & (df.oos_exp > 0)).mean().round(2))
print(df.groupby(["kind", "grp"])[["expR", "is_exp", "oos_exp"]].median().round(3))
print(df[(df.is_exp > 0) & (df.oos_exp > 0)].sort_values("expR", ascending=False).head(20).to_string())
