"""Rank ETFs that track the same index.

The score uses only what can be measured from prices and volumes: the realised
tracking difference (higher is better, it is the cost actually paid), the tracking
error (lower is better) and liquidity as the median daily traded value (higher is
better). Each criterion is turned into a rank between 0 and 1 and the weighted
ranks are summed, so no criterion can dominate through its units.
"""
import pandas as pd

DEFAULT_WEIGHTS = {"td": 0.5, "te": 0.25, "liquidity": 0.25}


def median_traded_value(close: pd.Series, volume: pd.Series, days: int = 250) -> float:
    """Median of close × volume over the last `days` sessions, in the quote currency."""
    traded = (close * volume).dropna().tail(days)
    return float(traded.median())


def score(table: pd.DataFrame, weights: dict = DEFAULT_WEIGHTS) -> pd.DataFrame:
    """Add a score column (0 worst to 1 best) and sort best first.

    table needs columns td, te and liquidity, one row per ETF.
    """
    ranks = pd.DataFrame({
        "td": table["td"].rank(pct=True),
        "te": (-table["te"]).rank(pct=True),
        "liquidity": table["liquidity"].rank(pct=True),
    })
    out = table.copy()
    out["score"] = sum(weights[k] * ranks[k] for k in weights) / sum(weights.values())
    return out.sort_values("score", ascending=False)
