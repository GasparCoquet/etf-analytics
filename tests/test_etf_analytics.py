import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etf_analytics import backtest, metrics, selection, tracking  # noqa: E402


def business_days(n, start="2020-01-01"):
    return pd.bdate_range(start, periods=n)


def index_path(n=500, seed=0):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.cumprod(1 + rng.normal(0.0004, 0.01, n)), index=business_days(n))


# tracking

def test_identical_series_have_zero_td_and_te():
    idx = index_path()
    assert tracking.tracking_difference(idx, idx) == pytest.approx(0.0, abs=1e-12)
    assert tracking.tracking_error(idx, idx) == pytest.approx(0.0, abs=1e-12)


def test_constant_daily_drag_gives_negative_td_and_zero_te():
    idx = index_path()
    r = idx.pct_change().fillna(0.0)
    etf = 100 * (1 + r - 0.0001).cumprod()   # one basis point a day behind the index
    assert tracking.tracking_difference(etf, idx) < -0.02
    assert tracking.tracking_error(etf, idx) == pytest.approx(0.0, abs=1e-9)


def test_tracking_error_is_annualised_std_of_differences():
    idx = index_path(seed=1)
    noise = pd.Series(np.random.default_rng(2).normal(0, 0.001, len(idx)), index=idx.index)
    etf = 100 * (1 + idx.pct_change().fillna(0.0) + noise).cumprod()
    r = tracking.aligned_returns(etf, idx)
    expected = (r["etf"] - r["index"]).std() * np.sqrt(252)
    assert tracking.tracking_error(etf, idx) == pytest.approx(expected)


def test_large_gap_is_listed_and_excluding_it_restores_tracking():
    idx = index_path()
    etf_r = idx.pct_change().fillna(0.0)
    etf_r.iloc[100] -= 0.005                                   # a dividend missing from the ETF price
    etf = 100 * (1 + etf_r).cumprod()
    gaps = tracking.large_gaps(etf, idx)
    assert list(gaps.index) == [idx.index[100]]
    assert tracking.tracking_difference(etf, idx) < -0.002
    assert tracking.tracking_difference_excluding(etf, idx, gaps.index) == pytest.approx(0.0, abs=1e-9)


# metrics

def test_max_drawdown_counts_a_loss_on_the_first_period():
    assert metrics.max_drawdown(pd.Series([-0.10, 0.05])) == pytest.approx(-0.10)


def test_max_drawdown_from_a_later_peak():
    r = pd.Series([0.10, -0.20, 0.05])
    assert metrics.max_drawdown(r) == pytest.approx(-0.20)


def test_annualised_return_of_constant_monthly_return():
    r = pd.Series([0.01] * 24)
    assert metrics.annualised_return(r, 12) == pytest.approx(1.01 ** 12 - 1)


# selection

def test_score_prefers_better_td_te_and_liquidity():
    table = pd.DataFrame({"td": [-0.001, -0.003], "te": [0.001, 0.004], "liquidity": [5e8, 1e8]},
                         index=["good", "bad"])
    ranked = selection.score(table)
    assert list(ranked.index) == ["good", "bad"]
    assert ranked["score"].between(0, 1).all()


# backtest

def monthly_universe(n=40, seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2018-01-31", periods=n, freq="ME")
    data = {t: 100 * np.cumprod(1 + rng.normal(m, 0.04, n)) for t, m in [("A", 0.01), ("B", 0.0), ("C", -0.01)]}
    data["CASH"] = 100 * np.cumprod(np.full(n, 1.001))
    return pd.DataFrame(data, index=idx)


def test_weights_do_not_use_future_prices():
    prices = monthly_universe()
    w = backtest.rotation_weights(prices, top_n=1, cash="CASH")
    t = w.index[5]
    shocked = prices.copy()
    shocked.loc[shocked.index > t, "C"] *= 10          # a huge rally after t
    w2 = backtest.rotation_weights(shocked, top_n=1, cash="CASH")
    assert w.loc[t].equals(w2.loc[t])


def test_weights_sum_to_one_and_cash_filter_applies():
    prices = monthly_universe()
    prices["CASH"] = 100 * np.cumprod(np.full(len(prices), 1.5))   # cash beats everything
    w = backtest.rotation_weights(prices, top_n=2, cash="CASH")
    assert np.allclose(w.sum(axis=1), 1.0)
    assert (w["CASH"] == 1.0).all()


def test_costs_reduce_return_by_traded_value_times_rate():
    prices = monthly_universe()
    w = backtest.rotation_weights(prices, top_n=1, cash="CASH")
    gross = backtest.run(prices, w, 0)
    net = backtest.run(prices, w, 10)
    traded = 2 * net["turnover"]
    assert np.allclose(gross["net"] - net["net"], traded * 10 / 1e4)
    assert net["turnover"].iloc[0] == pytest.approx(0.5)   # first month: buy 100% from cash
