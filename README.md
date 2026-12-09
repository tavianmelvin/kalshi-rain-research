# Prediction-Market Mispricing Study: Kalshi Rain Markets

Tavian Melvin and Jacob Song, Johns Hopkins University · Sep–Nov 2026

We looked for a repeatable, fee-clearing mispricing in Kalshi markets. We used AI research tools to screen 159 candidate edges across Kalshi, and only one held up on data: the daily "Will it rain in <city>?" markets (series `KXRAIN`, 28 US cities). The pattern was strong in historical data. It **failed a pre-registered forward test** once we traded it against the real order book with fees. We then ran a second pre-registered study to explain where the money goes.

No real trades were placed. Everything here uses Kalshi's public market-data API (no account or keys needed).

## Results at a glance

| Study | Question | Result |
|---|---|---|
| Backfill (Jul–Sep 2026) | Do rain markets overprice rain? | Yes in summer. YES traded 4–14 pts above the realized rain frequency. Buying NO made **+6.8¢/contract, CI90 [+3.2, +10.2]** on 20 cities we held out from discovery. |
| L25 forward test (Sep 24 – Nov 11) | Does it survive in autumn, at real fills? | **No. KILL** at the pre-registered 45-date look: **−3.6¢, CI90 [−8.2, +1.2]**, 656 trades / 47 dates, median slippage 2.6¢. |
| M1 microstructure study (Oct 15 – Nov 11) | Who earns the spread? | Makers keep **+0.73¢/contract after 60 min, CI95 [+0.45, +1.00]** (897k trades). Takers lean YES (54.6%) and lose **2.06¢/contract** to settlement after a 1.15¢ fee. |
| L27 (METAR trigger) | Can you buy YES right after the airport weather report shows rain? | No. The market is already at a median 0.83 an hour before the first wet report, and no YES offer is left a minute after it. |

**Takeaway:** the summer bias was real on paper. In autumn the market priced rain fairly (YES mid 0.36 vs 0.35 settled), and 4.4¢ per contract of trading costs (1.0¢ half-spread, 2.1¢ from walking a thin book, 1.3¢ fee) turned a near-zero edge negative. Historical candle data overstated the edge because it has no depth. Check executable depth before trusting a backtest.

## How we kept ourselves honest

- **Pre-registration.** Before seeing any forward data, we wrote down each test's trade rule, sample window, metric and GO/KILL criteria, then froze them with SHA-256 hashes (`project_state.md`, `rain/m1_freeze.json`). The M1 script refuses to run on the confirmation set if its own hash has changed. Every later edit is logged with a reason in the file's change log.
- **Honest fills.** Each trade buys a $100 clip by walking the recorded 20-level order book, pays Kalshi's taker fee `0.07·P(1−P)` per level and holds to settlement. No fills at the mid.
- **Correct uncertainty.** CIs come from a bootstrap that resamples by date, not by row, because cities on the same day share weather.
- **Out-of-sample splits.** The backfill held out 20 cities. M1 used separate exploration and confirmation date ranges, and only the confirmation run counted.
- **Kills are final.** When a rule said KILL, we stopped. Re-tuning after seeing the result would defeat the point of pre-registering.

## Data pipeline

- `rain/collector.py`: polls every open KXRAIN market every 60 s and logs both 20-level bid ladders with daily gzip rollover. It ran 24/7 on an Oracle Cloud Always Free VM under systemd (`rain/deploy/`) and collected **4.3M order-book snapshots across 1,639 markets**.
- `rain/pull_trades.py`: the public trade tape (**~2.0M trades**, 1,694 markets).
- `rain/pull_markets.py`, `pull_candles.py`, `pull_obs.py`: settled markets, 1-min candles, and airport METAR weather reports (IEM) for the backfill.
- `rain/kapi.py`: a small API client with rate limiting, retry/backoff and pagination.

Raw data (~190 MB) is not in the repo. The pull scripts and collector regenerate it.

## Repository layout

```
analysis/common.py           fees, date-clustered bootstrap CI, table helpers
rain/
  prereg_*.md                pre-registrations (frozen, with change logs)
  forward_l25.py             L25 forward-test evaluator (frozen)
  m1_taker_maker.py          M1 study (frozen; hash in m1_freeze.json)
  backfill_l25.py / _l27.py  historical backfill tests
  l27_timing.py              market vs. METAR timing study
  collector.py, kapi.py, pull_*.py   data collection
  reports/                   generated results for every test
  sweep_data/                early lead-discovery scripts
project_state.md             full research log: goals, criteria, closed ideas
```

## Reproducing

Python 3.10, `pandas`, `pyarrow`, `numpy`, `requests`.

```
python rain/pull_markets.py && python rain/pull_candles.py && python rain/pull_obs.py
python rain/backfill_l25.py
```

The forward test and M1 need the collected order books, which can't be re-pulled after the fact (Kalshi's API keeps no book history).

To check that frozen files are unchanged:

```
sha256sum rain/m1_taker_maker.py   # compare with rain/m1_freeze.json
```

## What we'd try next

- **Making instead of taking.** M1 shows makers earn a small positive spread while takers pay. A pre-registered passive-quoting test (draft: `rain/prereg_m2_passive_l25.md`) would ask whether a resting NO quote captures the bias, using queue position from the recorded books.
- **Seasonality.** Check whether the summer bias returns in summer 2027 with a forward test frozen in advance.
- **Other contracts.** Apply the same pipeline (collector → pre-registration → honest-fill evaluation) to other Kalshi series.
