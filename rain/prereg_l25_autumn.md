# Pre-registration — L25-autumn forward test (frozen 2026-09-22, before any forward data)

**Question:** does the KXRAIN summer wet bias (YES over-priced → buy NO) persist into autumn and early winter, **at executable fills with real depth**?

**Why a new test and not a rerun:** the original L25 rule was killed by its NYC-only winter leg (`reports/backfill_v1.md`). That leg was a weak test: the old NYC contract settled trace as YES, NYC shows no bias in any season, and the sign flips with evaluation resolution. The 20 never-tested KXRAIN cities passed a pre-registered out-of-sample check (+6.8¢, CI90 [+3.2, +10.2]). This test asks a narrower question, whose answer isn't in any data we've seen.

Code that implements this rule: `rain/forward_l25.py`. SHA-256 hashes of both files are recorded in `project_state.md` at freeze time. Any later change to either file must be logged below with a reason, and a change to the decision logic voids the test.

## Data
- `rain/collector.py`: every open KXRAIN market, polled every 60 s. It records the top 20 levels of both bid ladders from `/markets/{t}/orderbook`, plus summary fields. Output: `rain/data/forward/books_YYYY-MM-DD.csv` (UTC day).
- Labels: `result` from `/markets/{ticker}` after settlement.
- **Sample window:** markets with climate date **2026-09-24 through 2026-12-31** inclusive. All cities, including any added later. Markets are excluded only by the coverage rule below.

## Trade rule (identical to L25 except fills)
- For each market and each horizon bucket (hours before `close_time`): **20–30 h, 9–14 h, 5–9 h**.
- Scan the snapshots in the bucket in time order. Take the **first** snapshot where the top-of-book yes-mid ∈ [0.12, 0.70] and the top-of-book spread ≤ 5¢.
- **Fill:** buy NO for a **$100 clip**, walking the YES-bid ladder (buying NO at 1 − p executes against a YES bid at p). Take levels best-first until $100 of NO cost is spent. If the 20 visible levels hold less than $100, the trade uses what exists and is flagged `short_depth`.
- **Fee:** 0.07·P(1−P) per contract at each level's NO price, summed over levels and rounded up to the cent per order.
- **PnL per contract** = (1 − y) − avg NO fill − fee/contracts. Hold to settlement.
- **Coverage rule:** a market-bucket counts only if snapshots cover ≥ 80% of the bucket's minutes, counting a snapshot as covering its minute. Otherwise it is dropped, even if a qualifying snapshot exists. This stops collector gaps from shifting entries.

## Primary metric
Mean net PnL per contract over the pooled **20–30 h + 9–14 h** trades (the "9–30 h" set), **all cities**. Unit of resampling = climate date. 4,000-resample date-clustered bootstrap, **CI90**.

## Decision rules
**KILL** (checked at interim looks when valid dates first reach 45 and 75, and at the end). Any one of these:
1. Point estimate < +1.0¢.
2. CI90 upper bound < +3.25¢.
3. Median fill slippage > 2.5¢. Slippage = avg $100-clip NO fill − top-of-book NO mid (1 − yes-mid), over primary trades.

**GO** (final look only, after climate date 2026-12-31 settles). All of these:
1. ≥ 75 valid dates.
2. Point estimate ≥ +3.0¢.
3. CI90 lower bound > 0.
4. Nov 1 – Dec 31 subsample (≥ 30 dates): point > 0.
5. No single city contributes > 40% of total PnL.
6. Fill slippage ≤ 2.5¢.

**Otherwise INCONCLUSIVE.** No extension is pre-authorised; extending would need a new pre-registration.

## Pre-declared secondaries (reported, never decisive)
- The same metric excluding NYC, MIA, ATL and EWR (the fair or negative cities in the backfill). This exclusion is post-hoc, so it is informational only.
- The 5–9 h bucket alone.
- Top-of-book fill (no depth walk), for comparison with the candle backfill.
- The share of trades flagged `short_depth`, and the median $ available within 2¢ of the touch.
- By month (Sep/Oct, Nov, Dec).

## Change log
- 2026-09-22: frozen.
- 2026-09-23: operations only, no change to decision logic. The collector moved to an always-on Oracle Cloud VM, with `collector.py` unchanged and run under systemd. The local copy died when the PC slept at 01:13 UTC, and the VM started at 04:35 UTC, so data is missing for 2026-09-23 01:13–04:35 UTC. That gap is before the sample window, and the coverage rule handles gaps anyway. The local partial-day file was renamed to `books_2026-09-23_local.csv`, which the loader glob still picks up, and the two sources don't overlap in time. VM files are pulled into `rain/data/forward/` before each evaluation.
- 2026-11-11: **interim@45 → KILL. Test closed.** The look ran at 47 valid dates; it was taken late, but no earlier look was made. All three KILL criteria were hit: primary 9–30 h −3.6¢, CI90 [−8.2, +1.2], n = 656; median slippage 2.6¢. Hashes of all frozen files were verified before the run. Report: `reports/forward_l25.md`. The collector was stopped and disabled on the VM at 22:20 UTC. Its data stays on the VM, and a copy through 22:1x UTC is in `rain/data/forward/`.
