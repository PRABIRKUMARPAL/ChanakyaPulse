"""Provider-backed fundamental and earnings evidence for equity research."""
from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

STATEMENT_FIELDS = {
    "revenue": ("Total Revenue", "Operating Revenue", "Revenue"),
    "net_income": ("Net Income", "Net Income Common Stockholders"),
    "operating_cash_flow": (
        "Operating Cash Flow",
        "Cash Flow From Continuing Operating Activities",
    ),
    "total_assets": ("Total Assets",),
    "total_debt": ("Total Debt", "Long Term Debt And Capital Lease Obligation"),
    "stockholders_equity": ("Stockholders Equity", "Total Stockholder Equity"),
}


def _serialize(value: Any) -> Any:
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return None if pd.isna(value) else value.isoformat()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, (list, tuple, np.ndarray)):
        return [_serialize(item) for item in value]
    return value


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, (list, tuple, np.ndarray)):
        return any(_has_value(item) for item in value)
    if isinstance(value, dict):
        return any(_has_value(item) for item in value.values())
    missing = pd.isna(value)
    return not bool(missing) if isinstance(missing, (bool, np.bool_)) else True


class ResearchEvidenceProvider:
    """Fetch raw reported financial statements and earnings events from Yahoo Finance."""

    source = "Yahoo Finance via yfinance"

    async def fetch(self, symbol: str) -> dict[str, Any]:
        loop = asyncio.get_running_loop()
        try:
            return await loop.run_in_executor(None, self._fetch_sync, symbol)
        except Exception as exc:
            logger.warning("Research evidence retrieval failed for %s: %s", symbol, exc)
            fetched_at = datetime.now(timezone.utc).isoformat()
            error = f"{type(exc).__name__}: {exc}"
            return {
                "fundamentals": self._unavailable_domain(fetched_at, error),
                "earnings": self._unavailable_domain(fetched_at, error),
            }

    @classmethod
    def _unavailable_domain(cls, fetched_at: str, error: str | None = None) -> dict[str, Any]:
        result = {
            "status": "unavailable",
            "available": False,
            "source": cls.source,
            "retrieved_at": fetched_at,
        }
        if error:
            result["errors"] = [error]
        return result

    @classmethod
    def _fetch_sync(cls, symbol: str) -> dict[str, Any]:
        fetched_at = datetime.now(timezone.utc).isoformat()
        ticker = yf.Ticker(symbol)
        return {
            "fundamentals": cls._fundamentals(ticker, fetched_at),
            "earnings": cls._earnings(ticker, fetched_at),
        }

    @classmethod
    def _read_statement(
        cls, ticker: Any, quarterly_name: str, annual_name: str, errors: list[str]
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        statements = []
        for attribute in (quarterly_name, annual_name):
            try:
                statement = getattr(ticker, attribute)
                if isinstance(statement, pd.DataFrame):
                    statements.append(statement)
                else:
                    statements.append(pd.DataFrame())
            except Exception as exc:
                errors.append(f"{attribute}: {type(exc).__name__}: {exc}")
                statements.append(pd.DataFrame())
        return statements[0], statements[1]

    @classmethod
    def _fundamentals(cls, ticker: Any, fetched_at: str) -> dict[str, Any]:
        errors: list[str] = []
        statements = {
            "income": cls._read_statement(ticker, "quarterly_income_stmt", "income_stmt", errors),
            "balance_sheet": cls._read_statement(ticker, "quarterly_balance_sheet", "balance_sheet", errors),
            "cash_flow": cls._read_statement(ticker, "quarterly_cashflow", "cashflow", errors),
        }
        fields: dict[str, dict[str, Any]] = {}
        for field, labels in STATEMENT_FIELDS.items():
            statement_name = (
                "income" if field in {"revenue", "net_income"}
                else "cash_flow" if field == "operating_cash_flow"
                else "balance_sheet"
            )
            periods_by_end = {}
            for frame, frequency in zip(statements[statement_name], ("quarterly", "annual")):
                row_label = next(
                    (index for index in frame.index if str(index).strip().casefold() in {x.casefold() for x in labels}),
                    None,
                )
                if row_label is None:
                    continue
                for period_end, raw_value in frame.loc[row_label].items():
                    try:
                        if pd.isna(period_end):
                            continue
                        value = float(raw_value)
                        period = pd.Timestamp(period_end)
                    except (TypeError, ValueError):
                        continue
                    if pd.isna(period):
                        continue
                    if np.isfinite(value):
                        periods_by_end.setdefault(period.date().isoformat(), {
                            "period_end": _serialize(period),
                            "value": value,
                            "frequency": frequency,
                        })
            periods = list(periods_by_end.values())
            periods.sort(key=lambda item: item["period_end"], reverse=True)
            fields[field] = {
                "available": bool(periods),
                "periods": periods[:8],
                "source": cls.source,
            }

        available_count = sum(item["available"] for item in fields.values())
        status = "available" if available_count == len(fields) else "partial" if available_count else "unavailable"
        result = {
            "status": status,
            "available": available_count > 0,
            "source": cls.source,
            "retrieved_at": fetched_at,
            "fields": fields,
        }
        if errors:
            result["errors"] = errors
        return result

    @classmethod
    def _earnings(cls, ticker: Any, fetched_at: str) -> dict[str, Any]:
        errors: list[str] = []
        calendar: dict[str, Any] = {}
        try:
            raw_calendar = ticker.calendar
            if isinstance(raw_calendar, pd.DataFrame):
                calendar = {
                    str(column): values
                    for column in raw_calendar.columns
                    if _has_value(values := _serialize(raw_calendar[column].dropna().tolist()))
                }
            elif isinstance(raw_calendar, dict):
                calendar = {
                    str(key): serialized
                    for key, value in raw_calendar.items()
                    if _has_value(serialized := _serialize(value))
                }
        except Exception as exc:
            errors.append(f"calendar: {type(exc).__name__}: {exc}")

        results: list[dict[str, Any]] = []
        try:
            dates = ticker.earnings_dates
            if isinstance(dates, pd.DataFrame):
                for period_end, row in dates.head(8).iterrows():
                    event_date = pd.Timestamp(period_end)
                    if pd.isna(event_date):
                        continue
                    result = {"date": _serialize(event_date)}
                    for key, value in row.items():
                        if pd.notna(value):
                            result[str(key)] = _serialize(value)
                    results.append(result)
        except Exception as exc:
            errors.append(f"earnings_dates: {type(exc).__name__}: {exc}")

        available = bool(calendar or results)
        result = {
            "status": "available" if results else "partial" if calendar else "unavailable",
            "available": available,
            "source": cls.source,
            "retrieved_at": fetched_at,
            "calendar": calendar,
            "reported_results": results,
        }
        if errors:
            result["errors"] = errors
        return result
