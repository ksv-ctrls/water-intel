import pytest
from sqlalchemy import create_engine
from database import health
from database.health import check_db_health, verify_production_db, DBHealth
from database.session import create_app_engine

def test_development_mode_sqlite_allowed(monkeypatch):
    monkeypatch.setenv("WATER_INTEL_ENV", "development")
    monkeypatch.setattr("config.settings.settings.water_intel_env", "development")
    monkeypatch.setattr("config.settings.settings.database_url", "sqlite:///:memory:")
    
    eng = create_app_engine("sqlite:///:memory:", "development")
    health = check_db_health(eng)
    assert health.environment == "development"
    assert health.dialect == "sqlite"
    assert health.connection_status is True


def test_development_does_not_switch_unavailable_postgresql_to_sqlite():
    eng = create_app_engine(
        "postgresql+psycopg://waterintel:waterintel@localhost:5439/waterintel",
        "development",
    )
    assert eng.dialect.name == "postgresql"


def test_production_mode_sqlite_rejected(monkeypatch):
    monkeypatch.setenv("WATER_INTEL_ENV", "production")
    monkeypatch.setattr("config.settings.settings.water_intel_env", "production")
    monkeypatch.setattr("config.settings.settings.database_url", "sqlite:///:memory:")
    
    eng = create_engine("sqlite:///:memory:")
    with pytest.raises(RuntimeError) as exc_info:
        verify_production_db(eng)
    assert "PostgreSQL is required for production/intelligence runs" in str(exc_info.value)


def test_production_postgresql_is_accepted_when_connected(monkeypatch):
    monkeypatch.setenv("WATER_INTEL_ENV", "production")
    monkeypatch.setattr("config.settings.settings.water_intel_env", "production")
    expected = DBHealth(
        environment="production",
        engine_name="postgresql",
        dialect="postgresql",
        connection_status=True,
        database_url="postgresql+psycopg://waterintel:***@localhost/waterintel",
    )
    monkeypatch.setattr(health, "check_db_health", lambda engine=None: expected)
    assert verify_production_db() == expected


def test_production_mode_postgresql_unavailable_fails(monkeypatch):
    monkeypatch.setenv("WATER_INTEL_ENV", "production")
    monkeypatch.setattr("config.settings.settings.water_intel_env", "production")
    # Unreachable port 5439
    bad_url = "postgresql+psycopg://waterintel:waterintel@localhost:5439/waterintel"
    monkeypatch.setattr("config.settings.settings.database_url", bad_url)
    
    eng = create_app_engine(bad_url, "production")
    with pytest.raises(RuntimeError) as exc_info:
        verify_production_db(eng)
    assert "PostgreSQL is required for production/intelligence runs but is unavailable" in str(exc_info.value)

