"""Подключение к PostgreSQL"""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Формат: postgresql+psycopg2://<логин>:<пароль>@<хост>:<порт>/<имя_бд>
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://forum_user:forum_pass@localhost:5432/forum_db",
)

ECHO_SQL = os.getenv("SQL_ECHO", "0") == "1"

# Engine - пул соединений с СУБД. echo=True покажет все SQL-запросы
engine = create_engine(DATABASE_URL, pool_pre_ping=True, echo=ECHO_SQL)

# Фабрика сессий: autoflush=False - не отправлять SQL до commit; expire_on_commit=False -
# объекты остаются читаемыми после commit
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

# Базовый класс всех моделей - хранит метаданные таблиц
Base = declarative_base()


# Точка получения сессии; гарантированно закрывает её
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
