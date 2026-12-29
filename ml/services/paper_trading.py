"""Deterministic risk gate and paper-only execution for ChanakyaPulse AI Trader.

This module cannot place real broker orders. Live execution must be implemented
as a separate reviewed adapter after paper-trading and safety gates are met.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Dict, List


def money(value: Decimal | int | float | str) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Invalid monetary value") from exc
    if not amount.is_finite():
        raise ValueError("Monetary values must be finite")
    return amount.quantize(Decimal("0.01"))


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


@dataclass(frozen=True)
class TradeIntent:
    symbol: str
    side: Side
    quantity: int
    reference_price: Decimal
    rationale: str
    market_data_timestamp: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "symbol", self.symbol.strip().upper())
        object.__setattr__(self, "reference_price", money(self.reference_price))
        if not self.symbol:
            raise ValueError("symbol is required")
        if self.quantity <= 0:
            raise ValueError("quantity must be positive")
        if self.reference_price <= 0:
            raise ValueError("reference_price must be positive")
        if not self.rationale.strip():
            raise ValueError("rationale is required")
        if self.market_data_timestamp.tzinfo is None:
            raise ValueError("market_data_timestamp must be timezone-aware")


@dataclass(frozen=True)
class RiskLimits:
    initial_capital: Decimal
    max_order_value: Decimal
    max_position_value: Decimal
    max_daily_loss: Decimal
    max_orders_per_day: int
    max_market_data_age_seconds: int = 60

    def __post_init__(self) -> None:
        for name in ("initial_capital", "max_order_value", "max_position_value", "max_daily_loss"):
            value = money(getattr(self, name))
            object.__setattr__(self, name, value)
            if value <= 0:
                raise ValueError(f"{name} must be positive")
        if self.max_orders_per_day < 1:
            raise ValueError("max_orders_per_day must be at least 1")
        if self.max_market_data_age_seconds < 1:
            raise ValueError("max_market_data_age_seconds must be positive")


@dataclass
class Position:
    quantity: int = 0
    average_price: Decimal = Decimal("0.00")


@dataclass
class PaperAccount:
    cash: Decimal
    positions: Dict[str, Position] = field(default_factory=dict)
    orders_today: int = 0
    realized_pnl_today: Decimal = Decimal("0.00")
    kill_switch_enabled: bool = False


@dataclass(frozen=True)
class RiskDecision:
    approved: bool
    reasons: List[str]


class RiskManager:
    def __init__(self, limits: RiskLimits):
        self.limits = limits

    def evaluate(
        self,
        intent: TradeIntent,
        account: PaperAccount,
        *,
        now: datetime | None = None,
    ) -> RiskDecision:
        reasons: List[str] = []
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        if account.kill_switch_enabled:
            reasons.append("Kill switch is enabled")

        age = (current - intent.market_data_timestamp).total_seconds()
        if age < -5:
            reasons.append("Market-data timestamp is in the future")
        elif age > self.limits.max_market_data_age_seconds:
            reasons.append("Market data is stale")

        order_value = money(intent.reference_price * intent.quantity)
        if order_value > self.limits.max_order_value:
            reasons.append("Order value exceeds configured limit")
        if account.orders_today >= self.limits.max_orders_per_day:
            reasons.append("Daily order limit reached")
        if account.realized_pnl_today <= -self.limits.max_daily_loss:
            reasons.append("Daily loss limit reached")

        position = account.positions.get(intent.symbol, Position())
        current_position_value = money(position.quantity * intent.reference_price)
        if intent.side == Side.BUY:
            if order_value > account.cash:
                reasons.append("Insufficient paper cash")
            if current_position_value + order_value > self.limits.max_position_value:
                reasons.append("Position value would exceed configured limit")
        elif intent.side == Side.SELL:
            if intent.quantity > position.quantity:
                reasons.append("Sell quantity exceeds available holdings")
        else:
            reasons.append("Unsupported order side")

        return RiskDecision(approved=not reasons, reasons=reasons)


class PaperBroker:
    """In-memory paper broker. Fills at reference price; costs/slippage not modeled."""

    def __init__(self, initial_capital: Decimal | int | float | str):
        self.account = PaperAccount(cash=money(initial_capital))
        if self.account.cash <= 0:
            raise ValueError("initial_capital must be positive")
        self.order_log: List[dict] = []

    def execute(self, intent: TradeIntent, decision: RiskDecision) -> dict:
        if not decision.approved:
            record = {
                "status": "rejected",
                "symbol": intent.symbol,
                "side": intent.side.value,
                "quantity": intent.quantity,
                "reasons": list(decision.reasons),
            }
            self.order_log.append(record)
            return record

        value = money(intent.reference_price * intent.quantity)
        position = self.account.positions.setdefault(intent.symbol, Position())
        if intent.side == Side.BUY:
            new_quantity = position.quantity + intent.quantity
            total_cost = position.average_price * position.quantity + value
            position.average_price = money(total_cost / new_quantity)
            position.quantity = new_quantity
            self.account.cash = money(self.account.cash - value)
        else:
            proceeds = value
            cost_basis = money(position.average_price * intent.quantity)
            position.quantity -= intent.quantity
            self.account.cash = money(self.account.cash + proceeds)
            self.account.realized_pnl_today = money(
                self.account.realized_pnl_today + proceeds - cost_basis
            )
            if position.quantity == 0:
                self.account.positions.pop(intent.symbol, None)

        self.account.orders_today += 1
        record = {
            "status": "filled_paper",
            "symbol": intent.symbol,
            "side": intent.side.value,
            "quantity": intent.quantity,
            "fill_price": str(intent.reference_price),
            "gross_value": str(value),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "note": "Paper fill at reference price; fees, taxes and slippage are not modeled.",
        }
        self.order_log.append(record)
        return record
