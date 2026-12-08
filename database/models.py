"""ORM-модели: users, posts, comments, tags, post_tags."""
from sqlalchemy import (
    JSON, BigInteger, Boolean, CheckConstraint, Column, DateTime,
    ForeignKey, Index, Integer, String, Table, Text, func,
)
from sqlalchemy.orm import relationship

from database.db import Base

# Таблица-связка M:N "посты-теги"
post_tags = Table(
    "post_tags",
    Base.metadata,
    Column("post_id", BigInteger, ForeignKey("posts.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id",  BigInteger, ForeignKey("tags.id",  ondelete="CASCADE"), primary_key=True),
    Index("ix_post_tags_tag_id", "tag_id"),
)

# Таблица пользователей
class User(Base):
    __tablename__ = "users"

    id            = Column(BigInteger().with_variant(Integer, "sqlite"),
                           primary_key=True, autoincrement=True)
    username      = Column(String(50),  nullable=False, unique=True)
    email         = Column(String(255), nullable=False, unique=True)
    password_hash = Column(String(255), nullable=False)                       # хэш bcrypt
    role          = Column(String(20), nullable=False, default="USER", server_default="USER")
    is_banned     = Column(Boolean, nullable=False, default=False, server_default="false")
    created_at    = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    posts    = relationship("Post",    back_populates="author",  cascade="all, delete-orphan")
    comments = relationship("Comment", back_populates="author",  cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("role IN ('USER', 'ADMIN')", name="ck_users_role"),
    )

    def __repr__(self):
        return f"<User id={self.id} username={self.username!r} role={self.role}>"


class Post(Base):
    __tablename__ = "posts"

    id          = Column(BigInteger().with_variant(Integer, "sqlite"),
                         primary_key=True, autoincrement=True)
    author_id   = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"),
                         nullable=False, index=True)
    title       = Column(String(200), nullable=False)
    content     = Column(Text, nullable=False)
    likes_count = Column(Integer, nullable=False, default=0, server_default="0")
    created_at  = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at  = Column(DateTime(timezone=True), nullable=True)

    author   = relationship("User",    back_populates="posts")
    comments = relationship("Comment", back_populates="post", cascade="all, delete-orphan")
    tags     = relationship("Tag", secondary=post_tags, back_populates="posts")  # M:N через post_tags

    __table_args__ = (
        Index("ix_posts_created_at", "created_at"),  # индекс для сортировки ленты
    )


class Comment(Base):
    __tablename__ = "comments"

    id         = Column(BigInteger().with_variant(Integer, "sqlite"),
                        primary_key=True, autoincrement=True)
    post_id    = Column(BigInteger, ForeignKey("posts.id", ondelete="CASCADE"),
                         nullable=False, index=True)
    author_id  = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"),
                         nullable=False, index=True)
    parent_id  = Column(BigInteger, ForeignKey("comments.id", ondelete="CASCADE"),
                        nullable=True, index=True) # Ответ на комментарий
    body       = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    post   = relationship("Post", back_populates="comments")
    author = relationship("User", back_populates="comments")

    parent = relationship("Comment", remote_side=[id], back_populates="replies")
    replies = relationship("Comment", back_populates="parent", cascade="all, delete-orphan")

    __table_args__ = (
        # составной индекс для постраничной выборки комментариев поста
        Index("ix_comments_post_created_at", "post_id", "created_at"),
    )

class Tag(Base):
    __tablename__ = "tags"

    id   = Column(BigInteger().with_variant(Integer, "sqlite"),
                  primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, unique=True)

    posts = relationship("Post", secondary=post_tags, back_populates="tags")

class Notification(Base):
    __tablename__ = "notifications"

    id           = Column(BigInteger().with_variant(Integer, "sqlite"),
                          primary_key=True, autoincrement=True)
    recipient_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"),
                          nullable=False, index=True)  # чьё уведомление
    event        = Column(String(50), nullable=False)  # post.commented / ...
    message      = Column(Text, nullable=False)        # готовый текст для клиента
    payload      = Column(JSON, nullable=True)         # исходное событие целиком
    is_read      = Column(Boolean, nullable=False, default=False,
                          server_default="false")
    created_at   = Column(DateTime(timezone=True), nullable=False,
                          server_default=func.now())

    # каскад удаления пользователя
    recipient = relationship("User")

    def __repr__(self):
        return (f"<Notification id={self.id} user={self.recipient_id} "
                f"event={self.event!r} read={self.is_read}>")
