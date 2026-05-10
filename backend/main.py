from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from google.cloud import firestore

from core.config import settings
from api.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = firestore.AsyncClient(project=settings.GOOGLE_CLOUD_PROJECT)
    yield
    await app.state.db.close()


app = FastAPI(title="The Stream API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(router)
