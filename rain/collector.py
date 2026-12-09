"""KXRAIN forward collector (L25-autumn test, see prereg_l25_autumn.md). Read-only, public endpoints, no account.

Every POLL_SECONDS: list open KXRAIN markets, fetch each orderbook (top BOOK_DEPTH levels per side), append one row
per market to data/forward/books_YYYY-MM-DD.csv (UTC day). Previous days are gzipped on rollover.

Start (hidden, survives closing the terminal):
    Start-Process pythonw -ArgumentList "collector.py" -WorkingDirectory <rain dir> -WindowStyle Hidden
Stop:
    Stop-Process -Id (Get-Content data\\forward\\collector.pid)
Health: data\\forward\\collector.log (one line per tick: n markets, seconds, errors).
"""
import csv
import gzip
import os
import shutil
import sys
import time
import traceback
from datetime import datetime, timezone

import kapi
from kapi import DATA

SERIES = "KXRAIN"
POLL_SECONDS = 60
BOOK_DEPTH = 20
OUT = DATA / "forward"
OUT.mkdir(exist_ok=True)
FIELDS = ["ts", "ticker", "event_ticker", "close_ts", "yes_bid", "yes_ask", "yes_bid_size", "no_bid_size",
          "yes_book", "no_book", "volume", "open_interest", "last_price", "status"]

if sys.platform == "win32":
    import ctypes
    # block idle sleep while running (not lid-close / manual sleep)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


def log(msg):
    with open(OUT / "collector.log", "a", encoding="utf-8") as f:
        f.write(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {msg}\n")


def ladder(levels):
    """API ladder is ascending -> best-first 'price:qty|...' string and the best level."""
    lv = [(float(p), float(q)) for p, q in (levels or [])][::-1]
    return "|".join(f"{p:.2f}:{q:g}" for p, q in lv), (lv[0] if lv else (None, 0.0))


def iso_ts(s):
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()) if s else ""


def tick(writer):
    ms = kapi.paginate("/markets", "markets", series_ticker=SERIES, status="open", mve_filter="exclude")
    ts = int(time.time())
    errors = 0
    for m in ms:
        st, j = kapi.get(f"/markets/{m['ticker']}/orderbook", dict(depth=BOOK_DEPTH))
        if st != 200:
            errors += 1
            continue
        ob = (j or {}).get("orderbook_fp") or {}
        yb, (ybp, ybq) = ladder(ob.get("yes_dollars"))
        nb, (nbp, nbq) = ladder(ob.get("no_dollars"))
        writer.writerow(dict(ts=ts, ticker=m["ticker"], event_ticker=m.get("event_ticker"),
                             close_ts=iso_ts(m.get("close_time")),
                             yes_bid=ybp if ybp is not None else "",
                             yes_ask=round(1 - nbp, 4) if nbp is not None else "",
                             yes_bid_size=ybq, no_bid_size=nbq, yes_book=yb, no_book=nb,
                             volume=m.get("volume_fp", ""), open_interest=m.get("open_interest_fp", ""),
                             last_price=m.get("last_price_dollars", ""), status=m.get("status", "")))
    return len(ms), errors


def gzip_old(today):
    for p in OUT.glob("books_*.csv"):
        if p.stem != f"books_{today}":
            with open(p, "rb") as a, gzip.open(str(p) + ".gz", "wb") as b:
                shutil.copyfileobj(a, b)
            p.unlink()


def main():
    (OUT / "collector.pid").write_text(str(os.getpid()))
    log(f"start pid={os.getpid()} poll={POLL_SECONDS}s depth={BOOK_DEPTH}")
    day, f, w = None, None, None
    while True:
        t0 = time.time()
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        try:
            if today != day:
                if f:
                    f.close()
                gzip_old(today)
                path = OUT / f"books_{today}.csv"
                new = not path.exists()
                f = open(path, "a", newline="", encoding="utf-8")
                w = csv.DictWriter(f, fieldnames=FIELDS)
                if new:
                    w.writeheader()
                day = today
            n, err = tick(w)
            f.flush()
            log(f"ok n={n} err={err} {time.time() - t0:.1f}s")
        except Exception as e:  # never die; next tick retries
            log(f"ERROR {e!r} {traceback.format_exc(limit=2)!r}")
        time.sleep(max(1.0, POLL_SECONDS - (time.time() - t0)))


if __name__ == "__main__":
    main()
