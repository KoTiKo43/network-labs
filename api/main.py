"""Точка входа FastAPI: сборка приложения из роутеров.

Запуск из корня репозитория:
    uvicorn api.main:app --reload
"""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from api import grpc_client
from api.routers import auth, comments, posts, stats, tags, users
from database import crud


def create_app() -> FastAPI:
    app = FastAPI(
        title="Киберспортивный форум - API",
        version="1.0.0",
        description="REST API поверх слоя данных. "
                    "Аутентификация: POST /login, затем заголовок "
                    "Authorization: Bearer <token>. "
                    "Статистика /stats/... идёт через gRPC-сервис "
                    "(grpc_service/stats_server.py, отдельный процесс).",
    )

    # Браузерный клиент Notification Service (страница :8001)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Роутеры: каждый файл - своя группа эндпоинтов (в /docs видно по тегам)
    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(posts.router)
    app.include_router(comments.router)
    app.include_router(tags.router)
    app.include_router(stats.router)   # данные отдаёт gRPC Statistics Service

    # Глобальный маппинг исключения бизнес-слоя на HTTP-код:
    # AccessDeniedError из crud -> 403 Forbidden (везде, где забыли ловить явно)
    @app.exception_handler(crud.AccessDeniedError)
    async def access_denied_handler(request: Request, exc: crud.AccessDeniedError):
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    # gRPC-сервис статистики не запущен / упал -> 503 Service Unavailable
    @app.exception_handler(grpc_client.StatsUnavailableError)
    async def stats_unavailable_handler(request: Request,
                                        exc: grpc_client.StatsUnavailableError):
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    # gRPC-вызов не уложился в таймаут -> 504 Gateway Timeout
    @app.exception_handler(grpc_client.StatsTimeoutError)
    async def stats_timeout_handler(request: Request,
                                    exc: grpc_client.StatsTimeoutError):
        return JSONResponse(status_code=504, content={"detail": str(exc)})

    @app.get("/health", tags=["service"])
    def health():
        """Живость сервиса для мониторинга/балансировщика."""
        return {"status": "ok"}

    return app


app = create_app()
