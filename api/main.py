"""Точка входа FastAPI: сборка приложения из роутеров.

Запуск из корня репозитория:
    uvicorn api.main:app --reload
"""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from api.routers import auth, comments, posts, tags, users
from database import crud


def create_app() -> FastAPI:
    app = FastAPI(
        title="Киберспортивный форум - API",
        version="1.0.0",
        description="REST API поверх слоя данных. "
                    "Аутентификация: POST /login, затем заголовок "
                    "Authorization: Bearer <token>.",
    )

    # Роутеры: каждый файл - своя группа эндпоинтов (в /docs видно по тегам)
    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(posts.router)
    app.include_router(comments.router)
    app.include_router(tags.router)

    # Глобальный маппинг исключения бизнес-слоя на HTTP-код:
    # AccessDeniedError из crud -> 403 Forbidden (везде, где забыли ловить явно)
    @app.exception_handler(crud.AccessDeniedError)
    async def access_denied_handler(request: Request, exc: crud.AccessDeniedError):
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    @app.get("/health", tags=["service"])
    def health():
        """Живость сервиса для мониторинга/балансировщика."""
        return {"status": "ok"}

    return app


app = create_app()
