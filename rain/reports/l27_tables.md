# L27 phase-0 tables


## METAR (p01i ≥ 0.01, LST day) vs settlement
| sample | city-days | wet & YES | dry & NO | wet but NO | dry but YES | …of which trace only |
|---|---|---|---|---|---|---|
| KXRAIN all | 1355 | 303 | 1050 | 0 | 2 | 1 |
| NYC Apr-Oct | 137 | 50 | 73 | 0 | 14 | 14 |
| NYC Nov-Mar | 146 | 55 | 79 | 0 | 12 | 10 |

## Latency decay: median YES ask / share executable (ask ≤ 0.90) after the first wet ob
| sample | wet days | median mid 60m before | t0+1m | t0+3m | t0+5m | t0+15m |
|---|---|---|---|---|---|---|
| KXRAIN all | 300 | 0.83 | 1.00 / 9% | 1.00 / 4% | 1.00 / 2% | 1.00 / 2% |
| NYC Apr-Oct | 47 | 0.99 | 1.00 / 0% | 1.00 / 0% | 1.00 / 0% | 1.00 / 0% |
| NYC Nov-Mar | 55 | 0.99 | 1.00 / 2% | 1.00 / 0% | 1.00 / 0% | 1.00 / 0% |
| ALL | 402 | 0.89 | 1.00 / 7% | 1.00 / 3% | 1.00 / 2% | 1.00 / 1% |

## YES leg: buy at ask ≤ 0.90 (all samples pooled)
| entry | n | win rate | net | CI90 |
|---|---|---|---|---|
| t0+1m | 27 | 1.000 | +34.2¢ | [+28.4¢, +39.6¢] |
| t0+3m | 12 | 1.000 | +31.5¢ | [+21.0¢, +39.8¢] |
| t0+5m | 7 | 1.000 | +37.7¢ | [+22.3¢, +47.1¢] |
| t0+15m | 6 | 1.000 | +28.1¢ | [+17.6¢, +38.6¢] |

## NO leg: dry through 21:00 local, YES bid ≥ 0.03, buy NO at 1 − bid
| sample | n | avg NO price | win rate | net | CI90 |
|---|---|---|---|---|---|
| KXRAIN all | 228 | 0.827 | 0.882 | +4.8¢ | [+2.0¢, +7.4¢] |
| NYC Apr-Oct | 42 | 0.479 | 0.429 | -5.6¢ | [-12.7¢, +1.1¢] |
| NYC Nov-Mar | 35 | 0.517 | 0.486 | -3.8¢ | [-10.7¢, +2.6¢] |
| ALL | 305 | 0.743 | 0.774 | +2.4¢ | [-0.1¢, +4.7¢] |

## Phase-0 gate: **STOP L27**
- median YES ask at t0+1 min = 1.00 over 402 wet city-days (stop if ≥ 0.95)
- caveats: t0 is the ob's valid time; a real poller sees it ~2–5 min later, so t0+3m / t0+5m are the realistic columns. Candles carry no depth, so the ≥ 25-contract fill condition is untested.
