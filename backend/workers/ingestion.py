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

CATEGORY_META: dict[str, dict] = {
    "technology": {"accent_color": "#0D3D3D", "label": "Tech"},
    "cyber":      {"accent_color": "#003333", "label": "Cyber"},
    "science":    {"accent_color": "#0a1a3d", "label": "Ciencia"},
    "politics":   {"accent_color": "#1a0a2e", "label": "Política"},
    "economy":    {"accent_color": "#0a2d1a", "label": "Economía"},
    "culture":    {"accent_color": "#2d1a0a", "label": "Cultura"},
    "health":     {"accent_color": "#1a2d0a", "label": "Salud"},
    "world":      {"accent_color": "#1a1a2d", "label": "Mundo"},
}
DEFAULT_META = {"accent_color": "#1a1a1a", "label": "Noticia"}

# Temas GNews a consultar: (topic, max_articles)
# GNews topics: technology, world, nation, business, entertainment, sports, science, health
_GNEWS_TOPICS: list[tuple[str, int]] = [
    ("technology", 20),
    ("world", 20),
    ("nation", 10),
]

# Keywords para clasificación y filtrado
_CYBER_KW = {
    "cyber", "hack", "hacker", "hacking", "ransomware", "malware",
    "breach", "exploit", "vulnerability", "phishing", "botnet", "ddos",
    "zero-day", "zero day", "spyware", "surveillance", "infosec",
    "cybersecurity", "cyberattack", "cyberwar", "data leak", "data breach",
    "espionage", "wiretap", "nsa", "gchq", "apt group",
}
_CONFLICT_KW = {
    "war", "conflict", "military", "missile", "bomb", "airstrike",
    "troops", "invasion", "sanction", "nuclear", "drone strike",
    "weapon", "nato", "ukraine", "russia", "china", "iran", "israel",
    "gaza", "taiwan", "north korea", "army", "navy", "airforce",
    "casualt", "offensive", "frontline", "ceasefire", "occupation",
    "resistance", "blockade", "geopolit",
}
_TECH_KW = {
    "ai", "artificial intelligence", "machine learning", "llm", "gpt",
    "robot", "chip", "semiconductor", "quantum", "5g", "6g", "satellite",
    "software", "hardware", "startup", "tech", "algorithm", "compute",
    "gpu", "nvidia", "openai", "deepmind", "space", "launch",
}
# Artículos con estos términos dominantes se descartan si no hay nada de tech/cyber/conflict
_SKIP_DOMINANT_KW = {
    "nfl", "nba", "mlb", "nhl", "fifa", "premier league", "la liga",
    "formula 1", "f1 race", "celebrity", "kardashian", "bachelor",
    "reality show", "box office", "album chart", "fashion week",
    "make up", "beauty tips", "cooking recipe",
}


def _score_article(text: str) -> tuple[str, int]:
    """
    Devuelve (categoría_detectada, puntuación_de_relevancia).
    Mayor puntuación = más relevante para el feed.
    """
    t = text.lower()

    skip_hits = sum(1 for kw in _SKIP_DOMINANT_KW if kw in t)
    cyber_hits = sum(1 for kw in _CYBER_KW if kw in t)
    conflict_hits = sum(1 for kw in _CONFLICT_KW if kw in t)
    tech_hits = sum(1 for kw in _TECH_KW if kw in t)

    relevant_hits = cyber_hits + conflict_hits + tech_hits

    # Descartar si es dominantemente ruido y no tiene contenido relevante
    if skip_hits >= 2 and relevant_hits == 0:
        return "skip", 0

    if cyber_hits >= conflict_hits and cyber_hits >= tech_hits and cyber_hits > 0:
        return "cyber", cyber_hits * 3
    if conflict_hits >= tech_hits and conflict_hits > 0:
        return "world", conflict_hits * 2
    if tech_hits > 0:
        return "technology", tech_hits * 2

    # Sin keywords relevantes pero tampoco es ruido → pasa como world con baja prio
    if skip_hits == 0:
        return "world", 1
    return "skip", 0


def _map_priority(article: dict, relevance: int) -> int:
    has_image = bool(article.get("image"))
    content_len = len(article.get("content", ""))
    base = 1 if (has_image and content_len > 200) else (2 if (has_image or content_len > 100) else 3)
    # Artículos muy relevantes suben un nivel de prioridad
    if relevance >= 4 and base > 1:
        return base - 1
    return base


def _map_speed(priority: int) -> float:
    return {1: 0.8, 2: 1.0, 3: 1.2}.get(priority, 1.0)


def _parse_year(published_at: str) -> int:
    try:
        return int(published_at[:4])
    except (ValueError, TypeError):
        return 2024


async def _fetch_gnews_topic(
    client: httpx.AsyncClient,
    topic: str,
    max_articles: int,
) -> list[dict]:
    resp = await client.get(
        "https://gnews.io/api/v4/top-headlines",
        params={
            "token": settings.NEWS_API_KEY,
            "lang": settings.NEWS_API_LANG,
            "topic": topic,
            "max": max_articles,
        },
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json().get("articles", [])


async def _fetch_gnews(client: httpx.AsyncClient, _batch_size: int) -> list[dict]:
    seen_ids: set[str] = set()
    merged: list[dict] = []
    for topic, n in _GNEWS_TOPICS:
        try:
            batch = await _fetch_gnews_topic(client, topic, n)
            for art in batch:
                aid = art.get("id") or art.get("url", "")
                if aid not in seen_ids:
                    seen_ids.add(aid)
                    merged.append(art)
        except Exception as exc:
            print(f"[ingestion] advertencia: fallo en topic '{topic}' — {exc}")
        await asyncio.sleep(1.5)  # free plan: ~1 req/s
    return merged


async def _fetch_newsdata(client: httpx.AsyncClient, batch_size: int) -> list[dict]:
    resp = await client.get(
        "https://newsdata.io/api/1/news",
        params={
            "apikey": settings.NEWS_API_KEY,
            "language": settings.NEWS_API_LANG,
            "size": batch_size,
        },
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json().get("results", [])


def _normalize_gnews(article: dict) -> dict | None:
    text = f"{article.get('title', '')} {article.get('description', '')}"
    category, relevance = _score_article(text)
    if category == "skip":
        return None
    return {
        "title": article.get("title", ""),
        "content": article.get("description") or article.get("title", ""),
        "published_at": article.get("publishedAt", "2024"),
        "category": category,
        "image": article.get("image"),
        "relevance": relevance,
    }


def _normalize_newsdata(article: dict) -> dict | None:
    text = f"{article.get('title', '')} {article.get('description', '')}"
    category, relevance = _score_article(text)
    if category == "skip":
        return None
    cats = article.get("category") or []
    # Si newsdata ya tiene una categoría válida, úsala salvo que el scorer detecte algo más específico
    provider_cat = cats[0].lower() if cats else None
    final_cat = category if category != "world" else (provider_cat or "world")
    return {
        "title": article.get("title", ""),
        "content": article.get("description") or article.get("title", ""),
        "published_at": article.get("pubDate", "2024"),
        "category": final_cat,
        "image": article.get("image_url"),
        "relevance": relevance,
    }


def _to_trap_document(article: dict) -> TrapDocument:
    category = article["category"].lower()
    meta = CATEGORY_META.get(category, DEFAULT_META)
    priority = _map_priority(article, article.get("relevance", 1))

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
            articles = [n for a in raw if (n := _normalize_gnews(a)) is not None]
        else:
            raw = await _fetch_newsdata(client, batch_size)
            articles = [n for a in raw if (n := _normalize_newsdata(a)) is not None]

    # Ordenar por relevancia desc antes de escribir
    articles.sort(key=lambda a: a.get("relevance", 0), reverse=True)

    traps = [_to_trap_document(a) for a in articles if a.get("content")]

    batch = db.batch()
    for trap in traps:
        ref = col.document()
        batch.set(ref, trap.model_dump())
    await batch.commit()

    by_cat: dict[str, int] = {}
    for t in traps:
        by_cat[t.category] = by_cat.get(t.category, 0) + 1
    print(f"[ingestion] {len(traps)} eventos escritos — {by_cat}")
    db.close()


if __name__ == "__main__":
    asyncio.run(run_ingestion())
