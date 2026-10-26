"""JWT-токены: выпуск и проверка.

claims:
  sub  - subject: id пользователя (кому выдан);
  role - роль на момент входа (для быстрой проверки без похода в БД);
  exp  - expiry: время смерти токена (UTC); протухший токен не принимается.
"""
import os
from datetime import datetime, timedelta, timezone

import jwt

# Секрет подписи. В dev - значение по умолчанию
SECRET_KEY = os.getenv("JWT_SECRET", "dev-secret-change-me")
ALGORITHM = "HS256"                       # HMAC-SHA256: один секрет и на подпись, и на проверку
ACCESS_TOKEN_EXPIRE_MINUTES = 60


def create_access_token(user) -> str:
    """Подписать токен для пользователя (sub=id, role, exp=+60 минут)."""
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Проверить подпись и срок; вернуть claims.

    Бросает jwt.ExpiredSignatureError / jwt.InvalidTokenError,
    которые ловит зависимость get_current_user и отдаёт 401.
    """
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
