from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

# База данных будет лежать в папке backend
import os
from pathlib import Path
SQLALCHEMY_DATABASE_URL = os.getenv("LEAN_DATABASE_URL", "sqlite:///" + (Path(__file__).resolve().parents[1] / "lean_v02.db").as_posix())

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False, "timeout": 15}
)
@event.listens_for(engine, "connect")
def sqlite_constraints(connection, _):
    cursor=connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()