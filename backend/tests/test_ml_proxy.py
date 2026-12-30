import asyncio

import httpx
import pytest
from fastapi import HTTPException

from backend.routers.ml import _forward, agentic_research_stock, ResearchRequest


class MockClient:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = []

    async def request(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        if self.error:
            raise self.error
        return self.response


def _response(status_code, payload=None):
    request = httpx.Request("POST", "http://ml-service/api/test")
    return httpx.Response(status_code, json=payload or {}, request=request)


def test_proxy_preserves_upstream_validation_status():
    client = MockClient(_response(422, {"detail": "sensitive upstream message"}))

    with pytest.raises(HTTPException) as captured:
        asyncio.run(_forward(client, "POST", "/api/test"))

    assert captured.value.status_code == 422
    assert captured.value.detail == "ML service rejected the request"
    assert "sensitive upstream message" not in captured.value.detail


def test_proxy_maps_upstream_server_errors_to_bad_gateway():
    client = MockClient(_response(503, {"detail": "internal upstream detail"}))

    with pytest.raises(HTTPException) as captured:
        asyncio.run(_forward(client, "POST", "/api/test"))

    assert captured.value.status_code == 502
    assert captured.value.detail == "ML service unavailable"


def test_proxy_maps_connection_errors_to_service_unavailable():
    request = httpx.Request("POST", "http://ml-service/api/test")
    client = MockClient(error=httpx.ConnectError("connection refused", request=request))

    with pytest.raises(HTTPException) as captured:
        asyncio.run(_forward(client, "POST", "/api/test"))

    assert captured.value.status_code == 502
    assert captured.value.detail == "ML service unavailable"


def test_agentic_research_proxy_forwards_existing_contract():
    client = MockClient(_response(200, {"agentic_analysis": {"summary": "done"}}))

    result = asyncio.run(
        agentic_research_stock(
            "ABC", ResearchRequest(portfolio_symbols=["XYZ"]), client
        )
    )

    assert client.calls == [
        (
            "POST",
            "/api/agents/research/ABC",
            {"json": {"portfolio_symbols": ["XYZ"]}},
        )
    ]
    assert result == {"agentic_analysis": {"summary": "done"}}
