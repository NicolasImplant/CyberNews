from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Google Cloud / Firestore
    GOOGLE_CLOUD_PROJECT: str
    FIRESTORE_COLLECTION: str = "events"

    # API server
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:3000"

    # Worker — ingesta de noticias (NEWS_API_KEY validada en el worker, no al arrancar la API)
    NEWS_API_PROVIDER: str = "gnews"
    NEWS_API_KEY: str = ""
    NEWS_FETCH_INTERVAL_HOURS: int = 6
    NEWS_BATCH_SIZE: int = 50
    NEWS_API_LANG: str = "en"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",")]


settings = Settings()
