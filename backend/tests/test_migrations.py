"""PostgreSQL migration lifecycle checks in disposable schemas."""

import os
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from app.db import session as db_session
from app.models import (  # noqa: F401 - ensure the full model metadata is registered
    Account,
    Budget,
    DailyBudget,
    DailyBudgetNotification,
    DailyBudgetSetting,
    RecurringPayment,
    RecurringPaymentRecord,
    Transaction,
    User,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_ENV = dotenv_values(BACKEND_DIR / ".env.test")
DATABASE_URL = os.getenv("TEST_DATABASE_URL") or TEST_ENV.get("TEST_DATABASE_URL")
PREVIOUS_REVISION = "e8b5c2039a17"
HEAD_REVISION = "fdd2c87ef4a2"


def migration_config():
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return config


@pytest.fixture
def migration_schema(monkeypatch):
    """Run Alembic through a connection whose search_path is one disposable schema."""
    if not DATABASE_URL:
        pytest.fail("TEST_DATABASE_URL is missing from backend/.env.test")
    if make_url(DATABASE_URL).database != "clover_test":
        pytest.fail("Migration tests require the dedicated clover_test database")

    schema = f"migration_test_{uuid.uuid4().hex[:16]}"
    admin_engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    with admin_engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))

    scoped_url = make_url(DATABASE_URL).update_query_dict(
        {"options": f"-csearch_path={schema},public"}
    )
    migration_engine = create_engine(scoped_url, pool_pre_ping=True)
    monkeypatch.setattr(db_session, "engine", migration_engine)
    try:
        yield schema, migration_engine
    finally:
        migration_engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        admin_engine.dispose()


def upgrade(schema, revision):
    config = migration_config()
    command.upgrade(config, revision)


def assert_at_revision(engine, schema, revision):
    with engine.connect() as connection:
        current = connection.execute(
            text(f'SELECT version_num FROM "{schema}".alembic_version')
        ).scalar_one()
    assert current == revision


def assert_schema_matches_metadata(engine, schema):
    inspector = inspect(engine)
    actual_tables = set(inspector.get_table_names(schema=schema))
    expected_tables = set(db_session.Base.metadata.tables)
    assert actual_tables == expected_tables | {"alembic_version"}

    for table_name, model_table in db_session.Base.metadata.tables.items():
        actual_columns = {
            column["name"]: column for column in inspector.get_columns(table_name, schema=schema)
        }
        assert set(actual_columns) == set(model_table.columns.keys()), table_name
        for model_column in model_table.columns:
            reflected = actual_columns[model_column.name]
            assert reflected["nullable"] == model_column.nullable, (
                table_name,
                model_column.name,
            )
            if model_column.server_default is not None:
                assert reflected["default"] is not None, (
                    table_name,
                    model_column.name,
                    "expected a server default",
                )

        reflected_pk = inspector.get_pk_constraint(table_name, schema=schema)
        expected_pk = [column.name for column in model_table.primary_key.columns]
        assert reflected_pk["constrained_columns"] == expected_pk, table_name

        expected_fks = {
            tuple(fk.parent.name for fk in constraint.elements)
            for constraint in model_table.foreign_key_constraints
        }
        actual_fks = {
            tuple(fk["constrained_columns"])
            for fk in inspector.get_foreign_keys(table_name, schema=schema)
        }
        assert actual_fks == expected_fks, table_name

        expected_uniques = {
            tuple(column.name for column in constraint.columns)
            for constraint in model_table.constraints
            if constraint.__class__.__name__ == "UniqueConstraint"
        }
        actual_uniques = {
            tuple(constraint["column_names"])
            for constraint in inspector.get_unique_constraints(table_name, schema=schema)
        }
        assert actual_uniques == expected_uniques, table_name

        expected_checks = {
            constraint.name
            for constraint in model_table.constraints
            if constraint.__class__.__name__ == "CheckConstraint"
        }
        actual_checks = {
            constraint["name"]
            for constraint in inspector.get_check_constraints(table_name, schema=schema)
        }
        assert actual_checks == expected_checks, table_name

        expected_indexes = {
            (index.name, tuple(column.name for column in index.columns), index.unique)
            for index in model_table.indexes
        }
        unique_constraint_names = {
            constraint["name"]
            for constraint in inspector.get_unique_constraints(table_name, schema=schema)
        }
        actual_indexes = {
            (index["name"], tuple(index["column_names"]), index["unique"])
            for index in inspector.get_indexes(table_name, schema=schema)
            if index["name"] not in unique_constraint_names
        }
        assert actual_indexes == expected_indexes, table_name


def test_fresh_install_creates_current_schema_and_head(migration_schema):
    schema, engine = migration_schema

    upgrade(schema, "head")

    assert_schema_matches_metadata(engine, schema)
    assert_at_revision(engine, schema, HEAD_REVISION)


def test_upgrade_from_previous_revision_and_downgrade_reupgrade(migration_schema):
    schema, engine = migration_schema

    upgrade(schema, PREVIOUS_REVISION)
    with engine.connect() as connection:
        recurring_columns = {
            column["name"]
            for column in inspect(connection).get_columns("recurring_payments", schema=schema)
        }
    assert "monthly_day" in recurring_columns
    assert "monthly_end_of_month" in recurring_columns
    assert_at_revision(engine, schema, PREVIOUS_REVISION)

    upgrade(schema, "head")
    assert_schema_matches_metadata(engine, schema)
    assert_at_revision(engine, schema, HEAD_REVISION)

    command.downgrade(migration_config(), PREVIOUS_REVISION)
    with engine.connect() as connection:
        recurring_columns = {
            column["name"]
            for column in inspect(connection).get_columns("recurring_payments", schema=schema)
        }
        daily_tables = {
            "daily_budgets",
            "daily_budget_settings",
            "daily_budget_notifications",
        }
        current_tables = set(inspect(connection).get_table_names(schema=schema))
    assert "monthly_day" in recurring_columns
    assert "monthly_end_of_month" in recurring_columns
    assert not daily_tables.intersection(current_tables)
    assert_at_revision(engine, schema, PREVIOUS_REVISION)

    upgrade(schema, "head")
    assert_schema_matches_metadata(engine, schema)
    assert_at_revision(engine, schema, HEAD_REVISION)
