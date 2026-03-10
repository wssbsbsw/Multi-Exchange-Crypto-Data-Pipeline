from __future__ import annotations

from datetime import datetime
from typing import Any

from clients.http import HttpClient


class BinanceClient:
    def __init__(self, spot: HttpClient, usdm: HttpClient, coinm: HttpClient) -> None:
        self.spot = spot
        self.usdm = usdm
        self.coinm = coinm

    def _market_client(self, market_type: str) -> HttpClient:
        mapping = {
            "spot": self.spot,
            "usdm": self.usdm,
            "coinm": self.coinm,
        }
        if market_type not in mapping:
            raise ValueError(f"Unsupported Binance market_type: {market_type}")
        return mapping[market_type]

    def exchange_info(self, market_type: str) -> dict[str, Any]:
        client = self._market_client(market_type)
        if market_type == "spot":
            return client.get_json("/api/v3/exchangeInfo")
        if market_type == "usdm":
            return client.get_json("/fapi/v1/exchangeInfo")
        return client.get_json("/dapi/v1/exchangeInfo")

    def klines(
        self,
        market_type: str,
        symbol: str,
        interval: str,
        start_time_ms: int,
        end_time_ms: int,
        limit: int = 1000,
    ) -> list[list[Any]]:
        client = self._market_client(market_type)
        params = {
            "symbol": symbol,
            "interval": interval,
            "startTime": start_time_ms,
            "endTime": end_time_ms,
            "limit": limit,
        }
        if market_type == "spot":
            return client.get_json("/api/v3/klines", params=params)
        if market_type == "usdm":
            return client.get_json("/fapi/v1/klines", params=params)
        return client.get_json("/dapi/v1/klines", params=params)

    def index_price_klines(
        self,
        market_type: str,
        pair: str,
        interval: str,
        start_time_ms: int,
        end_time_ms: int,
        limit: int = 1000,
    ) -> list[list[Any]]:
        if market_type not in {"usdm", "coinm"}:
            raise ValueError("Index price klines only apply to futures")

        client = self._market_client(market_type)
        params = {
            "pair": pair,
            "interval": interval,
            "startTime": start_time_ms,
            "endTime": end_time_ms,
            "limit": limit,
        }
        endpoint = "/fapi/v1/indexPriceKlines" if market_type == "usdm" else "/dapi/v1/indexPriceKlines"
        return client.get_json(endpoint, params=params)

    def funding_rate_history(
        self,
        market_type: str,
        symbol: str,
        start_time_ms: int,
        end_time_ms: int,
        limit: int = 1000,
    ) -> list[dict[str, Any]]:
        if market_type not in {"usdm", "coinm"}:
            raise ValueError("Funding rate only applies to futures")

        client = self._market_client(market_type)
        params = {
            "symbol": symbol,
            "startTime": start_time_ms,
            "endTime": end_time_ms,
            "limit": limit,
        }
        endpoint = "/fapi/v1/fundingRate" if market_type == "usdm" else "/dapi/v1/fundingRate"
        return client.get_json(endpoint, params=params)

    def open_interest_statistics(
        self,
        market_type: str,
        symbol: str,
        pair: str | None,
        period: str,
        start_time_ms: int,
        end_time_ms: int,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        if market_type not in {"usdm", "coinm"}:
            raise ValueError("Open interest stats only apply to futures")

        client = self._market_client(market_type)
        if market_type == "coinm":
            params = {
                "pair": pair or symbol,
                "contractType": "PERPETUAL",
                "period": period,
                "startTime": start_time_ms,
                "endTime": end_time_ms,
                "limit": limit,
            }
        else:
            params = {
                "symbol": symbol,
                "period": period,
                "startTime": start_time_ms,
                "endTime": end_time_ms,
                "limit": limit,
            }
        return client.get_json("/futures/data/openInterestHist", params=params)

    def long_short_ratio(
        self,
        market_type: str,
        symbol: str,
        pair: str | None,
        period: str,
        start_time_ms: int,
        end_time_ms: int,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        if market_type not in {"usdm", "coinm"}:
            raise ValueError("Long short ratio only applies to futures")

        client = self._market_client(market_type)
        if market_type == "coinm":
            params = {
                "pair": pair or symbol,
                "contractType": "PERPETUAL",
                "period": period,
                "startTime": start_time_ms,
                "endTime": end_time_ms,
                "limit": limit,
            }
        else:
            params = {
                "symbol": symbol,
                "period": period,
                "startTime": start_time_ms,
                "endTime": end_time_ms,
                "limit": limit,
            }
        return client.get_json("/futures/data/globalLongShortAccountRatio", params=params)


class TimeWindowPaginator:
    def __init__(self, start: datetime, end: datetime) -> None:
        self.start = start
        self.end = end

    def to_millis(self) -> tuple[int, int]:
        return int(self.start.timestamp() * 1000), int(self.end.timestamp() * 1000)
