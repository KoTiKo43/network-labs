"""Слой доступа к истории уведомлений (таблица notifications)"""
from datetime import datetime, timezone

from sqlalchemy import select, update

from database import models
from database.db import SessionLocal


def save_notification(recipient_id: int, event: str, message: str,
                      payload: dict) -> int:
    """Записать уведомление в историю. Возвращает его id"""
    with SessionLocal() as db:
        notification = models.Notification(
            recipient_id=recipient_id, event=event,
            message=message, payload=payload)
        db.add(notification)
        db.commit()
        db.refresh(notification)
        return notification.id


def fetch_unread(recipient_id: int, limit: int = 50) -> list[dict]:
    """Непрочитанные уведомления пользователя; помечает их прочитанными.

    "Прочитано = доставлено": как только уведомление ушло в активный
    WebSocket (или клиент подключился и получил накопленное) - считаем
    обработанным
    """
    with SessionLocal() as db:
        rows = db.scalars(
            select(models.Notification)
            .where(recipient_id == models.Notification.recipient_id,
                   ~models.Notification.is_read)
            .order_by(models.Notification.created_at)
            .limit(limit)
        ).all()
        if not rows:
            return []
        db.execute(
            update(models.Notification)
            .where(models.Notification.id.in_([n.id for n in rows]))
            .values(is_read=True)
        )
        db.commit()
        return [{
            "id": n.id,
            "event": n.event,
            "message": n.message,
            "payload": n.payload,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        } for n in rows]


def mark_read(*notification_ids: int) -> None:
    """Пометить уведомления прочитанными (после доставки в активный WS)"""
    if not notification_ids:
        return
    with SessionLocal() as db:
        db.execute(
            update(models.Notification)
            .where(models.Notification.id.in_(notification_ids))
            .values(is_read=True)
        )
        db.commit()


def count_unread(recipient_id: int) -> int:
    with SessionLocal() as db:
        from sqlalchemy import func
        return db.scalar(
            select(func.count(models.Notification.id))
            .where(recipient_id == models.Notification.recipient_id,
                   ~models.Notification.is_read)) or 0


# Момент "сейчас" в ISO нужен для сообщений, у которых нет времени из события
def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
