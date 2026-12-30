"""PostgreSQL integration checks against a disposable CI database."""
import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, IntegrityError

TEST_DATABASE_CONFIRMATION_ENV = "CHANAKYAPULSE_TEST_DATABASE_CONFIRMATION"
TEST_DATABASE_CONFIRMATION = "I_UNDERSTAND_THIS_DATABASE_WILL_BE_CLEARED"


def _validated_test_database_url(database_url, confirmation):
    if confirmation != TEST_DATABASE_CONFIRMATION:
        raise ValueError(
            f"Set {TEST_DATABASE_CONFIRMATION_ENV} to "
            f"{TEST_DATABASE_CONFIRMATION} to run destructive database tests."
        )
    if not database_url:
        raise ValueError("PostgreSQL integration tests require DATABASE_URL.")

    try:
        url = make_url(database_url)
    except ArgumentError:
        raise ValueError("DATABASE_URL must be a valid PostgreSQL URL.") from None

    if url.drivername != "postgresql+psycopg2":
        raise ValueError("DATABASE_URL must use the postgresql+psycopg2 driver.")
    if url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("DATABASE_URL must point to a PostgreSQL server on loopback.")
    if url.database != "chanakya_test":
        raise ValueError(
            "DATABASE_URL must target the dedicated chanakya_test database."
        )
    return database_url


@pytest.fixture(scope="module")
def migrated_engine():
    try:
        database_url = _validated_test_database_url(
            os.environ.get("DATABASE_URL"),
            os.environ.get(TEST_DATABASE_CONFIRMATION_ENV),
        )
    except ValueError as exc:
        pytest.fail(str(exc), pytrace=False)

    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(database_url, pool_pre_ping=True)
    yield engine
    engine.dispose()


def test_postgres_tests_require_explicit_destructive_test_confirmation():
    with pytest.raises(ValueError, match=TEST_DATABASE_CONFIRMATION_ENV):
        _validated_test_database_url(
            "postgresql+psycopg2://localhost:5432/chanakya_test",
            None,
        )


def test_postgres_tests_accept_confirmed_dedicated_loopback_database():
    database_url = "postgresql+psycopg2://localhost:5432/chanakya_test"
    assert _validated_test_database_url(
        database_url,
        TEST_DATABASE_CONFIRMATION,
    ) == database_url


@pytest.mark.parametrize(
    "database_url",
    [
        "postgresql+psycopg2://localhost:5432/production_test",
        "postgresql+psycopg2://localhost:5432/chanakya_test_backup",
        "postgresql+psycopg2://db.example.com:5432/chanakya_test",
        "sqlite:///./chanakya_test.db",
    ],
)
def test_postgres_tests_reject_unsafe_database_urls(database_url):
    with pytest.raises(ValueError):
        _validated_test_database_url(database_url, TEST_DATABASE_CONFIRMATION)


@pytest.mark.postgres
def test_schema_and_numeric_precision(migrated_engine):
    inspector = inspect(migrated_engine)
    assert {"users", "portfolios", "transactions", "watchlists", "alembic_version"} <= set(inspector.get_table_names())
    portfolio = {c["name"]: c["type"] for c in inspector.get_columns("portfolios")}
    transactions = {c["name"]: c["type"] for c in inspector.get_columns("transactions")}
    for name in ("avg_price", "total_invested"):
        assert "NUMERIC" in str(portfolio[name]).upper()
    for name in ("price", "total_amount"):
        assert "NUMERIC" in str(transactions[name]).upper()


@pytest.mark.postgres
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


@pytest.mark.postgres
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
