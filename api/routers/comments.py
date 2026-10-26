"""Комментарии: правка и удаление (автор или ADMIN)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.deps import get_current_user
from api.schemas import CommentPublic, CommentUpdate
from database import crud, models
from database.db import get_db

router = APIRouter(tags=["comments"])


@router.patch("/comments/{comment_id}", response_model=CommentPublic)
def update_comment(comment_id: int, data: CommentUpdate,
                   user: models.User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    try:
        updated = crud.update_own_comment(db, user, comment_id, data.body)
    except crud.AccessDeniedError:
        raise HTTPException(status_code=403,
                            detail="Изменять комментарий может только автор или ADMIN")
    if updated is None:
        raise HTTPException(status_code=404, detail="Комментарий не найден")
    return updated


@router.delete("/comments/{comment_id}", status_code=204)
def delete_comment(comment_id: int,
                   user: models.User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    try:
        deleted = crud.delete_own_comment(db, user, comment_id)
    except crud.AccessDeniedError:
        raise HTTPException(status_code=403,
                            detail="Удалять комментарий может только автор или ADMIN")
    if not deleted:
        raise HTTPException(status_code=404, detail="Комментарий не найден")
