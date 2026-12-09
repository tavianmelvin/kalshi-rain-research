"""L25 backfill: wet bias, buy NO. Frozen rule (stage-2b plan):
for each market and horizon bucket (20-30h, 9-14h, 5-9h before close), take the FIRST evaluation time in the bucket where
yes-mid in [0.12, 0.70] and spread <= 5c; buy NO at 1 - yes_bid, hold to settlement, pay the taker fee.
Unit = climate date; date-clustered bootstrap CI90.

python backfill_l25.py            -> 1-min evaluation, writes reports/l25_tables.md
python backfill_l25.py --hourly   -> evaluate only at whole UTC hours (reproduces the hourly-candle discovery run)
"""
import sys

import numpy as np
import pandas as pd

from rainlib import DISCOVERY_CITIES, REPORTS, Quotes, ci_row, fmt_c, load_candles, load_markets, md_table, taker_fee

HOURLY = "--hourly" in sys.argv
BUCKETS = [("20-30h", 20, 30), ("9-14h", 9, 14), ("5-9h", 5, 9)]
PRIMARY = {"20-30h", "9-14h"}  # "9-30h pooled"


def trades(m, cs):
    rows = []
    for r in m.itertuples():
        g = cs.get(r.ticker)
        if g is None or g.empty:
            continue
        q = Quotes(g)
        for name, lo, hi in BUCKETS:
            t0, t1 = r.close_ts - hi * 3600, r.close_ts - lo * 3600
            if HOURLY:
                ts = np.arange(-(-t0 // 3600) * 3600, t1 + 1, 3600)
            else:
                ts = np.unique(np.concatenate([[t0], q.ts[(q.ts > t0) & (q.ts <= t1)]]))
            bid, ask = q.at(ts)
            mid = (np.nan_to_num(bid, nan=0.0) + np.nan_to_num(ask, nan=1.0)) / 2
            ok = (mid >= 0.12) & (mid <= 0.70) & (ask - bid <= 0.05 + 1e-9)
            if not ok.any():
                continue
            k = int(np.argmax(ok))
            p_no = 1 - bid[k]
            rows.append(dict(ticker=r.ticker, series=r.series, city=r.city, climate_date=r.climate_date,
                             season=r.season, bucket=name, t=ts[k], yes_mid=mid[k], spread=ask[k] - bid[k],
                             no_ask=p_no, y=r.y, pnl=(1 - r.y) - p_no - float(taker_fee(p_no))))
    return pd.DataFrame(rows)


def table(t, by):
    out = []
    for key, g in t.groupby(by, observed=True):
        s = ci_row(g, "pnl")
        key = key if isinstance(key, tuple) else (key,)
        out.append(list(key) + [s["n"], s["dates"], f"{g.yes_mid.mean():.2f} → {g.y.mean():.2f}",
                                fmt_c(s["mean"]), f"[{fmt_c(s['lo'])}, {fmt_c(s['hi'])}]"])
    return out


def calib(t):
    t = t.copy()
    t["pbin"] = pd.cut(t.yes_mid, [0.12, 0.3, 0.45, 0.55, 0.70], include_lowest=True)
    return [[b, str(p), len(g), f"{g.yes_mid.mean():.3f}", f"{g.y.mean():.3f}", f"{(g.y.mean() - g.yes_mid.mean()) * 100:+.1f}"]
            for (b, p), g in t.groupby(["bucket", "pbin"], observed=True) if len(g) >= 5]


m = load_markets()
cs = load_candles()
t = trades(m, cs)
t["primary"] = t.bucket.isin(PRIMARY)
t["discovery_city"] = t.city.isin(DISCOVERY_CITIES)
t.to_csv(REPORTS.parent / "data" / f"l25_trades{'_hourly' if HOURLY else ''}.csv", index=False)

A = t[t.series == "KXRAIN"]
disc = A[A.discovery_city & A.climate_date.between("2026-07-22", "2026-09-20")]
nyc = t[t.series == "KXRAINNYC"]
B = nyc[nyc.climate_date.between("2025-10-01", "2026-07-31")]
H = ["bucket", "n", "dates", "yes-mid → settled", "NO taker net", "CI90"]

sec = [f"# L25 backfill tables ({'hourly' if HOURLY else '1-min'} evaluation)\n"]
sec.append("## Reproduction: 8 discovery cities, Jul 22 – Sep 20\n" + md_table(table(disc, "bucket"), H))
sec.append("## Sample A: KXRAIN by city group\n" + md_table(
    table(A.assign(grp=np.where(A.discovery_city, "discovery 8", "other cities")), ["grp", "bucket"]), ["group"] + H))
sec.append("## Sample A: 9-30h pooled\n" + md_table(
    table(A[A.primary].assign(grp=np.where(A[A.primary].discovery_city, "discovery 8", "other cities")), "grp")
    + table(A[A.primary].assign(grp="all cities"), "grp"), ["group", "n", "dates", "yes-mid → settled", "NO taker net", "CI90"]))
sec.append("## Sample A: by city, 9-30h pooled\n" + md_table(table(A[A.primary], "city"), ["city", "n", "dates", "yes-mid → settled", "NO taker net", "CI90"]))
sec.append("## Sample B: KXRAINNYC Oct 2025 – Jul 2026, by season\n" + md_table(table(B, ["season", "bucket"]), ["season"] + H))
sec.append("## Sample B: 9-30h pooled by season\n" + md_table(table(B[B.primary], "season"), ["season", "n", "dates", "yes-mid → settled", "NO taker net", "CI90"]))
foot = nyc[~nyc.climate_date.between("2025-10-01", "2026-07-31")].copy()
foot["era"] = np.where(foot.climate_date < "2023-01-01", "2021-22 (thin)", "Jan-Sep 2025 (thin)")
sec.append("## Footnote: thin NYC eras, 9-30h pooled\n" + md_table(table(foot[foot.primary], "era"), ["era", "n", "dates", "yes-mid → settled", "NO taker net", "CI90"]))
sec.append("## Calibration (Sample A, all cities)\n" + md_table(calib(A), ["bucket", "yes-mid bin", "n", "mean mid", "hit rate", "hit − mid (pts)"]))
sec.append("## Calibration (Sample B, Nov–Mar)\n" + md_table(calib(B[B.season == "Nov-Mar"]), ["bucket", "yes-mid bin", "n", "mean mid", "hit rate", "hit − mid (pts)"]))

# pre-registered verdict
w = ci_row(B[B.primary & (B.season == "Nov-Mar")], "pnl")
a = ci_row(A[A.primary], "pnl")
o = ci_row(A[A.primary & ~A.discovery_city], "pnl")
if w["mean"] <= -0.01 or o["hi"] < 0.0325:
    v = "KILL L25"
elif w["mean"] > 0 and a["mean"] >= 0.03:
    v = "CONTINUE (build the collector)"
else:
    v = "INCONCLUSIVE (forward test decides)"
sec.append(f"## Pre-registered verdict: **{v}**\n"
           f"- NYC Nov–Mar 9-30h: {fmt_c(w['mean'])} (n={w['n']}, {w['dates']} dates), continue needs > 0, kill if ≤ −1¢\n"
           f"- KXRAIN all cities 9-30h: {fmt_c(a['mean'])} (n={a['n']}), continue needs ≥ +3¢\n"
           f"- KXRAIN non-discovery cities 9-30h CI90 upper: {fmt_c(o['hi'])} (mean {fmt_c(o['mean'])}, n={o['n']}), kill if < +3.25¢")
out = "\n\n".join(sec) + "\n"
(REPORTS / f"l25_tables{'_hourly' if HOURLY else ''}.md").write_text(out, encoding="utf-8")
print(out)
