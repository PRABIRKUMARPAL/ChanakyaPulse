"""Autonomous paper-trading engine for ChanakyaPulse.

This module deliberately has no broker integration. It simulates decisions and fills
against supplied market/research inputs so the strategy can be tested before any
live-money capability is considered.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone, date
from typing import Any


@dataclass(frozen=True)
class TraderConfig:
    starting_cash: float = 500.0
    max_position_fraction: float = 0.20
    max_daily_trades: int = 2
    stop_loss_fraction: float = 0.03
    take_profit_fraction: float = 0.06
    max_annualized_volatility: float = 0.35
    minimum_research_score: float = 65.0
    minimum_order_value: float = 1.0


class AutonomousPaperTrader:
    """Small, deterministic, long-only paper trader with hard risk limits."""

    def __init__(self, config: TraderConfig | None = None):
        self.config = config or TraderConfig()
        if self.config.starting_cash <= 0:
            raise ValueError("starting_cash must be positive")
        self.cash = float(self.config.starting_cash)
        self.positions: dict[str, dict[str, float]] = {}
        self.trades: list[dict[str, Any]] = []
        self.kill_switch = False
        self.created_at = datetime.now(timezone.utc).isoformat()
        self._trade_day = date.today()
        self._daily_trade_count = 0

    def _roll_day(self) -> None:
        today = date.today()
        if today != self._trade_day:
            self._trade_day = today
            self._daily_trade_count = 0

    def _record(self, event: str, symbol: str, **details: Any) -> dict[str, Any]:
        item = {
            "event": event,
            "symbol": symbol,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **details,
        }
        self.trades.append(item)
        return item

    def set_kill_switch(self, enabled: bool) -> dict[str, Any]:
        self.kill_switch = bool(enabled)
        return {"kill_switch": self.kill_switch, "message": "Trading halted." if enabled else "Paper trading re-enabled."}

    def _close_position(self, symbol: str, price: float, reason: str) -> dict[str, Any]:
        position = self.positions.pop(symbol)
        quantity = position["quantity"]
        proceeds = quantity * price
        cost = quantity * position["entry_price"]
        self.cash += proceeds
        pnl = proceeds - cost
        self._daily_trade_count += 1
        return self._record(
            "SELL", symbol, quantity=quantity, price=price,
            entry_price=position["entry_price"], realized_pnl=round(pnl, 4),
            reason=reason, cash_after=round(self.cash, 4),
        )

    def evaluate(
        self,
        symbol: str,
        price: float,
        research: dict[str, Any],
    ) -> dict[str, Any]:
        """Evaluate one symbol and simulate at most one action."""
        self._roll_day()
        symbol = symbol.strip().upper()
        if not symbol:
            raise ValueError("symbol is required")
        price = float(price)
        if price <= 0:
            raise ValueError("price must be positive")

        if self.kill_switch:
            return {"action": "HOLD", "reason": "kill_switch_enabled", "symbol": symbol}

        position = self.positions.get(symbol)
        if position:
            stop = position["entry_price"] * (1 - self.config.stop_loss_fraction)
            target = position["entry_price"] * (1 + self.config.take_profit_fraction)
            if price <= stop:
                trade = self._close_position(symbol, price, "stop_loss")
                return {"action": "SELL", "reason": "stop_loss", "trade": trade}
            if price >= target:
                trade = self._close_position(symbol, price, "take_profit")
                return {"action": "SELL", "reason": "take_profit", "trade": trade}
            return {"action": "HOLD", "reason": "position_within_exit_limits", "symbol": symbol}

        if self._daily_trade_count >= self.config.max_daily_trades:
            return {"action": "HOLD", "reason": "daily_trade_limit", "symbol": symbol}

        direction = research.get("direction", {}).get("label")
        regime = research.get("market_regime", {}).get("label")
        score = research.get("research_score", {}).get("score")
        risk = research.get("portfolio_risk", {}).get("annualized_volatility")
        if not isinstance(score, (int, float)) or not isinstance(risk, (int, float)):
            return {"action": "HOLD", "reason": "required_research_or_risk_data_unavailable", "symbol": symbol}
        if direction != "bullish" or regime != "bull":
            return {"action": "HOLD", "reason": "trend_and_regime_not_both_bullish", "symbol": symbol}
        if score < self.config.minimum_research_score:
            return {"action": "HOLD", "reason": "research_score_below_threshold", "symbol": symbol}
        if risk > self.config.max_annualized_volatility:
            return {"action": "HOLD", "reason": "volatility_limit_exceeded", "symbol": symbol}

        allocation = min(self.cash, self.config.starting_cash * self.config.max_position_fraction)
        if allocation < self.config.minimum_order_value:
            return {"action": "HOLD", "reason": "insufficient_cash", "symbol": symbol}
        quantity = allocation / price
        if quantity <= 0:
            return {"action": "HOLD", "reason": "invalid_order_quantity", "symbol": symbol}

        self.cash -= allocation
        self.positions[symbol] = {
            "quantity": quantity,
            "entry_price": price,
            "cost_basis": allocation,
            "opened_at": datetime.now(timezone.utc).isoformat(),
        }
        self._daily_trade_count += 1
        trade = self._record(
            "BUY", symbol, quantity=quantity, price=price,
            notional=round(allocation, 4), cash_after=round(self.cash, 4),
            reason="bullish_trend_regime_score_and_risk_filters_passed",
        )
        return {"action": "BUY", "reason": trade["reason"], "trade": trade}

    def snapshot(self, prices: dict[str, float] | None = None) -> dict[str, Any]:
        prices = prices or {}
        positions = []
        market_value = 0.0
        for symbol, position in self.positions.items():
            mark = float(prices.get(symbol, position["entry_price"]))
            value = position["quantity"] * mark
            market_value += value
            positions.append({
                "symbol": symbol,
                **position,
                "mark_price": mark,
                "market_value": round(value, 4),
                "unrealized_pnl": round(value - position["cost_basis"], 4),
            })
        equity = self.cash + market_value
        return {
            "mode": "paper_autonomous",
            "live_trading_enabled": False,
            "starting_cash": self.config.starting_cash,
            "cash": round(self.cash, 4),
            "market_value": round(market_value, 4),
            "equity": round(equity, 4),
            "total_pnl": round(equity - self.config.starting_cash, 4),
            "return_fraction": (equity / self.config.starting_cash) - 1,
            "positions": positions,
            "trade_count": len(self.trades),
            "daily_trade_count": self._daily_trade_count,
            "kill_switch": self.kill_switch,
            "created_at": self.created_at,
            "recent_trades": self.trades[-20:],
        }
