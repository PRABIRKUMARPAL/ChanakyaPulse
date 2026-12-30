import asyncio
import runpy
import sys

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("mlflow")
pytest.importorskip("transformers")
pytest.importorskip("torch")
pytest.importorskip("dotenv")

import main


def test_docker_entrypoint_registers_all_routes_before_starting_uvicorn(monkeypatch):
    registered_routes = []

    def fake_uvicorn_run(*args, **kwargs):
        app = sys._getframe(1).f_globals["app"]
        registered_routes.extend(
            (route.path, route.methods)
            for route in app.routes
            if hasattr(route, "methods")
        )

    monkeypatch.setattr(main.uvicorn, "run", fake_uvicorn_run)
    runpy.run_path(main.__file__, run_name="__main__")

    registered_paths = {path for path, _ in registered_routes}
    assert {
        "/health",
        "/api/correlation/find",
        "/api/correlation/matrix",
        "/api/earnings/summarize",
        "/api/sentiment/news",
        "/api/sentiment/batch",
        "/api/predict/forecast",
        "/api/predict/monte-carlo",
        "/api/market/overview",
        "/api/market/regime-validation",
        "/api/news/{symbol}",
        "/api/market/sector-strength",
        "/api/research/{symbol}",
        "/api/agents/research/{symbol}",
    } <= registered_paths
    assert ("POST" in next(
        methods for path, methods in registered_routes
        if path == "/api/agents/research/{symbol}"
    ))


def test_agentic_research_route_adds_agent_analysis(monkeypatch):
    class ResearchPipeline:
        async def analyze(self, symbol, portfolio_symbols):
            assert symbol == "ABC"
            assert portfolio_symbols == ["XYZ"]
            return {"symbol": symbol}

    class ChiefAgent:
        def analyze(self, research):
            assert research == {"symbol": "ABC"}
            return {"summary": "research summary"}

    monkeypatch.setattr(main, "research_pipeline", ResearchPipeline())
    monkeypatch.setattr(main, "chief_intelligence_agent", ChiefAgent())

    result = asyncio.run(
        main.agentic_research_stock(
            "ABC", main.ResearchRequest(portfolio_symbols=["XYZ"])
        )
    )

    assert result == {
        "symbol": "ABC",
        "agentic_analysis": {"summary": "research summary"},
    }
