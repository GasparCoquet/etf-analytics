"""A monthly ETF rotation, backtested net of trading costs.

Signal: 12-1 momentum, the return from 12 months ago to 1 month ago, which skips
the last month because one-month returns tend to reverse. Each month end the
strategy holds the `top_n` ETFs with the highest momentum, equally weighted. An ETF
whose momentum is below the cash proxy's (absolute momentum filter) is replaced by
the cash proxy.

Timing: weights set at month end t use prices up to t only and earn the returns of
the following month. Costs are charged on the traded value at each rebalance, in
basis points per unit traded, against the weights the portfolio has drifted to
since the last rebalance. Fund fees are already inside ETF prices.
"""
import pandas as pd


def momentum_12_1(monthly_prices: pd.DataFrame) -> pd.DataFrame:
    return monthly_prices.shift(1) / monthly_prices.shift(12) - 1


def rotation_weights(monthly_prices: pd.DataFrame, top_n: int, cash: str) -> pd.DataFrame:
    """Target weights at each month end, from information available that day."""
    mom = momentum_12_1(monthly_prices)
    risky = mom.drop(columns=cash)
    weights = pd.DataFrame(0.0, index=mom.index, columns=monthly_prices.columns)
    for date, row in risky.iterrows():
        if row.isna().any() or pd.isna(mom.at[date, cash]):
            continue
        for ticker in row.nlargest(top_n).index:
            target = ticker if row[ticker] > mom.at[date, cash] else cash
            weights.at[date, target] += 1 / top_n
    return weights.loc[weights.sum(axis=1) > 0]


def equal_weight(monthly_prices: pd.DataFrame, start) -> pd.DataFrame:
    """Benchmark: every ETF in the universe at the same weight, rebalanced monthly."""
    idx = monthly_prices.index[monthly_prices.index >= start]
    return pd.DataFrame(1 / monthly_prices.shape[1], index=idx, columns=monthly_prices.columns)


def run(monthly_prices: pd.DataFrame, weights: pd.DataFrame, cost_bps: float) -> pd.DataFrame:
    """Monthly gross and net returns of a weight schedule, starting from cash.

    Each row is labelled with the month end at which its return is earned.
    turnover is one-way: half the traded value, so a full switch between two
    funds counts 1.
    """
    asset_returns = monthly_prices.pct_change()
    dates = monthly_prices.index
    held = weights.reindex(columns=monthly_prices.columns).fillna(0.0)
    drifted = pd.Series(0.0, index=monthly_prices.columns)   # cash before the first rebalance
    rows = []
    for t in held.index:
        pos = dates.get_loc(t)
        if pos + 1 >= len(dates):
            break
        target = held.loc[t]
        traded = float((target - drifted).abs().sum())
        r = asset_returns.iloc[pos + 1].fillna(0.0)
        gross = float((target * r).sum())
        rows.append({"date": dates[pos + 1], "gross": gross,
                     "net": gross - traded * cost_bps / 1e4, "turnover": traded / 2})
        grown = target * (1 + r)
        drifted = grown / grown.sum()
    return pd.DataFrame(rows).set_index("date")
