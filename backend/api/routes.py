from fastapi import APIRouter, Depends, Query
from typing import Optional
from models.domain import TrapResponse
from services.event_service import EventService
from api.dependencies import get_event_service

router = APIRouter()


@router.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@router.get("/events", response_model=list[TrapResponse])
async def fetch_events(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    category: Optional[str] = None,
    from_year: Optional[int] = None,
    to_year: Optional[int] = None,
    service: EventService = Depends(get_event_service),
) -> list[TrapResponse]:
    return await service.get_stream_events(
        limit=limit,
        offset=offset,
        category=category,
        from_year=from_year,
        to_year=to_year,
    )
