# M1 — exploration set, climate dates 2026-09-24 → 2026-10-14


Run 2026-11-17 04:14 UTC, code sha256 `7b6923823ef11745`. Markets 633, tape trades 790,719 (22,746,612 contracts), in universe 680,358 (11,401,042 contracts).

## Gates
| gate | result | threshold | status |
|---|---|---|---|
| 1 volume reconciliation | 99.4% of 633 markets within 2% | ≥ 95% | PASS |
| 2 sign validation | API side agrees with the book in 98.5% of 38,383 trades (75% of stable-quote trades print at the touch) | ≥ 95% (≤ 5% = inverted) | PASS |
| 3 power | projected CI95 half-width on 28 dates: 0.31¢ | ≤ 1.0¢ | PASS |

## Primaries (exploratory, not a result)
|  | trades | dates | estimate | CI95 | verdict |
|---|---|---|---|---|---|
| H1a realized spread 60 min | 680,196 | 21 | +0.06¢ | [-0.30¢, +0.43¢] | — |
| H1b taker YES-buy share, L25 zone | 405,182 | 21 | 53.1% | [47.3%, 56.6%] | — |

## Secondary: decomposition
|  | trades | dates | contract-weighted mean | CI95 |
|---|---|---|---|---|
| effective half-spread | 680,358 | 21 | +2.91¢ | [+2.65¢, +3.18¢] |
| taker fee | 680,358 | 21 | +1.18¢ | [+1.13¢, +1.21¢] |
| price impact 5 min | 680,358 | 21 | +2.95¢ | [+2.51¢, +3.39¢] |
| realized spread 5 min | 680,358 | 21 | -0.03¢ | [-0.29¢, +0.21¢] |
| price impact 30 min | 680,358 | 21 | +2.83¢ | [+2.35¢, +3.35¢] |
| realized spread 30 min | 680,358 | 21 | +0.08¢ | [-0.25¢, +0.40¢] |
| price impact 60 min | 680,196 | 21 | +2.85¢ | [+2.34¢, +3.37¢] |
| realized spread 60 min | 680,196 | 21 | +0.06¢ | [-0.30¢, +0.43¢] |

## Secondary: by time to close (60 min)
| time to close | trades | effective | impact | impact share | realized | CI95 |
|---|---|---|---|---|---|---|
| 1-2h | 24,146 | +6.00¢ | +6.36¢ | 106% | -0.32¢ | [-4.88¢, +2.51¢] |
| 2-5h | 70,474 | +2.35¢ | +1.38¢ | 58% | +0.98¢ | [+0.29¢, +1.64¢] |
| 5-9h | 142,252 | +3.01¢ | +3.16¢ | 105% | -0.15¢ | [-1.10¢, +0.79¢] |
| 9-14h | 149,786 | +2.58¢ | +2.16¢ | 83% | +0.43¢ | [-0.33¢, +1.17¢] |
| 14-20h | 137,390 | +2.78¢ | +2.87¢ | 103% | -0.09¢ | [-0.60¢, +0.35¢] |
| 20-30h | 113,011 | +2.62¢ | +2.97¢ | 113% | -0.35¢ | [-0.86¢, +0.35¢] |
| 30h+ | 43,299 | +3.69¢ | +4.21¢ | 114% | -0.53¢ | [-0.83¢, -0.22¢] |

## Secondary: by taker side and trade size (realized spread 60 min)
|  | trades | dates | contract-weighted mean | CI95 |
|---|---|---|---|---|
| taker buys YES | 397,845 | 21 | -0.31¢ | [-1.54¢, +1.14¢] |
| taker buys NO | 282,351 | 21 | +0.55¢ | [-0.95¢, +1.96¢] |
| size < 25 | 587,052 | 21 | +0.35¢ | [+0.09¢, +0.63¢] |
| size 25-250 | 89,151 | 21 | +0.09¢ | [-0.25¢, +0.44¢] |
| size > 250 | 3,993 | 21 | -0.72¢ | [-1.76¢, +0.35¢] |

## Secondary: stale-quote sensitivity (quotes unchanged around the trade)
|  | trades | dates | contract-weighted mean | CI95 |
|---|---|---|---|---|
| effective half-spread | 108,813 | 21 | +0.93¢ | [+0.85¢, +1.00¢] |
| realized spread 60 min | 108,808 | 21 | +0.22¢ | [-0.18¢, +0.64¢] |
