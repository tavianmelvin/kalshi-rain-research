# KXRAIN backfill v1 (2026-09-22)

Full tables: `l25_tables.md` (1-min), `l25_tables_hourly.md` (reproduction run), `l27_tables.md`.
Data: `rain/data/` — 1,355 KXRAIN markets (Jul 15 – Sep 21 2026, 28 cities) and 769 KXRAINNYC/RAINNYC markets (2021-09 → 2026-07-15), 1.64M 1-min candles, IEM routine + special METARs for 28 stations.

## Verdicts under the pre-registered rules

| Lead | Rule | Result | Verdict |
|---|---|---|---|
| L27 (buy YES after the first wet METAR) | stop if median YES ask at t0+1 min ≥ 0.95 | **1.00** on 402 wet city-days | **STOP** |
| L25 (wet bias, buy NO) | kill if NYC Nov–Mar 9–30 h ≤ −1¢ **or** non-discovery CI90 upper < +3.25¢ | NYC Nov–Mar **−2.0¢** (n = 82, 61 dates); non-discovery +6.8¢ [+3.2, +10.2] | **KILL** (by the winter leg) |

## L27 — closed

- The market is ahead of the METAR. In KXRAIN, the median mid 60 min *before* the first wet ob is already 0.83. By t0+1 min the median ask is $1.00 (no offers).
- Share of wet city-days with an ask ≤ 0.90: 9% at t0+1 min, 4% at +3 min, 2% at +5 min. A real poller sees the ob about 2–5 min after its valid time, so only the +3/+5 columns are realistic. That leaves ~12 trades in 66 days across 28 cities, with no depth information. This fails the 10% executable-share kill as well.
- The NO leg (dry through 21:00 local) on KXRAIN is +4.8¢ [+2.0, +7.4] (n = 228, win 88%, avg NO 0.83). It's a small positive and a by-product of L25's bias, not a separate idea.
- Useful fact: **METAR p01i ≥ 0.01 on the local-standard-time day predicts KXRAIN settlement 1,353/1,355 times.** Trace-only days settle NO (162/163).

## L25 — killed by the rule, but the winter leg was a weaker test than planned

**What held up (new, never-tested data):**
- The 20 KXRAIN cities outside the discovery set show the bias at every horizon: 20–30 h +6.3¢, 9–14 h +7.6¢, 5–9 h +8.2¢. Pooled 9–30 h is **+6.8¢, CI90 [+3.2, +10.2]**, n = 593, 61 dates. The calibration is a monotone over-prediction of 4–14 pts at almost every price bin and horizon.
- All 28 cities pooled, 9–30 h: **+5.7¢ [+3.3, +8.1]**, n = 1,146.
- Per city, the bias is broad (CHI +20¢, DAL +17¢, BOS +13¢, DC +12¢, AUS +11¢). The exceptions are **NYC (−12¢)**, MIA (−2¢), ATL (−2¢) and EWR (−7¢, n = 21).

**What failed:**
- The winter leg of the rule tested **NYC only**, the one data source with winter history. NYC is the city where the bias is absent in *every* season: KXRAIN-NYC summer −12¢, KXRAINNYC Apr–Oct −9.8¢, Nov–Mar −2.0¢, 2021–22 −7.3¢. The kill therefore says "NYC has no wet bias". It doesn't say "the bias disappears in winter".
- The winter result is **knife-edge**. At the pre-registered 1-min evaluation it is −2.0¢ (n = 82) → KILL. At hourly evaluation (the discovery method) it is +1.0¢ (n = 43) → the rule would have said CONTINUE. Both CIs span roughly ±10¢. The kill stands because the plan fixed 1-min evaluation, but the winter leg has almost no power either way.
- The old NYC contract is also a **different contract**. It settled **YES on trace-only days (24/24)**, while KXRAIN settles them NO (162/163). The underlying probability being priced is not the same.
- The discovery 20–30 h bucket shrank from +7.5¢ to +2.7¢ [−1.7, +7.4] on re-measurement (1-min evaluation, n = 314 vs 185). The earlier discovery script wasn't saved, and my hourly re-run gives +3.5¢, so the original 20–30 h number looks optimistic. The 9–14 h and 5–9 h buckets reproduce (+7.0¢, +11.8¢).

**Still unanswered:** whether the bias survives outside summer convective season in the 24 cities that show it, and whether $50–200 fills exist at the signal time (candles have no depth). Neither can be answered from history.

**Decision for the user:** the pre-registered rule says kill. Overriding a pre-registered kill after seeing the data is exactly what the rule exists to prevent. The honest options are:
1. **Accept the kill** and close KXRAIN.
2. **Run a new, separately pre-registered forward test** framed as "does the 20-city summer bias persist into Oct–Dec". Freeze its rule now, before any autumn data is seen. It is justified by a result that was itself pre-registered and passed (the non-discovery cities). NYC/MIA/ATL/EWR should be excluded *only* if that exclusion is written into the new rule up front, and even then it is a post-hoc selection that the stopping rule must price in.

## Other facts learned
- Houston's settlement station switched from IAH to Hobby (`CLIHOU`) on 2026-08-14.
- Historical candles (`/historical/markets/{t}/candlesticks`) use `close`, `volume` and `open_interest`, not the live `*_dollars` / `*_fp` fields. `rain/pull_candles.py` handles both.
- KXRAINNYC volume peaked in Jan 2026 (16M contracts that month) and was replaced by the 28-city KXRAIN on 2026-07-15.
