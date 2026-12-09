"""Shared loaders for the rain backfill: markets, forward-filled quote state from sparse 1-min candles."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from analysis.common import boot_ci, md_table, taker_fee  # noqa: E402,F401

DATA = ROOT / "data"
REPORTS = ROOT / "reports"
REPORTS.mkdir(exist_ok=True)

DISCOVERY_CITIES = {"NYC", "MIA", "CHI", "ATL", "PHIL", "DC", "BOS", "NOLA"}
CITY_ALIAS = {"COL": "CLL", "MIL": "MKE", "PROV": "PVD"}
STATION_TZ = {"ATL": "America/New_York", "AUS": "America/Chicago", "BOS": "America/New_York",
              "ORD": "America/Chicago", "CLL": "America/Chicago", "CMH": "America/New_York",
              "DFW": "America/Chicago", "DCA": "America/New_York", "DEN": "America/Denver",
              "EWR": "America/New_York", "IAH": "America/Chicago", "HOU": "America/Chicago", "LAX": "America/Los_Angeles",
              "LEX": "America/New_York", "LAS": "America/Los_Angeles", "MIA": "America/New_York",
              "MKE": "America/Chicago", "MSP": "America/Chicago", "MSY": "America/Chicago",
              "NYC": "America/New_York", "OKC": "America/Chicago", "PHL": "America/New_York",
              "PHX": "America/Phoenix", "PVD": "America/New_York", "SAT": "America/Chicago",
              "SEA": "America/Los_Angeles", "SFO": "America/Los_Angeles", "TTN": "America/New_York"}


def load_markets():
    m = pd.read_csv(DATA / "markets.csv")
    m["city"] = m.city.replace(CITY_ALIAS)
    m["climate_date"] = pd.to_datetime(m.climate_date)
    m["y"] = (m.result == "yes").astype(int)
    m["month"] = m.climate_date.dt.month
    m["season"] = np.where(m.month.isin([11, 12, 1, 2, 3]), "Nov-Mar", "Apr-Oct")
    return m


def load_candles():
    c = pd.read_parquet(DATA / "candles_1m.parquet")
    return {t: g for t, g in c.groupby("ticker", sort=False)}


class Quotes:
    """Quote state of one market at any time t = the last 1-min candle with end_ts <= t (NaN = no quote)."""

    def __init__(self, g):
        g = g.sort_values("ts")
        self.ts = g.ts.to_numpy()
        self.bid = g.bid.to_numpy()
        self.ask = g.ask.to_numpy()

    def at(self, t):
        t = np.atleast_1d(np.asarray(t))
        i = np.searchsorted(self.ts, t, side="right") - 1
        ok = i >= 0
        bid = np.where(ok, self.bid[np.clip(i, 0, None)], np.nan)
        ask = np.where(ok, self.ask[np.clip(i, 0, None)], np.nan)
        return bid, ask


def ci_row(df, col, group="climate_date", level=0.90):
    v = df[col].to_numpy()
    if len(v) == 0:
        return dict(n=0, dates=0, mean=np.nan, lo=np.nan, hi=np.nan)
    lo, hi = boot_ci([g[col].to_numpy() for _, g in df.groupby(group)], level=level, n=4000)
    return dict(n=len(v), dates=df[group].nunique(), mean=v.mean(), lo=lo, hi=hi)


def fmt_c(x):
    return "—" if pd.isna(x) else f"{x * 100:+.1f}¢"
