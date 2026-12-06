"""Статистика форума: данные отдаёт gRPC-сервис"""
from fastapi import APIRouter, Query

from api import grpc_client
from api.schemas import AuthorStatPublic, PostStatPublic, TagStatPublic

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/top-posts", response_model=list[PostStatPublic])
def top_posts(limit: int = Query(10, ge=1, le=100)):
    """GET /stats/top-posts?limit=5 - топ постов по лайкам (через gRPC)."""
    return grpc_client.get_top_posts(limit=limit)


@router.get("/tags", response_model=list[TagStatPublic])
def tag_stats():
    """GET /stats/tags - число постов у каждого тега (через gRPC)."""
    return grpc_client.get_tag_stats()


@router.get("/authors", response_model=list[AuthorStatPublic])
def author_stats(limit: int = Query(10, ge=1, le=100)):
    """GET /stats/authors?limit=5 - рейтинг авторов (через gRPC)."""
    return grpc_client.get_author_stats(limit=limit)
