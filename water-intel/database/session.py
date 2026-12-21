from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from config.settings import settings


def create_app_engine(url: str, env: str):
    env = env.strip().lower()
    if env not in {"development", "testing", "production"}:
        raise RuntimeError(
            f"Unsupported WATER_INTEL_ENV '{env}'. Use development, testing, or production."
        )

    dialect = make_url(url).get_backend_name()
    if env == "production" and dialect != "postgresql":
        raise RuntimeError(
            "PostgreSQL is required for production/intelligence runs; "
            f"configured database dialect is '{dialect}'."
        )

    connect_args = {}
    if dialect == "sqlite":
        connect_args = {"check_same_thread": False}
    elif dialect == "postgresql":
        connect_args = {"connect_timeout": 10}

    return create_engine(url, pool_pre_ping=True, connect_args=connect_args)


env = (settings.water_intel_env or "production").strip().lower()
engine = create_app_engine(settings.database_url, env)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)




