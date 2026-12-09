"""L27 follow-up: is there ANY time delta between the METAR rain signal and KXRAIN price we can enter at?
Three windows, all on 1-min candles (forward-filled quote state) + IEM METARs, KXRAIN series only:
  A. Onset lead/lag: mid/ask path from t0-240m to t0+30m; when does the market cross 0.90 / 0.97 vs t0?
  B. Post-signal residual: after the first wet ob (settlement is then ~certain YES), how often and how long is the
     YES ask <= 0.97 / 0.98, and how much volume printed at <= 0.98 after t0+5m (the "late-certainty" leg).
  C. Dry decay: conditional on no wet ob so far, buy NO at 1 - YES bid at each local hour; realised vs price.
Writes reports/l27_timing.md."""
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from rainlib import DATA, REPORTS, STATION_TZ, Quotes, ci_row, fmt_c, load_candles, load_markets, md_table, taker_fee

LAT = 5 * 60  # realistic poller latency after the ob's valid time
OFFS = [-240, -120, -60, -30, -15, -5, 0, 1, 3, 5, 15, 30]


def load_obs(stn):  # same as backfill_l27.load_obs (that module runs on import)
    d = pd.read_csv(DATA / f"obs_{stn}.csv", na_values=["M"], low_memory=False)
    d.columns = [c.strip() for c in d.columns]
    d["p"] = pd.to_numeric(d.p01i.replace("T", 0.0), errors="coerce")
    d["ts"] = pd.to_datetime(d.valid, utc=True)
    std = pd.Timestamp("2026-01-15", tz=STATION_TZ[stn]).utcoffset()
    d["cdate"] = (d.ts.dt.tz_localize(None) + std).dt.normalize()
    return d.dropna(subset=["ts"]).sort_values("ts")

m = load_markets()
m = m[m.series == "KXRAIN"]
cs = load_candles()
obs = {s: load_obs(s) for s in m.station.unique() if (DATA / f"obs_{s}.csv").exists()}

A, B, C = [], [], []
for r in m.itertuples():
    d, g = obs.get(r.station), cs.get(r.ticker)
    if d is None or g is None or g.empty:
        continue
    dd = d[d.cdate == r.climate_date]
    if len(dd) < 18:
        continue
    g = g.sort_values("ts")
    q = Quotes(g)
    tz = ZoneInfo(STATION_TZ[r.station])
    wet = dd[dd.p >= 0.01]
    if len(wet):
        t0 = int(wet.ts.iloc[0].timestamp())
        if t0 + 60 >= r.close_ts:
            continue
        bid, ask = q.at([t0 + 60 * o for o in OFFS])
        mid = (bid + ask) / 2
        rec = dict(ticker=r.ticker, city=r.city, climate_date=r.climate_date, y=r.y, t0=t0,
                   hour0=wet.ts.iloc[0].tz_convert(tz).hour)
        rec.update({f"mid_{o}": v for o, v in zip(OFFS, mid)})
        rec.update({f"ask_{o}": v for o, v in zip(OFFS, ask)})
        # first time the market "knew": mid >= 0.90 / bid >= 0.97, searched from t0-6h
        w = g[(g.ts >= t0 - 6 * 3600) & (g.ts <= r.close_ts)]
        wm = (w.bid + w.ask) / 2
        for lab, hit in [("t_mid90", wm >= 0.90), ("t_bid97", w.bid >= 0.97)]:
            rec[lab] = (w.ts[hit].iloc[0] - t0) / 60 if hit.any() else np.nan
        A.append(rec)
        # B: after t0+LAT until close
        post = g[(g.ts >= t0 + LAT) & (g.ts < r.close_ts)]
        span = max(r.close_ts - (t0 + LAT), 1)
        if len(post):
            nxt = np.append(post.ts.to_numpy()[1:], r.close_ts)
            dur = nxt - post.ts.to_numpy()
            cheap = post.ask.to_numpy()
            b = dict(ticker=r.ticker, city=r.city, climate_date=r.climate_date, y=r.y,
                     ask_lat=float(q.at(t0 + LAT)[1][0]), min_ask=float(cheap.min()), hours_left=span / 3600)
            for th in (0.95, 0.97, 0.98):
                b[f"frac_le{int(th*100)}"] = dur[cheap <= th].sum() / span
            tr = post.dropna(subset=["price"])
            b["vol_le98"] = float(tr.vol[tr.price <= 0.98].sum())
            b["vol_le97"] = float(tr.vol[tr.price <= 0.97].sum())
            b["vol_post"] = float(post.vol.sum())
            B.append(b)
    # C: dry-so-far NO entries at local hours
    day0 = pd.Timestamp(r.climate_date.date()).tz_localize(tz)
    for h in range(8, 24):
        th = day0 + pd.Timedelta(hours=h)
        t = int(th.timestamp())
        if t >= r.close_ts - 60:
            break
        seen = dd[dd.ts <= th.tz_convert("UTC") - pd.Timedelta(seconds=LAT)]
        if (seen.p >= 0.01).any():
            break
        bid, ask = q.at(t)
        C.append(dict(ticker=r.ticker, city=r.city, climate_date=r.climate_date, y=r.y, hour=h,
                      bid=float(bid[0]), ask=float(ask[0])))

A, B, C = pd.DataFrame(A), pd.DataFrame(B), pd.DataFrame(C)
sec = ["# L27 timing follow-up: METAR signal vs KXRAIN price\n",
       f"KXRAIN only, {m.ticker.nunique()} markets. Poller latency assumed {LAT // 60} min after ob valid time.\n"]

# ---- A
rows = []
for o in OFFS:
    mm, aa = A[f"mid_{o}"], A[f"ask_{o}"]
    rows.append([f"{o:+d}m", f"{mm.quantile(.25):.2f} / {mm.median():.2f} / {mm.quantile(.75):.2f}",
                 f"{aa.median():.2f}", f"{(aa <= 0.90).mean():.0%}", f"{(aa <= 0.97).mean():.0%}"])
sec.append(f"## A. Onset event study ({len(A)} wet city-days)\n" + md_table(
    rows, ["t − t0", "mid p25 / p50 / p75", "median ask", "ask ≤ 0.90", "ask ≤ 0.97"]))
lead = []
for lab, name in [("t_mid90", "mid first ≥ 0.90"), ("t_bid97", "bid first ≥ 0.97")]:
    x = A[lab]
    lead.append([name, f"{x.notna().mean():.0%}", f"{x.quantile(.1):+.0f}", f"{x.quantile(.25):+.0f}", f"{x.median():+.0f}",
                 f"{x.quantile(.75):+.0f}", f"{x.quantile(.9):+.0f}", f"{(x > LAT / 60).mean():.0%}"])
sec.append("### When did the market know? (minutes relative to t0, searched from t0 − 6 h)\n" + md_table(
    lead, ["event", "reached", "p10", "p25", "p50", "p75", "p90", f"after t0+{LAT // 60}m"]))
hb = []
A["hb"] = pd.cut(A.hour0, [-1, 5, 11, 17, 23], labels=["00-05", "06-11", "12-17", "18-23"])
for k, gg in A.groupby("hb", observed=True):
    hb.append([k, len(gg), f"{gg['mid_-60'].median():.2f}", f"{gg.ask_5.median():.2f}", f"{(gg.ask_5 <= 0.90).mean():.0%}",
               f"{gg.t_mid90.median():+.0f}"])
sec.append("### By local hour of the first wet ob\n" + md_table(
    hb, ["local hour", "n", "median mid t0−60m", "median ask t0+5m", "ask ≤ 0.90 at +5m", "median t(mid ≥ .90)"]))

# ---- B
sec.append(f"## B. Late-certainty leg: YES ask after t0+{LAT // 60}m ({len(B)} wet city-days, "
           f"{int(B.y.sum())} settled YES)\n")
rows = []
for th in (0.95, 0.97, 0.98):
    ok = B.min_ask <= th
    rows.append([f"≤ {th:.2f}", f"{ok.mean():.0%}", f"{B[f'frac_le{int(th*100)}'].mean():.1%}",
                 f"{B.loc[ok, f'frac_le{int(th*100)}'].median() * B.loc[ok, 'hours_left'].median() * 60:.0f} min"])
sec.append(md_table(rows, ["YES ask", "days it ever happens", "mean share of remaining time", "typical duration (days it happens)"]))
tot = B.vol_post.sum()
sec.append(f"Traded volume after t0+{LAT // 60}m: {tot:,.0f} contracts total; at price ≤ 0.98: {B.vol_le98.sum():,.0f} "
           f"({B.vol_le98.sum() / max(tot, 1):.1%}); ≤ 0.97: {B.vol_le97.sum():,.0f}. "
           f"Per day median ≤ 0.98 volume: {B.vol_le98.median():,.0f}; mean {B.vol_le98.mean():,.0f}.\n")
x = B[B.ask_lat <= 0.98].copy()
x["pnl"] = x.y - x.ask_lat - taker_fee(x.ask_lat)
c = ci_row(x, "pnl")
x2 = B[B.min_ask <= 0.97].copy()
x2["pnl"] = x2.y - 0.97
c2 = ci_row(x2, "pnl")
sec.append(md_table([
    [f"taker at ask at t0+{LAT // 60}m if ≤ 0.98", c["n"], f"{x.y.mean():.3f}" if len(x) else "—", fmt_c(c["mean"]),
     f"[{fmt_c(c['lo'])}, {fmt_c(c['hi'])}]"],
    ["resting bid 0.97 filled if ask ever ≤ 0.97 (maker upper bound)", c2["n"], f"{x2.y.mean():.3f}" if len(x2) else "—",
     fmt_c(c2["mean"]), f"[{fmt_c(c2['lo'])}, {fmt_c(c2['hi'])}]"]],
    ["entry", "n", "win rate", "net / contract", "CI90"]))

# ---- C
C["p_no"] = 1 - C.bid
C = C[(C.bid >= 0.02) & (C.bid <= 0.97)]
C["pnl"] = (1 - C.y) - C.p_no - taker_fee(C.p_no)
rows = []
for h, gg in C.groupby("hour"):
    s = ci_row(gg, "pnl")
    rows.append([f"{h:02d}:00", s["n"], f"{gg.bid.mean():.3f}", f"{((gg.bid + gg.ask) / 2).mean():.3f}", f"{gg.y.mean():.3f}",
                 fmt_c(s["mean"]), f"[{fmt_c(s['lo'])}, {fmt_c(s['hi'])}]"])
sec.append("## C. Dry-so-far decay: buy NO at 1 − YES bid, no wet ob seen yet (bid 0.02–0.97)\n" + md_table(
    rows, ["local hour", "n", "mean YES bid", "mean YES mid", "rained later (YES)", "NO taker net", "CI90"]))

# ---- D: late dips after certainty, by how marginal the METAR total is and where t0 sits vs the LST boundary
def routine_total(dd):
    mode = dd.ts.dt.minute.mode().iloc[0]
    return dd[dd.ts.dt.minute == mode].p.fillna(0).sum()


D = []
for r in m.itertuples():
    d, g = obs.get(r.station), cs.get(r.ticker)
    if d is None or g is None or g.empty:
        continue
    dd = d[d.cdate == r.climate_date]
    wet = dd[dd.p >= 0.01]
    if len(dd) < 18 or not len(wet):
        continue
    t0 = int(wet.ts.iloc[0].timestamp())
    g = g.sort_values("ts")
    post = g[(g.ts >= t0 + LAT) & (g.ts < r.close_ts - 60)]
    if not len(post):
        continue
    tot = routine_total(dd)
    std = pd.Timestamp("2026-01-15", tz=STATION_TZ[r.station]).utcoffset()
    lst_hour = (wet.ts.iloc[0].tz_localize(None) + std).hour
    rec = dict(ticker=r.ticker, city=r.city, climate_date=r.climate_date, y=r.y, tot=tot, max_p=wet.p.max(),
               n_wet=len(wet), lst_hour0=lst_hour, min_ask=post.ask.min(), min_bid=post.bid.min())
    for X in (0.90, 0.95, 0.97):
        hit = post[post.ask <= X]  # a fresh candle (real quote that minute), not a forward-filled one
        rec[f"px{int(X*100)}"] = hit.ask.iloc[0] if len(hit) else np.nan
        rec[f"dt{int(X*100)}"] = (hit.ts.iloc[0] - t0) / 3600 if len(hit) else np.nan
    tr = post.dropna(subset=["price"])
    rec["vol_le95"] = float(tr.vol[tr.price <= 0.95].sum())
    D.append(rec)
D = pd.DataFrame(D)
D["kind"] = np.where(D.tot <= 0.02, "marginal (METAR total ≤ 0.02)", "clear (> 0.02)")
D["boundary"] = np.where(D.lst_hour0 <= 1, "t0 in LST hours 0–1", "t0 later")
rows = []
for keys, gg in list(D.groupby(["kind"])) + list(D.groupby(["boundary"])) + [(("all",), D)]:
    rows.append([keys[0] if isinstance(keys, tuple) else keys, len(gg), int(gg.y.sum()), f"{gg.min_bid.median():.2f}",
                 f"{(gg.px90.notna()).mean():.0%}", f"{(gg.px95.notna()).mean():.0%}", f"{(gg.px97.notna()).mean():.0%}",
                 f"{gg.dt95.median():.1f} h", f"{gg.vol_le95.sum():,.0f}"])
sec.append(f"## D. Late dips after the first wet ob (fresh quotes only, from t0+{LAT // 60}m to close)\n" + md_table(
    rows, ["group", "wet days", "settled YES", "median min bid", "ask ≤ .90 ever", "ask ≤ .95 ever", "ask ≤ .97 ever",
           "median hrs t0→first ask ≤ .95", "vol traded ≤ .95"]))
rows = []
for X in (0.90, 0.95, 0.97):
    x = D[D[f"px{int(X*100)}"].notna()].copy()
    x["pnl"] = x.y - x[f"px{int(X*100)}"] - taker_fee(x[f"px{int(X*100)}"])
    s = ci_row(x, "pnl")
    n = len(x)
    rows.append([f"first ask ≤ {X:.2f}", n, x.climate_date.nunique(), f"{x.y.mean():.3f}" if n else "—",
                 f"{x[f'px{int(X*100)}'].mean():.3f}" if n else "—", fmt_c(s["mean"]),
                 f"{1 - x[f'px{int(X*100)}'].mean() - taker_fee(x[f'px{int(X*100)}']).mean():.1%}" if n else "—",
                 f"{3 / len(D):.1%}"])
sec.append("### Buy YES at the first fresh ask ≤ X after the signal (taker, hold to settlement)\n" + md_table(
    rows, ["rule", "n", "dates", "win rate", "avg entry", "net / contract", "breakeven NO-rate",
           f"95% upper bound on wet→NO rate (0/{len(D)}, rule of 3)"]))
top = D[D.px95.notna()].sort_values("vol_le95", ascending=False).head(12)
sec.append("Largest dips (ask ≤ 0.95 after certainty):\n" + md_table(
    [[t.ticker, f"{t.tot:.2f}", t.n_wet, t.lst_hour0, f"{t.min_bid:.2f}", f"{t.dt95:.1f}", f"{t.vol_le95:,.0f}", t.y]
     for t in top.itertuples()],
    ["ticker", "METAR total", "wet obs", "LST hour t0", "min bid", "hrs to dip", "vol ≤ .95", "y"]))

# ---- E: false-wet across the boundary: calendar day D (local clock) rained only in the hour that belongs to LST day D-1
E = []
for r in m.itertuples():
    d, g = obs.get(r.station), cs.get(r.ticker)
    if d is None or g is None or g.empty:
        continue
    tz = ZoneInfo(STATION_TZ[r.station])
    day0 = pd.Timestamp(r.climate_date.date()).tz_localize(tz)
    lst0 = pd.Timestamp(r.climate_date.date()) - pd.Timestamp("2026-01-15", tz=STATION_TZ[r.station]).utcoffset()
    lst0 = lst0.tz_localize("UTC")
    if day0.tz_convert("UTC") >= lst0:
        continue  # no DST gap
    win = d[(d.ts >= day0.tz_convert("UTC")) & (d.ts < lst0)]
    dd = d[d.cdate == r.climate_date]
    if len(dd) < 18 or not (win.p >= 0.01).any():
        continue
    tw = int(win[win.p >= 0.01].ts.iloc[0].timestamp())
    q = Quotes(g)
    b, a = q.at([tw - 1800, tw + LAT, tw + 3600])
    E.append(dict(ticker=r.ticker, climate_date=r.climate_date, y=r.y, mid_before=(b[0] + a[0]) / 2,
                  mid_after=(b[1] + a[1]) / 2, mid_1h=(b[2] + a[2]) / 2, bid_after=b[1]))
E = pd.DataFrame(E)
if len(E):
    E["pnl"] = (1 - E.y) - (1 - E.bid_after) - taker_fee(1 - E.bid_after)
    s = ci_row(E, "pnl")
    sec.append(f"## E. Boundary check: wet ob between local midnight and 01:00 daylight time (it counts for the PREVIOUS day)\n"
               f"{len(E)} such city-days (only information known at the time is used). Median mid of the *new* day's market "
               f"30 min before → +{LAT // 60} min → +1 h: {E.mid_before.median():.2f} → {E.mid_after.median():.2f} → "
               f"{E.mid_1h.median():.2f}. Settled YES "
               f"{E.y.mean():.0%}. Buying NO at 1 − bid at +{LAT // 60} min: {fmt_c(s['mean'])} [{fmt_c(s['lo'])}, {fmt_c(s['hi'])}].\n")

out = "\n\n".join(sec) + "\n"
(REPORTS / "l27_timing.md").write_text(out, encoding="utf-8")
A.to_csv(DATA / "l27_timing_onset.csv", index=False)
B.to_csv(DATA / "l27_timing_post.csv", index=False)
print(out)
