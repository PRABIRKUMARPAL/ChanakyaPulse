import pytest
import requests

from backend.services.market_data.eodhd_provider import EODHDError, EODHDProvider


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return FakeResponse(self.payload)


class FailingSession:
    def get(self, url, **kwargs):
        response = requests.Response()
        response.status_code = 404
        raise requests.HTTPError(
            f"404 for {url}?api_token=secret-test-token",
            response=response,
        )


def test_eod_rows_are_normalized_and_sorted():
    session = FakeSession([
        {"date": "2026-01-05", "open": 10, "high": 12, "low": 9,
         "close": 11, "adjusted_close": 10.8, "volume": 200},
        {"date": "2026-01-02", "open": 8, "high": 10, "low": 7,
         "close": 9, "volume": 100},
    ])
    provider = EODHDProvider(api_key="test-token", session=session)

    rows = provider.get_eod("RELIANCE.NSE", date_from="2026-01-01")

    assert [row["date"] for row in rows] == ["2026-01-02", "2026-01-05"]
    assert rows[0]["adjusted_close"] == 9.0
    assert rows[0]["data_source"] == "eodhd"
    assert session.calls[0][1]["params"]["api_token"] == "test-token"


def test_missing_api_key_fails_without_request():
    provider = EODHDProvider(api_key="", session=FakeSession([]))
    with pytest.raises(EODHDError, match="EODHD_API_KEY"):
        provider.get_eod("AAPL")


def test_invalid_period_is_rejected():
    provider = EODHDProvider(api_key="test-token", session=FakeSession([]))
    with pytest.raises(ValueError, match="period"):
        provider.get_eod("AAPL", period="hourly")


def test_empty_symbol_search_is_rejected():
    provider = EODHDProvider(api_key="test-token", session=FakeSession([]))
    with pytest.raises(ValueError, match="search query"):
        provider.search_symbols("  ")


def test_request_errors_do_not_expose_or_chain_api_token():
    provider = EODHDProvider(
        api_key="secret-test-token",
        session=FailingSession(),
    )

    with pytest.raises(EODHDError) as captured:
        provider.get_eod("AAPL.US")

    assert "secret-test-token" not in str(captured.value)
    assert captured.value.__cause__ is None
    assert captured.value.__context__ is None
    assert "not found" in str(captured.value)
