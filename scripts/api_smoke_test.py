"""Проверка полной цепочки HTTP -> API Service -> gRPC -> PostgreSQL.

Запуск из КОРНЯ репозитория (оба сервиса должны быть запущены):
    python scripts/api_smoke_test.py

Скрипт использует только стандартную библиотеку (urllib), дополнительных
пакетов не требует. При остановленном gRPC-сервисе покажет ответ 503 -
это ожидаемое поведение (см. шаг проверки отказоустойчивости).
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

BASE = "http://localhost:8000"


def get(path: str) -> None:
    print(f"--- GET {path}")
    try:
        with urllib.request.urlopen(BASE + path, timeout=10) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            print(f"HTTP {resp.status}")
            print(json.dumps(body, ensure_ascii=False, indent=2))
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8")
        print(f"HTTP {err.code}  <- {body}")
    print()


def main() -> None:
    get("/health")                       # живость API Service
    get("/stats/top-posts?limit=3")      # HTTP -> gRPC GetTopPosts -> SQL
    get("/stats/tags")                   # HTTP -> gRPC GetTagStats -> SQL
    get("/stats/authors?limit=5")        # HTTP -> gRPC GetAuthorStats -> SQL


if __name__ == "__main__":
    main()
