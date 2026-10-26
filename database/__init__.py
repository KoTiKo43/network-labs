"""Пакет слоя доступа к данным.

Импорт из любой точки проекта (FastAPI в ЛР2, Alembic) из корня репозитория:

    from database import Base, engine, SessionLocal, get_db
    from database import crud, models
"""
from database.db import Base, engine, SessionLocal, get_db

__all__ = ["Base", "engine", "SessionLocal", "get_db"]
