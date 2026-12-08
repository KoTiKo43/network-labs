"""Посты: лента, карточка, создание, правка, удаление, лайки, комментарии."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.deps import get_current_user
from api.schemas import (CommentCreate, CommentPublic, PostCreate,
                         PostPublic, PostUpdate)
from database import crud, models
from database.db import get_db
from messaging.publisher import publisher

router = APIRouter(prefix="/posts", tags=["posts"])


@router.get("", response_model=list[PostPublic])
def feed(tag: str | None = None, limit: int = 20, offset: int = 0,
         db: Session = Depends(get_db)):
    """Лента: свежие сверху; ?tag=cs2 - фильтр, ?limit/&offset - пагинация."""
    return crud.list_posts(db, tag_name=tag,
                           limit=min(limit, 100), offset=max(offset, 0))


@router.post("", response_model=PostPublic, status_code=201)
def create_post(data: PostCreate,
                user: models.User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    return crud.create_post(db, user.id, data.title, data.content,
                            data.tag_names or None)


@router.get("/{post_id}", response_model=PostPublic)
def get_post(post_id: int, db: Session = Depends(get_db)):
    post = crud.get_post_details(db, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Пост не найден")
    return post


@router.patch("/{post_id}", response_model=PostPublic)
def update_post(post_id: int, data: PostUpdate,
                user: models.User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    fields = data.model_dump(exclude_none=True) # меняются только переданные поля
    try:
        post = crud.update_own_post(db, user, post_id, **fields)
    except crud.AccessDeniedError:
        raise HTTPException(status_code=403,
                            detail="Изменять пост может только автор или ADMIN")
    if post is None:
        raise HTTPException(status_code=404, detail="Пост не найден")
    return post


@router.delete("/{post_id}", status_code=204)
def delete_post(post_id: int,
                user: models.User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    try:
        deleted = crud.delete_own_post(db, user, post_id)
    except crud.AccessDeniedError:
        raise HTTPException(status_code=403,
                            detail="Удалять пост может только автор или ADMIN")
    if not deleted:
        raise HTTPException(status_code=404, detail="Пост не найден")


# Лайки
@router.post("/{post_id}/like")
def like_post(post_id: int, db: Session = Depends(get_db),
              user: models.User = Depends(get_current_user)):
    post = crud.get_post(db, post_id) # автор поста нужен для события
    if post is None:
        raise HTTPException(status_code=404, detail="Пост не найден")
    likes = crud.like_post(db, post_id)
    # Событие "пост залайкан" (автор поста узнаёт об этом в реальном
    # времени). Свой пост не лайкаем себе же в уведомления.
    if post.author_id != user.id:
        publisher.publish("post.liked", {
            "event": "post.liked",
            "recipient_id": post.author_id,
            "actor": {"id": user.id, "username": user.username},
            "post": {"id": post.id, "title": post.title},
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
    return {"post_id": post_id, "likes_count": likes}


@router.post("/{post_id}/unlike")
def unlike_post(post_id: int, db: Session = Depends(get_db),
                user: models.User = Depends(get_current_user)):
    likes = crud.unlike_post(db, post_id)
    if likes is None:
        raise HTTPException(status_code=404, detail="Пост не найден")
    return {"post_id": post_id, "likes_count": likes}


# Комментарии
@router.get("/{post_id}/comments", response_model=list[CommentPublic])
def list_comments(post_id: int, db: Session = Depends(get_db)):
    if crud.get_post(db, post_id) is None:
        raise HTTPException(status_code=404, detail="Пост не найден")
    return crud.list_comments(db, post_id)


@router.post("/{post_id}/comments", response_model=CommentPublic, status_code=201)
def create_comment(post_id: int, data: CommentCreate,
                   user: models.User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    post = crud.get_post(db, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Пост не найден")
    try:
        comment = crud.create_comment(db, post_id, user.id, data.body,
                                      parent_id=data.parent_id)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))

    # Событие публикуется после коммита в crud.create_comment
    notified: set[int] = set()          # кому уже уходит уведомление
    actor = {"id": user.id, "username": user.username}
    now = datetime.now(timezone.utc).isoformat()

    # 1) ответ на чужой комментарий -> уведомляем автора ветки
    if data.parent_id is not None:
        parent = db.get(models.Comment, data.parent_id)
        if parent is not None and parent.author_id != user.id:
            publisher.publish("comment.replied", {
                "event": "comment.replied",
                "recipient_id": parent.author_id,
                "actor": actor,
                "post": {"id": post.id, "title": post.title},
                "comment_id": comment.id,
                "created_at": now,
            })
            notified.add(parent.author_id)

    # 2) комментарий под чужим постом -> уведомляем автора поста.
    # Если он уже получил уведомление-ответ - не дублируем.
    if post.author_id != user.id and post.author_id not in notified:
        publisher.publish("post.commented", {
            "event": "post.commented",
            "recipient_id": post.author_id,
            "actor": actor,
            "post": {"id": post.id, "title": post.title},
            "comment_id": comment.id,
            "created_at": now,
        })
    return comment
