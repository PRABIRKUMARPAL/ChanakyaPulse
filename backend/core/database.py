
import os
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base

from backend.config.settings import settings


environment = os.getenv("ENVIRONMENT", "development")
is_production = environment.lower() == "production"

DATABASE_URL = settings.DATABASE_URL

engine_args = {}

if DATABASE_URL.startswith("sqlite"):
    engine_args["connect_args"] = {
        "check_same_thread": False,
        "timeout": 30
    }
else:
    engine_args.update({
        "pool_pre_ping": True,
        "pool_recycle": 300,
        "echo": not is_production
    })


engine = create_engine(
    DATABASE_URL,
    **engine_args
)


# Enable foreign-key enforcement for every SQLite connection.
if DATABASE_URL.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


if DATABASE_URL.startswith("sqlite:///"):
    db_file = DATABASE_URL.replace("sqlite:///", "", 1)
    print("DATABASE FILE:", Path(db_file).resolve())


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
