from datetime import datetime, timedelta, timezone
from decimal import Decimal

from services.paper_trading import (
    PaperBroker,
    RiskLimits,
    RiskManager,
    Side,
    TradeIntent,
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
