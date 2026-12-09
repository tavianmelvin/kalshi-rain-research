"""L27 phase-0 gate: how fast does the YES ask reprice after the first wet METAR/SPECI?
t0 = valid time of the first routine/special ob with p01i >= 0.01 in the climate day (midnight-midnight local
STANDARD time). Read the forward-filled YES ask at t0 + 1/3/5/15 min.
Gate (frozen): stop L27 if the median ask at t0+1 min is >= 0.95.
Also: executable share (ask <= 0.90), net PnL, METAR-vs-settlement agreement, 21:00-local NO leg.
Depth is not observable in candles -> the >= 25-contract condition is untested.
Writes reports/l27_tables.md."""
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from rainlib import DATA, REPORTS, STATION_TZ, Quotes, ci_row, fmt_c, load_candles, load_markets, md_table, taker_fee

LAGS = [1, 3, 5, 15]


def std_offset(tz):
    return pd.Timestamp("2026-01-15", tz=tz).utcoffset()


def load_obs(stn):
    d = pd.read_csv(DATA / f"obs_{stn}.csv", na_values=["M"], low_memory=False)
    d.columns = [c.strip() for c in d.columns]
    d["p"] = pd.to_numeric(d.p01i.replace("T", 0.0), errors="coerce")
    d["trace"] = d.p01i.astype(str).str.strip() == "T"
    d["ts"] = pd.to_datetime(d.valid, utc=True)
    # climate day in local standard time
    d["cdate"] = (d.ts.dt.tz_localize(None) + std_offset(STATION_TZ[stn])).dt.normalize()
    return d.dropna(subset=["ts"]).sort_values("ts")


m = load_markets()
m = m[(m.series == "KXRAIN") | (m.climate_date >= "2025-10-01")]
m["sample"] = np.where(m.series == "KXRAIN", "KXRAIN all", "NYC " + m.season)
cs = load_candles()
obs = {s: load_obs(s) for s in m.station.unique() if (DATA / f"obs_{s}.csv").exists()}

rows = []
for r in m.itertuples():
    d = obs.get(r.station)
    g = cs.get(r.ticker)
    if d is None or g is None or g.empty:
        continue
    dd = d[d.cdate == r.climate_date]
    if len(dd) < 18:  # need a mostly complete obs day
        continue
    q = Quotes(g)
    wet = dd[dd.p >= 0.01]
    rec = dict(ticker=r.ticker, sample=r.sample, city=r.city, climate_date=r.climate_date, y=r.y,
               metar_wet=len(wet) > 0, trace_only=(len(wet) == 0) and dd.trace.any(), n_obs=len(dd))
    if len(wet):
        t0 = int(wet.ts.iloc[0].timestamp())
        rec["t0"] = t0
        rec["t0_before_close"] = t0 + 60 < r.close_ts
        rec["mid_60m_before"] = float(np.nanmean(q.at(t0 - 3600)))
        for L in LAGS:
            _, ask = q.at(t0 + 60 * L)
            rec[f"ask_{L}m"] = float(ask[0]) if not np.isnan(ask[0]) else 1.0  # no ask = nothing to buy
    tz = ZoneInfo(STATION_TZ[r.station])
    t21 = pd.Timestamp(r.climate_date.date()).tz_localize(tz) + pd.Timedelta(hours=21)
    dry21 = not (dd[dd.ts <= t21.tz_convert("UTC")].p >= 0.01).any()
    bid, _ = q.at(int(t21.timestamp()))
    rec.update(dry_by_21=dry21, bid_21=float(bid[0]))
    rows.append(rec)
r = pd.DataFrame(rows)
r.to_csv(DATA / "l27_citydays.csv", index=False)

sec = ["# L27 phase-0 tables\n"]
agree = [[s, len(g), int((g.metar_wet & (g.y == 1)).sum()), int((~g.metar_wet & (g.y == 0)).sum()),
          int((g.metar_wet & (g.y == 0)).sum()), int((~g.metar_wet & (g.y == 1)).sum()),
          int((~g.metar_wet & (g.y == 1) & g.trace_only).sum())] for s, g in r.groupby("sample")]
sec.append("## METAR (p01i ≥ 0.01, LST day) vs settlement\n" + md_table(
    agree, ["sample", "city-days", "wet & YES", "dry & NO", "wet but NO", "dry but YES", "…of which trace only"]))

w = r[r.metar_wet & r.t0_before_close.fillna(False).astype(bool)]
dec = []
for s, g in list(w.groupby("sample")) + [("ALL", w)]:
    row = [s, len(g), f"{g.mid_60m_before.median():.2f}"]
    for L in LAGS:
        a = g[f"ask_{L}m"]
        row.append(f"{a.median():.2f} / {(a <= 0.90).mean():.0%}")
    dec.append(row)
sec.append("## Latency decay: median YES ask / share executable (ask ≤ 0.90) after the first wet ob\n" + md_table(
    dec, ["sample", "wet days", "median mid 60m before"] + [f"t0+{L}m" for L in LAGS]))

pn = []
for L in LAGS:
    x = w[w[f"ask_{L}m"] <= 0.90].copy()
    x["pnl"] = x.y - x[f"ask_{L}m"] - taker_fee(x[f"ask_{L}m"])
    s = ci_row(x, "pnl")
    pn.append([f"t0+{L}m", s["n"], f"{x.y.mean():.3f}" if len(x) else "—", fmt_c(s["mean"]), f"[{fmt_c(s['lo'])}, {fmt_c(s['hi'])}]"])
sec.append("## YES leg: buy at ask ≤ 0.90 (all samples pooled)\n" + md_table(pn, ["entry", "n", "win rate", "net", "CI90"]))

e = r[r.dry_by_21 & (r.bid_21 >= 0.03)].copy()
e["p_no"] = 1 - e.bid_21
e["pnl"] = (1 - e.y) - e.p_no - taker_fee(e.p_no)
no = []
for s, g in list(e.groupby("sample")) + [("ALL", e)]:
    c = ci_row(g, "pnl")
    no.append([s, c["n"], f"{g.p_no.mean():.3f}", f"{(g.y == 0).mean():.3f}", fmt_c(c["mean"]), f"[{fmt_c(c['lo'])}, {fmt_c(c['hi'])}]"])
sec.append("## NO leg: dry through 21:00 local, YES bid ≥ 0.03, buy NO at 1 − bid\n" + md_table(
    no, ["sample", "n", "avg NO price", "win rate", "net", "CI90"]))

med1 = w["ask_1m"].median()
sec.append(f"## Phase-0 gate: **{'STOP L27' if med1 >= 0.95 else 'PASS (build forward test)'}**\n"
           f"- median YES ask at t0+1 min = {med1:.2f} over {len(w)} wet city-days (stop if ≥ 0.95)\n"
           f"- caveats: t0 is the ob's valid time; a real poller sees it ~2–5 min later, so t0+3m / t0+5m are the "
           f"realistic columns. Candles carry no depth, so the ≥ 25-contract fill condition is untested.")
out = "\n\n".join(sec) + "\n"
(REPORTS / "l27_tables.md").write_text(out, encoding="utf-8")
print(out)
