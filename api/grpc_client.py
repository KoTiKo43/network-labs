"""gRPC-клиент: API Service вызывает Statistics Service (отдельный процесс).

Здесь всё общение с gRPC в одном месте. Роутеры api/routers/stats.py
вызывают простые функции get_top_posts / get_tag_stats / get_author_stats
и получают готовые списки словарей - про protobuf они знать не обязаны.

Адрес сервиса: переменная окружения GRPC_TARGET, по умолчанию
localhost:50051 (порт, на котором слушает grpc_service/stats_server.py).
"""
import os

import grpc

import stats_pb2
import stats_pb2_grpc

GRPC_TARGET = os.getenv("GRPC_TARGET", "localhost:50051")
GRPC_TIMEOUT = float(os.getenv("GRPC_TIMEOUT", "5"))  # секунды на вызов

# Канал создаём лениво и переиспользуем: одно HTTP/2-соединение на весь
# процесс, а не новое на каждый запрос.
_channel: grpc.Channel | None = None


class StatsUnavailableError(RuntimeError):
    """Statistics Service не отвечает (процесс не запущен или упал).

    Глобальный обработчик в api/main.py превращает её в HTTP 503."""

class StatsTimeoutError(RuntimeError):
    """Statistics Service не уложился в GRPC_TIMEOUT секунд.

    Глобальный обработчик в api/main.py превращает её в HTTP 504."""


def _stub() -> stats_pb2_grpc.StatisticsServiceStub:
    """Ленивое подключение: канал открывается при первом вызове."""
    global _channel
    if _channel is None:
        _channel = grpc.insecure_channel(GRPC_TARGET)
    return stats_pb2_grpc.StatisticsServiceStub(_channel)


def _call(method_name: str, request):
    """Обёртка: любой отказ транспорта превращаем в понятную ошибку."""
    try:
        return getattr(_stub(), method_name)(request, timeout=GRPC_TIMEOUT)
    except grpc.RpcError as err:
        if err.code() == grpc.StatusCode.UNAVAILABLE:
            raise StatsUnavailableError(
                f"Statistics Service недоступен по адресу {GRPC_TARGET} "
                f"(запущен ли python -m grpc_service.stats_server?)") from err
        if err.code() == grpc.StatusCode.DEADLINE_EXCEEDED:
            raise StatsTimeoutError(
                f"Statistics Service не ответил за {GRPC_TIMEOUT} с "
                f"({GRPC_TARGET})") from err
        raise  # прочие коды (DEADLINE_EXCEEDED и т.п.) отдаём как есть


def get_top_posts(limit: int = 10) -> list[dict]:
    resp = _call("GetTopPosts", stats_pb2.TopPostsRequest(limit=limit))
    return [{"post_id": r.post_id, "title": r.title,
             "likes_count": r.likes_count} for r in resp.posts]


def get_tag_stats() -> list[dict]:
    resp = _call("GetTagStats", stats_pb2.TagStatsRequest())
    return [{"tag": r.tag, "posts_count": r.posts_count}
            for r in resp.tags]


def get_author_stats(limit: int = 10) -> list[dict]:
    resp = _call("GetAuthorStats", stats_pb2.AuthorStatsRequest(limit=limit))
    return [{"username": r.username, "posts_count": r.posts_count,
             "comments_count": r.comments_count, "activity": r.activity}
            for r in resp.authors]
