import pytest

from services.autonomous_trader import AutonomousPaperTrader, TraderConfig


def bullish_research(score=75, risk=0.20):
    return {
        "direction": {"label": "bullish"},
        "market_regime": {"label": "bull"},
        "research_score": {"score": score},
        "portfolio_risk": {"annualized_volatility": risk},
    }


def test_paper_trader_starts_with_500_and_live_trading_disabled():
    trader = AutonomousPaperTrader()
    snapshot = trader.snapshot()
    assert snapshot["starting_cash"] == 500
    assert snapshot["cash"] == 500
    assert snapshot["live_trading_enabled"] is False


def test_autonomous_entry_respects_twenty_percent_position_cap():
    trader = AutonomousPaperTrader()
    result = trader.evaluate("TEST", 100, bullish_research())
    assert result["action"] == "BUY"
    assert result["trade"]["notional"] == pytest.approx(100)
    assert trader.cash == pytest.approx(400)


def test_trader_holds_when_research_or_risk_data_is_missing():
    trader = AutonomousPaperTrader()
    result = trader.evaluate("TEST", 100, {"direction": {"label": "bullish"}})
    assert result["action"] == "HOLD"
    assert result["reason"] == "required_research_or_risk_data_unavailable"
    assert trader.cash == 500


def test_trader_holds_when_trend_regime_or_risk_filters_fail():
    trader = AutonomousPaperTrader()
    research = bullish_research(risk=0.60)
    result = trader.evaluate("TEST", 100, research)
    assert result["action"] == "HOLD"
    assert result["reason"] == "volatility_limit_exceeded"


def test_stop_loss_closes_position_and_records_realized_loss():
    trader = AutonomousPaperTrader()
    trader.evaluate("TEST", 100, bullish_research())
    result = trader.evaluate("TEST", 97, bullish_research())
    assert result["action"] == "SELL"
    assert result["reason"] == "stop_loss"
    assert result["trade"]["realized_pnl"] == pytest.approx(-3)
    assert "TEST" not in trader.positions


def test_take_profit_closes_position_and_records_realized_gain():
    trader = AutonomousPaperTrader()
    trader.evaluate("TEST", 100, bullish_research())
    result = trader.evaluate("TEST", 106, bullish_research())
    assert result["action"] == "SELL"
    assert result["reason"] == "take_profit"
    assert result["trade"]["realized_pnl"] == pytest.approx(6)


def test_kill_switch_prevents_new_orders():
    trader = AutonomousPaperTrader()
    trader.set_kill_switch(True)
    result = trader.evaluate("TEST", 100, bullish_research())
    assert result["action"] == "HOLD"
    assert result["reason"] == "kill_switch_enabled"
    assert trader.cash == 500


def test_daily_trade_limit_blocks_additional_entries():
    trader = AutonomousPaperTrader(TraderConfig(max_daily_trades=1))
    trader.evaluate("ONE", 100, bullish_research())
    result = trader.evaluate("TWO", 100, bullish_research())
    assert result["action"] == "HOLD"
    assert result["reason"] == "daily_trade_limit"
