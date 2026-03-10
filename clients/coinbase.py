from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Any

from clients.http import HttpClient


@dataclass(frozen=True)
class CoinbaseDerivativesAuth:
    api_key: str
    passphrase: str
    secret: str


class CoinbaseClient:
    def __init__(
        self,
        client: HttpClient,
        derivatives_client: HttpClient | None = None,
        derivatives_auth: CoinbaseDerivativesAuth | None = None,
    ) -> None:
        self.client = client
        self.derivatives_client = derivatives_client
        self.derivatives_auth = derivatives_auth

    @property
    def derivatives_enabled(self) -> bool:
        return self.derivatives_client is not None and self.derivatives_auth is not None

    def _require_derivatives(self) -> tuple[HttpClient, CoinbaseDerivativesAuth]:
        if self.derivatives_client is None or self.derivatives_auth is None:
            raise ValueError("Coinbase derivatives client is not configured")
        return self.derivatives_client, self.derivatives_auth

    def _build_derivatives_headers(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        timestamp: str | None = None,
    ) -> dict[str, str]:
        _, auth = self._require_derivatives()
        ts = timestamp or str(int(time.time()))
        body_text = ""
        if body:
            body_text = json.dumps(body, separators=(",", ":"))

        message = f"{ts}{method.upper()}{path}{body_text}"
        hmac_key = base64.b64decode(auth.secret)
        signature = hmac.new(
            hmac_key,
            message.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).digest()
        signature_b64 = base64.b64encode(signature).decode("utf-8")
        return {
            "CB-ACCESS-KEY": auth.api_key,
            "CB-ACCESS-PASSPHRASE": auth.passphrase,
            "CB-ACCESS-SIGN": signature_b64,
            "CB-ACCESS-TIMESTAMP": ts,
        }

    def products(self) -> list[dict[str, Any]]:
        return self.client.get_json("/products")

    def candles(
        self,
        product_id: str,
        granularity_seconds: int,
        start_iso: str,
        end_iso: str,
    ) -> list[list[Any]]:
        return self.client.get_json(
            f"/products/{product_id}/candles",
            params={
                "granularity": granularity_seconds,
                "start": start_iso,
                "end": end_iso,
            },
        )

    def derivatives_instruments(
        self,
        symbols: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        client, _ = self._require_derivatives()
        body = {"symbols": symbols} if symbols else None
        return client.post_json(
            "/rest/instruments",
            json_body=body,
            headers=self._build_derivatives_headers("POST", "/rest/instruments", body),
        )

    def funding_rate_history(
        self,
        symbol: str,
        trading_session_date: str | None = None,
    ) -> list[dict[str, Any]]:
        client, _ = self._require_derivatives()
        params: dict[str, Any] = {"symbol": symbol}
        if trading_session_date is not None:
            params["trading_session_date"] = trading_session_date
        return client.get_json(
            "/rest/funding-rate",
            params=params,
            headers=self._build_derivatives_headers("GET", "/rest/funding-rate"),
        )
