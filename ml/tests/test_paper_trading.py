from datetime import datetime, timedelta, timezone
from decimal import Decimal

from services.paper_trading import (
    PaperBroker,
    Position,
    PaperAccount,
    RiskLimits,
    RiskManager,
    Side,
    TradeIntent,
    SQLitePaperLedger,
)


def limits():
    return RiskLimits(
        initial_capital=Decimal("500"),
        max_order_value=Decimal("200"),
        max_position_value=Decimal("300"),
        max_daily_loss=Decimal("25"),
        max_orders_per_day=3,
    )


def intent(side=Side.BUY, quantity=1, price="100", age_seconds=0):
    return TradeIntent(
        symbol="test",
        side=side,
        quantity=quantity,
        reference_price=Decimal(price),
        rationale="Test strategy signal",
        market_data_timestamp=datetime.now(timezone.utc) - timedelta(seconds=age_seconds),
    )


def test_paper_buy_reduces_cash_and_creates_position():
    broker = PaperBroker("500")
    risk = RiskManager(limits())
    trade = intent()
    decision = risk.evaluate(trade, broker.account)
    result = broker.execute(trade, decision)

    assert result["status"] == "filled_paper"
    assert broker.account.cash == Decimal("400.00")
    assert broker.account.positions["TEST"].quantity == 1


def test_risk_rejects_stale_market_data():
    broker = PaperBroker("500")
    decision = RiskManager(limits()).evaluate(intent(age_seconds=120), broker.account)
    assert not decision.approved
    assert "Market data is stale" in decision.reasons


def test_risk_rejects_order_above_limit():
    broker = PaperBroker("500")
    decision = RiskManager(limits()).evaluate(intent(quantity=3, price="100"), broker.account)
    assert not decision.approved
    assert "Order value exceeds configured limit" in decision.reasons


def test_risk_rejects_sell_without_holdings():
    broker = PaperBroker("500")
    decision = RiskManager(limits()).evaluate(intent(side=Side.SELL), broker.account)
    assert not decision.approved
    assert "Sell quantity exceeds available holdings" in decision.reasons


def test_kill_switch_blocks_trade():
    broker = PaperBroker("500")
    broker.account.kill_switch_enabled = True
    decision = RiskManager(limits()).evaluate(intent(), broker.account)
    assert not decision.approved
    assert "Kill switch is enabled" in decision.reasons


def test_paper_sell_updates_realized_pnl():
    broker = PaperBroker("500")
    risk = RiskManager(limits())
    buy = intent(price="100")
    broker.execute(buy, risk.evaluate(buy, broker.account))
    sell = intent(side=Side.SELL, price="110")
    result = broker.execute(sell, risk.evaluate(sell, broker.account))

    assert result["status"] == "filled_paper"
    assert broker.account.cash == Decimal("510.00")
    assert broker.account.realized_pnl_today == Decimal("10.00")
    assert "TEST" not in broker.account.positions


def test_paper_ledger_restores_account_after_restart(tmp_path):
    ledger = SQLitePaperLedger(tmp_path / "paper.sqlite3")
    broker = PaperBroker("500", ledger=ledger)
    risk = RiskManager(limits())
    trade = intent(price="100")
    broker.execute(trade, risk.evaluate(trade, broker.account), client_order_id="buy-001")

    restarted = PaperBroker("500", ledger=SQLitePaperLedger(tmp_path / "paper.sqlite3"))
    assert restarted.account.cash == Decimal("400.00")
    assert restarted.account.positions["TEST"].quantity == 1
    assert restarted.account.positions["TEST"].average_price == Decimal("100.00")


def test_paper_ledger_prevents_duplicate_order_execution(tmp_path):
    ledger = SQLitePaperLedger(tmp_path / "paper.sqlite3")
    broker = PaperBroker("500", ledger=ledger)
    risk = RiskManager(limits())
    trade = intent(price="100")
    decision = risk.evaluate(trade, broker.account)
    first = broker.execute(trade, decision, client_order_id="idempotent-1")
    second = broker.execute(trade, decision, client_order_id="idempotent-1")
    assert first == second
    assert broker.account.cash == Decimal("400.00")
    assert broker.account.positions["TEST"].quantity == 1


def test_paper_execution_applies_fee_and_slippage(tmp_path):
    broker = PaperBroker(
        "500", ledger=SQLitePaperLedger(tmp_path / "costs.sqlite3"),
        fee_rate="0.001", slippage_bps="10",
    )
    trade = intent(price="100")
    result = broker.execute(trade, RiskManager(limits()).evaluate(trade, broker.account))
    assert result["status"] == "filled_paper"
    assert result["fill_price"] == "100.10"
    assert result["fees"] == "0.10"
    assert broker.account.cash == Decimal("399.80")
    assert broker.account.positions["TEST"].average_price == Decimal("100.20")


def test_paper_execution_rejects_cash_shortfall_after_costs(tmp_path):
    broker = PaperBroker(
        "100", ledger=SQLitePaperLedger(tmp_path / "shortfall.sqlite3"),
        fee_rate="0.01", slippage_bps="10",
    )
    trade = intent(price="100")
    # An approved decision must not bypass execution-time cost-aware cash checks.
    result = broker.execute(trade, type("Decision", (), {"approved": True, "reasons": []})())
    assert result["status"] == "rejected"
    assert broker.account.cash == Decimal("100.00")


def test_risk_limits_reject_caps_above_initial_capital():
    import pytest
    with pytest.raises(ValueError):
        RiskLimits(
            initial_capital=Decimal("500"), max_order_value=Decimal("600"),
            max_position_value=Decimal("300"), max_daily_loss=Decimal("25"),
            max_orders_per_day=3,
        )


def test_paper_sell_deducts_fees_from_realized_pnl(tmp_path):
    broker = PaperBroker(
        "500", ledger=SQLitePaperLedger(tmp_path / "sell-fees.sqlite3"),
        fee_rate="0.01", slippage_bps="0",
    )
    risk = RiskManager(limits())
    buy = intent(price="100")
    broker.execute(buy, risk.evaluate(buy, broker.account))
    sell = intent(side=Side.SELL, price="110")
    result = broker.execute(sell, risk.evaluate(sell, broker.account))
    assert result["fees"] == "1.10"
    assert broker.account.cash == Decimal("507.90")
    assert broker.account.realized_pnl_today == Decimal("7.90")


def test_paper_broker_rejects_invalid_cost_assumptions():
    import pytest
    with pytest.raises(ValueError):
        PaperBroker("500", fee_rate="0.10")
    with pytest.raises(ValueError):
        PaperBroker("500", slippage_bps="501")


def test_paper_ledger_persists_kill_switch_state(tmp_path):
    ledger = SQLitePaperLedger(tmp_path / "kill-switch.sqlite3")
    broker = PaperBroker("500", ledger=ledger)
    broker.account.kill_switch_enabled = True
    ledger.save_account(broker.account)
    restored = PaperBroker("500", ledger=SQLitePaperLedger(tmp_path / "kill-switch.sqlite3"))
    assert restored.account.kill_switch_enabled is True


def test_durable_execution_without_client_id_still_writes_order_journal(tmp_path):
    ledger = SQLitePaperLedger(tmp_path / "automatic-id.sqlite3")
    broker = PaperBroker("500", ledger=ledger)
    trade = intent(price="100")
    result = broker.execute(trade, RiskManager(limits()).evaluate(trade, broker.account))
    assert result["status"] == "filled_paper"
    with ledger._connect() as db:
        rows = db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        snapshot = db.execute("SELECT payload FROM account_state WHERE id=1").fetchone()
    assert rows == 1
    assert snapshot is not None
    assert broker.account.cash == Decimal("400.00")


def test_atomic_ledger_does_not_overwrite_account_for_duplicate_id(tmp_path):
    ledger = SQLitePaperLedger(tmp_path / "atomic.sqlite3")
    broker = PaperBroker("500", ledger=ledger)
    trade = intent(price="100")
    decision = RiskManager(limits()).evaluate(trade, broker.account)
    first = broker.execute(trade, decision, client_order_id="same-id")
    before = ledger.load_account()
    assert ledger.commit_execution("same-id", {"status": "filled_paper", "symbol": "OTHER"}, PaperAccount(Decimal("1"))) is False
    after = ledger.load_account()
    assert first["status"] == "filled_paper"
    assert after.cash == before.cash
    assert after.positions == before.positions


def test_risk_daily_counters_reset_on_new_utc_date_and_survive_restart(tmp_path):
    from unittest.mock import patch

    ledger = SQLitePaperLedger(tmp_path / "trading-day.sqlite3")
    broker = PaperBroker("500", ledger=ledger)
    previous_day = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()
    broker.account.trading_date = previous_day
    broker.account.orders_today = 3
    broker.account.realized_pnl_today = Decimal("-10.00")
    ledger.save_account(broker.account)

    restarted = PaperBroker("500", ledger=SQLitePaperLedger(tmp_path / "trading-day.sqlite3"))
    fixed_now = datetime.now(timezone.utc).replace(hour=12, minute=0, second=0, microsecond=0)
    trade = TradeIntent(
        symbol="test", side=Side.BUY, quantity=1, reference_price=Decimal("100"),
        rationale="Daily rollover test", market_data_timestamp=fixed_now,
    )
    with patch("services.paper_trading.datetime") as clock:
        clock.now.return_value = fixed_now
        clock.now.side_effect = lambda tz=None: fixed_now if tz else fixed_now.replace(tzinfo=None)
        clock.strptime = datetime.strptime
        decision = RiskManager(limits()).evaluate(trade, restarted.account, now=fixed_now)
        result = restarted.execute(trade, decision)
    assert result["status"] == "filled_paper"
    assert restarted.account.orders_today == 1
    assert restarted.account.realized_pnl_today == Decimal("0.00")
    assert restarted.account.trading_date == fixed_now.date().isoformat()


def test_paper_broker_requires_risk_approval_even_when_called_directly():
    broker = PaperBroker("500")
    trade = intent(price="100")
    result = broker.execute(trade, type("Decision", (), {"approved": "yes", "reasons": []})())
    assert result["status"] == "rejected"
    assert broker.account.cash == Decimal("500.00")
    assert broker.account.positions == {}


def test_trading_day_store_is_idempotent(tmp_path):
    ledger = SQLitePaperLedger(tmp_path / "trading-day-store.sqlite3")
    account = PaperAccount(cash=Decimal("500.00"))
    first = ledger.ensure_trading_day(account, "2026-12-30")
    second = ledger.ensure_trading_day(PaperAccount(cash=Decimal("400.00")), "2026-12-30")
    assert first["created"] is True
    assert second["created"] is False
    assert second["opening_cash"] == "500.00"


def test_risk_blocks_trade_when_unrealized_daily_equity_loss_exceeds_limit():
    broker = PaperBroker("500")
    broker.account.cash = Decimal("400.00")
    broker.account.positions["TEST"] = Position(quantity=1, average_price=Decimal("100.00"))
    broker.account.trading_date = datetime.now(timezone.utc).date().isoformat()
    broker.account.day_opening_equity = Decimal("500.00")

    trade = intent(price="70")
    decision = RiskManager(limits()).evaluate(
        trade, broker.account, market_prices={"TEST": "70"}
    )

    assert not decision.approved
    assert "Daily equity loss limit reached" in decision.reasons


def test_risk_requires_marks_for_every_held_position_when_equity_guard_enabled():
    broker = PaperBroker("500")
    broker.account.positions["TEST"] = __import__(
        "services.paper_trading", fromlist=["Position"]
    ).Position(quantity=1, average_price=Decimal("100.00"))

    decision = RiskManager(limits()).evaluate(
        intent(), broker.account, market_prices={}
    )

    assert not decision.approved
    assert any("Missing market prices for held positions" in reason for reason in decision.reasons)


def test_daily_opening_equity_persists_across_paper_account_restart(tmp_path):
    ledger = SQLitePaperLedger(tmp_path / "equity-baseline.sqlite3")
    broker = PaperBroker("500", ledger=ledger)
    broker.account.day_opening_equity = Decimal("475.25")
    ledger.save_account(broker.account)

    restored = PaperBroker("500", ledger=SQLitePaperLedger(tmp_path / "equity-baseline.sqlite3"))
    assert restored.account.day_opening_equity == Decimal("475.25")



def test_ledger_reconciliation_verifies_latest_fill_against_account_snapshot(tmp_path):
    ledger = SQLitePaperLedger(tmp_path / "reconcile-ok.sqlite3")
    broker = PaperBroker("500", ledger=ledger)
    trade = intent(price="100")
    result = broker.execute(
        trade, RiskManager(limits()).evaluate(trade, broker.account),
        client_order_id="reconcile-buy-1",
    )

    reconciliation = ledger.reconcile_account()

    assert result["status"] == "filled_paper"
    assert reconciliation["status"] == "verified"
    assert reconciliation["client_order_id"] == "reconcile-buy-1"
    assert reconciliation["checks"] == ["cash", "positions"]


def test_ledger_reconciliation_detects_account_snapshot_mismatch(tmp_path):
    ledger = SQLitePaperLedger(tmp_path / "reconcile-mismatch.sqlite3")
    broker = PaperBroker("500", ledger=ledger)
    trade = intent(price="100")
    broker.execute(
        trade, RiskManager(limits()).evaluate(trade, broker.account),
        client_order_id="reconcile-buy-2",
    )
    broker.account.cash = Decimal("399.00")
    ledger.save_account(broker.account)

    reconciliation = ledger.reconcile_account()

    assert reconciliation["status"] == "mismatch"
    assert reconciliation["client_order_id"] == "reconcile-buy-2"
    assert reconciliation["expected"]["cash"] == "400.00"
    assert reconciliation["actual"]["cash"] == "399.00"


def test_ledger_reconciliation_does_not_claim_legacy_fills_are_verified(tmp_path):
    ledger = SQLitePaperLedger(tmp_path / "reconcile-legacy.sqlite3")
    account = PaperAccount(cash=Decimal("400.00"))
    account.positions["TEST"] = Position(quantity=1, average_price=Decimal("100.00"))
    ledger.save_account(account)
    ledger.record_order(
        "legacy-fill",
        {"status": "filled_paper", "symbol": "TEST", "side": "BUY", "quantity": 1},
    )

    reconciliation = ledger.reconcile_account()

    assert reconciliation["status"] == "legacy_unverifiable"
    assert reconciliation["client_order_id"] == "legacy-fill"
