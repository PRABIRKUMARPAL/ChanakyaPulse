"""Deterministic risk gate and durable paper-only execution for ChanakyaPulse."""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
from pathlib import Path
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
        if not isinstance(self.side, Side):
            raise ValueError("side must be a Side enum")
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
        if self.max_order_value > self.initial_capital:
            raise ValueError("max_order_value cannot exceed initial_capital")
        if self.max_position_value > self.initial_capital:
            raise ValueError("max_position_value cannot exceed initial_capital")
        if self.max_daily_loss > self.initial_capital:
            raise ValueError("max_daily_loss cannot exceed initial_capital")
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
    trading_date: str = ""
    day_opening_equity: Decimal | None = None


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
        market_prices: Dict[str, Decimal | int | float | str] | None = None,
    ) -> RiskDecision:
        reasons: List[str] = []
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        current_trading_date = current.astimezone(timezone.utc).date().isoformat()
        if account.trading_date != current_trading_date:
            account.trading_date = current_trading_date
            account.orders_today = 0
            account.realized_pnl_today = Decimal("0.00")
            account.day_opening_equity = None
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
        if market_prices is not None:
            normalized_prices: Dict[str, Decimal] = {}
            for symbol, price in market_prices.items():
                try:
                    mark = money(price)
                except ValueError:
                    reasons.append(f"Invalid market price for {symbol}")
                    continue
                if mark <= 0:
                    reasons.append(f"Invalid market price for {symbol}")
                    continue
                normalized_prices[symbol.strip().upper()] = mark
            missing_marks = sorted(set(account.positions) - set(normalized_prices))
            if missing_marks:
                reasons.append("Missing market prices for held positions: " + ", ".join(missing_marks))
            else:
                equity = money(account.cash + sum(
                    (Decimal(position.quantity) * normalized_prices[symbol] for symbol, position in account.positions.items()),
                    Decimal("0"),
                ))
                if account.day_opening_equity is None:
                    account.day_opening_equity = equity
                daily_equity_pnl = money(equity - account.day_opening_equity)
                if daily_equity_pnl <= -self.limits.max_daily_loss and "Daily loss limit reached" not in reasons:
                    reasons.append("Daily equity loss limit reached")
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


class SQLitePaperLedger:
    """SQLite-backed account snapshot and idempotent order journal."""
    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS account_state (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS orders (client_order_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS trading_days (trading_date TEXT PRIMARY KEY, opening_equity TEXT NOT NULL, opening_cash TEXT NOT NULL, max_equity TEXT NOT NULL DEFAULT '0')")
            columns = {row[1] for row in db.execute("PRAGMA table_info(trading_days)").fetchall()}
            if "max_equity" not in columns:
                db.execute("ALTER TABLE trading_days ADD COLUMN max_equity TEXT NOT NULL DEFAULT '0'")
            columns = {row[1] for row in db.execute("PRAGMA table_info(trading_days)").fetchall()}
            if "max_equity" not in columns:
                db.execute("ALTER TABLE trading_days ADD COLUMN max_equity TEXT NOT NULL DEFAULT '0'")

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        return db

    @staticmethod
    def _account_payload(account: PaperAccount) -> str:
        return json.dumps({
            "cash": str(account.cash),
            "positions": {key: {"quantity": value.quantity, "average_price": str(value.average_price)} for key, value in account.positions.items()},
            "orders_today": account.orders_today,
            "realized_pnl_today": str(account.realized_pnl_today),
            "kill_switch_enabled": account.kill_switch_enabled,
            "trading_date": account.trading_date,
            "day_opening_equity": str(account.day_opening_equity) if account.day_opening_equity is not None else None,
        }, separators=(",", ":"))

    def save_account(self, account: PaperAccount) -> None:
        payload = self._account_payload(account)
        with self._connect() as db:
            db.execute("INSERT INTO account_state(id,payload) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload", (payload,))

    def load_account(self) -> PaperAccount | None:
        with self._connect() as db:
            row = db.execute("SELECT payload FROM account_state WHERE id=1").fetchone()
        if row is None:
            return None
        data = json.loads(row[0])
        return PaperAccount(
            cash=money(data["cash"]),
            positions={key: Position(int(value["quantity"]), money(value["average_price"])) for key, value in data["positions"].items()},
            orders_today=int(data["orders_today"]),
            realized_pnl_today=money(data["realized_pnl_today"]),
            kill_switch_enabled=bool(data["kill_switch_enabled"]),
            trading_date=data.get("trading_date", ""),
            day_opening_equity=money(data["day_opening_equity"]) if data.get("day_opening_equity") is not None else None,
        )

    def ensure_trading_day(self, account: PaperAccount, trading_date: str, opening_equity: Decimal | None = None) -> dict:
        """Persist opening account equity/cash once for each exchange trading date."""
        with self._connect() as db:
            row = db.execute(
                "SELECT opening_equity, opening_cash FROM trading_days WHERE trading_date=?",
                (trading_date,),
            ).fetchone()
            if row is None:
                db.execute(
                    "INSERT INTO trading_days(trading_date,opening_equity,opening_cash,max_equity) VALUES(?,?,?,?)",
                    (trading_date, str(opening_equity if opening_equity is not None else account.cash), str(account.cash), str(opening_equity if opening_equity is not None else account.cash)),
                )
                return {"trading_date": trading_date, "opening_equity": str(opening_equity if opening_equity is not None else account.cash), "opening_cash": str(account.cash), "created": True}
            return {"trading_date": trading_date, "opening_equity": row[0], "opening_cash": row[1], "created": False}

    def orders_for_date(self, trading_date: str) -> list[dict]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT payload FROM orders WHERE substr(created_at,1,10)=? ORDER BY created_at",
                (trading_date,),
            ).fetchall()
        return [json.loads(row[0]) for row in rows]

    def get_order(self, client_order_id: str) -> dict | None:
        with self._connect() as db:
            row = db.execute("SELECT payload FROM orders WHERE client_order_id=?", (client_order_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def reconcile_account(self) -> dict:
        """Compare the durable account snapshot with the latest verifiable fill.

        Historical journal rows written before account_after was introduced are
        reported as unverifiable; they are never treated as reconciled.
        """
        account = self.load_account()
        if account is None:
            return {"status": "account_missing", "reason": "No durable account snapshot exists"}

        with self._connect() as db:
            rows = db.execute(
                "SELECT client_order_id, payload FROM orders ORDER BY created_at DESC"
            ).fetchall()

        latest_fill = None
        for client_order_id, payload in rows:
            record = json.loads(payload)
            if record.get("status") == "filled_paper":
                latest_fill = (client_order_id, record)
                break

        if latest_fill is None:
            return {"status": "no_filled_orders", "reason": "No filled paper orders exist"}

        client_order_id, record = latest_fill
        expected = record.get("account_after")
        if not isinstance(expected, dict):
            return {
                "status": "legacy_unverifiable",
                "client_order_id": client_order_id,
                "reason": "The latest filled order predates post-execution snapshots",
            }

        actual = {
            "cash": str(account.cash),
            "positions": {
                symbol: {"quantity": position.quantity, "average_price": str(position.average_price)}
                for symbol, position in sorted(account.positions.items())
            },
        }
        expected_positions = {
            symbol: {"quantity": int(position["quantity"]), "average_price": str(position["average_price"])}
            for symbol, position in sorted(expected.get("positions", {}).items())
        }
        normalized_expected = {"cash": str(expected.get("cash")), "positions": expected_positions}
        if actual != normalized_expected:
            return {
                "status": "mismatch",
                "client_order_id": client_order_id,
                "expected": normalized_expected,
                "actual": actual,
            }
        return {"status": "verified", "client_order_id": client_order_id, "checks": ["cash", "positions"]}

    def record_order(self, client_order_id: str, record: dict) -> bool:
        with self._connect() as db:
            cursor = db.execute(
                "INSERT OR IGNORE INTO orders(client_order_id,payload,created_at) VALUES(?,?,?)",
                (client_order_id, json.dumps(record, separators=(",", ":")), datetime.now(timezone.utc).isoformat()),
            )
            return cursor.rowcount == 1

    def commit_execution(self, client_order_id: str | None, record: dict, account: PaperAccount) -> bool:
        """Atomically persist an order journal row and resulting account snapshot."""
        payload = self._account_payload(account)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if client_order_id:
                cursor = db.execute(
                    "INSERT OR IGNORE INTO orders(client_order_id,payload,created_at) VALUES(?,?,?)",
                    (client_order_id, json.dumps(record, separators=(",", ":")), datetime.now(timezone.utc).isoformat()),
                )
                if cursor.rowcount != 1:
                    db.rollback()
                    return False
            db.execute(
                "INSERT INTO account_state(id,payload) VALUES(1,?) "
                "ON CONFLICT(id) DO UPDATE SET payload=excluded.payload", (payload,)
            )
            db.commit()
            return True


class PaperBroker:
    """Paper-only broker with optional durable ledger and configurable costs."""
    def __init__(self, initial_capital: Decimal | int | float | str, ledger: SQLitePaperLedger | None = None,
                 fee_rate: Decimal | str = Decimal("0"), slippage_bps: Decimal | str = Decimal("0")):
        self.ledger = ledger
        self.fee_rate = Decimal(str(fee_rate))
        self.slippage_bps = Decimal(str(slippage_bps))
        if not self.fee_rate.is_finite() or not Decimal("0") <= self.fee_rate <= Decimal("0.05"):
            raise ValueError("fee_rate must be between 0 and 0.05")
        if not self.slippage_bps.is_finite() or not Decimal("0") <= self.slippage_bps <= Decimal("500"):
            raise ValueError("slippage_bps must be between 0 and 500")
        restored = ledger.load_account() if ledger else None
        self.account = restored or PaperAccount(cash=money(initial_capital))
        if self.account.cash < 0 or (restored is None and self.account.cash <= 0):
            raise ValueError("initial_capital must be positive")
        self.order_log: List[dict] = []
        self._execution_lock = threading.RLock()

    def execute(self, intent: TradeIntent, decision: RiskDecision, client_order_id: str | None = None) -> dict:
        with self._execution_lock:
            return self._execute_locked(intent, decision, client_order_id)

    def _execute_locked(self, intent: TradeIntent, decision: RiskDecision, client_order_id: str | None = None) -> dict:
        today = datetime.now(timezone.utc).date().isoformat()
        if self.account.trading_date != today:
            # Re-evaluate at execution time: risk approval may have been created
            # before the UTC session boundary.
            self.account.trading_date = today
            self.account.orders_today = 0
            self.account.realized_pnl_today = Decimal("0.00")
        if self.ledger:
            # Persist the same effective date used by execution, without allowing
            # the daily opening snapshot to be overwritten.
            self.ledger.ensure_trading_day(self.account, today)
            self.ledger.save_account(self.account)
        if self.ledger and client_order_id is None:
            client_order_id = str(uuid.uuid4())
        if client_order_id and self.ledger:
            existing = self.ledger.get_order(client_order_id)
            if existing is not None:
                return existing
        if not decision.approved:
            record = {"status": "rejected", "symbol": intent.symbol, "side": intent.side.value,
                      "quantity": intent.quantity, "reasons": list(decision.reasons)}
            self.order_log.append(record)
            if client_order_id and self.ledger:
                self.ledger.record_order(client_order_id, record)
            return record

        if decision.approved is not True:
            return {"status": "rejected", "symbol": intent.symbol, "side": intent.side.value,
                    "quantity": intent.quantity, "reasons": ["A valid approved risk decision is required"]}
        slip = self.slippage_bps / Decimal("10000")
        direction = Decimal("1") + slip if intent.side == Side.BUY else Decimal("1") - slip
        fill_price = money(intent.reference_price * direction)
        gross_value = money(fill_price * intent.quantity)
        fees = money(gross_value * self.fee_rate)
        position = self.account.positions.get(intent.symbol, Position())
        if intent.side == Side.BUY and gross_value + fees > self.account.cash:
            record = {"status": "rejected", "symbol": intent.symbol, "side": intent.side.value,
                      "quantity": intent.quantity, "reasons": ["Insufficient cash after fees and slippage"]}
            self.order_log.append(record)
            if client_order_id and self.ledger:
                self.ledger.record_order(client_order_id, record)
            return record

        if intent.side == Side.BUY:
            total_cost = position.average_price * position.quantity + gross_value + fees
            new_quantity = position.quantity + intent.quantity
            position.average_price = money(total_cost / new_quantity)
            position.quantity = new_quantity
            self.account.positions[intent.symbol] = position
            self.account.cash = money(self.account.cash - gross_value - fees)
        else:
            proceeds = money(gross_value - fees)
            cost_basis = money(position.average_price * intent.quantity)
            position.quantity -= intent.quantity
            self.account.cash = money(self.account.cash + proceeds)
            self.account.realized_pnl_today = money(self.account.realized_pnl_today + proceeds - cost_basis)
            if position.quantity == 0:
                self.account.positions.pop(intent.symbol, None)

        self.account.orders_today += 1
        record = {
            "status": "filled_paper", "symbol": intent.symbol, "side": intent.side.value,
            "quantity": intent.quantity, "reference_price": str(intent.reference_price),
            "fill_price": str(fill_price), "gross_value": str(gross_value),
            "fees": str(fees), "slippage_bps": str(self.slippage_bps),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "account_after": {
                "cash": str(self.account.cash),
                "positions": {
                    symbol: {"quantity": held.quantity, "average_price": str(held.average_price)}
                    for symbol, held in sorted(self.account.positions.items())
                },
            },
            "note": "Simulated paper fill; fee and slippage assumptions are configurable, not broker quotes.",
        }
        self.order_log.append(record)
        if self.ledger:
            if not self.ledger.commit_execution(client_order_id, record, self.account):
                existing = self.ledger.get_order(client_order_id) if client_order_id else None
                return existing or {"status": "rejected", "reasons": ["Duplicate order id"]}
        return record
