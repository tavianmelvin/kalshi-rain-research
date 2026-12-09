"""M1 — taker flow and maker realized spread in KXRAIN. Implements prereg_m1_taker_maker.md.

python m1_taker_maker.py            -> exploration set (2026-09-24..10-14): gates + exploratory tables
python m1_taker_maker.py --confirm  -> confirmation set (2026-10-15..11-11). Refused unless m1_freeze.json holds
                                       this file's SHA-256 (python m1_taker_maker.py --freeze writes it).
After the freeze, any edit to this file changes the hash and the confirmation run is refused again.
"""
import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from rainlib import DATA, REPORTS, md_table

FWD = DATA / "forward"
TAPE = FWD / "tape"
FREEZE = Path(__file__).with_name("m1_freeze.json")
EXPLORE = ("2026-09-24", "2026-10-14")
CONFIRM = ("2026-10-15", "2026-11-11")
HORIZONS = [5, 30, 60]          # minutes; 60 is primary
PRIMARY_H = 60
MAX_STALE = 90                  # s: a snapshot must exist this soon before the trade
MAX_LATE = 300                  # s: the markout snapshot must come within this long after t+h
ZONE = (0.05, 0.95)             # H1a universe (m0)
L25_ZONE = (0.12, 0.70)         # H1b universe (m0), 5-30 h before close
N_BOOT = 4000
TAU_BINS = [1, 2, 5, 9, 14, 20, 30, 400]
TAU_LABELS = ["1-2h", "2-5h", "5-9h", "9-14h", "14-20h", "20-30h", "30h+"]


def sha():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def climate_date(tickers):
    return pd.to_datetime(tickers.str.split("-").str[1], format="%y%b%d")


def load_books(window):
    cols = ["ts", "ticker", "close_ts", "yes_bid", "yes_ask"]
    parts = []
    for p in sorted(FWD.glob("books_*.csv*")):
        b = pd.read_csv(p, usecols=cols)
        parts.append(b[climate_date(b.ticker).between(*window)])
    b = pd.concat(parts, ignore_index=True).drop_duplicates(["ticker", "ts"])
    b["bid"] = b.yes_bid.fillna(0.0)
    b["ask"] = b.yes_ask.fillna(1.0)
    b["mid"] = (b.bid + b.ask) / 2
    return b[["ts", "ticker", "close_ts", "bid", "ask", "mid"]].sort_values("ts").reset_index(drop=True)


def load_tape(tickers):
    rows = []
    for t in tickers:
        p = TAPE / f"{t}.jsonl.gz"
        if not p.exists():
            continue
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                rows.append((t, d["created_time"], float(d["yes_price_dollars"]), float(d["count_fp"]),
                             d.get("taker_side"), bool(d.get("is_block_trade"))))
    tr = pd.DataFrame(rows, columns=["ticker", "created", "p", "q", "taker_side", "block"])
    tr["t"] = pd.to_datetime(tr.created, utc=True, format="ISO8601").astype("int64") / 1e9
    return tr.sort_values("t").reset_index(drop=True)


def join(tr, b):
    """Attach the snapshot before each trade, the one after it, and the markout snapshots."""
    bb = b.rename(columns={"ts": "ts0", "bid": "bid0", "ask": "ask0", "mid": "m0"}).astype({"ts0": "float64"})
    out = pd.merge_asof(tr, bb, left_on="t", right_on="ts0", by="ticker", direction="backward",
                        allow_exact_matches=False)
    nx = b[["ts", "ticker", "bid", "ask"]].rename(columns={"ts": "ts1", "bid": "bid1", "ask": "ask1"}).astype({"ts1": "float64"})
    out = pd.merge_asof(out, nx, left_on="t", right_on="ts1", by="ticker", direction="forward")
    for h in HORIZONS:
        out[f"t{h}"] = out.t + h * 60
        mh = b[["ts", "ticker", "mid"]].rename(columns={"ts": f"ts{h}", "mid": f"m{h}"}).astype({f"ts{h}": "float64"})
        out = pd.merge_asof(out.sort_values(f"t{h}"), mh, left_on=f"t{h}", right_on=f"ts{h}", by="ticker",
                            direction="forward", tolerance=MAX_LATE).sort_values("t")
    out["climate_date"] = climate_date(out.ticker)
    out["tau"] = (out.close_ts - out.t) / 3600
    return out.reset_index(drop=True)


def gate1(tr, b_tickers):
    """Volume reconciliation needs the raw volume column; done on totals in the pull check (see prereg log)."""
    vol = {}
    for p in sorted(FWD.glob("books_*.csv*")):
        v = pd.read_csv(p, usecols=["ts", "ticker", "close_ts", "volume"])
        v = v[v.ticker.isin(b_tickers)]
        for t, g in v.groupby("ticker"):
            last = g.loc[g.ts.idxmax()]
            if t not in vol or last.ts > vol[t][0]:
                vol[t] = (last.ts, last.volume, last.close_ts)
    v = pd.DataFrame(vol, index=["last_ts", "vol", "close"]).T
    v = v[(v.vol > 0) & (v.last_ts >= v.close - 120)]          # markets observed through close
    tape = tr.groupby("ticker").q.sum()
    ratio = (tape.reindex(v.index).fillna(0) / v.vol)
    share = ((ratio - 1).abs() <= 0.02).mean()
    return share, len(v)


def gate2(x):
    """Unchanged quotes around the trade, spread >= 2c: price at ask = taker YES buy, at bid = taker NO buy."""
    g = x[(x.bid0 == x.bid1) & (x.ask0 == x.ask1) & (x.ask0 - x.bid0 >= 0.02 - 1e-9) & x.ts0.notna() & ~x.block]
    at_ask, at_bid = np.isclose(g.p, g.ask0), np.isclose(g.p, g.bid0)
    g = g[at_ask | at_bid]
    book_yes = np.isclose(g.p, g.ask0)
    agree = (book_yes == (g.taker_side == "yes")).mean()
    return agree, len(g), (at_ask | at_bid).mean()


def universe(x):
    u = x[~x.block & x.ts0.notna() & (x.t - x.ts0 <= MAX_STALE) & (x.tau >= 1.0)
          & (x.m0 >= ZONE[0]) & (x.m0 <= ZONE[1])].copy()
    u["s"] = np.where(u.taker_side == "yes", 1.0, -1.0)
    u["eff"] = u.s * (u.p - u.m0)
    for h in HORIZONS:
        u[f"imp{h}"] = u.s * (u[f"m{h}"] - u.m0)
        u[f"rs{h}"] = u.eff - u[f"imp{h}"]
    u["fee"] = 0.07 * u.p * (1 - u.p)
    u["tb"] = pd.cut(u.tau, TAU_BINS, labels=TAU_LABELS, right=False)
    return u


def wmean_ci(df, col, level=0.95, seed=0):
    """Contract-weighted mean with a date-clustered bootstrap CI."""
    d = df[df[col].notna()]
    if d.empty:
        return np.nan, np.nan, np.nan, 0, 0
    g = d.assign(num=d[col] * d.q).groupby("climate_date").agg(num=("num", "sum"), den=("q", "sum"))
    num, den = g.num.to_numpy(), g.den.to_numpy()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), (N_BOOT, len(g)))
    boot = num[idx].sum(1) / den[idx].sum(1)
    lo, hi = np.percentile(boot, [(1 - level) / 2 * 100, 100 - (1 - level) / 2 * 100])
    return num.sum() / den.sum(), lo, hi, len(d), len(g)


def share_ci(df, level=0.95, seed=0):
    """H1b: mean over dates of the YES-buy share of taker contracts, date bootstrap."""
    d = df.assign(yq=np.where(df.s > 0, df.q, 0.0)).groupby("climate_date").agg(yq=("yq", "sum"), q=("q", "sum"))
    sh = (d.yq / d.q).to_numpy()
    rng = np.random.default_rng(seed)
    boot = sh[rng.integers(0, len(sh), (N_BOOT, len(sh)))].mean(1)
    lo, hi = np.percentile(boot, [(1 - level) / 2 * 100, 100 - (1 - level) / 2 * 100])
    return sh.mean(), lo, hi, len(df), len(sh)


def c(x):
    return "—" if pd.isna(x) else f"{x * 100:+.2f}¢"


def row(label, df, col):
    m, lo, hi, n, nd = wmean_ci(df, col)
    return [label, f"{n:,}", nd, c(m), f"[{c(lo)}, {c(hi)}]"]


NEGLIGIBLE = 0.005              # H1a only: CI95 containing 0 and inside +/- 0.5c


def verdict(lo, hi, null, band=None):
    if lo > null:
        return "SUPPORTED"
    if hi < null:
        return "REFUTED"
    if band is not None and lo > null - band and hi < null + band:
        return "NEGLIGIBLE"
    return "INCONCLUSIVE"


def main():
    confirm = "--confirm" in sys.argv
    if "--freeze" in sys.argv:
        FREEZE.write_text(json.dumps({"sha256": sha(), "frozen_utc": pd.Timestamp.now(tz="UTC").isoformat()}))
        print("frozen", sha())
        return
    if confirm and (not FREEZE.exists() or json.loads(FREEZE.read_text())["sha256"] != sha()):
        raise SystemExit("confirmation set is locked: no freeze record matching this file's hash")
    window = CONFIRM if confirm else EXPLORE
    name = "confirmation" if confirm else "exploration"

    b = load_books(window)
    tr = load_tape(sorted(b.ticker.unique()))
    x = join(tr, b)
    u = universe(x)
    H = ["", "trades", "dates", "contract-weighted mean", "CI95"]
    sec = [f"# M1 — {name} set, climate dates {window[0]} → {window[1]}\n",
           f"Run {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC, code sha256 `{sha()[:16]}`. Markets {b.ticker.nunique()}, "
           f"tape trades {len(tr):,} ({tr.q.sum():,.0f} contracts), in universe {len(u):,} ({u.q.sum():,.0f} contracts)."]

    if not confirm:
        g1, n1 = gate1(tr, set(b.ticker.unique()))
        g2, n2, touch = gate2(x)
        p = u[u[f"rs{PRIMARY_H}"].notna()]
        m, lo, hi, _, nd = wmean_ci(p, f"rs{PRIMARY_H}")
        half28 = (hi - lo) / 2 * np.sqrt(nd / 28)
        sec.append("## Gates\n" + md_table([
            ["1 volume reconciliation", f"{g1:.1%} of {n1} markets within 2%", "≥ 95%", "PASS" if g1 >= 0.95 else "FAIL"],
            ["2 sign validation", f"API side agrees with the book in {g2:.1%} of {n2:,} trades "
                                  f"({touch:.0%} of stable-quote trades print at the touch)", "≥ 95% (≤ 5% = inverted)",
             "PASS" if g2 >= 0.95 else "INVERTED" if g2 <= 0.05 else "FAIL"],
            ["3 power", f"projected CI95 half-width on 28 dates: {half28 * 100:.2f}¢", "≤ 1.0¢",
             "PASS" if half28 <= 0.01 else "UNDERPOWERED"]], ["gate", "result", "threshold", "status"]))

    p = u[u[f"rs{PRIMARY_H}"].notna()]
    m, lo, hi, n, nd = wmean_ci(p, f"rs{PRIMARY_H}")
    z = u[(u.m0 >= L25_ZONE[0]) & (u.m0 <= L25_ZONE[1]) & (u.tau >= 5) & (u.tau < 30)]
    sm, slo, shi, sn, snd = share_ci(z)
    tag = "" if confirm else " (exploratory, not a result)"
    sec.append(f"## Primaries{tag}\n" + md_table([
        ["H1a realized spread 60 min", f"{n:,}", nd, c(m), f"[{c(lo)}, {c(hi)}]", verdict(lo, hi, 0.0, NEGLIGIBLE) if confirm else "—"],
        ["H1b taker YES-buy share, L25 zone", f"{sn:,}", snd, f"{sm:.1%}", f"[{slo:.1%}, {shi:.1%}]",
         verdict(slo, shi, 0.5) if confirm else "—"]], ["", "trades", "dates", "estimate", "CI95", "verdict"]))

    dec = [row("effective half-spread", u, "eff"), row("taker fee", u, "fee")]
    for h in HORIZONS:
        dec += [row(f"price impact {h} min", u, f"imp{h}"), row(f"realized spread {h} min", u, f"rs{h}")]
    sec.append("## Secondary: decomposition\n" + md_table(dec, H))
    by_tau = []
    for lab in TAU_LABELS:
        g = u[u.tb == lab]
        e, i, r = wmean_ci(g, "eff")[0], wmean_ci(g, f"imp{PRIMARY_H}")[0], wmean_ci(g, f"rs{PRIMARY_H}")
        by_tau.append([lab, f"{len(g):,}", c(e), c(i), "—" if not e else f"{i / e:.0%}", c(r[0]), f"[{c(r[1])}, {c(r[2])}]"])
    sec.append("## Secondary: by time to close (60 min)\n" + md_table(
        by_tau, ["time to close", "trades", "effective", "impact", "impact share", "realized", "CI95"]))
    u["size"] = pd.cut(u.q, [0, 25, 250, np.inf], labels=["< 25", "25-250", "> 250"], right=False)
    sec.append("## Secondary: by taker side and trade size (realized spread 60 min)\n" + md_table(
        [row(f"taker buys {'YES' if s > 0 else 'NO'}", u[u.s == s], f"rs{PRIMARY_H}") for s in (1.0, -1.0)] +
        [row(f"size {k}", u[u["size"] == k], f"rs{PRIMARY_H}") for k in ["< 25", "25-250", "> 250"]], H))
    st = u[(u.bid0 == u.bid1) & (u.ask0 == u.ask1)]
    sec.append("## Secondary: stale-quote sensitivity (quotes unchanged around the trade)\n" + md_table(
        [row("effective half-spread", st, "eff"), row("realized spread 60 min", st, f"rs{PRIMARY_H}")], H))
    if confirm:
        lab = json.loads((FWD / "labels.json").read_text())
        w = u[u.ticker.isin(lab)].copy()
        w["settle"] = w.s * (w.ticker.map(lab) - w.p) - w.fee
        sec.append("## Secondary: taker P&L to settlement, net of fee (noisy)\n" + md_table(
            [row("all takers", w, "settle"), row("taker buys YES", w[w.s > 0], "settle"),
             row("taker buys NO", w[w.s < 0], "settle")], H))
        last = x[~x.block & x.ts0.notna() & (x.tau < 1) & (x.tau >= 0) & x.ticker.isin(lab)].copy()
        last["s"] = np.where(last.taker_side == "yes", 1.0, -1.0)
        last["settle"] = last.s * (last.ticker.map(lab) - last.p) - 0.07 * last.p * (1 - last.p)
        sec.append("## Secondary: final 60 minutes, on settlement value\n" + md_table([row("all takers", last, "settle")], H))

    out = "\n\n".join(sec) + "\n"
    (REPORTS / f"m1_{name}.md").write_text(out, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
