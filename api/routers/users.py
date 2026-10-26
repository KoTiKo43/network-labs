"""Пользователи: /users/me, список (ADMIN), бан/разбан (ADMIN)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.deps import get_current_user, require_admin
from api.schemas import UserPublic
from database import crud, models
from database.db import get_db

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserPublic)
def me(user: models.User = Depends(get_current_user)):
    """Кто я по текущему токену."""
    return user


@router.get("", response_model=list[UserPublic],
            dependencies=[Depends(require_admin)])
def list_users(db: Session = Depends(get_db)):
    """Список всех пользователей - только ADMIN."""
    return crud.list_users(db)


@router.post("/{user_id}/ban", response_model=UserPublic,
             dependencies=[Depends(require_admin)])
def ban_user(user_id: int, db: Session = Depends(get_db),
             admin: models.User = Depends(get_current_user)):
    user = crud.admin_ban_user(db, admin, user_id, banned=True)
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return user


@router.delete("/{user_id}/ban", response_model=UserPublic,
               dependencies=[Depends(require_admin)])
def unban_user(user_id: int, db: Session = Depends(get_db),
               admin: models.User = Depends(get_current_user)):
    user = crud.admin_ban_user(db, admin, user_id, banned=False)
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return user
