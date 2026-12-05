from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import get_settings
from app.routes import chat, summarize, webpage


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="WebSage AI-Powered Web Research Assistant RAG Backend",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list(),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(webpage.router)
    app.include_router(chat.router)
    app.include_router(summarize.router)

    @app.get("/health")
    async def health_check() -> dict[str, str]:
        return {
            "status": "ok",
            "llm_provider": settings.llm_provider,
            "vector_database": settings.vector_database,
            "embedding_model": settings.embedding_model,
        }

    return app


app = create_app()
