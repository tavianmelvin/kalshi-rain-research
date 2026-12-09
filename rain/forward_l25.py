"""L25-autumn forward test — implements prereg_l25_autumn.md exactly. Do not edit decision logic (see prereg change log).

python forward_l25.py   -> fetches missing labels, writes reports/forward_l25.md (interim or final verdict)
"""
import json
import math

import numpy as np
import pandas as pd

import kapi
from rainlib import DATA, REPORTS, ci_row, fmt_c, md_table

FWD = DATA / "forward"
LABELS = FWD / "labels.json"
WINDOW = ("2026-09-24", "2026-12-31")
BUCKETS = [("20-30h", 20, 30), ("9-14h", 9, 14), ("5-9h", 5, 9)]
PRIMARY = {"20-30h", "9-14h"}
CLIP = 100.0
COVERAGE = 0.80
EXCLUDE_2ND = {"NYC", "MIA", "ATL", "EWR"}


def load_books():
    files = sorted(FWD.glob("books_*.csv*"))
    if not files:
        raise SystemExit("no forward data yet")
    b = pd.concat([pd.read_csv(p, low_memory=False) for p in files], ignore_index=True)
    b["city"] = b.ticker.str.split("-").str[-1]
    b["climate_date"] = pd.to_datetime(b.event_ticker.str.split("-").str[1], format="%y%b%d")
    b = b[b.climate_date.between(*WINDOW)]
    return b.sort_values(["ticker", "ts"])


def labels(tickers, close_ts):
    lab = json.loads(LABELS.read_text()) if LABELS.exists() else {}
    now = pd.Timestamp.now(tz="UTC").timestamp()
    for t in tickers:
        if t in lab or close_ts[t] > now:
            continue
        st, j = kapi.get(f"/markets/{t}")
        if st != 200:
            st, j = kapi.get(f"/historical/markets/{t}")
        res = ((j or {}).get("market") or {}).get("result")
        if res in ("yes", "no"):
            lab[t] = 1 if res == "yes" else 0
    LABELS.write_text(json.dumps(lab))
    return lab


def walk_no(yes_book):
    """Buy NO for CLIP dollars against the YES-bid ladder ('p:q|...', best first).
    Returns (contracts, avg NO price, fee per contract, short_depth)."""
    spent, n, fee = 0.0, 0.0, 0.0
    for lvl in str(yes_book).split("|") if isinstance(yes_book, str) and yes_book else []:
        p, q = (float(x) for x in lvl.split(":"))
        pn = 1 - p
        take = min(q, (CLIP - spent) / pn)
        spent += take * pn
        n += take
        fee += 0.07 * pn * (1 - pn) * take
        if spent >= CLIP - 1e-9:
            break
    if n == 0:
        return 0.0, np.nan, np.nan, True
    fee = math.ceil(round(fee * 100, 6)) / 100  # rounded up to the cent per order
    return n, spent / n, fee / n, spent < CLIP - 1e-9


def trades(b, lab):
    rows = []
    for t, g in b.groupby("ticker"):
        if t not in lab:
            continue
        close = int(g.close_ts.iloc[-1])
        bid, ask = g.yes_bid.to_numpy(float), g.yes_ask.to_numpy(float)
        mid = (np.nan_to_num(bid, nan=0.0) + np.nan_to_num(ask, nan=1.0)) / 2
        for name, lo, hi in BUCKETS:
            t0, t1 = close - hi * 3600, close - lo * 3600
            inb = (g.ts > t0).to_numpy() & (g.ts <= t1).to_numpy()
            minutes = (g.ts[inb] // 60).nunique()
            if minutes < COVERAGE * (hi - lo) * 60:
                continue
            ok = inb & (mid >= 0.12) & (mid <= 0.70) & (ask - bid <= 0.05 + 1e-9)
            if not ok.any():
                continue
            k = int(np.argmax(ok))
            n, p_no, fee, short = walk_no(g.yes_book.iloc[k])
            if n == 0:
                continue
            y = lab[t]
            top_no = 1 - bid[k]
            rows.append(dict(ticker=t, city=g.city.iloc[0], climate_date=g.climate_date.iloc[0], bucket=name,
                             ts=int(g.ts.iloc[k]), yes_mid=mid[k], y=y, contracts=n, no_fill=p_no, short_depth=short,
                             slippage=p_no - (1 - mid[k]),
                             pnl=(1 - y) - p_no - fee,
                             pnl_top=(1 - y) - top_no - 0.07 * top_no * (1 - top_no)))
    return pd.DataFrame(rows)


def verdict(t):
    p = t[t.bucket.isin(PRIMARY)]
    s = ci_row(p, "pnl")
    slip = p.slippage.median() if len(p) else np.nan
    nd = s["dates"]
    kill = [c for c, bad in [("point < +1.0¢", s["mean"] < 0.01), ("CI90 upper < +3.25¢", s["hi"] < 0.0325),
                             ("median slippage > 2.5¢", slip > 0.025)] if bad]
    final = pd.Timestamp.now(tz="UTC") > pd.Timestamp("2027-01-02", tz="UTC")  # Dec 31 markets settled
    look = "final" if final else ("interim@75" if nd >= 75 else "interim@45" if nd >= 45 else "no decision yet (< 45 dates)")
    if nd >= 45 and kill:
        v = "KILL — " + "; ".join(kill)
    elif final:
        nd_ = p[p.climate_date >= "2026-11-01"]
        city_share = (p.groupby("city").pnl.sum() / p.pnl.sum()).max() if p.pnl.sum() > 0 else np.inf
        go = [nd >= 75, s["mean"] >= 0.03, s["lo"] > 0, nd_.climate_date.nunique() >= 30 and nd_.pnl.mean() > 0,
              city_share <= 0.40, slip <= 0.025]
        v = "GO" if all(go) else f"INCONCLUSIVE (GO conditions met: {go})"
    else:
        v = "CONTINUE (no kill condition met)"
    return s, slip, look, v


def tab(t, by, col="pnl"):
    out = []
    for key, g in t.groupby(by):
        s = ci_row(g, col)
        out.append([key, s["n"], s["dates"], f"{g.yes_mid.mean():.2f} → {g.y.mean():.2f}", fmt_c(s["mean"]),
                    f"[{fmt_c(s['lo'])}, {fmt_c(s['hi'])}]"])
    return out


if __name__ == "__main__":
    b = load_books()
    close = b.groupby("ticker").close_ts.last().to_dict()
    lab = labels(sorted(close), close)
    t = trades(b, lab)
    t.to_csv(FWD / "trades.csv", index=False)
    H = ["", "n", "dates", "yes-mid → settled", "net", "CI90"]
    sec = [f"# L25-autumn forward test — {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC\n",
           f"Snapshots: {len(b):,} rows, {b.ticker.nunique()} markets, {b.climate_date.min():%Y-%m-%d} → "
           f"{b.climate_date.max():%Y-%m-%d}. Labelled markets: {sum(1 for x in close if x in lab)}."]
    if t.empty:
        sec.append("No qualifying settled trades yet.")
    else:
        s, slip, look, v = verdict(t)
        p = t[t.bucket.isin(PRIMARY)]
        sec.append(f"## Verdict ({look}): **{v}**\n- primary 9-30h: {fmt_c(s['mean'])} CI90 [{fmt_c(s['lo'])}, "
                   f"{fmt_c(s['hi'])}], n={s['n']}, {s['dates']} dates\n- median slippage vs NO mid: {fmt_c(slip)}\n"
                   f"- short-depth share: {p.short_depth.mean():.0%}")
        sec.append("## By bucket\n" + md_table(tab(t, "bucket"), ["bucket"] + H[1:]))
        sec.append("## Secondary: primary excl. NYC/MIA/ATL/EWR (post-hoc, informational)\n" +
                   md_table(tab(p[~p.city.isin(EXCLUDE_2ND)].assign(g="excl"), "g"), H))
        sec.append("## Secondary: top-of-book fill (no depth walk)\n" + md_table(tab(p.assign(g="top"), "g", "pnl_top"), H))
        sec.append("## Secondary: by month (primary)\n" + md_table(tab(p.assign(m=p.climate_date.dt.strftime("%Y-%m")), "m"), ["month"] + H[1:]))
        sec.append("## By city (primary)\n" + md_table(tab(p, "city"), ["city"] + H[1:]))
    out = "\n\n".join(sec) + "\n"
    (REPORTS / "forward_l25.md").write_text(out, encoding="utf-8")
    print(out)
