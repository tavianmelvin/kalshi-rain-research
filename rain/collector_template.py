#!/usr/bin/env python3
"""
Kalshi Rain Research -- Step 1: The Watcher
-------------------------------------------
Read-only data collector. It places NO trades and needs NO account or API key
(it only touches Kalshi's PUBLIC market-data endpoints).

Every few seconds it records, for EVERY currently-open 15-minute BTC contract,
side by side, into a CSV:
  - YES bid/ask/mid derived from the live order book (the executable prices),
    plus the /markets summary quote alongside for comparison
  - last trade, volume, time left, strike
  - a few levels of order-book depth for both sides
  - Kalshi's own BTC index, three series: the true live BRTI, its trailing 60s
    mean (what the site shows as NOW and what the market settles on), and --
    during the final minute only -- Kalshi's projected settlement value
  - the live BTC spot price from Coinbase, as an independent cross-check

That CSV is the raw material we'll use in later steps to build and test a
fair-value model -- i.e. to find out whether any edge exists at all.

Two more CSVs are written per run:
  btc15m_index_*   per-second index series, deduplicated. Each index fetch
                   carries the trailing ~60s, so short stalls self-backfill.
                   This is the series settlement is computed from.
  btc15m_timing_*  per-tick phase timings (each API call, the file write, the
                   sleep) so silent stalls can be attributed to a cause.

Run:   python watcher.py
Stop:  Ctrl+C   (rows are saved continuously, so stopping never loses data)
"""

import csv
import sys
import time
import signal
from datetime import datetime, timezone
from pathlib import Path

import requests

if sys.platform == "win32":
    import ctypes
    _kernel32 = ctypes.windll.kernel32

# ---------------------------------------------------------------------------
# Config -- tweak these if you like
# ---------------------------------------------------------------------------
SERIES_TICKER    = "KXBTC15M"                 # Kalshi 15-min BTC series
POLL_SECONDS     = 2                          # sample every N seconds (2s = well under rate limits)
BACKOFF_FACTOR   = 2                          # exponential growth per consecutive failed tick
MAX_POLL_SECONDS = 60                         # backoff cap
MAX_PAGES        = 5                          # safety cap on /markets pagination
ORDERBOOK_DEPTH  = 5                          # price levels per side fetched from the orderbook endpoint
OUTPUT_DIR       = "watcher_data"             # each run's CSV goes here
OUTPUT_PREFIX    = "btc15m_watch"             # data CSV prefix; run timestamp is appended
TIMING_PREFIX    = "btc15m_timing"            # per-tick timing CSV prefix (diagnostics)
INDEX_PREFIX     = "btc15m_index"             # per-second BTC index CSV prefix
SLOW_TICK_SECONDS = 5                         # flag a tick or sleep overshoot longer than this
KALSHI_BASE      = "https://api.elections.kalshi.com/trade-api/v2"   # public, no auth
COINBASE_TICKER  = "https://api.exchange.coinbase.com/products/BTC-USD/ticker"
BTC_INDEX_URL    = "https://kalshi-public-docs.s3.amazonaws.com/external/crypto/btc_current.json"
REQUEST_TIMEOUT  = 5                          # seconds per HTTP request

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def now_utc_iso():
    return datetime.now(timezone.utc).isoformat()


ES_CONTINUOUS      = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


def keep_awake(enable):
    """Block Windows idle sleep while the watcher runs (display may still turn
    off). Does not override lid-close or a manual Sleep. No-op off Windows."""
    if sys.platform != "win32":
        return
    flags = ES_CONTINUOUS | ES_SYSTEM_REQUIRED if enable else ES_CONTINUOUS
    _kernel32.SetThreadExecutionState(flags)


def unbiased_seconds():
    """Seconds of uptime EXCLUDING time the system spent asleep. Unlike
    time.monotonic() on Windows, this lets a stall be classified: wall clock
    jumps but this doesn't -> system slept; both jump -> process was starved.
    Falls back to time.monotonic() off Windows."""
    if sys.platform != "win32":
        return time.monotonic()
    t = ctypes.c_ulonglong()
    _kernel32.QueryUnbiasedInterruptTime(ctypes.byref(t))
    return t.value / 1e7


def safe_float(v, ndigits=4):
    """Parse v as a float and round it. Returns '' for missing/unparseable values."""
    if v is None or v == "":
        return ""
    try:
        return round(float(v), ndigits)
    except (TypeError, ValueError):
        return ""


def parse_iso(ts):
    """Parse an ISO8601 timestamp (handles trailing 'Z'). Returns datetime or None."""
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def extract_strike(m):
    """The window's target price is exposed under different keys by market type.
    Grab whatever is present; blank is fine for step one."""
    for k in ("floor_strike", "cap_strike", "strike", "yes_sub_title", "subtitle"):
        val = m.get(k)
        if val not in (None, ""):
            return val
    return ""


def get_open_btc15m_markets():
    """Return ALL currently-open markets in SERIES_TICKER, sorted by close_time
    ascending (soonest first). [] if none open. Paginates defensively up to
    MAX_PAGES (should normally be a single page for one 15-min series)."""
    markets = []
    cursor = None
    for _ in range(MAX_PAGES):
        params = {
            "series_ticker": SERIES_TICKER,
            "status": "open",
            "limit": 100,
            "mve_filter": "exclude",
        }
        if cursor:
            params["cursor"] = cursor
        r = requests.get(f"{KALSHI_BASE}/markets", params=params, timeout=REQUEST_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        markets.extend(data.get("markets", []))
        cursor = data.get("cursor")
        if not cursor:
            break
    markets.sort(key=lambda m: (parse_iso(m.get("close_time")) or datetime.max.replace(tzinfo=timezone.utc)))
    return markets


def get_orderbook_levels(ticker, depth=ORDERBOOK_DEPTH):
    """Fetch up to `depth` price levels per side from Kalshi's dedicated orderbook
    endpoint. Returns (yes_levels, no_levels), each a list of (price, qty) tuples
    ordered best-first (highest price first). Both sides are BID ladders -- Kalshi's
    orderbook endpoint does not return a separate ask array (YES ask = 1 - best NO
    bid and vice versa); we store the raw bid ladders as-is rather than deriving
    synthetic ask ladders here."""
    r = requests.get(
        f"{KALSHI_BASE}/markets/{ticker}/orderbook",
        params={"depth": depth},
        timeout=REQUEST_TIMEOUT,
    )
    r.raise_for_status()
    ob = r.json().get("orderbook_fp") or {}

    def parse_side(levels):
        out = []
        for pair in levels or []:
            try:
                out.append((round(float(pair[0]), 4), float(pair[1])))
            except (TypeError, ValueError, IndexError):
                continue
        out.reverse()  # API gives ascending price; we want best (highest) first
        return out

    return parse_side(ob.get("yes_dollars")), parse_side(ob.get("no_dollars"))


def format_book(levels):
    """Serialize [(price, qty), ...] (best-first) into 'price:qty|price:qty|...'.
    '' if empty."""
    return "|".join(f"{p:.4f}:{q:g}" for p, q in levels) if levels else ""


def get_btc_index():
    """Kalshi's own BTC index feed -- the series its site displays and its markets
    settle on. Returns (maturity_ts_ms, raw, avg60): two per-second lists whose
    last element is at maturity_ts_ms.

    `avg60` is the trailing 60-second mean of the true CF Benchmarks BRTI at all
    times; the site shows it as NOW and its value at close IS the settlement.

    `raw` is the true BRTI EXCEPT during the final minute of each window
    (clock seconds :14:00-:14:59, :29:00-:29:59, ...), where the feed swaps in
    Kalshi's projected settlement:
        (sum of true BRTI so far this minute + (60-n) * current true BRTI) / 60
    Verified to the cent across many boundaries. IndexTracker undoes this.

    Undocumented endpoint (it backs the website, not the public API), so it may
    change shape without notice -- Coinbase stays recorded as an independent check."""
    r = requests.get(BTC_INDEX_URL, timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    d = r.json()
    return (d.get("maturity_ts_ms"),
            d.get("timeseries_adjusted", {}).get("second") or [],
            d.get("timeseries", {}).get("second") or [])


def is_settlement_minute(ts_ms):
    """True for the final minute of a 15m window (windows close on :00/:15/:30/:45)."""
    return datetime.fromtimestamp(ts_ms / 1000, timezone.utc).minute % 15 == 14


class IndexTracker:
    """Turns successive index fetches into deduplicated per-second rows and
    separates the feed's `raw` series into what it really is:

      brti_true  the true BRTI. Outside the settlement minute it is `raw`; inside
                 it is reconstructed from avg60, which stays honest:
                     true[t] = 60 * (avg[t] - avg[t-1]) + true[t-60]
      brti_proj  Kalshi's projected settlement -- `raw` inside the settlement
                 minute, blank otherwise

    Each fetch carries the trailing ~60 seconds, so any stall shorter than that
    is backfilled on the next successful tick with no gap.

    Reconstruction needs 60s of true history, so if the run starts inside (or
    within 60s after) a settlement minute, brti_true is blank for those first
    seconds only."""

    HISTORY_MS = 130_000

    def __init__(self):
        self.hist = {}          # ts_ms -> (true, avg)
        self.last_ts_ms = 0
        self.latest = None      # most recent enriched row dict
        self._warned = False

    def _reconstruct(self, ts_ms, avg):
        prev = self.hist.get(ts_ms - 1000)
        back = self.hist.get(ts_ms - 60_000)
        if prev is None or back is None or prev[1] == "" or back[0] == "":
            return ""
        return round(60 * (avg - prev[1]) + back[0], 2)

    def update(self, maturity_ts_ms, raw, avg):
        """Ingest one fetch. Returns the list of new enriched row dicts (may be
        empty) and updates self.latest."""
        n = max(len(raw), len(avg))
        out = []
        for i in range(n):
            ts_ms = maturity_ts_ms - (n - 1 - i) * 1000
            if ts_ms <= self.last_ts_ms:
                continue
            raw_v = raw[i] if i < len(raw) else ""
            avg_v = avg[i] if i < len(avg) else ""

            final = is_settlement_minute(ts_ms)
            recon = self._reconstruct(ts_ms, avg_v) if avg_v != "" else ""
            if final:
                true_v, proj_v = recon, raw_v
            else:
                true_v, proj_v = raw_v, ""
                # Tripwire: outside the settlement minute the feed's raw must equal
                # the reconstruction. If it doesn't, the endpoint changed shape.
                if (not self._warned and recon != "" and raw_v != ""
                        and abs(recon - raw_v) > 0.01):
                    print(f"[INDEX] {now_utc_iso()} feed shape changed? raw={raw_v} "
                          f"reconstructed={recon} at {ts_ms}")
                    self._warned = True

            self.hist[ts_ms] = (true_v, avg_v)
            row = {
                "ts_utc": datetime.fromtimestamp(ts_ms / 1000, timezone.utc).isoformat(),
                "brti_raw": raw_v, "brti_avg60": avg_v,
                "brti_true": true_v, "brti_proj": proj_v,
            }
            out.append(row)
            self.last_ts_ms = ts_ms
            self.latest = row

        cutoff = self.last_ts_ms - self.HISTORY_MS
        for k in [k for k in self.hist if k < cutoff]:
            del self.hist[k]
        return out

    def stamp(self, row):
        """Copy the latest index reading onto a market row (blanks if none yet)."""
        L = self.latest
        row["brti_raw"]   = L["brti_raw"]   if L else ""
        row["brti_true"]  = L["brti_true"]  if L else ""
        row["brti_proj"]  = L["brti_proj"]  if L else ""
        row["brti_avg60"] = L["brti_avg60"] if L else ""
        row["brti_ts"]    = L["ts_utc"]     if L else ""
        if L and L["brti_true"] != "" and L["brti_avg60"] != "":
            row["brti_div"] = round(L["brti_true"] - L["brti_avg60"], 4)
        else:
            row["brti_div"] = ""


def get_coinbase_btc():
    """Return (price, bid, ask) for BTC-USD from Coinbase as floats."""
    r = requests.get(COINBASE_TICKER, timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    d = r.json()
    return safe_float(d.get("price")), safe_float(d.get("bid")), safe_float(d.get("ask"))


# ---------------------------------------------------------------------------
# CSV plumbing
# ---------------------------------------------------------------------------
FIELDS = [
    "ts_utc",            # when we took the sample
    "market_ticker",
    "is_new_market",      # "1" the first time this ticker appears in this run, else "0"
    "close_time",
    "secs_to_close",
    "strike",            # window target, if exposed
    "yes_bid", "yes_ask", "yes_mid",              # from the orderbook (executable prices)
    "summary_yes_bid", "summary_yes_ask",         # from /markets summary, kept for comparison
    "last_price",
    "volume",
    "yes_book", "no_book",   # order-book depth, "price:qty|price:qty|..."
    "brti_raw",              # the feed's series verbatim (true BRTI, or the projection in the final minute)
    "brti_true",             # true live BRTI (reconstructed during the final minute)
    "brti_proj",             # Kalshi's projected settlement; final minute only, else blank
    "brti_avg60",            # trailing 60s mean of true BRTI -- the site's NOW, and the settlement basis
    "brti_div",              # brti_true - brti_avg60: how far NOW lags the live index
    "brti_ts",               # timestamp of the index reading (join key to the index CSV)
    "btc_spot", "btc_bid", "btc_ask",                # Coinbase, independent cross-check
]

INDEX_FIELDS = ["ts_utc", "brti_raw", "brti_avg60", "brti_true", "brti_proj"]


TIMING_FIELDS = [
    "ts_utc",            # tick start
    "gap_s",             # wall seconds since previous tick start
    "tick_s",            # fetch + write + log (everything except sleep)
    "markets_s", "coinbase_s", "index_s",
    "orderbook_s", "orderbook_max_s", "n_markets",
    "write_s",           # csv writerow + flush
    "log_s",             # stdout prints
    "sleep_req_s", "sleep_wall_s", "sleep_unbiased_s",   # wall includes system sleep; unbiased excludes it
    "had_error",
]


def open_writer(prefix, fields, run_stamp):
    Path(OUTPUT_DIR).mkdir(exist_ok=True)
    path = Path(OUTPUT_DIR) / f"{prefix}_{run_stamp}.csv"
    f = path.open("x", newline="")
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    f.flush()
    return path, f, w


def build_market_row(m):
    """One row for a single open market. Never raises -- on any error it fills
    what it can and leaves the rest blank."""
    row = {k: "" for k in FIELDS}
    row["market_ticker"] = m.get("ticker", "")
    row["close_time"]    = m.get("close_time", "")
    ct = parse_iso(m.get("close_time"))
    if ct:
        row["secs_to_close"] = round((ct - datetime.now(timezone.utc)).total_seconds(), 1)
    row["strike"] = extract_strike(m)

    row["summary_yes_bid"] = safe_float(m.get("yes_bid_dollars"))
    row["summary_yes_ask"] = safe_float(m.get("yes_ask_dollars"))
    row["last_price"] = safe_float(m.get("last_price_dollars"))
    row["volume"]      = m.get("volume_fp", "")

    yes_levels, no_levels = get_orderbook_levels(m.get("ticker", ""))
    row["yes_book"] = format_book(yes_levels)
    row["no_book"]  = format_book(no_levels)

    # A resting NO bid at p is a YES offer at 1-p, so the YES ask comes from the NO ladder.
    if yes_levels:
        row["yes_bid"] = yes_levels[0][0]
    if no_levels:
        row["yes_ask"] = round(1.0 - no_levels[0][0], 4)
    if row["yes_bid"] != "" and row["yes_ask"] != "":
        row["yes_mid"] = round((row["yes_bid"] + row["yes_ask"]) / 2.0, 4)

    return row


def fetch_snapshot():
    """One full poll cycle: all open markets + the BTC index + Coinbase. Returns
    (rows, had_error, timings, index) where timings holds per-phase seconds and
    index is (maturity_ts_ms, raw, avg60) or None.
    Never raises -- every external call is individually try/excepted so one bad
    source doesn't drop the tick."""
    had_error = False
    rows = []
    timings = {"markets_s": 0.0, "coinbase_s": 0.0, "index_s": 0.0,
               "orderbook_s": 0.0, "orderbook_max_s": 0.0, "n_markets": 0}

    t0 = time.perf_counter()
    try:
        markets = get_open_btc15m_markets()
    except Exception as e:
        print(f"[{now_utc_iso()}] Kalshi markets-list error: {e}")
        markets, had_error = [], True
    timings["markets_s"] = round(time.perf_counter() - t0, 3)

    t0 = time.perf_counter()
    index = None
    try:
        index = get_btc_index()
    except Exception as e:
        print(f"[{now_utc_iso()}] BTC index fetch error: {e}")
        had_error = True
    timings["index_s"] = round(time.perf_counter() - t0, 3)

    t0 = time.perf_counter()
    try:
        spot, bid, ask = get_coinbase_btc()
    except Exception as e:
        print(f"[{now_utc_iso()}] Coinbase fetch error: {e}")
        spot, bid, ask, had_error = "", "", "", True
    timings["coinbase_s"] = round(time.perf_counter() - t0, 3)

    ts = now_utc_iso()
    timings["n_markets"] = len(markets)
    for m in markets:
        t0 = time.perf_counter()
        try:
            row = build_market_row(m)
        except Exception as e:
            print(f"[{now_utc_iso()}] Orderbook fetch error for {m.get('ticker')}: {e}")
            row = {k: "" for k in FIELDS}
            row["market_ticker"] = m.get("ticker", "")
            had_error = True
        dt = time.perf_counter() - t0
        timings["orderbook_s"] += dt
        timings["orderbook_max_s"] = max(timings["orderbook_max_s"], dt)
        row["ts_utc"] = ts
        row["btc_spot"], row["btc_bid"], row["btc_ask"] = spot, bid, ask
        rows.append(row)
    timings["orderbook_s"] = round(timings["orderbook_s"], 3)
    timings["orderbook_max_s"] = round(timings["orderbook_max_s"], 3)

    return rows, had_error, timings, index


def mark_rollovers(rows, seen_tickers):
    """Set row['is_new_market'] to '1' the first time a market_ticker is seen in
    this run, else '0'. Mutates seen_tickers in place."""
    for row in rows:
        t = row.get("market_ticker")
        if not t:
            row["is_new_market"] = ""
            continue
        row["is_new_market"] = "0" if t in seen_tickers else "1"
        seen_tickers.add(t)


def next_sleep_seconds(consecutive_failures):
    if consecutive_failures <= 0:
        return POLL_SECONDS
    return min(MAX_POLL_SECONDS, POLL_SECONDS * (BACKOFF_FACTOR ** consecutive_failures))


def main():
    run_stamp = datetime.now(timezone.utc).strftime("%m-%d-%y_%H%M")
    path, f, w = open_writer(OUTPUT_PREFIX, FIELDS, run_stamp)
    tpath, tf, tw = open_writer(TIMING_PREFIX, TIMING_FIELDS, run_stamp)
    ipath, jf, iw = open_writer(INDEX_PREFIX, INDEX_FIELDS, run_stamp)
    out_dir = Path(OUTPUT_DIR).resolve()
    print(f"[{now_utc_iso()}] Watching {SERIES_TICKER}. Writing to {path}. Ctrl+C to stop.")
    print(f"[{now_utc_iso()}] Per-second BTC index -> {ipath}")
    print(f"[{now_utc_iso()}] Timing diagnostics -> {tpath}")
    print(f"[{now_utc_iso()}] Python {sys.version.split()[0]} on {sys.platform}; "
          f"output dir {out_dir} (under OneDrive: {'OneDrive' in str(out_dir)})")

    keep_awake(True)
    if sys.platform == "win32":
        print(f"[{now_utc_iso()}] Keep-awake requested (blocks idle sleep; verify with: powercfg /requests)")

    def handle_sigint(sig, frame):
        print(f"\n[{now_utc_iso()}] Stopping. Data saved to {path}.")
        keep_awake(False)
        f.close()
        tf.close()
        jf.close()
        sys.exit(0)
    signal.signal(signal.SIGINT, handle_sigint)

    seen_tickers = set()
    consecutive_failures = 0
    sleep_seconds = POLL_SECONDS
    prev_tick_wall = None
    tracker = IndexTracker()

    while True:
        tick_wall = time.time()
        tick_ts = datetime.fromtimestamp(tick_wall, timezone.utc).isoformat()
        gap_s = round(tick_wall - prev_tick_wall, 3) if prev_tick_wall else ""
        prev_tick_wall = tick_wall

        rows, had_error, timings, index = fetch_snapshot()
        mark_rollovers(rows, seen_tickers)

        t0 = time.perf_counter()
        if index and index[0]:
            new_index = tracker.update(index[0], index[1], index[2])
            for irow in new_index:
                iw.writerow(irow)
            if new_index:
                jf.flush()
        for row in rows:
            tracker.stamp(row)
            w.writerow(row)
        f.flush()
        write_s = round(time.perf_counter() - t0, 3)

        t0 = time.perf_counter()
        if not rows:
            print(f"{now_utc_iso()}  (no open markets)")
        for row in rows:
            tag = "[NEW] " if row["is_new_market"] == "1" else ""
            print(f"{tag}{row['ts_utc']}  {row['market_ticker']}  "
                  f"yes={row['yes_bid']}/{row['yes_ask']}  mid={row['yes_mid']}  "
                  f"strike={row['strike']}  now={row['brti_avg60']}  "
                  f"true={row['brti_true']}  proj={row['brti_proj']}  div={row['brti_div']}  "
                  f"t-{row['secs_to_close']}s")
        log_s = round(time.perf_counter() - t0, 3)

        tick_s = round(time.time() - tick_wall, 3)
        if tick_s > SLOW_TICK_SECONDS:
            print(f"[SLOW] {now_utc_iso()} tick {tick_s}s: markets={timings['markets_s']} "
                  f"coinbase={timings['coinbase_s']} orderbook={timings['orderbook_s']} "
                  f"(max {timings['orderbook_max_s']}, n={timings['n_markets']}) "
                  f"write={write_s} log={log_s}")

        consecutive_failures = consecutive_failures + 1 if had_error else 0
        new_sleep_seconds = next_sleep_seconds(consecutive_failures)
        if new_sleep_seconds != sleep_seconds:
            if new_sleep_seconds > POLL_SECONDS:
                print(f"[{now_utc_iso()}] Backing off: polling every {new_sleep_seconds}s "
                      f"after {consecutive_failures} failed tick(s).")
            else:
                print(f"[{now_utc_iso()}] Recovered: back to polling every {new_sleep_seconds}s.")
        sleep_seconds = new_sleep_seconds

        w0, u0 = time.time(), unbiased_seconds()
        time.sleep(sleep_seconds)
        sleep_wall = round(time.time() - w0, 3)
        sleep_unbiased = round(unbiased_seconds() - u0, 3)
        if sleep_wall - sleep_seconds > SLOW_TICK_SECONDS:
            cause = "system slept" if sleep_wall - sleep_unbiased > SLOW_TICK_SECONDS else "process starved"
            print(f"[STALL] {now_utc_iso()} sleep({sleep_seconds}s) took "
                  f"{sleep_wall}s wall / {sleep_unbiased}s unbiased -> {cause}")

        tw.writerow({
            "ts_utc": tick_ts, "gap_s": gap_s, "tick_s": tick_s,
            **timings,
            "write_s": write_s, "log_s": log_s,
            "sleep_req_s": sleep_seconds, "sleep_wall_s": sleep_wall, "sleep_unbiased_s": sleep_unbiased,
            "had_error": int(had_error),
        })
        tf.flush()


if __name__ == "__main__":
    main()
