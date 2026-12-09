"""1-min candles for every market in data/markets.csv. Resumable: parts in data/candle_parts/, merged at the end
into data/candles_1m.parquet. Usage: python pull_candles.py"""
import json

import numpy as np
import pandas as pd

from kapi import DATA, candles

PARTS = DATA / "candle_parts"
PARTS.mkdir(exist_ok=True)
DONE = PARTS / "done.json"
CHUNK_S = 3 * 24 * 3600  # keep each request < 5000 one-minute periods

m = pd.read_csv(DATA / "markets.csv")
done = set(json.loads(DONE.read_text())) if DONE.exists() else set()
todo = m[~m.ticker.isin(done)]
print("markets", len(m), "todo", len(todo), flush=True)


def fp(x, k):
    """Live candles use 'close_dollars', historical ones 'close'."""
    x = x or {}
    v = x.get(k, x.get(k.replace("_dollars", "")))
    return float(v) if v is not None else np.nan


buf, failed = [], []
def flush():
    global buf
    if buf:
        n = len(list(PARTS.glob("part_*.parquet")))
        pd.DataFrame(buf).to_parquet(PARTS / f"part_{n:04d}.parquet", index=False)
        buf = []
    DONE.write_text(json.dumps(sorted(done)))


for i, r in enumerate(todo.itertuples()):
    ok = True
    for s in range(int(r.open_ts) - 60, int(r.close_ts) + 60, CHUNK_S):
        st, cs = candles(r.ticker, r.series, s, min(s + CHUNK_S, int(r.close_ts) + 60), 1, bool(r.historical))
        if st != 200:
            ok = False
            break
        for c in cs:
            buf.append(dict(ticker=r.ticker, ts=int(c["end_period_ts"]),
                            bid=fp(c.get("yes_bid"), "close_dollars"), ask=fp(c.get("yes_ask"), "close_dollars"),
                            price=fp(c.get("price"), "close_dollars"),
                            vol=float(c.get("volume_fp") or c.get("volume") or 0),
                            oi=float(c.get("open_interest_fp") or c.get("open_interest") or 0)))
    if ok:
        done.add(r.ticker)
    else:
        failed.append((r.ticker, st))
    if (i + 1) % 100 == 0:
        flush()
        print("pulled", i + 1, "/", len(todo), "failed", len(failed), flush=True)
flush()
print("failed", failed[:20], flush=True)

c = pd.concat([pd.read_parquet(p) for p in sorted(PARTS.glob("part_*.parquet"))], ignore_index=True)
c = c.drop_duplicates(["ticker", "ts"], keep="last").sort_values(["ticker", "ts"])  # later parts = re-pulls
c.to_parquet(DATA / "candles_1m.parquet", index=False)
print("candles", len(c), "markets with candles", c.ticker.nunique(), "of", len(m), flush=True)
