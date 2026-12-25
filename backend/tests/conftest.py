
import os
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from app.main import app
from app.db.session import Base, get_db

# Load the dedicated test database configuration.
backend_dir = Path(__file__).resolve().parents[1]
test_env = dotenv_values(backend_dir / ".env.test")

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL") or test_env.get("TEST_DATABASE_URL")

if not TEST_DATABASE_URL:
    raise RuntimeError("TEST_DATABASE_URL is missing from .env.test")

# Safety check: never allow tests to run against another database.
database_name = make_url(TEST_DATABASE_URL).database

if database_name != "clover_test":
    raise RuntimeError(
        f"Tests must use clover_test, not {database_name}"
    )

test_engine = create_engine(
    TEST_DATABASE_URL,
    pool_pre_ping=True,
)

@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    Base.metadata.create_all(bind=test_engine)

    yield

    test_engine.dispose()

@pytest.fixture()
def db():
    connection = test_engine.connect()
    transaction = connection.begin()

    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
    )

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture()
def client(db):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()

@pytest.fixture()
def concurrent_client_factory():
    """Create clients whose requests each receive an independent test DB session.

    The regular ``client`` fixture deliberately shares one transaction-bound
    Session for fast rollback-based tests. Concurrent requests must not share
    that Session, so this fixture opens a fresh Session per request.
    """
    def override_get_db():
        with Session(test_engine, autoflush=False, autocommit=False) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    yield lambda **kwargs: TestClient(app, **kwargs)

    app.dependency_overrides.pop(get_db, None)



@pytest.fixture(scope="session")
def test_database_engine():
    """Expose the dedicated test engine for committed concurrency-test cleanup."""
    return test_engine
