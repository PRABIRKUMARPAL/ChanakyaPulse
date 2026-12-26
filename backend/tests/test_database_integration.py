"""PostgreSQL integration checks against a disposable CI database."""
import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

DATABASE_URL = os.environ["DATABASE_URL"]


@pytest.fixture(scope="module")
def migrated_engine():
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    yield engine
    engine.dispose()


def test_schema_and_numeric_precision(migrated_engine):
    inspector = inspect(migrated_engine)
    assert {"users", "portfolios", "transactions", "watchlists", "alembic_version"} <= set(inspector.get_table_names())
    portfolio = {c["name"]: c["type"] for c in inspector.get_columns("portfolios")}
    transactions = {c["name"]: c["type"] for c in inspector.get_columns("transactions")}
    for name in ("avg_price", "total_invested"):
        assert "NUMERIC" in str(portfolio[name]).upper()
    for name in ("price", "total_amount"):
        assert "NUMERIC" in str(transactions[name]).upper()


def test_unique_email_and_foreign_key_constraints(migrated_engine):
    with migrated_engine.begin() as connection:
        connection.execute(text("DELETE FROM transactions"))
        connection.execute(text("DELETE FROM portfolios"))
        connection.execute(text("DELETE FROM watchlists"))
        connection.execute(text("DELETE FROM users"))
        connection.execute(text(
            "INSERT INTO users (email, hashed_password, is_active) "
            "VALUES ('db-test@example.invalid', 'hash', true)"
        ))
        with pytest.raises(IntegrityError):
            with connection.begin_nested():
                connection.execute(text(
                    "INSERT INTO users (email, hashed_password, is_active) "
                    "VALUES ('db-test@example.invalid', 'duplicate', true)"
                ))
        with pytest.raises(IntegrityError):
            with connection.begin_nested():
                connection.execute(text(
                    "INSERT INTO portfolios (user_id, symbol, shares, avg_price, total_invested) "
                    "VALUES (-999, 'TEST', 1, 10, 10)"
                ))


def test_financial_check_constraints(migrated_engine):
    with migrated_engine.begin() as connection:
        connection.execute(text("DELETE FROM transactions"))
        connection.execute(text("DELETE FROM portfolios"))
        connection.execute(text("DELETE FROM watchlists"))
        connection.execute(text("DELETE FROM users"))
        user_id = connection.execute(text(
            "INSERT INTO users (email, hashed_password, is_active) "
            "VALUES ('constraint-test@example.invalid', 'hash', true) RETURNING id"
        )).scalar_one()
        with pytest.raises(IntegrityError):
            with connection.begin_nested():
                connection.execute(text(
                    "INSERT INTO portfolios (user_id, symbol, shares, avg_price, total_invested) "
                    "VALUES (:uid, 'BAD', 0, 10, 0)"
                ), {"uid": user_id})
