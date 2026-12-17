import sys, pandas as pd
src, dst = sys.argv[1], sys.argv[2]
df = pd.read_csv(src, usecols=["timestamp","ask","bid"])
df["timestamp"] = pd.to_datetime(df["timestamp"])
df = df.set_index("timestamp")
mid = df["bid"]
o = mid.resample("1min").ohlc()
o["spread"] = (df["ask"]-df["bid"]).resample("1min").mean()
o["ticks"] = mid.resample("1min").count()
o = o.dropna()
o.to_csv(dst)
