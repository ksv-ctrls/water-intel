from database.session import engine
from database.models import Base


def init_db():
    from database.health import verify_production_db

    verify_production_db(engine)
    Base.metadata.create_all(bind=engine)
