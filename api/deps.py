"""Зависимости FastAPI (Dependency Injection).

FastAPI вызывает функцию-зависимость ДО обработчика и передаёт ей параметры
следующих зависимостей. Цепочка на каждый защищённый запрос:

    get_db -> get_current_user -> (require_admin) -> обработчик
"""
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from api.security import ALGORITHM, SECRET_KEY, decode_access_token
from database import crud, models
from database.db import get_db

# Схема авторизации: ждём заголовок Authorization: Bearer <token>.
# auto_error=False - отдаём 401 вместо дефолтного 403.
bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> models.User:
    """Достаёт пользователя из JWT: проверка подписи -> поиск в БД -> не забанен."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется заголовок Authorization: Bearer <token>",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Токен истёк")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Недействительный токен")

    user = db.get(models.User, int(payload["sub"]))
    if user is None:
        raise HTTPException(status_code=401, detail="Пользователь токена не найден")
    if user.is_banned:
        raise HTTPException(status_code=403, detail="Учётная запись заблокирована")
    return user


def require_admin(user: models.User = Depends(get_current_user)) -> models.User:
    """Защита админских ручек: Depends(require_admin) в декораторе будет достаточно."""
    if user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Требуется роль ADMIN")
    return user
