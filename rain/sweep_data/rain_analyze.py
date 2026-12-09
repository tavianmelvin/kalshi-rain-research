import pandas as pd, numpy as np, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
SP = os.path.dirname(os.path.abspath(__file__))
CITIES = {"NYC": ("NYC", "America/New_York"), "MIA": ("MIA", "America/New_York"), "CHI": ("ORD", "America/Chicago"), "ATL": ("ATL", "America/New_York"), "PHIL": ("PHL", "America/New_York"), "DC": ("DCA", "America/New_York"), "BOS": ("BOS", "America/New_York"), "NOLA": ("MSY", "America/Chicago")}
c = pd.read_csv(os.path.join(SP, "rain_candles.csv")).drop_duplicates(["ticker", "end_ts"])
c["y"] = (c.result == "yes").astype(int); c["mid"] = (c.bid.fillna(0) + c.ask.fillna(1)) / 2; c["spread"] = c.ask - c.bid
c["t"] = pd.to_datetime(c.end_ts, unit="s", utc=True)
c["date"] = (pd.to_datetime(c.close_ts, unit="s", utc=True) - pd.Timedelta(hours=12)).dt.date
print("markets", c.ticker.nunique(), "candles/market", round(len(c) / c.ticker.nunique(), 1), "spread median", c.spread.median(), "base rate yes", c.groupby("ticker").y.first().mean().round(2))
# calibration by hours to close
c["h"] = (c.close_ts - c.end_ts) / 3600
hb = pd.cut(c.h, [-1, 2, 5, 9, 14, 20, 30, 50]); pb = pd.cut(c.mid, [0, .05, .15, .3, .45, .55, .7, .85, .95, 1])
t = c[c.spread <= .1].groupby([hb, pb], observed=True).agg(n=("y", "size"), nt=("ticker", "nunique"), m=("mid", "mean"), hit=("y", "mean")).reset_index()
t["edge_c"] = ((t.hit - t.m) * 100).round(1)
print(t[t.n >= 10].round(3).to_string(index=False))
rows = []
for city, (stn, tz) in CITIES.items():
    fn = os.path.join(SP, f"asos_p_{stn}.csv")
    if not os.path.exists(fn) or os.path.getsize(fn) < 5000: continue
    d = pd.read_csv(fn, comment="#", na_values=["M"])
    d.columns=[x.strip() for x in d.columns]; d["p"] = pd.to_numeric(d["p01i"].replace("T", 0.0), errors="coerce").fillna(0)
    d["ts"] = pd.to_datetime(d["valid"], utc=True); d["date"] = d.ts.dt.tz_convert(tz).dt.date
    cc = c[c.city == city]
    for tk, g in cc.groupby("ticker"):
        date = g.date.iloc[0]; dd = d[d.date == date]
        if dd.empty: continue
        first = dd[dd.p >= 0.01].ts.min()
        y = g.y.iloc[0]
        rec = dict(city=city, date=date, y=y, metar_rain=pd.notna(first))
        if pd.notna(first):
            for lag in [0, 1, 2]:
                snap = g[g.t <= first + pd.Timedelta(hours=lag)].sort_values("t").tail(1)
                rec[f"ask_after{lag}h"] = snap.ask.iloc[0] if len(snap) else np.nan
            pre = g[g.t <= first - pd.Timedelta(hours=1)].sort_values("t").tail(1)
            rec["mid_1h_before"] = pre.mid.iloc[0] if len(pre) else np.nan
        # evening snapshot: 21:00 local
        tcut = pd.Timestamp(f"{date} 21:00", tz=tz).tz_convert("UTC")
        snap = g[g.t <= tcut].sort_values("t").tail(1)
        rec["bid_21h"] = snap.bid.iloc[0] if len(snap) else np.nan; rec["ask_21h"] = snap.ask.iloc[0] if len(snap) else np.nan
        rec["rain_by_21h"] = bool((dd[dd.ts <= tcut].p >= 0.01).any())
        rows.append(rec)
r = pd.DataFrame(rows)
print("\nagreement METAR-hourly-rain vs settlement:", pd.crosstab(r.metar_rain, r.y).to_string())
x = r[r.metar_rain]
print("\nwhen first METAR >=0.01 appears: ask at that hour / +1h / +2h, and mid 1h before (n=%d, settled yes frac %.2f)" % (len(x), x.y.mean()))
print(x[["mid_1h_before", "ask_after0h", "ask_after1h", "ask_after2h"]].describe().round(2).to_string())
for k in ["ask_after0h", "ask_after1h"]:
    z = x.dropna(subset=[k]); z = z[z[k] <= 0.90]
    pnl = np.where(z.y == 1, 1 - z[k], -z[k]) - 0.07 * z[k] * (1 - z[k])
    print(f"  buy YES at {k} when ask<=0.90: n={len(z)} avg ask={z[k].mean():.2f} win={z.y.mean():.2f} net={pnl.mean()*100:.1f}c")
e = r[(~r.rain_by_21h)].dropna(subset=["bid_21h"])
print(f"\nno rain by 21:00 local: n={len(e)} settled-yes frac={e.y.mean():.3f} mean yes bid at 21h={e.bid_21h.mean():.3f} ask={e.ask_21h.mean():.3f}")
z = e[e.bid_21h >= 0.03]; pno = 1 - z.bid_21h
pnl = np.where(z.y == 0, 1 - pno, -pno) - 0.07 * pno * (1 - pno)
print(f"  buy NO at 21h (taker at 1-bid) when yes bid>=0.03: n={len(z)} avg NO price={pno.mean():.3f} win={(z.y==0).mean():.3f} net={pnl.mean()*100:.2f}c")
print(e.groupby("city").agg(n=("y", "size"), yes=("y", "mean"), bid=("bid_21h", "mean")).round(3).to_string())
