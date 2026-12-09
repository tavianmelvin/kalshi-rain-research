# Pre-registration — M1: who pays whom in KXRAIN (taker flow and maker realized spread)

**Status: FROZEN 2026-11-17 04:17 UTC**, before any confirmation-set trade was loaded. Code: `rain/m1_taker_maker.py`; its SHA-256 is in the change log and in `rain/m1_freeze.json`, and the script refuses the confirmation set if its own hash differs. This file's hash is in `project_state.md`. A later change to the decision logic voids the test.

## Question
The L25-autumn test lost 3.6¢ per contract as a taker: +0.9¢ gross at mid, minus 1.0¢ half-spread, 2.1¢ depth walk and 1.3¢ fee. M1 asks what the other side of those trades earns, and which way takers lean.

- **H1a (maker realized spread).** After 60 minutes, makers keep a positive part of the spread they quote: contract-weighted mean realized spread at 60 min > 0.
- **H1b (taker direction).** In the L25 zone, takers are net buyers of YES (rain): the share of taker contracts that buy YES is > 50%.

This is a measurement study. No outcome of M1 is a trading decision.

## What is already known (contamination statement)
- Seen on the full sample, Sep 24 – Nov 11: the L25 trade list and its settlement P&L by date, city and bucket; quoted spread, touch size, depth within 2¢, volume and 1-minute mid volatility by time to close. Resting depth within 2¢ is 1.5–4× larger on the NO-bid side than on the YES-bid side, which is why H1b is stated with a direction.
- Not seen: any trade-tape record beyond the format of 5 trades, any markout, any signed flow.
- Because some structure is known, the test uses a time split, and only the confirmation set counts.

## Data
- Trade tape: `GET /markets/trades?ticker=…`, paginated, for every ticker in `rain/data/forward/` (1,694). Fields used: `created_time`, `yes_price_dollars`, `count_fp`, taker side. Pull once, store raw JSON, never re-pull selectively.
- Books: the existing 60 s, 20-level snapshots. Labels: `labels.json`.
- **Exploration set:** climate dates 2026-09-24 → 2026-10-14. Used to write and debug code, run the gates below, and nothing else.
- **Confirmation set:** climate dates 2026-10-15 → 2026-11-11 (28 dates). The loader refuses these dates until the freeze hash is recorded.

## Gates (run on the exploration set; a failed gate stops the study)
1. **Volume reconciliation.** Per market, the sum of tape contracts is within 2% of the last `volume` snapshot, for ≥ 95% of markets.
2. **Sign validation.** Take trades where the snapshots before and after show the same best bid and ask and the spread is ≥ 2¢. A trade printed at the ask is a taker YES buy; at the bid, a taker NO buy. The API taker-side field must agree in ≥ 95% of these. If it agrees in ≤ 5%, the field is inverted: flip it and log that here. Anything in between stops the study.
3. **Power.** Compute the date-level SD of the H1a metric. If the projected CI95 half-width on 28 dates is > 1.0¢, record "underpowered" here before unblinding. The test still runs, but a null is then reported as uninformative.

## Definitions (per trade i)
- `s` = +1 if the taker buys YES, −1 if the taker buys NO. `p` = YES price. `q` = contracts.
- `m0` = top-of-book YES mid in the last snapshot strictly before the trade. `m60` = mid in the first snapshot ≥ 60 min after it. An empty side counts as 0 (bid) or 1 (ask).
- Effective half-spread = `s·(p − m0)`. Price impact = `s·(m60 − m0)`. **Realized spread = effective half-spread − price impact = `s·(p − m60)`.**
- Taker fee = `0.07·p·(1−p)` per contract; per-order rounding is ignored.

## Universe
Confirmation-set trades with `m0` ∈ [0.05, 0.95], made ≥ 60 min before `close_time`, with a snapshot within 90 s before the trade. Block trades are excluded. H1b uses the narrower L25 zone: `m0` ∈ [0.12, 0.70] and 5–30 h before close.

## Primary metrics and decision rules
Resampling unit = climate date, 4,000 date-clustered bootstrap resamples. Two primaries, so each uses **CI95**.

| | Metric | Supported | Refuted | Otherwise |
|---|---|---|---|---|
| H1a | Σ q·realized spread / Σ q | CI95 lower > 0 | CI95 upper < 0 | **Negligible** if the CI95 contains 0 and lies entirely inside ±0.5¢; else inconclusive |
| H1b | Mean over dates of (YES-buy contracts / all contracts) | CI95 lower > 0.50 | CI95 upper < 0.50 | Inconclusive |

Supported and refuted take precedence over negligible. "Negligible" means makers earn or lose less than half a cent per contract at 60 minutes, after adverse selection and before any fee.

No extension, no re-run with a different horizon or zone. Any such change needs a new pre-registration on new data.

## Pre-declared secondaries (reported, never decisive)
- The decomposition at 5, 30 and 60 min, and by time to close (0–2, 2–5, 5–9, 9–14, 14–20, 20–30, 30 h+).
- Price impact as a share of effective half-spread, by the same buckets.
- By taker side, and by trade size (< 25, 25–250, > 250 contracts).
- Taker P&L to settlement, `s·(y − p) − fee`, by side. Expected to be noisy: the date-level SD of settlement P&L in L25 was 18.7¢.
- Stale-quote sensitivity: the primary restricted to trades whose surrounding snapshots show an unchanged best bid and ask.
- The final 60 minutes, reported separately on settlement value.

## Known limitations
- `m0` can be up to 60 s stale, which inflates the measured effective spread when a trade follows a quote change.
- Snapshots show displayed depth only. Maker identity is unknown, so "makers" means the passive side of each trade in aggregate.
- 28 dates is one autumn regime. A result describes Oct 15 – Nov 11 2026.

## Change log
- (draft) not frozen.
- 2026-11-16, pre-freeze: trade tape pulled with `pull_trades.py` (1,997,619 trades, 1,694 tickers, 0 failures). A completeness check compared tape contract totals with snapshot volume for **every** ticker, confirmation dates included: 99.3% of fully observed markets within 2%. It read no prices, sides or outcomes.
- 2026-11-16, pre-freeze: code written, `m1_taker_maker.py`. Implementation details fixed here because the draft left them open: the markout snapshot must arrive within 300 s after t + h, otherwise the trade is dropped from that horizon; "≥ 60 min before close" is applied as time to close ≥ 1.0 h; taker side is the API `taker_side` field.
- 2026-11-16, pre-freeze: gates on the exploration set (`reports/m1_exploration.md`). Gate 1 PASS: 99.4% of 633 markets within 2%. Gate 2 PASS: API side agrees with the book in 98.5% of 38,383 stable-quote trades; not inverted. Gate 3 PASS: projected CI95 half-width on 28 dates is 0.31¢.
- Note: realized spread is `s·(p − m60)` and does not use `m0`, so the H1a metric is unaffected by the up-to-60 s staleness of the pre-trade snapshot. `m0` only decides which trades are in the universe. The effective-spread and price-impact secondaries are affected.
- 2026-11-16, pre-freeze: added the H1a "negligible" verdict (CI95 contains 0 and lies inside ±0.5¢). Reason: on the exploration set the realized spread was +0.06¢ [−0.30, +0.43], so the original rule would call a tight null "inconclusive". The bound was chosen after seeing exploration data and before any confirmation data.
- 2026-11-17 04:17 UTC: **frozen.** `m1_taker_maker.py` SHA-256 `f111aac7f0aa073ab5fbb199eec1bfb1b273c241c7ef21c9bc2bff9604863308`. The exploration report was produced by the previous revision, which differs only in the verdict function used on the confirmation set.
- 2026-11-17 04:51 UTC: **confirmation run made, once. Test closed.** Hashes of both frozen files verified immediately before the run. 28 dates, 897,513 trades in the H1a universe. **H1a SUPPORTED:** realized spread at 60 min +0.73¢, CI95 [+0.45, +1.00]. **H1b SUPPORTED:** taker YES-buy share in the L25 zone 54.6%, CI95 [53.6%, 55.5%]. Report: `reports/m1_confirmation.md`. Caveat recorded with the result: the exploration set gave +0.06¢ [−0.30, +0.43] for H1a and 53.1% [47.3%, 56.6%] for H1b, so the H1a estimate differs between the two periods and its size should not be treated as stable. Entries from here on change this file's hash from the frozen value in `project_state.md`.
