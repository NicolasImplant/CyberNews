from repositories.firestore_repo import EventRepository
from models.domain import TrapResponse


class EventService:
    def __init__(self, repo: EventRepository):
        self._repo = repo

    async def get_stream_events(
        self,
        limit: int,
        offset: int = 0,
        category: str | None = None,
        from_year: int | None = None,
        to_year: int | None = None,
    ) -> list[TrapResponse]:
        return await self._repo.get_events(
            limit=limit,
            offset=offset,
            category=category,
            from_year=from_year,
            to_year=to_year,
        )
