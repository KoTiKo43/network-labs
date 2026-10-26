"""Теги: справочник (создание/удаление тегов - право ADMIN)."""
from fastapi import APIRouter, Depends

from api.schemas import TagPublic
from database import crud
from database.db import get_db

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("", response_model=list[TagPublic])
def list_tags(db=Depends(get_db)):
    return crud.list_tags(db)
