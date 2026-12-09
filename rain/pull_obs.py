"""IEM ASOS routine + special METARs (p01i) for every settlement station. Writes data/obs_<STN>.csv.
Station comes from the market rules ("CLIATL" -> ATL, "KLEX" -> LEX)."""
import re
import time

import pandas as pd
import requests

from kapi import DATA

IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"

m = pd.read_csv(DATA / "markets.csv")
m["station"] = m.rules_primary.str.extract(r"precipitation at (?:CLI|K)([A-Z]{3})")[0]
m.loc[m.series == "KXRAINNYC", "station"] = "NYC"  # Central Park
m.to_csv(DATA / "markets.csv", index=False)
assert m.station.notna().all(), m[m.station.isna()].ticker.tolist()[:5]

for stn, g in m.groupby("station"):
    fn = DATA / f"obs_{stn}.csv"
    if fn.exists() and fn.stat().st_size > 5000:
        continue
    d0 = pd.Timestamp(g.climate_date.min()) - pd.Timedelta(days=2)
    d1 = pd.Timestamp(g.climate_date.max()) + pd.Timedelta(days=2)
    # report_type 3 = routine, 4 = specials; year chunks keep each request small
    parts = []
    for y in range(d0.year, d1.year + 1):
        a, b = max(d0, pd.Timestamp(f"{y}-01-01")), min(d1, pd.Timestamp(f"{y}-12-31"))
        if y in (2023, 2024) and stn == "NYC":
            continue  # no markets those years
        for attempt in range(5):
            try:
                r = requests.get(IEM, params=[("station", stn), ("data", "p01i"), ("year1", a.year), ("month1", a.month),
                                              ("day1", a.day), ("year2", b.year), ("month2", b.month), ("day2", b.day),
                                              ("tz", "Etc/UTC"), ("format", "comma"), ("latlon", "no"), ("missing", "M"),
                                              ("trace", "T"), ("direct", "no"), ("report_type", "3"), ("report_type", "4")],
                                 timeout=180)
                if r.status_code == 200 and "valid" in r.text[:2000]:
                    break
            except requests.RequestException:
                pass
            time.sleep(10 * (attempt + 1))
        lines = [l for l in r.text.splitlines() if not l.startswith("#")]
        parts.append("\n".join(lines if not parts else lines[1:]))
        time.sleep(2)
    fn.write_text("\n".join(parts))
    print(stn, "rows", sum(p.count("\n") for p in parts), flush=True)
print("done")
