from google.cloud.firestore_v1 import AsyncClient, AsyncCollectionReference, Query
from models.domain import TrapResponse, TrapDocument


class EventRepository:
    def __init__(self, db: AsyncClient, collection: str):
        self._db = db
        self._col: AsyncCollectionReference = db.collection(collection)

    async def get_events(
        self,
        limit: int,
        offset: int = 0,
        category: str | None = None,
        from_year: int | None = None,
        to_year: int | None = None,
    ) -> list[TrapResponse]:
        query = self._col

        if category:
            query = query.where("category", "==", category)
        if from_year is not None:
            query = query.where("year", ">=", from_year)
        if to_year is not None:
            query = query.where("year", "<=", to_year)

        # Nota: filtros combinados sobre campos distintos requieren
        # índices compuestos en Firestore (firebase console → Indexes).
        query = query.order_by("year", direction=Query.DESCENDING)

        if offset > 0:
            # offset() cobra lecturas por documentos saltados;
            # para lotes grandes migrar a cursor-based pagination (start_after).
            query = query.offset(offset)

        query = query.limit(limit)

        results: list[TrapResponse] = []
        async for doc in query.stream():
            data = doc.to_dict()
            results.append(
                TrapResponse(
                    id=doc.id,
                    label=data["label"],
                    content=data["content"],
                    year=data["year"],
                    category=data["category"],
                    accent_color=data["accent_color"],
                    weight=data["weight"],
                    speed_modifier=data["speed_modifier"],
                    priority=data["priority"],
                )
            )
        return results

    async def add_events_batch(self, events: list[TrapDocument]) -> int:
        batch = self._db.batch()
        for event in events:
            ref = self._col.document()
            batch.set(ref, event.model_dump())
        await batch.commit()
        return len(events)
