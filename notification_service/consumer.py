"""Консьюмер RabbitMQ: события форума -> уведомления пользователям."""
import asyncio
import json
import os

import aio_pika
from aio_pika import ExchangeType

from . import storage
from .manager import manager

RABBITMQ_URL = os.getenv(
    "RABBITMQ_URL",
    "amqp://guest:guest@127.0.0.1:5672/%2F",
)
EXCHANGE = "forum.events"
QUEUE = "forum.notifications"
ROUTING_KEYS = ("post.commented", "comment.replied", "post.liked")

# Тексты уведомлений: API публикует сырые факты ("кто" и "над чем"),
# а как их показать пользователю - знает Notification Service.
TEMPLATES = {
    "post.commented":  "{actor} прокомментировал ваш пост «{title}»",
    "comment.replied": "{actor} ответил на ваш комментарий "
                       "к посту «{title}»",
    "post.liked":      "{actor} оценил ваш пост «{title}»",
}


def build_message(event: dict) -> str:
    """Сырое событие -> человекочитаемый текст уведомления."""
    template = TEMPLATES.get(event.get("event"), "Новое событие: {event}")
    return template.format(
        actor=event.get("actor", {}).get("username", "кто-то"),
        title=event.get("post", {}).get("title", "…"),
        event=event.get("event", "?"),
    )


async def handle_event(message: aio_pika.IncomingMessage) -> None:
    """Один шаг конвейера: разобрать -> сохранить -> доставить."""
    try:
        event = json.loads(message.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        # битое сообщение снова ack-аем: снова и снова обрабатывать его
        # бессмысленно (poison message), очередь не должна затыкаться
        print(f"[consumer] ! битое сообщение отброшено: {message.body[:80]!r}")
        return

    recipient_id = event.get("recipient_id")
    if recipient_id is None:
        print(f"[consumer] ! событие без recipient_id отброшено: {event}")
        return

    text = build_message(event)
    print(f"[consumer] {message.routing_key}: {text}")

    # 1) история: даже если пользователь оффлайн, уведомление не потеряется
    notification_id = await asyncio.to_thread(
        storage.save_notification,
        recipient_id, event.get("event", "unknown"), text, event)

    # 2) доставка всем активным сокетам получателя
    delivered = await manager.send_to_user(recipient_id, {
        "type": "notification",
        "id": notification_id,
        "event": event.get("event"),
        "message": text,
        "payload": event,
        "created_at": event.get("created_at") or storage.now_iso(),
    })
    if delivered:
        # доставлено в реальном времени -> считаем прочитанным, иначе
        # уведомление пришло бы повторно при следующем подключении
        await asyncio.to_thread(storage.mark_read, notification_id)
    print(f"[consumer]    -> user {recipient_id}: "
          f"{'доставлено в WS' if delivered else 'оффлайн, сохранено в истории'}")


async def consume_forever() -> None:
    """Жизненный цикл консюмера: подключение + вечное потребление."""
    while True:
        try:
            connection = await aio_pika.connect_robust(RABBITMQ_URL)
        except Exception as err:                      # брокер ещё не поднялся
            print(f"[consumer] брокер недоступен ({err.__class__.__name__}), "
                  f"повтор через 5 с")
            await asyncio.sleep(5)
            continue

        try:
            channel = await connection.channel()
            await channel.set_qos(prefetch_count=10)
            await channel.declare_exchange(EXCHANGE, type=ExchangeType.DIRECT,
                                            durable=True)
            queue = await channel.declare_queue(QUEUE, durable=True)
            for key in ROUTING_KEYS:
                await queue.bind(EXCHANGE, key)
            print(f"[consumer] слушаю очередь {QUEUE} "
                  f"(keys={list(ROUTING_KEYS)})")
            async with queue.iterator() as messages:
                async for message in messages:
                    async with message.process():     # ack после обработки
                        await handle_event(message)
        except asyncio.CancelledError:
            await connection.close()
            raise
        except Exception as err:                      # неожиданный обрыв
            print(f"[consumer] соединение потеряно "
                  f"({err.__class__.__name__}), переподключаюсь...")
            await asyncio.sleep(3)
