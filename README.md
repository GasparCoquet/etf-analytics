# ETF Analytics

What does it really cost to hold an ETF, how do you pick between funds that track
the same index, and does a simple ETF strategy survive trading costs? This repo
measures all three on S&P 500 trackers listed in New York and London, from January
2015 to November 2026, with daily Yahoo Finance prices.

Four findings.

1. **The fee is not the cost, the tracking difference is.** Against the S&P 500
   total return index, VOO lagged 0.03% a year and SPY 0.11%. Among London listings,
   the swap-based Invesco fund kept up with the index while the physical funds
   lagged by 0.08% to 0.19% a year.
2. **Tracking error on a London price is mostly a clock problem.** A London close
   at 16:30 UK and the index close at 16:00 New York are four and a half hours
   apart, which alone puts the daily tracking error of every London line near 15%.
3. **The data had an error worth checking for.** Yahoo's IVV history skips the
   March 2016 dividend, which costs IVV 0.05% a year in the raw numbers.
4. **The momentum rotation does not beat equal weight.** It cuts the worst
   drawdown from 23% to 18% but earns a lower Sharpe ratio, 0.56 against 0.64 at
   10 bps of trading cost.

All numbers below are the output of `python scripts/run_study.py` (saved in
`results/study_output.md`).

---

## 1. Tracking difference and tracking error

Tracking difference (TD) is the annualised ETF return minus the annualised index
return over the whole period, so it is what the investor actually paid. Tracking
error (TE) is the annualised standard deviation of the period-by-period return
gaps, so it is how noisy that cost is.

```
TD = (P_etf,end / P_etf,start)^(1/years) − (I_end / I_start)^(1/years)
TE = std(r_etf − r_index) × √periods per year
```

| ETF | listing | structure | from | TD per year | TE monthly |
|---|---|---|---|---|---|
| VOO | New York | physical | 2015 | -0.03% | 0.26% |
| IVV | New York | physical | 2015 | -0.04% (after the data fix, -0.09% raw) | 0.32% |
| SPY | New York | physical, unit investment trust | 2015 | -0.11% | 0.29% |
| SPXS.L | London, USD | synthetic (swap) | 2015 | -0.00% | 3.38% |
| VUAA.L | London, USD | physical | 2019 | -0.08% | 4.19% |
| CSPX.L | London, USD | physical | 2015 | -0.17% | 3.39% |
| SPY5.L | London, USD | physical | 2015 | -0.19% | 3.40% |

**New York.** The three funds hold the same 500 stocks. SPY lags most of the
three. It is also the most expensive, and as a unit investment trust it holds the
dividends it receives in cash until it pays them out, where the other two can
reinvest them. Its huge liquidity is what traders pay for.

**London.** The benchmark here is the gross total return index, with dividends
reinvested before any tax. An Irish physical fund holding US shares pays 15%
withholding tax on the dividends it receives, so it starts every year behind that
index. A swap-based fund receives the index return from a bank counterparty, and
the usual explanation for its edge is that the swap is not hit by that withholding
tax. Against the gross index, the synthetic fund tracked flat while the physical
ones lagged, which is the pattern that explanation predicts. Swap funds carry
counterparty risk in exchange.

**Why the London TE is so high.** Every London line shows a daily TE near 15% and a
monthly TE near 3.4%, against below 1% and 0.3% in New York. The funds do not track
worse. Their price is taken four and a half hours before the index closes, so each
daily gap includes the index move in between. Monthly returns shrink the problem
without removing it, because each month still starts and ends on a misaligned
close. An issuer measures TE on the NAV, struck at the index close, which is the
right number. The same clock problem explains the calendar-year TD of the London
lines, which swings by up to 1% (`results/yearly_td.csv`), partly because London
closes at 12:30 on 31 December.

## 2. A data error, found by looking at the gaps

`large_gaps` lists every day where an ETF and the index differ by more than 0.40%.
On the New York funds nearly every such gap reverses within a few days (the
volatile weeks of March 2020, the half-day session of 3 July 2019). One does not.
On 23 March 2016, IVV's ex-dividend date, its adjusted price falls 0.55% against
the index and never recovers, and Yahoo's own dividend list for IVV has no entry
that quarter. The dividend is simply missing from the data. Excluding that day
moves IVV's TD from -0.09% to -0.04% a year, in line with VOO. The fix is listed explicitly in `scripts/run_study.py`, not automated, because
a gap that does not reverse can also be a real event.

## 3. Choosing between trackers of the same index

The score ranks each fund within its own market on three things that can be
measured from prices and volumes. The tracking difference (weight 0.5) is the cost,
the monthly TE (0.25) is the noise, and the median daily traded value over the last
250 sessions (0.25) is the liquidity. Each criterion becomes a percentile rank
between 0 and 1 before weighting, so no criterion wins through its units.

| market | rank | ETF | TD per year | TE monthly | median daily traded value | score |
|---|---|---|---|---|---|---|
| New York | 1 | VOO | -0.03% | 0.26% | $4,755M | 0.92 |
| New York | 2 | SPY | -0.11% | 0.29% | $41,587M | 0.58 |
| New York | 3 | IVV | -0.04% | 0.32% | $4,528M | 0.50 |
| London, since 2019 | 1 | SPXS.L | 0.08% | 3.77% | $21M | 0.81 |
| London, since 2019 | 2 | VUAA.L | -0.08% | 4.19% | $22M | 0.62 |
| London, since 2019 | 3 | SPY5.L | -0.11% | 3.77% | $5M | 0.56 |
| London, since 2019 | 4 | CSPX.L | -0.12% | 3.78% | $92M | 0.50 |

The weights are a choice, not a result. A long-term holder should put almost all
the weight on TD. A trader moving size should look at liquidity and spreads first,
and for London ETFs the exchange volume used here understates liquidity, because
much of their trading happens off exchange through brokers.

## 4. An ETF rotation net of costs

The universe is SPY (US equities), EFA (developed ex-US), EEM (emerging markets),
VNQ (US real estate), GLD (gold), TLT and IEF (long and intermediate Treasuries),
with SHY (1 to 3 year Treasuries) as cash. Each month end the strategy holds the three funds
with the best 12-1 momentum, equally weighted, and replaces any of them whose
momentum is below cash by cash.

```
momentum(t) = P(t − 1 month) / P(t − 12 months) − 1
cost(t)     = cost per unit traded × Σ |w_target(t) − w_drifted(t)|
```

Weights set at month end t use prices up to t only (a test shifts future prices
and checks the weights do not move). Costs are charged against the weights the
portfolio has drifted to since the last rebalance. Returns run from February 2016.

| portfolio | cost per unit traded | CAGR | vol | Sharpe over cash | max drawdown | one-way turnover per year |
|---|---|---|---|---|---|---|
| rotation | 0 bps | 7.93% | 11.56% | 0.60 | -17.70% | 2.1 |
| rotation | 10 bps | 7.48% | 11.56% | 0.56 | -17.77% | 2.1 |
| rotation | 25 bps | 6.79% | 11.56% | 0.50 | -17.86% | 2.1 |
| equal weight | 0 bps | 7.61% | 10.40% | 0.64 | -23.35% | 0.1 |
| equal weight | 10 bps | 7.57% | 10.40% | 0.64 | -23.37% | 0.1 |
| equal weight | 25 bps | 7.51% | 10.40% | 0.63 | -23.40% | 0.1 |

Before costs the rotation earns slightly more than equal weight, after 10 bps it
earns slightly less, and its Sharpe ratio is lower at every cost level. What it
buys is a smaller worst drawdown. By the end of March 2020 it held only gold and
Treasuries, and by September 2022 two thirds of it was in cash, while equal weight
kept its equity and long bond funds through both falls. Trading 2.1 times the portfolio a year one way, each
10 bps of cost takes about 0.4% a year off the return. One universe, one signal and
ten years are not enough to call it a strategy, and the result is reported as it
came out.

## Limitations

- Prices are exchange closes, not NAVs, and Yahoo data has errors (one found, others may remain).
- The London lines are compared with a New York close, so their TE overstates the real tracking error.
- No bid-ask spreads. Liquidity is exchange traded value only.
- The backtest charges a flat cost per unit traded and ignores taxes and fund-level capacity.

## Run it

```
python -m venv .venv
.venv\Scripts\activate        # source .venv/bin/activate on Linux or macOS
pip install -r requirements.txt
python scripts/run_study.py --refresh   # downloads the prices into data/, then prints every table
python -m pytest -q
```

## Layout

```
etf_analytics/
  data.py        Yahoo Finance download and CSV cache
  tracking.py    tracking difference, tracking error, gap check
  selection.py   percentile-rank score within a family of trackers
  backtest.py    12-1 momentum rotation and the cost-aware backtest engine
  metrics.py     CAGR, volatility, Sharpe, max drawdown
scripts/run_study.py
tests/test_etf_analytics.py
results/         the tables above as CSV, and the full printed output
```
