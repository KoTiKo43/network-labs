"""Statistics Service - gRPC-сервис статистики, ОТДЕЛЬНЫЙ процесс.

Это НЕ часть FastAPI-приложения: свой процесс, свой порт (50051), свои
сессии к той же базе PostgreSQL. API Service из api/main.py при обработке
запросов /stats/... вызывает методы этого сервиса по gRPC.

Запуск из КОРНЯ репозитория (второй терминал, пока uvicorn работает в первом):
    python -m grpc_service.stats_server

Логи каждого вызова печатаются в консоль этого процесса - это доказательство
того, что запрос HTTP -> gRPC действительно прошёл через отдельный сервис.
"""
import os
import traceback
from concurrent import futures

import grpc

import stats_pb2
import stats_pb2_grpc
from database import crud
from database.db import SessionLocal

GRPC_HOST = os.getenv("GRPC_HOST", "0.0.0.0")
GRPC_PORT = os.getenv("GRPC_PORT", "50051")


def clamp_limit(value: int, default: int = 10) -> int:
    """Обрезает limit в разумные границы (0 -> default, максимум 100)."""
    return max(1, min(value if value > 0 else default, 100))


def _abort_internal(context) -> None:
    """Ошибка БД/логики: печатаем полный traceback в КОНСОЛЬ сервиса и
    отдаём клиенту статус INTERNAL с человеческим описанием.

    Без этого обработчика клиент увидел бы безликий UNKNOWN."""
    traceback.print_exc()
    context.abort(grpc.StatusCode.INTERNAL,
                  "Statistics Service: внутренняя ошибка (см. лог сервиса)")


class StatisticsService(stats_pb2_grpc.StatisticsServiceServicer):
    """Реализация контракта из protos/stats.proto.

    Каждый метод: печать лога -> открытие своей сессии к PostgreSQL ->
    вызов готовой функции из database/crud.py -> упаковка строк в сообщение.
    """

    def GetTopPosts(self, request, context):
        limit = clamp_limit(request.limit)
        print(f"[gRPC] GetTopPosts(limit={limit})", flush=True)
        try:
            with SessionLocal() as db:
                rows = crud.top_posts_by_likes(db, limit=limit)
        except Exception:
            _abort_internal(context)
        return stats_pb2.TopPostsResponse(
            posts=[stats_pb2.PostStat(post_id=r.id,
                                      title=r.title,
                                      likes_count=r.likes_count)
                   for r in rows],
        )

    def GetTagStats(self, request, context):
        print("[gRPC] GetTagStats()", flush=True)
        try:
            with SessionLocal() as db:
                rows = crud.tag_stats(db)
        except Exception:
            _abort_internal(context)
        return stats_pb2.TagStatsResponse(
            tags=[stats_pb2.TagStat(tag=r.name, posts_count=r.posts_count)
                  for r in rows],
        )

    def GetAuthorStats(self, request, context):
        limit = clamp_limit(request.limit)
        print(f"[gRPC] GetAuthorStats(limit={limit})", flush=True)
        try:
            with SessionLocal() as db:
                rows = crud.author_stats(db, limit=limit)
        except Exception:
            _abort_internal(context)
        return stats_pb2.AuthorStatsResponse(
            authors=[stats_pb2.AuthorStat(username=r.username,
                                          posts_count=r.posts,
                                          comments_count=r.comments,
                                          activity=r.activity)
                     for r in rows],
        )


def serve() -> None:
    """Создаёт сервер, регистрирует сервис и слушает порт до Ctrl+C."""
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    stats_pb2_grpc.add_StatisticsServiceServicer_to_server(
        StatisticsService(), server)
    port = server.add_insecure_port(f"{GRPC_HOST}:{GRPC_PORT}")
    if port == 0:
        raise SystemExit(f"Порт {GRPC_PORT} занят - gRPC-сервер не запущен")
    server.start()
    print(f"Statistics Service запущен: gRPC-порт {GRPC_PORT} "
          f"(PostgreSQL через DATABASE_URL из database/db.py)", flush=True)
    print("Ожидание вызовов... (Ctrl+C - остановка)", flush=True)
    server.wait_for_termination()


if __name__ == "__main__":
    serve()
