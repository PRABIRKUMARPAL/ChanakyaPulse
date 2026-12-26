import os
import tempfile

os.environ.setdefault("DATABASE_URL", "sqlite:///" + tempfile.mkdtemp() + "/test.db")

import pandas as pd
import pytest
import yfinance as yf
from fastapi.testclient import TestClient

from backend.main import app


class FakeTicker:
    info = {"longName": "Test Co", "previousClose": 99.0}

    def __init__(self, symbol):
        pass

    def history(self, period="1d"):
        return pd.DataFrame({"Close": [100.0]}, index=[pd.Timestamp("2026-12-24")])


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(yf, "Ticker", FakeTicker)
    return TestClient(app)


def test_health(client):
    assert client.get("/health").status_code == 200


def test_register_login_trade(client):
    user = {"email": "trader@example.com", "password": "long-enough-password"}
    assert client.post("/api/v1/auth/register", json=user).status_code == 200
    token = client.post(
        "/api/v1/auth/login",
        data={"username": user["email"], "password": user["password"]},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    def trade(kind, shares):
        return client.post(
            "/api/v1/portfolio/transactions",
            headers=headers,
            json={"symbol": "TST", "transaction_type": kind, "shares": shares, "price": 100},
        )

    assert trade("buy", 10).status_code == 200
    assert trade("sell", 4).json()["shares"] == 6
    assert trade("sell", 7).status_code == 400
    assert client.get("/api/v1/portfolio/", headers=headers).status_code == 200


def test_short_password_rejected(client):
    user = {"email": "short@example.com", "password": "abc"}
    assert client.post("/api/v1/auth/register", json=user).status_code == 422
