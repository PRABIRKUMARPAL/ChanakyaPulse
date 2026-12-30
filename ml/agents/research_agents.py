"""Evidence-driven Agentic AI layer for ChanakyaPulse research.

These are specialist analysis agents over the existing research pipeline output.
Fundamental and earnings agents summarize only provider-supplied evidence.
"""
from __future__ import annotations

from typing import Any


def _agent(name: str, status: str, conclusion: str, evidence: list[str], confidence: str = "low") -> dict[str, Any]:
    return {
        "agent": name,
        "status": status,
        "conclusion": conclusion,
        "evidence": evidence,
        "confidence": confidence,
    }


class BullAgent:
    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        direction = data["direction"]["label"]
        regime = data["market_regime"]["label"]
        evidence = []
        if direction == "bullish":
            evidence.append("Stock direction rules indicate bullish trend.")
        if regime == "bull":
            evidence.append("Benchmark regime is classified as bull.")
        if data["news_sentiment"]["sentiment"] == "positive" and data["news_sentiment"]["available"]:
            evidence.append("Available headline sentiment is positive.")
        return _agent("Bull Agent", "completed", "Constructive case present." if evidence else "No strong bullish case established.", evidence, "moderate" if len(evidence) >= 2 else "low")


class BearAgent:
    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        direction = data["direction"]["label"]
        regime = data["market_regime"]["label"]
        risk = data["portfolio_risk"].get("annualized_volatility")
        evidence = []
        if direction == "bearish":
            evidence.append("Stock direction rules indicate bearish trend.")
        if regime == "bear":
            evidence.append("Benchmark regime is classified as bear.")
        if data["news_sentiment"]["sentiment"] == "negative" and data["news_sentiment"]["available"]:
            evidence.append("Available headline sentiment is negative.")
        if risk is not None and risk >= 0.40:
            evidence.append(f"Annualized portfolio volatility is elevated ({risk:.1%}).")
        return _agent("Bear Agent", "completed", "Downside risks identified." if evidence else "No strong bearish case established.", evidence, "moderate" if len(evidence) >= 2 else "low")


class ContrarianAgent:
    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        direction = data["direction"]["label"]
        regime = data["market_regime"]["label"]
        sentiment = data["news_sentiment"]["sentiment"]
        evidence = []
        if direction == "bullish" and sentiment == "negative":
            evidence.append("Price trend and available news sentiment disagree.")
        if direction == "bearish" and sentiment == "positive":
            evidence.append("Price trend and available news sentiment disagree.")
        if direction == "bullish" and regime == "bear":
            evidence.append("Stock trend is stronger than the bearish benchmark regime.")
        if direction == "bearish" and regime == "bull":
            evidence.append("Stock trend is weaker than the bullish benchmark regime.")
        return _agent("Contrarian Agent", "completed", "Cross-signal divergence requires review." if evidence else "No major cross-signal divergence detected.", evidence)


class FundamentalAgent:
    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        evidence_data = data.get("fundamental_evidence") or {}
        fields = evidence_data.get("fields") or {}
        evidence = []
        for name, details in fields.items():
            for period in details.get("periods", []):
                evidence.append(
                    f"{name.replace('_', ' ').title()} for {period['period_end']}: "
                    f"{period['value']:g} (provider-reported units)."
                )
        available = bool(evidence_data.get("available") and evidence)
        status = evidence_data.get("status", "unavailable") if available else "unavailable"
        if status not in {"available", "partial"}:
            status = "unavailable"
        if not evidence:
            errors = evidence_data.get("errors") or []
            evidence = [
                "Fundamental statement data unavailable; no financial values were inferred."
                + (f" Provider error: {errors[0]}" if errors else "")
            ]
        result = _agent(
            "Fundamental Agent",
            "completed" if status == "available" else status,
            "Provider-reported statement data available; no fundamental score is applied."
            if available else "Fundamental assessment unavailable.",
            evidence,
        )
        result["structured_evidence"] = evidence_data
        result["provenance"] = {
            key: evidence_data[key]
            for key in ("source", "retrieved_at", "errors")
            if key in evidence_data
        }
        return result


class TechnicalAgent:
    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        m = data["technical_evidence"]
        evidence = [
            f"20-day return: {m['return_20d']:.2%}.",
            f"60-day return: {m['return_60d']:.2%}.",
            f"EMA20: {m['ema20']:.2f}; EMA50: {m['ema50']:.2f}.",
            f"RSI(14): {m['rsi14']:.1f}.",
            f"Current drawdown: {m['current_drawdown']:.2%}.",
        ]
        return _agent("Technical Agent", "completed", f"Technical direction: {data['direction']['label']}.", evidence, "moderate")


class SentimentAgent:
    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        s = data["news_sentiment"]
        if not s.get("available"):
            return _agent("Sentiment Agent", "unavailable", "News sentiment unavailable.", ["No usable headlines or successful sentiment inference was returned."])
        return _agent("Sentiment Agent", "completed", f"Headline sentiment: {s['sentiment']}.", [f"{s['headline_count']} headlines analysed.", f"Model confidence: {s['confidence']:.2f}."], "moderate")


class MacroAgent:
    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        regime = data["market_regime"]
        return _agent("Macro Agent", "completed", f"Benchmark regime: {regime['label']}.", [f"Benchmark: {regime['benchmark']}.", f"Benchmark 60-day return: {regime['benchmark_return_60d']:.2%}."], "low")


class EarningsAgent:
    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        evidence_data = data.get("earnings_evidence") or {}
        calendar = evidence_data.get("calendar") or {}
        reported_results = evidence_data.get("reported_results") or []
        evidence = []
        if calendar:
            evidence.append(f"Provider returned earnings calendar fields: {', '.join(calendar)}.")
        if reported_results:
            evidence.append(f"Provider returned {len(reported_results)} dated earnings record(s).")
        available = bool(evidence_data.get("available") and evidence)
        status = evidence_data.get("status", "unavailable") if available else "unavailable"
        if status not in {"available", "partial"}:
            status = "unavailable"
        if not evidence:
            errors = evidence_data.get("errors") or []
            evidence = [
                "Earnings calendar and reported results unavailable; no event details were inferred."
                + (f" Provider error: {errors[0]}" if errors else "")
            ]
        result = _agent(
            "Earnings Agent",
            "completed" if status == "available" else status,
            "Provider-reported earnings event data available; no transcript interpretation is applied."
            if available else "Earnings event analysis unavailable.",
            evidence,
        )
        result["structured_evidence"] = evidence_data
        result["provenance"] = {
            key: evidence_data[key]
            for key in ("source", "retrieved_at", "errors")
            if key in evidence_data
        }
        return result


class ValuationAgent:
    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        return _agent("Valuation Agent", "unavailable", "Valuation assessment not produced.", ["P/E, P/B, EV/EBITDA, cash-flow and peer valuation inputs are not available in this research response."])


class RiskAgent:
    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        risk = data["portfolio_risk"]
        vol = risk.get("annualized_volatility")
        var = risk.get("historical_var_95")
        evidence = [f"Symbols analysed: {', '.join(risk.get('symbols_analyzed', [])) or 'none'}."]
        evidence.append(f"Annualized volatility: {vol:.2%}." if vol is not None else "Annualized volatility unavailable.")
        evidence.append(f"Historical daily VaR (95%): {var:.2%}." if var is not None else "Historical VaR unavailable.")
        return _agent("Risk Agent", "completed", "Risk metrics calculated where data permitted.", evidence, "moderate" if vol is not None and var is not None else "low")


class PortfolioAgent:
    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        symbols = data["portfolio_risk"].get("symbols_analyzed", [])
        return _agent("Portfolio Agent", "completed" if symbols else "partial", f"Portfolio risk universe contains {len(symbols)} analysed symbol(s).", [", ".join(symbols) if symbols else "No multi-asset portfolio was supplied; risk reflects available stock data only.", "Equal-weight historical returns are used; account holdings and user weights are not inferred."], "low")


class QuantAgent:
    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        score = data["research_score"]
        components = score.get("components", [])
        evidence = [f"Composite research score: {score['score']}/100 (not a probability)."]
        evidence.extend(f"{item['factor']}: {item['score']}/100 at {item['weight']:.0%} weight." for item in components)
        return _agent("Quant Agent", "completed", "Explainable weighted score assembled from available evidence.", evidence, score.get("confidence", "low"))


class ResearchDirectorAgent:
    def run(self, data: dict[str, Any], agents: list[dict[str, Any]]) -> dict[str, Any]:
        completed = sum(a["status"] == "completed" for a in agents)
        incomplete = [a["agent"] for a in agents if a["status"] in {"unavailable", "partial"}]
        direction = data["direction"]["label"]
        regime = data["market_regime"]["label"]
        stance = "mixed / monitor" if direction == "mixed" or (direction == "bullish" and regime == "bear") or (direction == "bearish" and regime == "bull") else direction
        evidence = [f"{completed} specialist agents completed analysis."]
        if incomplete:
            evidence.append("Unavailable or partial data domains: " + ", ".join(incomplete) + ".")
        evidence.append("This is research context, not an execution instruction or personalised investment recommendation.")
        return _agent("Research Director Agent", "completed", f"Research stance: {stance}.", evidence, data["research_score"]["confidence"])


class ChiefIntelligenceAgent:
    """Coordinates specialist agents and returns a traceable multi-agent report."""

    def __init__(self) -> None:
        self.specialists = [
            BullAgent(), BearAgent(), ContrarianAgent(), FundamentalAgent(),
            TechnicalAgent(), SentimentAgent(), MacroAgent(), EarningsAgent(),
            ValuationAgent(), RiskAgent(), PortfolioAgent(), QuantAgent(),
        ]
        self.director = ResearchDirectorAgent()

    def analyze(self, research: dict[str, Any]) -> dict[str, Any]:
        findings = [agent.run(research) for agent in self.specialists]
        director = self.director.run(research, findings)
        return {
            "orchestrator": "Chief Intelligence Agent",
            "agent_count": 14,
            "completed_count": sum(x["status"] == "completed" for x in findings + [director]),
            "unavailable_count": sum(x["status"] == "unavailable" for x in findings + [director]),
            "agents": findings + [director],
            "disclaimer": "Agent outputs are evidence summaries over available data. They are not autonomous trade execution, guaranteed predictions, or buy/sell advice.",
        }
