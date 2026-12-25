from sqlalchemy.exc import OperationalError


def test_database_health_returns_connected(client):
    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "connected",
    }


def test_database_health_returns_503_when_database_is_unavailable(client):
    from app.main import app
    from app.db.session import get_db

    class UnavailableDatabaseSession:
        def execute(self, statement):
            raise OperationalError(
                str(statement), {}, Exception("connection refused")
            )

    def failing_db():
        yield UnavailableDatabaseSession()

    app.dependency_overrides[get_db] = failing_db
    try:
        response = client.get("/health/db")
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 503
    assert response.json()["detail"] == "Database is unavailable"



def test_cors_origins_are_loaded_from_environment(monkeypatch):
    from app.main import _get_cors_origins

    monkeypatch.setenv(
        "CORS_ORIGINS",
        "https://clover.example.com, https://admin.clover.example.com/",
    )

    assert _get_cors_origins() == [
        "https://clover.example.com",
        "https://admin.clover.example.com",
    ]


def test_production_requires_explicit_cors_origins(monkeypatch):
    import pytest
    from app.main import _get_cors_origins

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        _get_cors_origins()
