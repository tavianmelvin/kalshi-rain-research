# M1 — confirmation set, climate dates 2026-10-15 → 2026-11-11


Run 2026-11-17 04:51 UTC, code sha256 `f111aac7f0aa073a`. Markets 972, tape trades 1,082,972 (27,615,796 contracts), in universe 899,059 (14,311,660 contracts).

## Primaries
|  | trades | dates | estimate | CI95 | verdict |
|---|---|---|---|---|---|
| H1a realized spread 60 min | 897,513 | 28 | +0.73¢ | [+0.45¢, +1.00¢] | SUPPORTED |
| H1b taker YES-buy share, L25 zone | 506,883 | 28 | 54.6% | [53.6%, 55.5%] | SUPPORTED |

## Secondary: decomposition
|  | trades | dates | contract-weighted mean | CI95 |
|---|---|---|---|---|
| effective half-spread | 899,059 | 28 | +2.72¢ | [+2.49¢, +2.94¢] |
| taker fee | 899,059 | 28 | +1.15¢ | [+1.11¢, +1.19¢] |
| price impact 5 min | 898,856 | 28 | +2.27¢ | [+2.02¢, +2.54¢] |
| realized spread 5 min | 898,856 | 28 | +0.45¢ | [+0.21¢, +0.66¢] |
| price impact 30 min | 898,304 | 28 | +2.14¢ | [+1.83¢, +2.46¢] |
| realized spread 30 min | 898,304 | 28 | +0.58¢ | [+0.26¢, +0.86¢] |
| price impact 60 min | 897,513 | 28 | +1.99¢ | [+1.71¢, +2.28¢] |
| realized spread 60 min | 897,513 | 28 | +0.73¢ | [+0.45¢, +1.00¢] |

## Secondary: by time to close (60 min)
| time to close | trades | effective | impact | impact share | realized | CI95 |
|---|---|---|---|---|---|---|
| 1-2h | 40,806 | +3.41¢ | +1.11¢ | 33% | +2.30¢ | [+1.30¢, +3.52¢] |
| 2-5h | 103,051 | +2.11¢ | +0.97¢ | 46% | +1.14¢ | [+0.44¢, +1.71¢] |
| 5-9h | 168,734 | +2.52¢ | +1.90¢ | 75% | +0.63¢ | [-0.27¢, +1.36¢] |
| 9-14h | 189,855 | +2.42¢ | +1.25¢ | 52% | +1.17¢ | [+0.62¢, +1.76¢] |
| 14-20h | 174,264 | +2.41¢ | +1.91¢ | 79% | +0.50¢ | [-0.00¢, +0.97¢] |
| 20-30h | 158,168 | +3.20¢ | +3.37¢ | 105% | -0.17¢ | [-0.75¢, +0.35¢] |
| 30h+ | 64,181 | +4.74¢ | +4.78¢ | 101% | -0.04¢ | [-0.67¢, +0.55¢] |

## Secondary: by taker side and trade size (realized spread 60 min)
|  | trades | dates | contract-weighted mean | CI95 |
|---|---|---|---|---|
| taker buys YES | 511,152 | 28 | +1.28¢ | [+0.00¢, +2.63¢] |
| taker buys NO | 386,361 | 28 | +0.09¢ | [-1.54¢, +1.58¢] |
| size < 25 | 780,992 | 28 | +0.80¢ | [+0.61¢, +0.97¢] |
| size 25-250 | 111,420 | 28 | +0.82¢ | [+0.57¢, +1.07¢] |
| size > 250 | 5,101 | 28 | +0.33¢ | [-0.77¢, +1.31¢] |

## Secondary: stale-quote sensitivity (quotes unchanged around the trade)
|  | trades | dates | contract-weighted mean | CI95 |
|---|---|---|---|---|
| effective half-spread | 142,502 | 28 | +1.08¢ | [+0.90¢, +1.28¢] |
| realized spread 60 min | 142,178 | 28 | +0.55¢ | [+0.15¢, +0.85¢] |

## Secondary: taker P&L to settlement, net of fee (noisy)
|  | trades | dates | contract-weighted mean | CI95 |
|---|---|---|---|---|
| all takers | 874,812 | 27 | -2.06¢ | [-2.65¢, -1.42¢] |
| taker buys YES | 498,672 | 27 | -8.16¢ | [-15.23¢, -1.12¢] |
| taker buys NO | 376,140 | 27 | +5.08¢ | [-2.11¢, +12.39¢] |

## Secondary: final 60 minutes, on settlement value
|  | trades | dates | contract-weighted mean | CI95 |
|---|---|---|---|---|
| all takers | 44,513 | 27 | -0.31¢ | [-1.49¢, +1.06¢] |
