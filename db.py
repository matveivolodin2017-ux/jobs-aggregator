"""Database engine, session factory and schema initialization."""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from config import settings
from models import Base

engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)

# expire_on_commit=False keeps ORM instances usable after commit so freshly
# collected vacancies can be read while building alert messages.
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    """Create all tables that do not yet exist."""
    Base.metadata.create_all(engine)
