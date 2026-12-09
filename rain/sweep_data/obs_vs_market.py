import pandas as pd, numpy as np, requests, glob, os, sys, io, time
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
SP = os.environ.get("SWEEP_DATA_DIR", os.path.dirname(os.path.abspath(__file__)))  # input/output dir; defaults to this folder
ST = {"KXHIGHNY": ("NYC", "America/New_York"), "KXHIGHCHI": ("ORD", "America/Chicago"), "KXHIGHMIA": ("MIA", "America/New_York"), "KXHIGHLAX": ("LAX", "America/Los_Angeles")}
obs = {}
for s, (stn, tz) in ST.items():
    fn = os.path.join(SP, f"asos_{stn}.csv")
    for _try in range(6):
        if os.path.exists(fn) and os.path.getsize(fn) > 5000 and 'valid' in open(fn).read(3000): break
        time.sleep(15)
        r = requests.get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py", params=dict(station=stn, data="tmpf", year1=2026, month1=7, day1=20, year2=2026, month2=9, day2=21, tz="Etc/UTC", format="comma", latlon="no", missing="M", trace="T", direct="no", report_type="3"), timeout=120)
        open(fn, "w").write(r.text)
    d = pd.read_csv(fn, comment="#", na_values=["M"])
    d["ts"] = pd.to_datetime(d["valid"], utc=True)
    d = d.dropna(subset=["tmpf"])
    d["local"] = d.ts.dt.tz_convert(tz)
    d["date"] = d.local.dt.date
    obs[s] = d
    print(s, stn, "obs rows", len(d), d.ts.min(), d.ts.max())
c = pd.concat([pd.read_csv(f) for f in glob.glob(os.path.join(SP, "cand4_w*.csv"))], ignore_index=True)
wx = pd.read_csv(os.path.join(SP, "wx_settled.csv"), low_memory=False)
wx = wx[wx.series.isin(ST)].copy()
wx["close_ts"] = pd.to_datetime(wx.close_time, format="ISO8601", utc=True)
wx["date"] = (wx.close_ts - pd.Timedelta(hours=12)).dt.date
wx["y"] = (wx.result == "yes").astype(int)
m = c.merge(wx[["ticker", "series", "event_ticker", "date", "y", "strike_type", "floor_strike", "cap_strike", "close_ts"]], on="ticker")
m["t"] = pd.to_datetime(m.end_ts, unit="s", utc=True)
m["mid"] = (m.bid.fillna(0) + m.ask.fillna(1)) / 2
m["spread"] = m.ask - m.bid
rows = []
for s, (stn, tz) in ST.items():
    d = obs[s]
    ms = m[(m.series == s) & (m.strike_type == "between")]
    for (ev, date), g in ms.groupby(["event_ticker", "date"]):
        dd = d[d.date == date]
        if len(dd) < 10: continue
        day_max = dd.tmpf.max()
        win = g[g.y == 1]
        if win.empty: continue
        wf, wc = float(win.floor_strike.iloc[0]), float(win.cap_strike.iloc[0])
        settled_in_obs = wf - 0.5 <= day_max <= wc + 0.5  # bucket like 70.5-72.5 => 71-72
        for hl in [13, 15, 17, 19, 21]:  # local hour
            tcut = pd.Timestamp(f"{date} {hl:02d}:00", tz=tz).tz_convert("UTC")
            runmax = dd[dd.ts <= tcut].tmpf.max()
            if np.isnan(runmax): continue
            # market snapshot: last candle at or before tcut
            snap = g[g.t <= tcut].sort_values("t").groupby("ticker").tail(1)
            if snap.empty: continue
            # bucket containing running max
            def contains(r): return float(r.floor_strike) <= runmax <= float(r.cap_strike)
            cb = snap[snap.apply(contains, axis=1)]
            hit_final = (runmax == day_max)
            rows.append(dict(series=s, date=date, hour=hl, runmax=runmax, daymax=day_max, final_by_now=hit_final, settled_in_obs=settled_in_obs,
                             cb_mid=cb.mid.iloc[0] if len(cb) else np.nan, cb_ask=cb.ask.iloc[0] if len(cb) else np.nan, cb_y=cb.y.iloc[0] if len(cb) else np.nan,
                             win_mid=win.merge(snap[["ticker", "mid"]], on="ticker", suffixes=("", "_s")).mid_s.iloc[0] if not win.merge(snap[["ticker", "mid"]], on="ticker").empty else np.nan))
r = pd.DataFrame(rows)
r.to_csv(os.path.join(SP, "obs_vs_market.csv"), index=False)
print("\nfraction of days where the settled value equals the METAR day max (obs quality):")
print(r[r.hour == 21].groupby("series").settled_in_obs.mean().round(3).to_string())
print("\nBy local hour: P(running METAR max is already the final day max), and market price of the bucket containing the running max, and how often that bucket wins:")
g = r.groupby(["series", "hour"]).agg(n=("date", "size"), final_by_now=("final_by_now", "mean"), cb_mid=("cb_mid", "mean"), cb_ask=("cb_ask", "mean"), cb_wins=("cb_y", "mean"), win_mid=("win_mid", "mean")).round(3)
print(g.to_string())
print("\npooled:")
print(r.groupby("hour").agg(n=("date", "size"), final_by_now=("final_by_now", "mean"), cb_mid=("cb_mid", "mean"), cb_ask=("cb_ask", "mean"), cb_wins=("cb_y", "mean")).round(3).to_string())
# EV of buying the running-max bucket at ask at each hour, taker fee
r["fee"] = 0.07 * r.cb_ask * (1 - r.cb_ask)
r["pnl"] = np.where(r.cb_y == 1, 1 - r.cb_ask, -r.cb_ask) - r.fee
print("\nnet PnL per contract buying running-max bucket at ASK (taker fee), by hour; bootstrap 90% CI over days:")
for h, gg in r.dropna(subset=["pnl"]).groupby("hour"):
    v = gg.pnl.values; rng = np.random.default_rng(0)
    bs = [rng.choice(v, len(v)).mean() for _ in range(2000)]
    print(h, "n", len(v), "mean", round(v.mean() * 100, 2), "c  CI", round(np.percentile(bs, 5) * 100, 2), round(np.percentile(bs, 95) * 100, 2), " ask<=0.85 subset:", round(gg[gg.cb_ask <= 0.85].pnl.mean() * 100, 2), "n", (gg.cb_ask <= 0.85).sum())
