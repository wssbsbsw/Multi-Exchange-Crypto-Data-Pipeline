import time
from datetime import datetime, timezone
from typing import Iterable

import pandas as pd
import requests


def fetch_binance_klines(
    symbols,
    start_date,
    end_date,
    interval="1d",
    limit=1000,
    pause_s=0.2,
):
    """Fetch klines via Binance HTTP API into a DataFrame."""
    all_frames = []
    for symbol in symbols:
        start_ms = int(
            datetime.fromisoformat(start_date)
            .replace(tzinfo=timezone.utc)
            .timestamp()
            * 1000
        )
        end_ms = int(
            datetime.fromisoformat(end_date)
            .replace(tzinfo=timezone.utc)
            .timestamp()
            * 1000
        )
        while start_ms <= end_ms:
            params = {
                "symbol": symbol,
                "interval": interval,
                "startTime": start_ms,
                "endTime": end_ms,
                "limit": limit,
            }
            resp = requests.get(
                "https://api.binance.com/api/v3/klines",
                params=params,
                timeout=30,
            )
            resp.raise_for_status()
            rows = resp.json()
            if not rows:
                break
            df = pd.DataFrame(
                rows,
                columns=[
                    "open_time",
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume",
                    "close_time",
                    "quote_asset_volume",
                    "number_of_trades",
                    "taker_buy_base",
                    "taker_buy_quote",
                    "ignore",
                ],
            )
            df["symbol"] = symbol
            all_frames.append(df)
            last_open = int(rows[-1][0])
            start_ms = last_open + 1
            time.sleep(pause_s)
    if not all_frames:
        return pd.DataFrame()
    out = pd.concat(all_frames, ignore_index=True)
    out["open_time"] = pd.to_datetime(out["open_time"], unit="ms", utc=True)
    out["close_time"] = pd.to_datetime(out["close_time"], unit="ms", utc=True)
    return out.sort_values(["symbol", "open_time"]).reset_index(drop=True)


def yf_download_adjusted_open_high_low_close_prices(
    tickers: Iterable[str],
    start: str,
    end: str,
    session=None,
    forward_fill: bool = True,
):
    import yfinance as yf

    data = yf.download(list(tickers), start, end, session=session, auto_adjust=True)
    if forward_fill:
        data = data.ffill()
    return data["Open"].copy(), data["High"].copy(), data["Low"].copy(), data["Close"].copy()