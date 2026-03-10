from __future__ import annotations

from typing import Any

from clients.http import HttpClient


class OkxClient:
    def __init__(self, client: HttpClient) -> None:
        self.client = client

    def instruments(self, inst_type: str) -> dict[str, Any]:
        return self.client.get_json("/api/v5/public/instruments", params={"instType": inst_type})

    def funding_rate_history(
        self,
        inst_id: str,
        before: str | None = None,
        after: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"instId": inst_id, "limit": limit}
        if before is not None:
            params["before"] = before
        if after is not None:
            params["after"] = after
        return self.client.get_json("/api/v5/public/funding-rate-history", params=params)

    def history_index_candles(
        self,
        inst_id: str,
        bar: str,
        before: str | None = None,
        after: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"instId": inst_id, "bar": bar, "limit": limit}
        if before is not None:
            params["before"] = before
        if after is not None:
            params["after"] = after
        return self.client.get_json("/api/v5/market/history-index-candles", params=params)

    def history_candles(
        self,
        inst_id: str,
        bar: str,
        before: str | None = None,
        after: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"instId": inst_id, "bar": bar, "limit": limit}
        if before is not None:
            params["before"] = before
        if after is not None:
            params["after"] = after
        return self.client.get_json("/api/v5/market/history-candles", params=params)

    def history_mark_price_candles(
        self,
        inst_id: str,
        bar: str,
        before: str | None = None,
        after: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"instId": inst_id, "bar": bar, "limit": limit}
        if before is not None:
            params["before"] = before
        if after is not None:
            params["after"] = after
        return self.client.get_json("/api/v5/market/history-mark-price-candles", params=params)

    def open_interest_volume(
        self,
        ccy: str,
        period: str,
        begin_ms: int | None = None,
        end_ms: int | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"ccy": ccy, "period": period, "limit": limit}
        if begin_ms is not None:
            params["begin"] = begin_ms
        if end_ms is not None:
            params["end"] = end_ms
        return self.client.get_json("/api/v5/rubik/stat/contracts/open-interest-volume", params=params)

    def long_short_account_ratio(
        self,
        ccy: str,
        period: str,
        begin_ms: int | None = None,
        end_ms: int | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"ccy": ccy, "period": period, "limit": limit}
        if begin_ms is not None:
            params["begin"] = begin_ms
        if end_ms is not None:
            params["end"] = end_ms
        return self.client.get_json(
            "/api/v5/rubik/stat/contracts/long-short-account-ratio",
            params=params,
        )
