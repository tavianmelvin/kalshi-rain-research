import pandas as pd, glob, os, sys, io, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
SP = os.environ.get("SWEEP_DATA_DIR", os.path.dirname(os.path.abspath(__file__)))  # input/output dir; defaults to this folder
files = [os.path.join(SP, f) for f in ["settled.csv", "cal_settled.csv", "cal_w1.csv", "cal_w2.csv", "cal_w3.csv", "cal_w4.csv"]]
allseries = json.load(open(os.path.join(SP, "all_series.json"), encoding="utf-8"))
cw = {s["ticker"]: s for s in allseries if s.get("category") == "Climate and Weather"}
dfs = []
for f in files:
    try:
        d = pd.read_csv(f, low_memory=False)
        d["src"] = os.path.basename(f)
        dfs.append(d)
        print(f, len(d), d["close_time"].min(), d["close_time"].max())
    except Exception as e:
        print("fail", f, e)
df = pd.concat(dfs, ignore_index=True).drop_duplicates(subset=["ticker"])
print("total unique settled", len(df))
wx = df[df["series"].isin(cw.keys())].copy()
print("weather settled unique", len(wx))
wx["volume_fp"] = pd.to_numeric(wx["volume_fp"], errors="coerce").fillna(0)
g = wx.groupby("series").agg(n=("ticker", "size"), vol=("volume_fp", "sum"), first=("close_time", "min"), last=("close_time", "max")).sort_values("vol", ascending=False)
g["title"] = [cw[s]["title"] for s in g.index]
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 400)
print(g.head(120))
wx.to_csv(os.path.join(SP, "wx_settled.csv"), index=False)
