# L27 timing follow-up: METAR signal vs KXRAIN price


KXRAIN only, 1355 markets. Poller latency assumed 5 min after ob valid time.


## A. Onset event study (300 wet city-days)
| t − t0 | mid p25 / p50 / p75 | median ask | ask ≤ 0.90 | ask ≤ 0.97 |
|---|---|---|---|---|
| -240m | 0.50 / 0.74 / 0.87 | 0.78 | 74% | 89% |
| -120m | 0.52 / 0.77 / 0.92 | 0.80 | 67% | 86% |
| -60m | 0.62 / 0.83 / 0.94 | 0.88 | 57% | 78% |
| -30m | 0.77 / 0.92 / 0.98 | 0.94 | 39% | 60% |
| -15m | 0.85 / 0.97 / 0.99 | 0.98 | 26% | 44% |
| -5m | 0.94 / 0.99 / 0.99 | 1.00 | 16% | 30% |
| +0m | 0.97 / 0.99 / 0.99 | 1.00 | 10% | 17% |
| +1m | 0.98 / 0.99 / 0.99 | 1.00 | 9% | 17% |
| +3m | 0.99 / 0.99 / 0.99 | 1.00 | 4% | 8% |
| +5m | 0.99 / 0.99 / 0.99 | 1.00 | 2% | 6% |
| +15m | 0.99 / 0.99 / 0.99 | 1.00 | 2% | 3% |
| +30m | 0.99 / 0.99 / 0.99 | 1.00 | 2% | 3% |

### When did the market know? (minutes relative to t0, searched from t0 − 6 h)
| event | reached | p10 | p25 | p50 | p75 | p90 | after t0+5m |
|---|---|---|---|---|---|---|---|
| mid first ≥ 0.90 | 100% | -359 | -264 | -62 | -19 | -2 | 3% |
| bid first ≥ 0.97 | 100% | -264 | -58 | -19 | -2 | +3 | 6% |

### By local hour of the first wet ob
| local hour | n | median mid t0−60m | median ask t0+5m | ask ≤ 0.90 at +5m | median t(mid ≥ .90) |
|---|---|---|---|---|---|
| 00-05 | 83 | 0.88 | 1.00 | 7% | -102 |
| 06-11 | 53 | 0.88 | 1.00 | 0% | -96 |
| 12-17 | 102 | 0.79 | 1.00 | 0% | -56 |
| 18-23 | 62 | 0.76 | 1.00 | 2% | -50 |

## B. Late-certainty leg: YES ask after t0+5m (296 wet city-days, 296 settled YES)


| YES ask | days it ever happens | mean share of remaining time | typical duration (days it happens) |
|---|---|---|---|
| ≤ 0.95 | 5% | 0.4% | 34 min |
| ≤ 0.97 | 8% | 0.6% | 12 min |
| ≤ 0.98 | 9% | 0.9% | 24 min |

Traded volume after t0+5m: 5,911,019 contracts total; at price ≤ 0.98: 279,874 (4.7%); ≤ 0.97: 209,111. Per day median ≤ 0.98 volume: 0; mean 946.


| entry | n | win rate | net / contract | CI90 |
|---|---|---|---|---|
| taker at ask at t0+5m if ≤ 0.98 | 20 | 1.000 | +16.0¢ | [+7.0¢, +25.7¢] |
| resting bid 0.97 filled if ask ever ≤ 0.97 (maker upper bound) | 23 | 1.000 | +3.0¢ | [+3.0¢, +3.0¢] |

## C. Dry-so-far decay: buy NO at 1 − YES bid, no wet ob seen yet (bid 0.02–0.97)
| local hour | n | mean YES bid | mean YES mid | rained later (YES) | NO taker net | CI90 |
|---|---|---|---|---|---|---|
| 08:00 | 849 | 0.279 | 0.309 | 0.224 | +4.6¢ | [+2.9¢, +6.3¢] |
| 09:00 | 796 | 0.284 | 0.315 | 0.229 | +4.6¢ | [+2.8¢, +6.4¢] |
| 10:00 | 749 | 0.289 | 0.320 | 0.232 | +4.8¢ | [+3.1¢, +6.6¢] |
| 11:00 | 719 | 0.293 | 0.323 | 0.234 | +5.0¢ | [+3.0¢, +7.0¢] |
| 12:00 | 686 | 0.288 | 0.317 | 0.227 | +5.1¢ | [+3.3¢, +7.1¢] |
| 13:00 | 644 | 0.291 | 0.321 | 0.228 | +5.4¢ | [+3.6¢, +7.3¢] |
| 14:00 | 610 | 0.276 | 0.305 | 0.207 | +6.1¢ | [+4.1¢, +8.1¢] |
| 15:00 | 581 | 0.258 | 0.287 | 0.181 | +6.8¢ | [+4.8¢, +9.0¢] |
| 16:00 | 545 | 0.242 | 0.271 | 0.169 | +6.5¢ | [+4.2¢, +8.8¢] |
| 17:00 | 493 | 0.223 | 0.254 | 0.152 | +6.3¢ | [+3.9¢, +8.6¢] |
| 18:00 | 464 | 0.201 | 0.233 | 0.131 | +6.2¢ | [+3.8¢, +8.4¢] |
| 19:00 | 408 | 0.181 | 0.213 | 0.115 | +5.9¢ | [+3.6¢, +8.2¢] |
| 20:00 | 338 | 0.163 | 0.197 | 0.104 | +5.3¢ | [+3.0¢, +7.4¢] |
| 21:00 | 289 | 0.128 | 0.167 | 0.073 | +5.0¢ | [+3.0¢, +6.9¢] |
| 22:00 | 241 | 0.113 | 0.156 | 0.054 | +5.4¢ | [+3.4¢, +7.2¢] |
| 23:00 | 220 | 0.091 | 0.134 | 0.036 | +5.0¢ | [+2.9¢, +6.7¢] |

## D. Late dips after the first wet ob (fresh quotes only, from t0+5m to close)
| group | wet days | settled YES | median min bid | ask ≤ .90 ever | ask ≤ .95 ever | ask ≤ .97 ever | median hrs t0→first ask ≤ .95 | vol traded ≤ .95 |
|---|---|---|---|---|---|---|---|---|
| clear (> 0.02) | 250 | 250 | 0.99 | 1% | 3% | 6% | 0.1 h | 54,474 |
| marginal (METAR total ≤ 0.02) | 46 | 46 | 0.99 | 11% | 15% | 20% | 1.9 h | 76,216 |
| t0 in LST hours 0–1 | 44 | 44 | 0.99 | 5% | 9% | 14% | 0.1 h | 42,054 |
| t0 later | 252 | 252 | 0.99 | 2% | 4% | 7% | 0.8 h | 88,637 |
| all | 296 | 296 | 0.99 | 3% | 5% | 8% | 0.3 h | 130,690 |

### Buy YES at the first fresh ask ≤ X after the signal (taker, hold to settlement)
| rule | n | dates | win rate | avg entry | net / contract | breakeven NO-rate | 95% upper bound on wet→NO rate (0/296, rule of 3) |
|---|---|---|---|---|---|---|---|
| first ask ≤ 0.90 | 8 | 7 | 1.000 | 0.887 | +10.6¢ | 10.6% | 1.0% |
| first ask ≤ 0.95 | 15 | 11 | 1.000 | 0.937 | +5.9¢ | 5.9% | 1.0% |
| first ask ≤ 0.97 | 23 | 16 | 1.000 | 0.952 | +4.5¢ | 4.5% | 1.0% |

Largest dips (ask ≤ 0.95 after certainty):
| ticker | METAR total | wet obs | LST hour t0 | min bid | hrs to dip | vol ≤ .95 | y |
|---|---|---|---|---|---|---|---|
| KXRAIN-26SEP05-ATL | 0.28 | 2 | 18 | 0.86 | 2.0 | 32,708 | 1 |
| KXRAIN-26SEP21-BOS | 0.02 | 2 | 0 | 0.74 | 0.2 | 28,515 | 1 |
| KXRAIN-26JUL25-DC | 0.01 | 2 | 4 | 0.67 | 14.3 | 16,110 | 1 |
| KXRAIN-26AUG15-SFO | 0.01 | 1 | 4 | 0.76 | 2.4 | 14,468 | 1 |
| KXRAIN-26AUG13-LV | 0.02 | 2 | 0 | 0.76 | 1.9 | 13,026 | 1 |
| KXRAIN-26AUG31-NYC | 0.03 | 3 | 20 | 0.90 | 0.1 | 8,109 | 1 |
| KXRAIN-26AUG05-NYC | 0.07 | 5 | 17 | 0.76 | 0.1 | 6,394 | 1 |
| KXRAIN-26SEP07-HOU | 0.14 | 2 | 16 | 0.93 | 0.8 | 6,165 | 1 |
| KXRAIN-26JUL24-MIN | 0.01 | 1 | 7 | 0.67 | 9.7 | 898 | 1 |
| KXRAIN-26JUL15-OKC | 0.09 | 1 | 12 | 0.83 | 0.1 | 423 | 1 |
| KXRAIN-26SEP21-NYC | 0.02 | 1 | 0 | 0.88 | 0.1 | 392 | 1 |
| KXRAIN-26JUL24-SATX | 0.13 | 2 | 2 | 0.45 | 9.1 | 204 | 1 |

## E. Boundary check: wet ob between local midnight and 01:00 daylight time (it counts for the PREVIOUS day)
29 such city-days (only information known at the time is used). Median mid of the *new* day's market 30 min before → +5 min → +1 h: 0.87 → 0.89 → 0.94. Settled YES 66%. Buying NO at 1 − bid at +5 min: +9.2¢ [-4.0¢, +28.1¢].

