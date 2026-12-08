"""Публикатор событий в RabbitMQ"""
import json
import os
import threading

import pika

# amqp://<логин>:<пароль>@<хост>:<порт>/<vhost>; %2F - закодированный "/"
RABBITMQ_URL = os.getenv(
    "RABBITMQ_URL",
    "amqp://guest:guest@127.0.0.1:5672/%2F",
)

# Direct-exchange: событие адресуется ключом (= имя события); новый
# потребитель просто заводит свою очередь и биндится на нужные ключи.
EXCHANGE = "forum.events"


class EventPublisher:
    """Потокобезопасный публикатор с ленивым соединением и реконнектом."""

    def __init__(self, url: str = RABBITMQ_URL):
        self._url = url
        self._conn: pika.BlockingConnection | None = None
        self._lock = threading.Lock()

    # внутреннее: живое соединение + объявленный exchange
    def _connection(self) -> pika.BlockingConnection:
        if self._conn is None or self._conn.is_closed:
            params = pika.URLParameters(self._url)
            # heartbeat=0: долгий простой между событиями не должен
            # убивать соединение (RabbitMQ не закрывает idle-каналы)
            params.heartbeat = 0
            self._conn = pika.BlockingConnection(params)
            self._conn.channel().exchange_declare(
                exchange=EXCHANGE, exchange_type="direct", durable=True)
            print(f"[events] соединение с брокером установлено: {self._url}")
        return self._conn

    def _close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    # публичное API
    def publish(self, routing_key: str, payload: dict) -> bool:
        """Опубликовать событие. False = брокер недоступен (вызывающий
        продолжает работать - см. докстринг модуля)."""
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        with self._lock:                       # threadpool -> один сокет
            for attempt in (1, 2):             # 2-я попытка после реконнекта
                try:
                    channel = self._connection().channel()
                    channel.basic_publish(
                        exchange=EXCHANGE,
                        routing_key=routing_key,
                        body=body,
                        properties=pika.BasicProperties(
                            content_type="application/json",
                            delivery_mode=2,   # persist: переживёт рестарт брокера
                        ),
                    )
                    print(f"[events] опубликовано: {routing_key} "
                          f"-> user {payload.get('recipient_id')}")
                    return True
                except pika.exceptions.AMQPError as err:
                    self._close()
                    if attempt == 2:
                        print(f"[events] ! брокер недоступен "
                              f"({err.__class__.__name__}): событие "
                              f"'{routing_key}' не опубликовано, "
                              f"запрос пользователя не затронут")
                        return False
        return False


# Один экземпляр на процесс, импортируется роутерами
publisher = EventPublisher()
