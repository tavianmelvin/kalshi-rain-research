"""Shared helpers for the analysis scripts."""
import math

import numpy as np

TAKER_RATE = 0.07
MAKER_RATE = 0.0175


def phi(z):
    """Standard normal CDF, vectorised, no scipy."""
    z = np.asarray(z, dtype=float)
    return 0.5 * (1.0 + np.vectorize(math.erf)(z / math.sqrt(2.0)))


def taker_fee(p):
    """Expected taker fee per contract at price p (Kalshi: 0.07 * P * (1-P),
    rounded up to the cent per ORDER -- rounding ignored here, it's < 1c/order)."""
    p = np.asarray(p, dtype=float)
    return TAKER_RATE * p * (1.0 - p)


def maker_fee(p):
    p = np.asarray(p, dtype=float)
    return MAKER_RATE * p * (1.0 - p)


def boot_ci(values_by_group, stat=np.mean, n=2000, seed=0, level=0.95):
    """Bootstrap CI for a statistic, resampling GROUPS (windows / dates) with replacement.
    values_by_group: list of 1-D arrays, one per group. Returns (lo, hi) at `level`."""
    groups = [np.asarray(g, dtype=float) for g in values_by_group if len(g)]
    if not groups:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    out = np.empty(n)
    for i in range(n):
        pick = rng.integers(0, len(groups), len(groups))
        out[i] = stat(np.concatenate([groups[j] for j in pick]))
    tail = (1 - level) / 2 * 100
    return (np.nanpercentile(out, tail), np.nanpercentile(out, 100 - tail))


def md_table(rows, header):
    """rows: list of lists; header: list of str -> markdown table string."""
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)
