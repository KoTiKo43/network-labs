# ============================================================
# Один образ для всех python-компонентов форума
# (API Service, gRPC Service, Notification Service, init-контейнер).
# Разница между контейнерами - только команда запуска в docker-compose.yml.
# Сборка: docker compose build  (или сразу docker compose up --build)
# ============================================================
FROM python:3.12-slim

# PYTHONUNBUFFERED=1  - print() сразу виден в "docker compose logs" (иначе
#                       буферизуется и логи "запаздывают");
# PYTHONDONTWRITEBYTECODE - не плодить .pyc внутри контейнера;
# PIP_NO_CACHE_DIR    - не хранить кэш pip, образ меньше.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Рабочая директория ВНУТРИ контейнера - корень проекта
WORKDIR /app

# Сначала копируем ТОЛЬКО requirements.txt: пока он не менялся, Docker
# берёт кэшированный слой и зависимости не переустанавливаются
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Теперь весь остальной код проекта
COPY . .

# Порты, которые слушают сервисы внутри контейнера (публикация наружу -
# в docker-compose.yml). Это строка-документация, она ничего не открывает.
EXPOSE 8000 8001 50051

# Команду запуска каждому контейнеру задаёт docker-compose.yml.
# Значение по умолчанию - просто заглушка.
CMD ["python", "-m", "notification_service.main"]
