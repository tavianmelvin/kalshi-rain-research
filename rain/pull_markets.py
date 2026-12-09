"""Settled '>0 inches' rain markets: KXRAIN (live + historical) and KXRAINNYC/RAINNYC (historical).
Writes data/markets.csv."""
import pandas as pd

from kapi import DATA, paginate

rows = []
for series, path, hist in [("KXRAIN", "/markets", False), ("KXRAIN", "/historical/markets", True),
                           ("KXRAINNYC", "/historical/markets", True)]:
    params = dict(series_ticker=series)
    if not hist:
        params["status"] = "settled"
    ms = paginate(path, "markets", **params)
    print(series, path, len(ms))
    for m in ms:
        rows.append(dict(ticker=m["ticker"], series=series, historical=hist, event_ticker=m.get("event_ticker"),
                         strike_type=m.get("strike_type"), floor_strike=m.get("floor_strike"),
                         open_time=m["open_time"], close_time=m["close_time"], result=m.get("result"),
                         volume=float(m.get("volume_fp") or 0), rules_primary=m.get("rules_primary")))

df = pd.DataFrame(rows).drop_duplicates("ticker", keep="first")
# keep only the "> 0 inches" contract: KXRAIN has one market per city-day; NYC series has a few T0.05.. ladders
df = df[df.ticker.str.endswith("-T0") | (df.series == "KXRAIN")]
df = df[df.result.isin(["yes", "no"])]
df["city"] = df.ticker.str.split("-").str[-1].where(df.series == "KXRAIN", "NYC")
df["open_ts"] = pd.to_datetime(df.open_time, format="ISO8601", utc=True).astype("int64") // 10**9
df["close_ts"] = pd.to_datetime(df.close_time, format="ISO8601", utc=True).astype("int64") // 10**9
# climate date is encoded in the event ticker, e.g. KXRAIN-26SEP20 / KXRAINNYC-26JUL15 / RAINNYC-21SEP08
df["climate_date"] = pd.to_datetime(df.event_ticker.str.split("-").str[1].str[:7], format="%y%b%d").dt.date
df = df.sort_values(["series", "climate_date", "city"])
df.to_csv(DATA / "markets.csv", index=False)
print(df.groupby("series").agg(n=("ticker", "size"), first=("climate_date", "min"), last=("climate_date", "max"),
                               yes=("result", lambda s: (s == "yes").mean())).to_string())
print(df[df.series == "KXRAIN"].city.value_counts().to_string())
