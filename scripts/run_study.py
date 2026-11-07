"""Run the whole study and print the tables used in the README.

    python scripts/run_study.py            # uses the cached CSVs in data/ when present
    python scripts/run_study.py --refresh  # downloads again from Yahoo Finance
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from etf_analytics import backtest, data, metrics, selection, tracking  # noqa: E402

INDEX = "^SP500TR"   # S&P 500 total return, dividends reinvested gross of withholding tax
US_TRACKERS = ["SPY", "IVV", "VOO"]
UCITS_TRACKERS = ["CSPX.L", "VUAA.L", "SPXS.L", "SPY5.L"]   # USD lines on the London Stock Exchange
ROTATION = ["SPY", "EFA", "EEM", "VNQ", "GLD", "TLT", "IEF"]
CASH = "SHY"
START, END = "2015-01-01", "2026-11-06"
COSTS_BPS = [0, 10, 25]
# Checked by hand. Yahoo's IVV history has no dividend in March 2016 (its own dividend list skips
# the quarter) and the adjusted price falls 0.55% against the index on the 23 March 2016 ex-date,
# a gap that never reverses. Every other gap above 0.40% reverses within days.
KNOWN_DATA_ERRORS = {"IVV": ["2016-03-23"]}


def pct(x: float, digits: int = 2) -> str:
    return f"{100 * x:.{digits}f}%"


def main(refresh: bool) -> None:
    tickers = sorted(set(US_TRACKERS + UCITS_TRACKERS + ROTATION + [CASH, INDEX]))
    d = data.load(tickers, START, END, refresh)
    adj = d["adj_close"]
    out = ROOT / "results"
    out.mkdir(exist_ok=True)

    # 1. Tracking
    track = tracking.summary(adj[US_TRACKERS + UCITS_TRACKERS + [INDEX]], INDEX)
    track.to_csv(out / "tracking.csv")
    print("\nTracking against the S&P 500 total return index, full common history")
    print("| ETF | from | TD per year | TE daily | TE monthly |")
    print("|---|---|---|---|---|")
    for etf, row in track.iterrows():
        print(f"| {etf} | {row['start']} | {pct(row['td'])} | {pct(row['te_daily'])} | {pct(row['te_monthly'])} |")

    print("\nData check, US listings: daily gaps above 0.40% against the index")
    for etf in US_TRACKERS:
        gaps = tracking.large_gaps(adj[etf], adj[INDEX])
        listed = ", ".join(f"{d.date()} {pct(g)}" for d, g in gaps.items()) or "none"
        print(f"- {etf}: {listed}")
    for etf, dates in KNOWN_DATA_ERRORS.items():
        clean = tracking.tracking_difference_excluding(adj[etf], adj[INDEX], pd.to_datetime(dates))
        print(f"- {etf} without its known data error(s) {', '.join(dates)}: TD per year "
              f"{pct(track.at[etf, 'td'])} raw, {pct(clean)} corrected")

    yearly = pd.DataFrame({etf: tracking.yearly_tracking_difference(adj[etf], adj[INDEX])
                           for etf in US_TRACKERS + UCITS_TRACKERS})
    yearly.index = yearly.index.year
    yearly.to_csv(out / "yearly_td.csv")
    print("\nCalendar-year tracking difference (ETF minus index)")
    print("| year | " + " | ".join(yearly.columns) + " |")
    print("|---|" + "---|" * len(yearly.columns))
    for year, row in yearly.iterrows():
        print(f"| {year} | " + " | ".join("" if pd.isna(v) else pct(v) for v in row) + " |")

    # 2. Selection, within each family (same market, same quote currency)
    for key, name, family in [("us", "US listings", US_TRACKERS), ("ucits", "UCITS, London USD lines", UCITS_TRACKERS)]:
        since = max(adj[t].first_valid_index() for t in family)   # common window, fair comparison
        etf_px = {t: adj[t].loc[since:] for t in family}
        idx_px = adj[INDEX].loc[since:]
        td = {t: tracking.tracking_difference_excluding(etf_px[t], idx_px, pd.to_datetime(KNOWN_DATA_ERRORS.get(t, [])))
              for t in family}
        table = pd.DataFrame({
            "td": td,
            "te": {t: tracking.tracking_error(adj[t].loc[since:], adj[INDEX].loc[since:], "ME") for t in family},
            "liquidity": {t: selection.median_traded_value(d["close"][t], d["volume"][t]) for t in family},
        })
        ranked = selection.score(table)
        ranked.to_csv(out / f"selection_{key}.csv")
        print(f"\nSelection, {name}, common window from {since.date()}")
        print("| rank | ETF | TD per year | TE monthly | median daily traded value | score |")
        print("|---|---|---|---|---|---|")
        for i, (etf, row) in enumerate(ranked.iterrows(), 1):
            print(f"| {i} | {etf} | {pct(row['td'])} | {pct(row['te'])} | {row['liquidity'] / 1e6:,.0f}M | {row['score']:.2f} |")

    # 3. Rotation backtest
    monthly = adj[ROTATION + [CASH]].resample("ME").last().dropna()
    weights = backtest.rotation_weights(monthly, top_n=3, cash=CASH)
    bench = backtest.equal_weight(monthly[ROTATION], start=weights.index[0])
    cash_returns = monthly[CASH].pct_change()
    print(f"\nRotation (top 3 of {len(ROTATION)}, 12-1 momentum, cash filter) vs equal weight, "
          f"returns from {monthly.index[monthly.index.get_loc(weights.index[0]) + 1].date()}")
    print("| portfolio | cost per unit traded | CAGR | vol | Sharpe over cash | max drawdown | one-way turnover per year |")
    print("|---|---|---|---|---|---|---|")
    rows = []
    for label, w, prices in [("rotation", weights, monthly), ("equal weight", bench, monthly[ROTATION])]:
        for bps in COSTS_BPS:
            res = backtest.run(prices, w, bps)
            r = res["net"]
            stats = {"portfolio": label, "cost_bps": bps,
                     "cagr": metrics.annualised_return(r, 12), "vol": metrics.annualised_vol(r, 12),
                     "sharpe": metrics.sharpe(r, 12, cash_returns), "max_dd": metrics.max_drawdown(r),
                     "turnover_per_year": res["turnover"].iloc[1:].mean() * 12}
            rows.append(stats)
            print(f"| {label} | {bps} bps | {pct(stats['cagr'])} | {pct(stats['vol'])} | {stats['sharpe']:.2f} | "
                  f"{pct(stats['max_dd'])} | {stats['turnover_per_year']:.1f} |")
    pd.DataFrame(rows).to_csv(out / "backtest.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    main(parser.parse_args().refresh)
