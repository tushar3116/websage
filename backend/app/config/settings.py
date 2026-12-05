from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "WebSage API"
    app_version: str = "1.0.0"

    # LLM settings
    llm_provider: Literal["gemini", "openai"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Embedding and vector database settings
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    vector_database: Literal["faiss", "chroma"] = "faiss"

    # Chunking settings
    chunk_size: int = Field(default=1000, ge=100, le=8000)
    chunk_overlap: int = Field(default=200, ge=0, le=2000)

    # Storage & server
    vectorstore_dir: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parent.parent / "vectorstore"
    )
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "*"

    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    settings = Settings()
    settings.vectorstore_dir.mkdir(parents=True, exist_ok=True)
    return settings
