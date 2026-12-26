"""Database integration checks run against the DATABASE_URL supplied by CI.

These tests intentionally use a disposable database. Alembic owns schema creation;
the application must not create production tables implicitly.
"""
import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError


DATABASE_URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not DATABASE_URL,
    reason="Set DATABASE_URL to a disposable test database",
)


@pytest.fixture(scope="module")
def migrated_engine():
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    yield engine
    engine.dispose()


def test_all_application_tables_exist(migrated_engine):
    tables = set(inspect(migrated_engine).get_table_names())
    assert {"users", "portfolios", "transactions", "watchlists"} <= tables
    assert "alembic_version" in tables


def test_financial_columns_use_fixed_precision(migrated_engine):
    inspector = inspect(migrated_engine)
    portfolio_columns = {c["name"]: c["type"] for c in inspector.get_columns("portfolios")}
    transaction_columns = {c["name"]: c["type"] for c in inspector.get_columns("transactions")}
    assert "NUMERIC" in str(portfolio_columns["avg_price"]).upper()
    assert "NUMERIC" in str(portfolio_columns["total_invested"]).upper()
    assert "NUMERIC" in str(transaction_columns["price"]).upper()
    assert "NUMERIC" in str(transaction_columns["total_amount"]).upper()


def test_user_uniqueness_and_foreign_keys(migrated_engine):
    with migrated_engine.begin() as connection:
        connection.execute(text("DELETE FROM transactions"))
        connection.execute(text("DELETE FROM portfolios"))
        connection.execute(text("DELETE FROM watchlists"))
        connection.execute(text("DELETE FROM users"))
        connection.execute(
            text("INSERT INTO users (email, hashed_password, is_active) VALUES "
                 "('db-test@example.invalid', 'not-a-real-password-hash', true)")
        )
        with pytest.raises(IntegrityError):
            with migrated_engine.begin() as duplicate:
                duplicate.execute(
                    text("INSERT INTO users (email, hashed_password, is_active) "
                         "VALUES ('db-test@example.invalid', 'another-hash', true)")
                )
        with pytest.raises(IntegrityError):
            with migrated_engine.begin() as orphan:
                orphan.execute(
                    text("INSERT INTO portfolios "
                         "(user_id, symbol, shares, avg_price, total_invested) "
                         "VALUES (-999, 'TEST', 1, 10, 10)")
                )
        connection.execute(text("DELETE FROM users WHERE email='db-test@example.invalid'"))


def test_database_rejects_invalid_financial_values(migrated_engine):
    with migrated_engine.begin() as connection:
        connection.execute(text("DELETE FROM transactions"))
        connection.execute(text("DELETE FROM portfolios"))
        connection.execute(text("DELETE FROM watchlists"))
        connection.execute(text("DELETE FROM users"))
        user_id = connection.execute(
            text("INSERT INTO users (email, hashed_password, is_active) "
                 "VALUES ('constraint-test@example.invalid', 'hash', true) RETURNING id")
        ).scalar_one()
        with pytest.raises(IntegrityError):
            with migrated_engine.begin() as invalid:
                invalid.execute(
                    text("INSERT INTO portfolios "
                         "(user_id, symbol, shares, avg_price, total_invested) "
                         "VALUES (:uid, 'BAD', 0, 10, 0)"),
                    {"uid": user_id},
                )
        connection.execute(text("DELETE FROM users WHERE id=:uid"), {"uid": user_id})
