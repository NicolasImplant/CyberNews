from fastapi import Request
from repositories.firestore_repo import EventRepository
from services.event_service import EventService
from core.config import settings


def get_event_service(request: Request) -> EventService:
    repo = EventRepository(
        db=request.app.state.db,
        collection=settings.FIRESTORE_COLLECTION,
    )
    return EventService(repo)
