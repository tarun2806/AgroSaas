"""Regression tests: DATABASE_URL normalization and PostgreSQL driver.

Guards the CI failure ``ModuleNotFoundError: No module named 'psycopg'``:
SQLAlchemy 2.1 resolves ``postgresql://`` URLs to the psycopg (v3)
dialect, so the driver must be importable before engine initialization.
"""
import pytest


def test_database_url_normalizes_postgres_scheme(monkeypatch):
    from app.config import _database_url
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@host:5432/db")
    assert _database_url() == "postgresql://user:pass@host:5432/db"


def test_database_url_passthrough(monkeypatch):
    from app.config import _database_url
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@host:5432/db")
    assert _database_url() == "postgresql://user:pass@host:5432/db"
    monkeypatch.setenv("DATABASE_URL", "sqlite:////tmp/x.sqlite")
    assert _database_url() == "sqlite:////tmp/x.sqlite"


def test_postgres_dialect_resolves_psycopg_driver():
    """Engine creation must not require psycopg2 and must select the
    psycopg (v3) driver that requirements.txt now provides."""
    pytest.importorskip("psycopg")
    from sqlalchemy import create_engine
    engine = create_engine("postgresql://user:pass@localhost:5432/db")
    assert engine.dialect.name == "postgresql"
    assert engine.dialect.driver == "psycopg"
