"""Создание таблиц по моделям. Запуск: python init_db.py
С флагом --reset сначала удаляет старые таблицы со всеми данными."""
import sys

from database import Base, engine
import models

if __name__ == "__main__":
    if "--reset" in sys.argv:
        Base.metadata.drop_all(bind=engine)
        print("Старые таблицы удалены.")
    Base.metadata.create_all(bind=engine)
    print("Таблицы созданы:", ", ".join(sorted(Base.metadata.tables)))