"""Performance metrics on periodic simple returns."""
import numpy as np
import pandas as pd


def annualised_return(returns: pd.Series, periods_per_year: int) -> float:
    """Geometric average return per year (CAGR)."""
    r = returns.dropna()
    growth = float((1 + r).prod())
    return growth ** (periods_per_year / len(r)) - 1


def annualised_vol(returns: pd.Series, periods_per_year: int) -> float:
    return float(returns.dropna().std() * np.sqrt(periods_per_year))


def sharpe(returns: pd.Series, periods_per_year: int, rf: pd.Series | None = None) -> float:
    """Annualised Sharpe ratio of the returns in excess of rf (0 if rf is None)."""
    excess = returns if rf is None else returns - rf.reindex(returns.index)
    excess = excess.dropna()
    return float(excess.mean() / excess.std() * np.sqrt(periods_per_year))


def max_drawdown(returns: pd.Series) -> float:
    """Largest fall from a peak of the wealth curve, as a negative fraction.

    Wealth starts at 1 before the first period, so a loss in the first period
    already counts as a fall from that starting peak.
    """
    wealth = (1 + returns.dropna()).cumprod()
    peak = wealth.cummax().clip(lower=1.0)
    return float((wealth / peak - 1).min())
