from __future__ import annotations

from typing import Any

from clients.http import HttpClient


class GateClient:
    def __init__(self, client: HttpClient) -> None:
        self.client = client

    def products(self) -> list[dict[str, Any]]:
        return self.client.get_json("/api/v4/spot/currency_pairs")

    def candles(
        self,
        currency_pair: str,
        interval: str,
        from_epoch_s: int,
        to_epoch_s: int,
        limit: int = 1000,
    ) -> list[list[Any]]:
        return self.client.get_json(
            "/api/v4/spot/candlesticks",
            params={
                "currency_pair": currency_pair,
                "interval": interval,
                "from": from_epoch_s,
                "to": to_epoch_s,
                "limit": limit,
            },
        )

    def futures_contracts(self, settle: str = "usdt") -> list[dict[str, Any]]:
        return self.client.get_json(f"/api/v4/futures/{settle}/contracts")

    def futures_candlesticks(
        self,
        contract: str,
        interval: str,
        from_epoch_s: int,
        to_epoch_s: int,
        settle: str = "usdt",
    ) -> list[dict[str, Any]]:
        return self.client.get_json(
            f"/api/v4/futures/{settle}/candlesticks",
            params={
                "contract": contract,
                "interval": interval,
                "from": from_epoch_s,
                "to": to_epoch_s,
            },
        )

    def futures_funding_rate(
        self,
        contract: str,
        settle: str = "usdt",
        limit: int = 1000,
    ) -> list[dict[str, Any]]:
        return self.client.get_json(
            f"/api/v4/futures/{settle}/funding_rate",
            params={"contract": contract, "limit": limit},
        )

    def futures_contract_stats(
        self,
        contract: str,
        interval: str,
        from_epoch_s: int,
        to_epoch_s: int,
        settle: str = "usdt",
    ) -> list[dict[str, Any]]:
        return self.client.get_json(
            f"/api/v4/futures/{settle}/contract_stats",
            params={
                "contract": contract,
                "from": from_epoch_s,
                "to": to_epoch_s,
                "interval": interval,
            },
        )
