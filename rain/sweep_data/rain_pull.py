import pandas as pd, numpy as np, requests, time, os, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
SP = os.path.dirname(os.path.abspath(__file__))
BASE = "https://api.elections.kalshi.com/trade-api/v2"
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 research"
w = pd.read_csv(os.path.join(SP, "wx_settled.csv"), low_memory=False)
w = w[w.series == "KXRAIN"].copy()
w["city"] = w.ticker.str.split("-").str[-1]
CITIES = {"NYC": ("NYC", "America/New_York"), "MIA": ("MIA", "America/New_York"), "CHI": ("ORD", "America/Chicago"), "ATL": ("ATL", "America/New_York"), "PHIL": ("PHL", "America/New_York"), "DC": ("DCA", "America/New_York"), "BOS": ("BOS", "America/New_York"), "NOLA": ("MSY", "America/Chicago")}
w = w[w.city.isin(CITIES)]
w["open_ts"] = pd.to_datetime(w.open_time, format="ISO8601", utc=True).astype("int64") // 10**9
w["close_ts"] = pd.to_datetime(w.close_time, format="ISO8601", utc=True).astype("int64") // 10**9
print("markets", len(w), w.groupby("city").size().to_dict(), flush=True)
rows = []
for i, r in enumerate(w.itertuples()):
    for attempt in range(3):
        try:
            j = S.get(f"{BASE}/series/KXRAIN/markets/{r.ticker}/candlesticks", params=dict(start_ts=int(r.open_ts) - 60, end_ts=int(r.close_ts) + 60, period_interval=60), timeout=30)
            if j.status_code == 200: break
        except Exception: pass
        time.sleep(1 + attempt)
    time.sleep(0.15)
    if j.status_code != 200: continue
    for c in j.json().get("candlesticks", []):
        def fp(x, k):
            v = (x or {}).get(k); return float(v) if v is not None else np.nan
        rows.append(dict(ticker=r.ticker, city=r.city, end_ts=c["end_period_ts"], bid=fp(c.get("yes_bid"), "close_dollars"), ask=fp(c.get("yes_ask"), "close_dollars"), price=fp(c.get("price"), "close_dollars"), vol=float(c.get("volume_fp", 0) or 0), open_ts=r.open_ts, close_ts=r.close_ts, result=r.result))
    if i % 100 == 0: print("pulled", i, flush=True)
pd.DataFrame(rows).to_csv(os.path.join(SP, "rain_candles.csv"), index=False)
print("candles done", len(rows), flush=True)
# IEM hourly precip (p01i) for stations
for city, (stn, tz) in CITIES.items():
    fn = os.path.join(SP, f"asos_p_{stn}.csv")
    if os.path.exists(fn) and os.path.getsize(fn) > 5000: continue
    r = requests.get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py", params=dict(station=stn, data="p01i", year1=2026, month1=7, day1=20, year2=2026, month2=9, day2=21, tz="Etc/UTC", format="comma", latlon="no", missing="M", trace="T", direct="no", report_type="3"), timeout=180)
    open(fn, "w").write(r.text); print("iem", stn, len(r.text), flush=True); time.sleep(2)
print("done")
