"""Minimal Kalshi public-API client: throttle, backoff, pagination, live/historical candles."""
import time
from pathlib import Path

import requests

BASE = "https://api.elections.kalshi.com/trade-api/v2"
DATA = Path(__file__).resolve().parent / "data"
DATA.mkdir(exist_ok=True)

_S = requests.Session()
_S.headers["User-Agent"] = "kalshi-research"
_MIN_GAP = 1 / 8  # ~8 req/s, well under the 20/s Basic limit
_last = 0.0


def get(path, params=None, tries=6):
    """GET BASE+path -> (status, json|None). Retries 429/5xx/network errors with backoff."""
    global _last
    for i in range(tries):
        wait = _MIN_GAP - (time.time() - _last)
        if wait > 0:
            time.sleep(wait)
        _last = time.time()
        try:
            r = _S.get(BASE + path, params=params, timeout=30)
        except requests.RequestException:
            time.sleep(2 ** i)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(2 ** i)
            continue
        return r.status_code, (r.json() if r.status_code == 200 else None)
    return None, None


def paginate(path, key, **params):
    out, cur = [], None
    while True:
        p = dict(params, limit=1000)
        if cur:
            p["cursor"] = cur
        st, j = get(path, p)
        if st != 200:
            raise RuntimeError(f"{path} {params} -> {st}")
        out += j.get(key, [])
        cur = j.get("cursor")
        if not cur or not j.get(key):
            return out


def candles(ticker, series, start_ts, end_ts, interval=1, historical=False):
    path = (f"/historical/markets/{ticker}/candlesticks" if historical
            else f"/series/{series}/markets/{ticker}/candlesticks")
    st, j = get(path, dict(start_ts=int(start_ts), end_ts=int(end_ts), period_interval=interval))
    return st, (j or {}).get("candlesticks", [])
