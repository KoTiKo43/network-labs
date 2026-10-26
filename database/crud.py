"""CRUD-операции и бизнес-функции."""
from datetime import datetime, timezone

import bcrypt
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from database import models


# ---------- Хэширование паролей ----------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


class AccessDeniedError(PermissionError):
    """Действие разрешено только владельцу ресурса или роли ADMIN."""

# ---------- Проверка прав ----------
def require_admin(user: models.User | None) -> None:
    """Роль ADMIN проверяется на уровне бизнес-логики.

    В ЛР2 роль дополнительно будет проверяться по claims JWT-токена;
    здесь - повторная проверка на стороне слоя доступа к данным
    """
    if user is None or user.role != "ADMIN":
        raise AccessDeniedError("Требуется роль ADMIN")

def can_modify(owner_id: int, user: models.User) -> bool:
    """Свои ресурсы пользователь меняет сам; ADMIN - любые."""
    return user.id == owner_id or user.role == "ADMIN"


# ---------- Пользователи: CRUD ----------
def create_user(db: Session, username: str, email: str, password: str,
                role: str = "USER") -> models.User:
    """CREATE: пароль хэшируем, роль по умолчанию USER."""
    user = models.User(username=username, email=email,
                       password_hash=hash_password(password), role=role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_user(db: Session, user_id: int) -> models.User | None:
    """READ по первичному ключу."""
    return db.get(models.User, user_id)


def get_user_by_username(db: Session, username: str) -> models.User | None:
    return db.scalar(select(models.User).where(username == models.User.username))


def list_users(db: Session) -> list[models.User]:
    return db.scalars(select(models.User).order_by(models.User.id)).all()


def update_user(db: Session, user_id: int, **fields) -> models.User | None:
    """UPDATE произвольных полей: update_user(db, 5, role='ADMIN')."""
    user = db.get(models.User, user_id)
    if user is None:
        return None
    for key, value in fields.items():
        setattr(user, key, value)
    db.commit()
    db.refresh(user)
    return user


def ban_user(db: Session, user_id: int, banned: bool = True) -> models.User | None:
    """Блокировка администратором."""
    return update_user(db, user_id, is_banned=banned)

def admin_ban_user(db: Session, admin: models.User,
                   user_id: int, banned: bool = True) -> models.User | None:
    """Блокировки от имени администратора: только роль ADMIN."""
    require_admin(admin)
    return update_user(db, user_id, is_banned=banned)

def delete_user(db: Session, user_id: int) -> bool:
    """DELETE: каскад уберёт посты/комментарии пользователя."""
    user = db.get(models.User, user_id)
    if user is None:
        return False
    db.delete(user)
    db.commit()
    return True


# ---------- Регистрация и вход ----------
def register_user(db: Session, username: str, email: str, password: str) -> models.User:
    if get_user_by_username(db, username) is not None:
        raise ValueError(f"Имя пользователя '{username}' уже занято")
    try:
        return create_user(db, username, email, password)
    except IntegrityError:
        # Гонка: конкурентный запрос успел вставить это же имя между нашей
        # проверкой и INSERT. Последнее слово - за UNIQUE-ограничением в БД.
        db.rollback()
        raise ValueError(f"Имя пользователя '{username}' уже занято")


def login_user(db: Session, username: str, password: str) -> models.User:
    user = get_user_by_username(db, username)
    if user is None or not verify_password(password, user.password_hash):
        raise ValueError("Неверное имя пользователя или пароль")
    if user.is_banned:
        raise ValueError("Учётная запись заблокирована администратором")
    return user


# ---------- Теги ----------
def create_tag(db: Session, name: str) -> models.Tag:
    tag = models.Tag(name=name)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


def get_or_create_tags(db: Session, names: list[str]) -> list[models.Tag]:
    """Находит теги по именам, отсутствующие создаёт.
    flush() отправляет INSERT, не завершая транзакцию - становятся доступны id."""
    tags = []
    for name in names:
        tag = db.scalar(select(models.Tag).where(name == models.Tag.name))
        if tag is None:
            tag = models.Tag(name=name)
            db.add(tag)
            db.flush()
        tags.append(tag)
    return tags


def rename_tag(db: Session, tag_id: int, new_name: str) -> models.Tag | None:
    tag = db.get(models.Tag, tag_id)
    if tag is None:
        return None
    tag.name = new_name
    db.commit(); db.refresh(tag)
    return tag


def delete_tag(db: Session, tag_id: int) -> bool:
    tag = db.get(models.Tag, tag_id)
    if tag is None:
        return False
    db.delete(tag)   # каскад снимет тег со всех постов (post_tags)
    db.commit()
    return True


def list_tags(db: Session) -> list[models.Tag]:
    return db.scalars(select(models.Tag).order_by(models.Tag.name)).all()


# ---------- Посты ----------
def create_post(db: Session, author_id: int, title: str, content: str,
                tag_names: list[str] | None = None) -> models.Post:
    """Пост и его связи с тегами сохраняются в ОДНОЙ транзакции."""
    post = models.Post(author_id=author_id, title=title, content=content)
    if tag_names:
        post.tags = get_or_create_tags(db, tag_names)
    db.add(post); db.commit(); db.refresh(post)
    return post


def get_post(db: Session, post_id: int) -> models.Post | None:
    return db.get(models.Post, post_id)


def get_post_details(db: Session, post_id: int) -> models.Post | None:
    """Карточка поста: автор и теги одним запросом."""
    return db.scalar(
        select(models.Post)
        .options(joinedload(models.Post.author), joinedload(models.Post.tags))
        .where(post_id == models.Post.id)
    )


def list_posts(db: Session, tag_name: str | None = None,
               offset: int = 0, limit: int = 20) -> list[models.Post]:
    """Лента: свежие сверху, фильтр по тегу, пагинация."""
    stmt = (select(models.Post)
            .options(joinedload(models.Post.author),
                     selectinload(models.Post.tags))
            .order_by(models.Post.created_at.desc())
            .offset(offset).limit(limit))
    if tag_name:
        stmt = stmt.where(models.Post.tags.any(models.Tag.name == tag_name))
    return db.scalars(stmt).all()


def update_post(db: Session, post_id: int, **fields) -> models.Post | None:
    """PATCH своего поста: поля + обязательная простановка updated_at."""
    post = db.get(models.Post, post_id)
    if post is None:
        return None
    for key, value in fields.items():
        setattr(post, key, value)
    post.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(post)
    return post

def update_own_post(db: Session, user: models.User,
                    post_id: int, **fields) -> models.Post | None:
    """UPDATE своего поста; чужой пост редактирует только ADMIN."""
    post = db.get(models.Post, post_id)
    if post is None:
        return None
    if not can_modify(post.author_id, user):
        raise AccessDeniedError("Изменять пост может только автор или ADMIN")
    for key, value in fields.items():
        setattr(post, key, value)
    post.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(post)
    return post


def set_post_tags(db: Session, post_id: int, tag_names: list[str]) -> models.Post | None:
    post = db.get(models.Post, post_id)
    if post is None:
        return None
    post.tags = get_or_create_tags(db, tag_names)
    db.commit(); db.refresh(post)
    return post


def delete_post(db: Session, post_id: int) -> bool:
    post = db.get(models.Post, post_id)
    if post is None:
        return False
    db.delete(post)
    db.commit()
    return True

def delete_own_post(db: Session, user: models.User, post_id: int) -> bool:
    """DELETE своего поста; чужой пост удаляет только ADMIN."""
    post = db.get(models.Post, post_id)
    if post is None:
        return False
    if not can_modify(post.author_id, user):
        raise AccessDeniedError("Удалять пост может только автор или ADMIN")
    db.delete(post)
    db.commit()
    return True


# ---------- Лайки ----------
def like_post(db: Session, post_id: int) -> int | None:
    """Атомарный инкремент на стороне SQL: UPDATE ... SET likes_count = likes_count + 1.
    Никаких гонок при параллельных запросах; None = поста нет."""
    result = db.execute(
        update(models.Post)
        .where(post_id == models.Post.id)
        .values(likes_count=models.Post.likes_count + 1)
    )
    db.commit()
    if result.rowcount == 0:
        return None
    return db.scalar(select(models.Post.likes_count).where(post_id == models.Post.id))


def unlike_post(db: Session, post_id: int) -> int | None:
    result = db.execute(
        update(models.Post)
        .where(post_id == models.Post.id)
        .values(likes_count=func.greatest(models.Post.likes_count - 1, 0))  # не ниже нуля
    )
    db.commit()
    if result.rowcount == 0:
        return None
    return db.scalar(select(models.Post.likes_count).where(post_id == models.Post.id))


# ---------- Комментарии ----------
def create_comment(db: Session, post_id: int, author_id: int, body: str,
                   parent_id: int | None = None) -> models.Comment:
    """CREATE комментария; parent_id задаёт ответ (вложенную ветку)."""
    if parent_id is not None:
        parent = db.get(models.Comment, parent_id)
        if parent is None or parent.post_id != post_id:
            raise ValueError("Родительский комментарий не найден в этом посте")
    comment = models.Comment(post_id=post_id, author_id=author_id,
                             body=body, parent_id=parent_id)
    db.add(comment); db.commit(); db.refresh(comment)
    return comment

def update_comment(db: Session, comment_id: int, **fields) -> models.Comment | None:
    """UPDATE комментария без проверки прав"""
    comment = db.get(models.Comment, comment_id)
    if comment is None:
        return None
    for key, value in fields.items():
        setattr(comment, key, value)
    db.commit(); db.refresh(comment)
    return comment

def update_own_comment(db: Session, user: models.User,
                       comment_id: int, body: str) -> models.Comment | None:
    """UPDATE своего комментария; чужой - только ADMIN."""
    comment = db.get(models.Comment, comment_id)
    if comment is None:
        return None
    if not can_modify(comment.author_id, user):
        raise AccessDeniedError("Изменять комментарий может только автор или ADMIN")
    comment.body = body
    db.commit(); db.refresh(comment)
    return comment

def delete_own_comment(db: Session, user: models.User, comment_id: int) -> bool:
    """DELETE своего комментария; чужой - только ADMIN."""
    comment = db.get(models.Comment, comment_id)
    if comment is None:
        return False
    if not can_modify(comment.author_id, user):
        raise AccessDeniedError("Удалять комментарий может только автор или ADMIN")
    db.delete(comment); db.commit()
    return True


def list_comments(db: Session, post_id: int, offset: int = 0, limit: int = 20):
    """Первая страница комментариев - по составному индексу (post_id, created_at)."""
    stmt = (select(models.Comment)
            .options(joinedload(models.Comment.author))
            .where(post_id == models.Comment.post_id)
            .order_by(models.Comment.created_at.asc())
            .offset(offset).limit(limit))
    return db.scalars(stmt).all()


def delete_comment(db: Session, comment_id: int) -> bool:
    comment = db.get(models.Comment, comment_id)
    if comment is None:
        return False
    db.delete(comment); db.commit()
    return True


# ---------- Статистика ----------
def top_posts_by_likes(db: Session, limit: int = 10):
    stmt = (select(models.Post.id, models.Post.title, models.Post.likes_count)
            .order_by(models.Post.likes_count.desc(), models.Post.id)
            .limit(limit))
    return db.execute(stmt).all()


def tag_stats(db: Session):
    """Сколько постов у каждого тега."""
    stmt = (select(models.Tag.name,
                   func.count(models.post_tags.c.post_id).label("posts_count"))
            .join(models.post_tags, models.post_tags.c.tag_id == models.Tag.id, isouter=True)
            .group_by(models.Tag.name)
            .order_by(func.count(models.post_tags.c.post_id).desc()))
    return db.execute(stmt).all()


def author_stats(db: Session, limit: int = 10):
    """Рейтинг авторов: посты + комментарии."""
    posts_count = (select(func.count(models.Post.id))
                   .where(models.Post.author_id == models.User.id)
                   .correlate(models.User).scalar_subquery())
    comments_count = (select(func.count(models.Comment.id))
                      .where(models.Comment.author_id == models.User.id)
                      .correlate(models.User).scalar_subquery())
    stmt = (select(models.User.username,
                   posts_count.label("posts"),
                   comments_count.label("comments"),
                   (posts_count + comments_count).label("activity"))
            .order_by((posts_count + comments_count).desc())
            .limit(limit))
    return db.execute(stmt).all()
