# ChanakyaPulse AI Trader — Architecture

## Product decision
- Target mode: autonomous decision-making.
- Initial capital for simulation: INR 500.
- Broker: intentionally undecided; use a broker adapter interface later.
- Initial execution mode: PAPER ONLY. No live broker orders or credentials are supported by this milestone.
- Live execution remains disabled until broker/API eligibility, account permissions, order safeguards, compliance, and paper-trading evidence are reviewed.

## Runtime flow
1. Market Data Gateway obtains timestamped prices and source metadata.
2. Research/Signal layer consumes validated data and produces a structured trade intent.
3. Portfolio layer supplies cash, positions, and daily realized P&L.
4. Risk Manager checks data freshness, order value, position value, available cash/holdings, daily loss, and order-count limits.
5. Execution Adapter receives approved intents. The first adapter is an in-memory Paper Broker.
6. Ledger records every accepted/rejected order, fill, fee assumption, and reason.
7. Monitoring reports equity, cash, positions, realized/unrealized P&L, and kill-switch state.

## Agents and responsibilities
- Market Research Agent: gathers evidence; cannot place orders.
- Strategy Agent: proposes BUY/SELL/HOLD intents with rationale and expiry.
- Risk Agent: deterministic policy gate; may veto any intent.
- Execution Agent: submits only risk-approved orders to the configured adapter.
- Portfolio & Audit Agent: reconciles positions, cash, orders, and P&L.

The LLM/agents must never bypass deterministic risk checks or directly access broker credentials.

## First implementation milestone
- Implement deterministic risk limits and a paper-only broker.
- Start with INR 500 simulated capital.
- No leverage, short selling, derivatives, margin, or real-money execution.
- Broker-specific live adapter is a later, separately reviewed milestone.
- Never treat simulated returns as evidence of future profits.

## Required evidence before live mode
- Walk-forward/backtest results including fees, taxes, slippage, partial fills, and rejected orders.
- Paper-trading results over a meaningful period and across different market regimes.
- Verified broker API order lifecycle, idempotency, reconciliation, rate limits, and failure handling.
- Hard daily loss and exposure caps, kill switch, audit trail, secure secret storage, and manual emergency disable.
- Review of current Indian broker, exchange, and regulatory requirements.
