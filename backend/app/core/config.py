from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"  # was missing; logging.py reads settings.log_level
    SECRET_KEY: str = "dev-secret-change-in-prod"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Groq LLM
    GROQ_API_KEY: str = ''
    GROQ_MODEL_NAME: str = "openai/gpt-oss-120b"

    # Multilingual Embeddings (EN / FR / Darija)
    EMBEDDING_MODEL_NAME: str = "BAAI/bge-m3"

    # PostgreSQL
    DATABASE_URL: str = (
        "postgresql+asyncpg://support_admin:support_secret_pass@postgres:5432/ecommerce_support"
    )

    # Redis
    REDIS_URL: str = "redis://redis:6379/0"

    # Qdrant
    QDRANT_URL: str = "http://qdrant:6333"
    QDRANT_COLLECTION: str = "company_kb"

    @property
    def log_level(self) -> str:
        return self.LOG_LEVEL


settings = Settings()
