import os
from typing import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from app.core.config import settings
from app.core.logging import logger


class Base(DeclarativeBase):
    pass


def _build_engine():
    db_url = settings.DATABASE_URL
    is_sqlite = db_url.startswith("sqlite")
    if is_sqlite:
        # Ensure parent directory exists for SQLite file
        if "///" in db_url:
            path_part = db_url.split("///", 1)[1]
            if path_part != ":memory:":
                parent = os.path.dirname(os.path.abspath(path_part))
                os.makedirs(parent, exist_ok=True)
        eng = create_engine(
            db_url,
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
        )

        @event.listens_for(eng, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return eng

    return create_engine(
        db_url,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        pool_recycle=1800,
    )


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    try:
        from app.db import models  # noqa: F401
        Base.metadata.create_all(bind=engine)
        if settings.DATABASE_URL.startswith("sqlite"):
            with engine.begin() as connection:
                columns = {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(users)").fetchall()}
                if "password_hash" not in columns:
                    connection.exec_driver_sql(
                        "ALTER TABLE users ADD COLUMN password_hash VARCHAR(255)"
                    )
        logger.info("Database schema initialized (%s)", settings.DATABASE_URL.split("://")[0])
    except (SQLAlchemyError, OSError) as exc:
        logger.error("Database initialization failed: %s", exc)
        raise


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
