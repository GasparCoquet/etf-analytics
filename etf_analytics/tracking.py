"""How closely an ETF follows its index.

Tracking difference (TD) is what the investor actually pays or gains against the
index over a year: the ETF's annualised return minus the index's. It includes the
TER, but also dividend withholding tax, cash drag, securities lending income and
swap costs, so it is the real cost of holding the fund.

Tracking error (TE) is how noisy that gap is: the annualised standard deviation of
the period-by-period return differences. A fund can have a large TD and a tiny TE
(a steady drag) or the reverse.
"""
import numpy as np
import pandas as pd

from .metrics import annualised_return


def aligned_returns(etf: pd.Series, index: pd.Series, freq: str = "D") -> pd.DataFrame:
    """Simple returns of the ETF and the index on common dates.

    freq "D" uses every common trading day, "W" week ends, "ME" month ends.
    Coarser frequencies matter for funds listed outside the index's market: a
    London price at 16:30 UK and the S&P 500 close at 16:00 New York are four and
    a half hours apart, which adds noise to daily differences that is not tracking.
    """
    prices = pd.concat({"etf": etf, "index": index}, axis=1, sort=True).dropna()
    if freq != "D":
        prices = prices.resample(freq).last().dropna()
    return prices.pct_change().dropna()


def tracking_difference(etf: pd.Series, index: pd.Series) -> float:
    """Annualised ETF return minus annualised index return over the common period."""
    prices = pd.concat({"etf": etf, "index": index}, axis=1, sort=True).dropna()
    years = (prices.index[-1] - prices.index[0]).days / 365.25
    growth = prices.iloc[-1] / prices.iloc[0]
    return float(growth["etf"] ** (1 / years) - growth["index"] ** (1 / years))


def tracking_error(etf: pd.Series, index: pd.Series, freq: str = "D") -> float:
    """Annualised standard deviation of the return differences at the given frequency."""
    periods = {"D": 252, "W": 52, "ME": 12}[freq]
    r = aligned_returns(etf, index, freq)
    return float((r["etf"] - r["index"]).std() * np.sqrt(periods))


def large_gaps(etf: pd.Series, index: pd.Series, threshold: float = 0.004) -> pd.Series:
    """Daily ETF-minus-index return gaps above threshold, to be checked by hand.

    Most reverse within days (a stale print, a closing auction, a volatile week) and
    cancel in the tracking difference. One that never reverses is a real event or a
    data error, typically a dividend missing from the adjusted price.
    """
    r = aligned_returns(etf, index)
    gap = r["etf"] - r["index"]
    return gap[gap.abs() > threshold]


def tracking_difference_excluding(etf: pd.Series, index: pd.Series, dates) -> float:
    """Tracking difference after giving the ETF the index return on the listed dates."""
    r = aligned_returns(etf, index)
    r.loc[r.index.isin(dates), "etf"] = r.loc[r.index.isin(dates), "index"]
    years = (r.index[-1] - r.index[0]).days / 365.25
    growth = (1 + r).prod()
    return float(growth["etf"] ** (1 / years) - growth["index"] ** (1 / years))


def yearly_tracking_difference(etf: pd.Series, index: pd.Series) -> pd.Series:
    """Calendar-year ETF return minus index return, one value per full year."""
    prices = pd.concat({"etf": etf, "index": index}, axis=1, sort=True).dropna()
    year_end = prices.resample("YE").last()
    yearly = year_end.pct_change().dropna()
    return yearly["etf"] - yearly["index"]


def summary(prices: pd.DataFrame, index_col: str) -> pd.DataFrame:
    """TD, daily and monthly TE for every ETF column against index_col."""
    rows = {}
    for col in prices.columns.drop(index_col):
        etf, index = prices[col], prices[index_col]
        common = pd.concat([etf, index], axis=1, sort=True).dropna()
        rows[col] = {
            "start": common.index[0].date(),
            "td": tracking_difference(etf, index),
            "te_daily": tracking_error(etf, index, "D"),
            "te_monthly": tracking_error(etf, index, "ME"),
            "etf_return": annualised_return(etf.loc[common.index].pct_change(), 252),
        }
    return pd.DataFrame(rows).T
