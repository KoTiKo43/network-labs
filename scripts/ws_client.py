"""Консольный клиент уведомлений

Третий процесс в цепочке: логинится в API Service, подключается к
Notification Service по WebSocket и печатает уведомления в реальном
времени. Запуск из корня репо:

    python scripts/ws_client.py --username alice
    python scripts/ws_client.py --username bob --password qwerty123 \
        --api http://localhost:8000 --ws ws://localhost:8001
"""
import argparse
import asyncio
import json
import urllib.error
import urllib.request

import websockets


def login(api_url: str, username: str, password: str) -> str:
    """POST /login в API Service -> JWT (обычный REST-вызов)"""
    body = json.dumps({"username": username, "password": password}).encode()
    req = urllib.request.Request(
        api_url.rstrip("/") + "/login", data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())["access_token"]


async def listen_once(ws_url: str, token: str, username: str) -> None:
    """Одно подключение: печатает уведомления, пока сокет не закроется"""
    uri = f"{ws_url.rstrip('/')}/ws?token={token}"
    async with websockets.connect(uri) as ws:
        print(f"[ws] подключено как {username}; жду уведомления\n")
        async for raw in ws:
            data = json.loads(raw)
            if data["type"] == "hello":
                if data["unread"]:
                    print(f"[история] непрочитанных при подключении: "
                          f"{data['unread']}")
            elif data["type"] == "notification":
                print(f"[уведомление] {data['message']}")
                print(f"              ({data['event']}, "
                      f"RabbitMQ -> WebSocket)\n")


async def listen(ws_url: str, token: str, username: str) -> None:
    """Цикл подключений"""
    attempt = 0
    while True:
        try:
            await listen_once(ws_url, token, username)
            attempt = 0          # соединение закрыто штатно - начинаем счёт заново
        except (websockets.ConnectionClosed, ConnectionError, OSError) as err:
            reason = getattr(err, "rcvd", None) or err
            print(f"[ws] соединение закрыто ({reason}); "
                  f"переподключение через 3 с...")
            attempt += 1
            await asyncio.sleep(3)


def main() -> None:
    parser = argparse.ArgumentParser(description="WS-клиент уведомлений")
    parser.add_argument("--username", required=True)
    parser.add_argument("--password", default="qwerty123")
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--ws", default="ws://localhost:8001")
    args = parser.parse_args()

    token = login(args.api, args.username, args.password)
    print(f"[api] логин {args.username}: ok")
    try:
        asyncio.run(listen(args.ws, token, args.username))
    except KeyboardInterrupt:
        print("\n[ws] отключение")


if __name__ == "__main__":
    main()
