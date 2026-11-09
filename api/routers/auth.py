"""Регистрация и вход: POST /register, POST /login."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.schemas import LoginRequest, Token, UserCreate, UserPublic
from api.security import create_access_token
from database import crud
from database.db import get_db

router = APIRouter(tags=["auth"])


@router.post("/register", response_model=UserPublic, status_code=201)
def register(data: UserCreate, db: Session = Depends(get_db)):
    try:
        return crud.register_user(db, data.username, data.email, data.password)
    except ValueError as err:
        # дубль имени/гонка регистрации - конфликт с существующим ресурсом
        raise HTTPException(status_code=409, detail=str(err))


@router.post("/login", response_model=Token)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    try:
        user = crud.login_user(db, data.username, data.password)
    except ValueError as err:
        raise HTTPException(status_code=401, detail=str(err))
    return Token(access_token=create_access_token(user))
