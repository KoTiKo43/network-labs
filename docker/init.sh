#!/bin/sh
# ============================================================
# Одноразовая инициализация БД (контейнер "init").
#   1) применяет миграции Alembic (создаёт схему: 0001 + 0002);
#   2) засевает тестовые данные (admin/alice/bob/troll и т.д.).
# Контейнер завершается с кодом 0, и только после этого compose
# запускает api и notification (depends_on: service_completed_successfully).
# Скрипт безопасно переносит повторный "docker compose up": если данные
# уже засеяны, шаг seed пропускается (иначе упал бы на unique-конфликте).
# ============================================================
set -e   # любая ошибка => немедленный выход с ненулевым кодом,
         # зависимые сервисы не стартуют (это и нужно увидеть в логах)

echo "[init] 1/2 применяю миграции Alembic..."
alembic upgrade head

echo "[init] 2/2 проверяю тестовые данные..."
if python -c "
from database.db import SessionLocal
from database import models
with SessionLocal() as db:
    if db.query(models.User).filter_by(username='admin').first() is None:
        raise SystemExit(1)
print('[init] данные уже есть - seed пропускаю')
"; then
    : # сиды на месте, ничего не делаем
else
    echo "[init] пустая база - засеваю (python -m database.seed)..."
    python -m database.seed
fi

echo "[init] база готова. Контейнер init завершается (код 0)."
