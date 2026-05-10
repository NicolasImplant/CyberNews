"""
Worker de ingesta: consume una API de noticias y escribe en Firestore.
Puede ejecutarse manualmente, via Cloud Scheduler, o como Pub/Sub trigger.

Uso:
    python -m workers.ingestion
"""

import asyncio
import time
import httpx
from google.cloud import firestore
from core.config import settings
from models.domain import TrapDocument

# Mapeo de categoría → accent_color y label
CATEGORY_META: dict[str, dict] = {
    "technology": {"accent_color": "#0D3D3D", "label": "Tech"},
    "science":    {"accent_color": "#0a1a3d", "label": "Ciencia"},
    "politics":   {"accent_color": "#1a0a2e", "label": "Política"},
    "economy":    {"accent_color": "#0a2d1a", "label": "Economía"},
    "culture":    {"accent_color": "#2d1a0a", "label": "Cultura"},
    "health":     {"accent_color": "#1a2d0a", "label": "Salud"},
    "world":      {"accent_color": "#1a1a2d", "label": "Mundo"},
}
DEFAULT_META = {"accent_color": "#1a1a1a", "label": "Noticia"}


def _map_priority(article: dict) -> int:
    """Prioridad basada en si el artículo tiene imagen y longitud del contenido."""
    has_image = bool(article.get("image"))
    content_len = len(article.get("content", ""))
    if has_image and content_len > 200:
        return 1
    if has_image or content_len > 100:
        return 2
    return 3


def _map_speed(priority: int) -> float:
    return {1: 0.8, 2: 1.0, 3: 1.2}.get(priority, 1.0)


def _parse_year(published_at: str) -> int:
    try:
        return int(published_at[:4])
    except (ValueError, TypeError):
        return 2024


async def _fetch_gnews(client: httpx.AsyncClient, batch_size: int) -> list[dict]:
    resp = await client.get(
        "https://gnews.io/api/v4/top-headlines",
        params={
            "token": settings.NEWS_API_KEY,
            "lang": "es",
            "max": batch_size,
        },
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json().get("articles", [])


async def _fetch_newsdata(client: httpx.AsyncClient, batch_size: int) -> list[dict]:
    resp = await client.get(
        "https://newsdata.io/api/1/news",
        params={
            "apikey": settings.NEWS_API_KEY,
            "language": "es",
            "size": batch_size,
        },
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json().get("results", [])


def _normalize_gnews(article: dict, category: str) -> dict:
    return {
        "title": article.get("title", ""),
        "content": article.get("description") or article.get("title", ""),
        "published_at": article.get("publishedAt", "2024"),
        "category": category,
        "image": article.get("image"),
    }


def _normalize_newsdata(article: dict) -> dict:
    cats = article.get("category") or []
    category = cats[0] if cats else "world"
    return {
        "title": article.get("title", ""),
        "content": article.get("description") or article.get("title", ""),
        "published_at": article.get("pubDate", "2024"),
        "category": category,
        "image": article.get("image_url"),
    }


def _to_trap_document(article: dict) -> TrapDocument:
    category = article["category"].lower()
    meta = CATEGORY_META.get(category, DEFAULT_META)
    priority = _map_priority(article)

    return TrapDocument(
        label=meta["label"],
        content=article["content"],
        year=_parse_year(article["published_at"]),
        category=category,
        accent_color=meta["accent_color"],
        weight="bold" if priority == 1 else "normal",
        speed_modifier=_map_speed(priority),
        priority=priority,
        timestamp=int(time.time() * 1000),
        status="pending",
    )


async def run_ingestion() -> None:
    if not settings.NEWS_API_KEY:
        raise RuntimeError(
            "[ingestion] NEWS_API_KEY no configurada. "
            "Añádela al archivo .env antes de ejecutar el worker."
        )

    db = firestore.AsyncClient(project=settings.GOOGLE_CLOUD_PROJECT)
    col = db.collection(settings.FIRESTORE_COLLECTION)
    batch_size = settings.NEWS_BATCH_SIZE

    async with httpx.AsyncClient() as client:
        if settings.NEWS_API_PROVIDER == "gnews":
            raw = await _fetch_gnews(client, batch_size)
            articles = [_normalize_gnews(a, "world") for a in raw]
        else:
            raw = await _fetch_newsdata(client, batch_size)
            articles = [_normalize_newsdata(a) for a in raw]

    traps = [_to_trap_document(a) for a in articles if a.get("content")]

    batch = db.batch()
    for trap in traps:
        ref = col.document()
        batch.set(ref, trap.model_dump())
    await batch.commit()

    print(f"[ingestion] {len(traps)} eventos escritos en Firestore.")
    await db.close()


if __name__ == "__main__":
    asyncio.run(run_ingestion())
