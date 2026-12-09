# Pre-registration DRAFT — M2: L25 entries as resting orders (fill rate and adverse selection)

**Status: DRAFT, not frozen.** Depends on M1's gates 1 and 2 passing (the trade tape reconciles and its side field is validated). Freeze before any confirmation-set fill is simulated.

## Question
L25-autumn paid 4.4¢ of costs per contract to cross the spread for $100. A resting NO bid pays no spread and, on KXRAIN, probably no fee. M2 asks whether such an order would have filled, and what the market did right after it filled.

- **H2a (fills).** A NO bid joined at the back of the best-bid queue at the L25 signal time fills in full within 4 hours at least half the time.
- **H2b (adverse selection).** Fills are adversely selected but not fully: the 60-minute markout of filled orders is below the half-spread earned at entry, and above zero.

A positive result licenses one thing: a new, separately pre-registered forward paper test. It is not evidence of a tradable edge.

## What is already known (contamination statement)
- Seen: the L25 signal snapshots and their settlement outcomes on every date through Nov 11; average half-spread at entry (1.0¢); displayed depth by side.
- Not seen: the trade tape after any signal, so no fill status and no markout.
- Settlement P&L by date is known for the same market-days, so settlement P&L is **not** a decision metric here.

## Data and split
Same as M1: trade tape, 60 s books, labels. Exploration set = climate dates 2026-09-24 → 2026-10-14 (code and debugging only). Confirmation set = 2026-10-15 → 2026-11-11.

## Order rule
- **Signal:** identical to `prereg_l25_autumn.md`. Buckets 20–30 h and 9–14 h before close; the first snapshot with yes-mid ∈ [0.12, 0.70] and spread ≤ 5¢; the same 80% coverage rule. Reuse `forward_l25.py`'s selection code unchanged.
- **Order:** at the signal snapshot time `t`, bid for **25 NO contracts** at the best NO bid `b` (join, never improve). Time in force 4 hours, then cancel. One order per market-bucket, no re-posting.
- **Fee:** read `fee_type` for KXRAIN from `/series/KXRAIN` at freeze and record it here. If maker fees apply, charge `0.0175·b·(1−b)` per contract; otherwise 0.

## Fill model (from the trade tape)
A resting NO bid at `b` is filled by takers buying YES at YES price `1 − b`.
- `Q` = displayed size at `b` in the signal snapshot (queue ahead).
- `V(τ)` = cumulative contracts of taker YES buys at YES price ≥ `1 − b`, from `t` to `τ`.
- **Conservative fill (primary):** filled in full at the first `τ` with `V(τ) ≥ Q + 25`. Assumes nobody ahead cancels.
- **Optimistic fill (secondary):** filled at the first `τ` with `V(τ) ≥ 25`. Assumes front of queue.
- A partial fill at the 4-hour cancel counts as unfilled for H2a and is included pro rata in markouts.

## Definitions
- Half-spread earned at entry = `(1 − m_t) − b`, where `m_t` is the yes-mid at the signal.
- **Markout60** per filled contract = `(1 − m_fill+60) − b − fee`, where `m_fill+60` is the yes-mid in the first snapshot ≥ 60 min after the fill. If the market closes first, use the settlement value and flag it.

## Primary metrics and decision rules
Resampling unit = climate date, 4,000 date-clustered resamples, **CI95** for each of the two primaries.

| | Metric | Rule |
|---|---|---|
| H2a | Share of orders filled in full within 4 h (conservative model) | Supported if CI95 lower ≥ 0.50. Refuted if CI95 upper < 0.50. |
| H2b | Mean Markout60 over filled contracts | **Retains edge** if CI95 lower > 0. **Toxic** if CI95 upper < 0. Otherwise inconclusive. |

Overall verdict:
- **PASSIVE-VIABLE:** H2a supported and H2b retains edge → write a forward paper-trading pre-registration with live queue tracking.
- **DEAD:** H2b toxic, or H2a refuted → the L25 idea is closed for passive execution too.
- **INCONCLUSIVE** otherwise. No extension on this data.

Power gate, on the exploration set before freeze: if the projected CI95 half-width of Markout60 on 28 dates is > 1.0¢ (the size of the half-spread itself), record "underpowered" here first.

## Pre-declared secondaries (reported, never decisive)
- Optimistic-fill versions of both primaries. The truth lies between the two models.
- Time to fill (median, p90), by bucket.
- Markout at 5 and 30 min; markout by bucket.
- Selection check: mean of (y − m_t) for filled vs unfilled orders, with CI. Low power is expected.
- P&L per posted order to settlement (unfilled = 0), with CI. Reported for completeness; 28 dates give a standard error near 3.5¢.
- Sensitivity to order size: 10 and 100 contracts.

## Known limitations
- Queue position is modelled, not observed. Cancellations ahead make the conservative model too pessimistic; hidden joins at the same timestamp make the optimistic one too generous.
- 60 s snapshots: `Q` can be stale by up to a minute at the signal.
- A simulated order does not move the market. At 25 contracts against a typical touch of $10–20 this is a real assumption, which is why the size is small.
- One autumn regime, 28 dates.

## Change log
- (draft) not frozen.
