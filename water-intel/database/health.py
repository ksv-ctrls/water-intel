from __future__ import annotations
import logging
from dataclasses import dataclass
from typing import Optional
from sqlalchemy import text
from sqlalchemy.engine import Engine
from config.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class DBHealth:
    environment: str
    engine_name: str
    dialect: str
    connection_status: bool
    database_url: str
    error: Optional[str] = None


def check_db_health(engine: Optional[Engine] = None) -> DBHealth:
    from database.session import engine as global_engine
    target_engine = engine or global_engine
    env = (settings.water_intel_env or "production").lower()
    url_str = (
        target_engine.url.render_as_string(hide_password=True)
        if target_engine
        else settings.database_url
    )
    dialect_name = target_engine.dialect.name if target_engine else ("sqlite" if "sqlite" in url_str else "postgresql")
    
    status = False
    err_msg = None
    if target_engine:
        try:
            with target_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                status = True
        except Exception as e:
            err_msg = str(e)
            
    return DBHealth(
        environment=env,
        engine_name=dialect_name,
        dialect=dialect_name,
        connection_status=status,
        database_url=url_str,
        error=err_msg
    )


def verify_production_db(engine: Optional[Engine] = None) -> DBHealth:
    """
    Enforces strict production database requirements:
    In production mode (WATER_INTEL_ENV=production):
    1. Database MUST be PostgreSQL.
    2. PostgreSQL connection MUST succeed.
    Raises RuntimeError if requirements are not met.
    """
    health = check_db_health(engine)
    if health.environment == "production":
        _require_postgresql(health)
    return health


def verify_postgresql_db(engine: Optional[Engine] = None) -> DBHealth:
    """Require a reachable PostgreSQL database regardless of environment."""
    health = check_db_health(engine)
    _require_postgresql(health)
    return health


def _require_postgresql(health: DBHealth) -> None:
    if health.dialect != "postgresql":
        raise RuntimeError(
            "PostgreSQL is required for production/intelligence runs; "
            f"configured database dialect is '{health.dialect}'."
        )
    if not health.connection_status:
        raise RuntimeError(
            "PostgreSQL is required for production/intelligence runs but is unavailable. "
            f"Details: {health.error}"
        )
