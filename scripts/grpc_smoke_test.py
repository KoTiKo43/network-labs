"""Прямая проверка Statistics Service по gRPC, минуя HTTP.

Запуск из КОРНЯ репозитория (gRPC-сервис должен быть запущен в другом терминале):
    python scripts/grpc_smoke_test.py
"""
import sys
from pathlib import Path

# Гарантируем, что корень репозитория в sys.path - тогда import stats_pb2
# и import database.* работают, откуда бы скрипт ни запустили.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import grpc

import stats_pb2
import stats_pb2_grpc

TARGET = "localhost:50051"


def main() -> None:
    channel = grpc.insecure_channel(TARGET)
    grpc.channel_ready_future(channel).result(timeout=5)
    print(f"Соединение с Statistics Service установлено: {TARGET}\n")
    stub = stats_pb2_grpc.StatisticsServiceStub(channel)

    print("1) GetTopPosts(limit=3)")
    resp = stub.GetTopPosts(stats_pb2.TopPostsRequest(limit=3), timeout=5)
    for p in resp.posts:
        print(f"   {p.likes_count:>3} лайков  [{p.post_id}] {p.title}")
    print()

    print("2) GetTagStats()")
    resp = stub.GetTagStats(stats_pb2.TagStatsRequest(), timeout=5)
    for t in resp.tags:
        print(f"   {t.tag}: {t.posts_count} постов")
    print()

    print("3) GetAuthorStats(limit=5)")
    resp = stub.GetAuthorStats(stats_pb2.AuthorStatsRequest(limit=5), timeout=5)
    for a in resp.authors:
        print(f"   {a.username}: постов {a.posts_count}, "
              f"комментариев {a.comments_count}, активность {a.activity}")

    print("\nВсе три gRPC-вызова успешны.")


if __name__ == "__main__":
    try:
        main()
    except grpc.RpcError as err:
        print(f"\nОшибка gRPC: {err.code().name}. "
              f"Запущен ли python -m grpc_service.stats_server?")
        sys.exit(1)
