"""Pull the full public trade tape for every KXRAIN ticker in data/forward/ (see prereg_m1_taker_maker.md).

Raw API records, one gzipped JSON-lines file per ticker in data/forward/tape/. Resumable: a ticker with a file is
skipped, and files are written atomically. Read-only, public endpoint, no account.

python pull_trades.py
"""
import gzip
import json
import os
import time

import pandas as pd

import kapi
from kapi import DATA

FWD = DATA / "forward"
TAPE = FWD / "tape"
TAPE.mkdir(exist_ok=True)


def tickers():
    cache = TAPE / "_tickers.json"
    if cache.exists():
        return json.loads(cache.read_text())
    seen = set()
    for p in sorted(FWD.glob("books_*.csv*")):
        seen |= set(pd.read_csv(p, usecols=["ticker"]).ticker.unique())
    out = sorted(seen)
    cache.write_text(json.dumps(out))
    return out


def main():
    ts = tickers()
    t0, n_trades, failed = time.time(), 0, []
    for i, t in enumerate(ts):
        path = TAPE / f"{t}.jsonl.gz"
        if path.exists():
            continue
        try:
            trades = kapi.paginate("/markets/trades", "trades", ticker=t)
        except Exception as e:  # keep going; rerun picks up the gaps
            failed.append(t)
            print(f"FAIL {t} {e!r}", flush=True)
            continue
        tmp = str(path) + ".tmp"
        with gzip.open(tmp, "wt", encoding="utf-8") as f:
            for tr in trades:
                f.write(json.dumps(tr) + "\n")
        os.replace(tmp, path)
        n_trades += len(trades)
        if i % 25 == 0:
            print(f"{i + 1}/{len(ts)} {t} trades={len(trades)} total={n_trades:,} {time.time() - t0:.0f}s", flush=True)
    print(f"DONE tickers={len(ts)} new_trades={n_trades:,} failed={len(failed)} {time.time() - t0:.0f}s", flush=True)
    if failed:
        print("failed:", failed, flush=True)


if __name__ == "__main__":
    main()
