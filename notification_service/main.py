"""Точка входа Notification Service: WebSocket + фоновый консьюмер.

Отдельный процесс, запуск из корня репо:

    python -m notification_service.main
    или: uvicorn notification_service.main:app --port 8001

Интерфейсы:
    GET  /          - браузерный тестовый клиент (static/index.html)
    GET  /health    - состояние + кто сейчас онлайн
    WS   /ws?token= - поток уведомлений для вошедшего пользователя

Аутентификация WS: JWT передаётся query-параметром - браузерный
JavaScript не умеет добавлять заголовки при открытии WebSocket, а
передавать токен первым сообщением менее наглядно. Токен тот же, что
выдаёт POST /login API Service (общий SECRET_KEY).

Запуск консьюмера идёт через lifespan: таска живёт, пока жив процесс.
"""
import asyncio
import json
import os
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import jwt
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from api.security import decode_access_token
from database import models
from database.db import SessionLocal
from . import storage
from .consumer import consume_forever
from .manager import manager

NOTIFICATION_PORT = int(os.getenv("NOTIFICATION_PORT", "8001"))


def check_user(user_id: int) -> tuple[int, str] | None:
    """Пользователь токена существует и не забанен? (выполняется в потоке)"""
    with SessionLocal() as db:
        user = db.get(models.User, user_id)
        if user is None or user.is_banned:
            return None
        return user.id, user.username


@asynccontextmanager
async def lifespan(app: FastAPI):
    consumer_task = asyncio.create_task(consume_forever())
    yield
    consumer_task.cancel()
    with suppress(asyncio.CancelledError):
        await consumer_task


def create_app() -> FastAPI:
    app = FastAPI(
        title="Киберспортивный форум - Notification Service",
        version="1.0.0",
        lifespan=lifespan,
        description="ЛР4: консюмер RabbitMQ + WebSocket-доставка уведомлений.",
    )

    @app.get("/", include_in_schema=False)
    def index():
        """Простейший браузерный клиент для демонстрации WS."""
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    @app.get("/health", tags=["service"])
    def health():
        """Живость сервиса; online_users - кто сейчас держит WS."""
        return {"status": "ok", "service": "notification",
                "online_users": manager.online_users()}

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket, token: str = Query(...)):
        # Handshake обязан пройти до любого close - иначе часть клиентов
        # не увидит причину отказа (особенность протокола, не наша воля).
        await ws.accept()

        # 1) токен -> id пользователя
        try:
            payload = decode_access_token(token)
            user_id = int(payload["sub"])
        except (jwt.InvalidTokenError, KeyError, ValueError, TypeError):
            await ws.close(code=1008, reason="Невалидный или истёкший токен")
            return

        # 2) пользователь жив и не забанен (SQL - в отдельном потоке)
        user = await asyncio.to_thread(check_user, user_id)
        if user is None:
            await ws.close(code=1008, reason="Пользователь не найден или забанен")
            return
        user_id, username = user

        manager.connect(user_id, ws)
        print(f"[ws] + {username} (user_id={user_id}); "
              f"онлайн: {manager.online_users()}")

        # 3) всё, что накопилось, пока клиент был оффлайн
        unread = await asyncio.to_thread(storage.fetch_unread, user_id)
        await ws.send_text(json.dumps({
            "type": "hello", "username": username,
            "unread": len(unread), }, ensure_ascii=False))
        for item in unread:
            await ws.send_text(json.dumps(
                {**item, "type": "notification"}, ensure_ascii=False))

        # 4) держим соединение: клиент может слать ping
        try:
            while True:
                text = await ws.receive_text()
                if text == "ping":
                    await ws.send_text(json.dumps({"type": "pong"}))
        except WebSocketDisconnect:
            manager.disconnect(user_id, ws)
            print(f"[ws] - {username} (user_id={user_id}); "
                  f"онлайн: {manager.online_users()}")

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=NOTIFICATION_PORT)
