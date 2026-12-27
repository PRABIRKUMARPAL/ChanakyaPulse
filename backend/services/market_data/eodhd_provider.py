"""Small, testable EODHD REST client for normalized daily market data.

The API token is read only from EODHD_API_KEY. Never log request URLs or
query parameters because EODHD authenticates with a query-string token.
"""
from __future__ import annotations

import os
from typing import Any, Optional

import requests


class EODHDError(RuntimeError):
    """Raised when EODHD cannot provide a usable response."""


class EODHDProvider:
    BASE_URL = "https://eodhd.com/api"

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        session: Optional[requests.Session] = None,
        timeout: tuple[float, float] = (5, 20),
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("EODHD_API_KEY", "")).strip()
        self.base_url = (base_url or os.getenv("EODHD_BASE_URL") or self.BASE_URL).rstrip("/")
        self.session = session or requests.Session()
        self.timeout = timeout

    def _get(self, path: str, params: Optional[dict[str, Any]] = None) -> Any:
        if not self.api_key:
            raise EODHDError("EODHD_API_KEY is not configured")
        query = dict(params or {})
        query.update({"api_token": self.api_key, "fmt": "json"})
        error_message = None
        payload = None
        try:
            response = self.session.get(
                f"{self.base_url}/{path.lstrip('/')}",
                params=query,
                timeout=self.timeout,
                headers={"User-Agent": "ChanakyaPulse/1.0"},
            )
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            # Store only a sanitized message. Raise after leaving the except
            # block so the original exception (which may contain the API token
            # in its URL) is not retained as exception context.
            if status in (401, 403):
                error_message = "EODHD authentication or subscription access failed"
            elif status == 404:
                error_message = "EODHD resource was not found; verify the ticker and exchange"
            else:
                error_message = "EODHD request failed; check network and provider status"
        except ValueError:
            error_message = "EODHD returned invalid JSON"

        if error_message:
            raise EODHDError(error_message)

        if isinstance(payload, dict) and payload.get("error"):
            raise EODHDError(f"EODHD API error: {payload['error']}")
        return payload

    def get_eod(
        self,
        symbol: str,
        *,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        period: str = "d",
    ) -> list[dict[str, Any]]:
        """Return normalized OHLCV rows for an explicit EODHD ticker."""
        ticker = symbol.strip().upper()
        if not ticker:
            raise ValueError("A stock symbol is required")
        if period not in {"d", "w", "m"}:
            raise ValueError("period must be one of: d, w, m")
        params: dict[str, Any] = {"period": period}
        if date_from:
            params["from"] = date_from
        if date_to:
            params["to"] = date_to

        payload = self._get(f"eod/{ticker}", params)
        if not isinstance(payload, list):
            raise EODHDError(f"EODHD returned an unexpected payload for {ticker}")

        rows: list[dict[str, Any]] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            try:
                row = {
                    "date": str(item["date"]),
                    "open": float(item["open"]),
                    "high": float(item["high"]),
                    "low": float(item["low"]),
                    "close": float(item["close"]),
                    "adjusted_close": float(item.get("adjusted_close", item["close"])),
                    "volume": int(item.get("volume") or 0),
                    "symbol": ticker,
                    "data_source": "eodhd",
                }
            except (KeyError, TypeError, ValueError):
                continue
            rows.append(row)
        rows.sort(key=lambda row: row["date"])
        return rows

    def search_symbols(self, query: str) -> list[dict[str, Any]]:
        term = query.strip()
        if not term:
            raise ValueError("A search query is required")
        payload = self._get(f"search/{requests.utils.quote(term, safe='')}")
        if not isinstance(payload, list):
            raise EODHDError("EODHD returned an unexpected symbol-search payload")
        return payload

    def list_exchanges(self) -> list[dict[str, Any]]:
        payload = self._get("exchanges-list")
        if not isinstance(payload, list):
            raise EODHDError("EODHD returned an unexpected exchanges payload")
        return payload
