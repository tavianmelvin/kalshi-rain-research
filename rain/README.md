# KXRAIN — working folder

> **Forward test closed 2026-11-11 (KILL); see the top-level README.**

Daily "Will it rain in <city>?" markets, 28 cities, settle ~05:00Z the next day on The Weather Company's daily precip value (≥ 0.01 in = YES). Taker fee `0.07·P(1−P)`, fee_multiplier 1 (confirmed live via `/series/KXRAIN`). Contract rules: Kalshi's [regulatory filings](https://kalshi.com/regulatory/filings).

Data files (`data/`, `sweep_data/*.csv`) aren't in the repo; the pull scripts and collector regenerate them.

## Files

| Path | What |
|---|---|
| `kapi.py` | Kalshi public-API client: rate limit, retry/backoff, pagination, candles. |
| `pull_markets.py`, `pull_candles.py`, `pull_obs.py` | Backfill pulls: settled markets, 1-min candles, IEM METAR weather reports. |
| `pull_trades.py` | Public trade tape for every collected market (used by M1). |
| `rainlib.py` | Shared backfill loaders: markets, and quote state forward-filled from sparse 1-min candles. |
| `backfill_l25.py`, `backfill_l27.py` | Historical tests of the two ideas → `reports/l25_tables*.md`, `reports/l27_tables.md`, summary in `reports/backfill_v1.md`. |
| `l27_timing.py` | Market price vs. timing of the first wet METAR → `reports/l27_timing.md`. |
| `prereg_l25_autumn.md`, `forward_l25.py` | Pre-registered autumn forward test and its evaluator (frozen) → `reports/forward_l25.md`. |
| `collector.py`, `deploy/kxrain-collector.service` | 60 s, 20-level order-book logger and the systemd unit that ran it on the cloud VM. |
| `prereg_m1_taker_maker.md`, `m1_taker_maker.py`, `m1_freeze.json` | Pre-registered maker/taker study (frozen; hash in `m1_freeze.json`) → `reports/m1_exploration.md`, `reports/m1_confirmation.md`. |
| `prereg_m2_passive_l25.md` | Draft of a passive-quoting follow-up (not frozen, no code). |
| `collector_template.py` | Earlier BTC 15-min market watcher the collector was adapted from. |
| `sweep_data/*.py` | Early discovery scripts (hourly-candle pull, horizon analysis, METAR vs. market). |
| `../analysis/common.py` | `taker_fee`, `maker_fee`, date-clustered `boot_ci`, `md_table`. |
