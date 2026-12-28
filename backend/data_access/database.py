"""Koneksi Database Relasional MySQL menggunakan SQLAlchemy ORM (Materi 5)."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from api.config import settings


def _build_engine():
    url = settings.database_url
    connect_args = {}
    engine_kwargs = {"pool_pre_ping": True}

    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        # MySQL pooling settings
        engine_kwargs["pool_recycle"] = 1800
        engine_kwargs["pool_size"] = 5
        engine_kwargs["max_overflow"] = 10

    return create_engine(url, connect_args=connect_args, **engine_kwargs)


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """Dependency injection session database per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> bool:
    """Mengecek kesehatan koneksi database untuk endpoint /health."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def init_db() -> None:
    """Membuat tabel ORM jika belum ada dan memastikan kolom tambahan tersedia."""
    from models import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    # Migrasi ringan aman jika tabel reports sudah ada sebelum kolom evidence_image ditambahkan
    try:
        from sqlalchemy import inspect
        insp = inspect(engine)
        if "reports" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("reports")]
            if "evidence_image" not in cols:
                with engine.begin() as conn:
                    conn.execute(text("ALTER TABLE reports ADD COLUMN evidence_image VARCHAR(255) NULL"))
    except Exception:
        pass
