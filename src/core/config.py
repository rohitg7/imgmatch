from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://paintdrop:paintdrop@localhost:5432/paintdrop"
    STORAGE_PATH: str = "./storage"
    API_KEY_HEADER: str = "X-API-Key"
    LOG_LEVEL: str = "INFO"
    GEMINI_API_KEY: str = ""
    EMBEDDING_MODEL: str = "google/siglip2-base-patch16-224"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
