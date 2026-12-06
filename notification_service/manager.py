"""Реестр активных WebSocket-подключений.

Ключ - id пользователя (из JWT), значение - МНОЖЕСТВО сокетов: один
пользователь может быть подключен с телефона и с браузера одновременно.
Рассылка идёт всем его устройствам; умершие соединения вычищаются на месте.
"""
import json
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        self._connections: dict[int, set[WebSocket]] = {}

    def connect(self, user_id: int, ws: WebSocket) -> None:
        self._connections.setdefault(user_id, set()).add(ws)

    def disconnect(self, user_id: int, ws: WebSocket) -> None:
        sockets = self._connections.get(user_id)
        if sockets is None:
            return
        sockets.discard(ws)
        if not sockets:
            self._connections.pop(user_id, None)

    async def send_to_user(self, user_id: int, data: dict) -> int:
        """Доставить сообщение всем активным сокетам пользователя.

        Возвращает число доставок (0 = пользователь оффлайн - уведомление
        уже сохранено в БД и уйдёт при следующем подключении).
        """
        sockets = self._connections.get(user_id)
        if not sockets:
            return 0
        text = json.dumps(data, ensure_ascii=False)
        delivered = 0
        dead: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_text(text)
                delivered += 1
            except Exception:          # сокет закрылся, не дождавшись disconnect
                dead.append(ws)
        for ws in dead:
            self.disconnect(user_id, ws)
        return delivered

    def online_users(self) -> list[int]:
        """Кто сейчас подключён (для /health - наглядно на демо)."""
        return sorted(self._connections)


# Один экземпляр на процесс: им пользуются и WS-эндпоинт, и консьюмер.
manager = ConnectionManager()
