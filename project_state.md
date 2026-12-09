# Kalshi Rain Research — Project State

Last updated: 2026-11-16

---

## 1. Goal

**Find a Kalshi market (or class of bets) where we can demonstrate a repeatable, fee-clearing edge from data — before any capital is involved.**

A candidate qualifies only if all four hold on recorded data:

1. **Mispricing is real.** Price differs from a defensible fair value (model, external signal, or structural fact) in a direction predictable *before* the price moves.
2. **It clears fees and spread.** Taker `0.07·P(1−P)`; maker fee is zero on ~99% of series (`0.0175·P(1−P)` only on ~160 `quadratic_with_maker_fees` series — check `/series` `fee_type`). No settlement fee. At P = 0.50 a hold-to-settlement taker trade with a 1¢ spread needs > 2.25¢.
3. **It is executable.** Enough resting depth on the right side when the signal fires.
4. **It survives statistical hygiene.** CIs bootstrapped by independent unit (window / event / date), not by row. Multiple regimes. Stopping rule written *before* the test.

Pipeline per candidate: mechanism in one sentence → stopping rule → collect → fair value → event study with real fees and honest fills (taker at the touch; maker only as a flagged upper bound) → verdict.

---

## 2. Current focus

**M1 — KXRAIN microstructure study (measurement only, not a trading candidate).** KXRAIN stays closed as a trade (see below). M1 asks what makers keep after adverse selection and which way takers lean, using the existing book snapshots plus the public trade tape.
- Pre-registration `rain/prereg_m1_taker_maker.md`, **frozen 2026-11-17 04:17 UTC**. SHA-256 at freeze:
  - `rain/prereg_m1_taker_maker.md` `92ff66b980c2be763016a6283320a5cc1a478bf889cd72ce2f6af1a5bfe770d5`
  - `rain/m1_taker_maker.py` `f111aac7f0aa073ab5fbb199eec1bfb1b273c241c7ef21c9bc2bff9604863308` (also in `rain/m1_freeze.json`)
- Trade tape: `rain/pull_trades.py` → `rain/data/forward/tape/` (1,997,619 trades, 1,694 tickers).
- Gates passed on the exploration set (climate dates Sep 24 – Oct 14): `rain/reports/m1_exploration.md`.
- **Confirmation run made 2026-11-17, once; M1 closed.** H1a SUPPORTED: makers' realized spread at 60 min is +0.73¢, CI95 [+0.45, +1.00] (28 dates, 897,513 trades). H1b SUPPORTED: takers buy YES with 54.6% of contracts in the L25 zone, CI95 [53.6%, 55.5%]. Takers lost 2.06¢ per contract to settlement net of a 1.15¢ fee. Caveat: the exploration set (21 dates) gave +0.06¢ [−0.30, +0.43] for H1a, so the size is not stable across periods. Report: `rain/reports/m1_confirmation.md`. This is a measurement, not a trading result. The prereg file gained a post-run change-log entry, so its hash no longer matches the freeze value above.
- `rain/prereg_m2_passive_l25.md` is a draft, not frozen, with no code yet.

**Reusable infrastructure:**
- Oracle Cloud VM (connection details kept outside the repo). It's Always Free on a Pay As You Go account. The systemd unit `kxrain-collector` is stopped and disabled. Template: [rain/deploy/kxrain-collector.service](rain/deploy/kxrain-collector.service).
- `rain/collector.py`: a 60 s, 20-level orderbook logger with daily gzip rollover. `rain/data/forward/` holds about 4.3M rows of KXRAIN book snapshots, 2026-09-22 → 11-11.
- Fact: METAR p01i ≥ 0.01 on the LST day matches KXRAIN settlement in 1,353 of 1,355 cases.

---

## 3. Closed — don't retry

- **KXRAIN L25 wet bias** (buy NO 9–30 h before close; Sep 22 – Nov 11 2026). The summer backfill showed +6.8¢ out of sample. The pre-registered autumn forward test (`rain/prereg_l25_autumn.md`) with real $100 fills hit **KILL at the 45-date look**: −3.6¢, CI90 [−8.2, +1.2], 656 trades / 47 dates, 2.6¢ median slippage. The autumn market priced rain fairly (YES mid 0.36 vs 0.35 settled), and fees plus slippage (~4¢) made a zero edge negative. The summer bias may be seasonal, but book depth alone eats most of it. Report: `rain/reports/forward_l25.md`. Lesson: candle backfills overstate edge in thin books, so check depth early.
- **KXRAIN L27 METAR-triggered** (buy YES after the first wet ob): the market is already at ~0.83 an hour before the first wet METAR, and the YES ask is $1.00 a minute after it. See `rain/reports/backfill_v1.md`.
- **KXBTC15M** (Sep 19 2026, 59 windows): market prices off true BRTI within ~1 s; final-minute model no better than market (Brier 0.0142 vs 0.0142); book imbalance real but ~½ tick; no stale open; ≥$40-jump continuation unresolved, low prior. Efficient against all public data.
- **Research sweep** (18 sweeps, 159 leads, 63 clusters, 21 deep-dives, Sep 20–22): 0 survivors. Notable negatives: "sports favorites 65–95¢ lose" is a volume-selection artifact; daily-high "bucket above hourly METAR max" = 0¢; daily AAA gas prices momentum correctly; Kalshi/Polymarket arb dead after fees. Killed on live-API evidence: KXCPINDEX vs KXCPIYOY rounding arb (L23), LIP/maker-rebate farming, thin-ladder sum-of-bins, sports/crypto/econ leads.
- Research lesson: ranking leads by `source_count × confidence` buries specific, data-tested single-source leads — pick by evidence, not by popularity.

---

## 4. Tooling and notes

| File | Purpose |
|---|---|
| `analysis/common.py` | `phi`, `taker_fee`, `maker_fee`, `boot_ci` (by group), `md_table`. Series-agnostic. |
| `rain/collector_template.py` | Former BTC watcher: multi-market, depth ladders, exponential backoff, keep-awake, per-run CSVs. Start: `Start-Process python -ArgumentList "-u","<script>" -RedirectStandardOutput "<log>" -PassThru`. |

Kalshi API: `https://api.elections.kalshi.com/trade-api/v2`, no auth for market data; `_dollars`/`_fp` fields; `mve_filter=exclude`; orderbook `yes_dollars`/`no_dollars` are both BID ladders (YES ask = 1 − best NO bid); `/markets` summary quotes disagree with the live book 72% of the time — always use the book. Candlesticks: `/series/{s}/markets/{t}/candlesticks?period_interval=1|60`. Rate limit 20 GET/s (Basic).

Environment: Python 3.10.11, PowerShell 5.1, project under OneDrive; pandas, pyarrow, numpy, matplotlib; no scipy.
