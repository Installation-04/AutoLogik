from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from backend import config

engine = create_engine(config.DATABASE_URL, connect_args={"check_same_thread": False})


@event.listens_for(engine, "connect")
def _pragmas(conn, _):  # pragma: no cover - trivial
    cur = conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL")
    cur.execute("PRAGMA busy_timeout=5000")
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from backend import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    # migration légère : colonnes ajoutées après la première version (SQLite n'ajoute pas de colonne via create_all)
    from sqlalchemy import inspect, text
    cols = {c["name"] for c in inspect(engine).get_columns("programs")}
    with engine.begin() as cx:
        for col in ("plc_model", "plc_version"):
            if col not in cols:
                cx.execute(text(f"ALTER TABLE programs ADD COLUMN {col} VARCHAR(60) NOT NULL DEFAULT ''"))
        if "format_ref" not in cols:
            cx.execute(text("ALTER TABLE programs ADD COLUMN format_ref VARCHAR(32) NOT NULL DEFAULT ''"))
