"""Daily prices and volumes from Yahoo Finance, cached to CSV.

Adjusted close is used as a total return price: for distributing funds Yahoo
adjusts it for dividends, for accumulating funds it equals the close. It is the
exchange price, not the NAV, which is what an issuer would use for tracking.
"""
from pathlib import Path

import pandas as pd
import yfinance as yf

CACHE = Path(__file__).resolve().parent.parent / "data"


def load(tickers: list[str], start: str, end: str, refresh: bool = False) -> dict[str, pd.DataFrame]:
    """Return {"adj_close": ..., "close": ..., "volume": ...}, one column per ticker."""
    CACHE.mkdir(exist_ok=True)
    files = {name: CACHE / f"{name}.csv" for name in ("adj_close", "close", "volume")}
    if not refresh and all(f.exists() for f in files.values()):
        frames = {name: pd.read_csv(f, index_col=0, parse_dates=True) for name, f in files.items()}
        if set(tickers) <= set(frames["adj_close"].columns):
            return {name: df[tickers] for name, df in frames.items()}
    raw = yf.download(tickers, start=start, end=end, auto_adjust=False, progress=False)
    frames = {"adj_close": raw["Adj Close"], "close": raw["Close"], "volume": raw["Volume"]}
    for name, df in frames.items():
        df.to_csv(files[name])
    return {name: df[tickers] for name, df in frames.items()}
