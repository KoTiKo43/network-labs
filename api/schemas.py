"""Pydantic-схемы: DTO для HTTP-запросов и ответов."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# Пользователи
class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50, examples=["alice"])
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # читать поля из ORM-объекта

    id: int
    username: str
    email: str
    role: str
    is_banned: bool
    created_at: datetime


class LoginRequest(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# Теги
class TagPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


# Посты
class PostCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    tag_names: list[str] = Field(default_factory=list, max_length=10)


class PostUpdate(BaseModel):
    """PATCH: переданы только те поля, которые меняем."""
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1)


class PostPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    likes_count: int
    created_at: datetime
    updated_at: datetime | None
    author: UserPublic
    tags: list[TagPublic] = []


# Комментарии
class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    parent_id: int | None = None      # ответ на комментарий, если есть


class CommentUpdate(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class CommentPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    post_id: int
    parent_id: int | None
    body: str
    created_at: datetime
    author: UserPublic


# Статистика (DTO поверх ответов gRPC-сервиса)
class PostStatPublic(BaseModel):
    post_id: int
    title: str
    likes_count: int


class TagStatPublic(BaseModel):
    tag: str
    posts_count: int


class AuthorStatPublic(BaseModel):
    username: str
    posts_count: int
    comments_count: int
    activity: int
