"""Inicialização do FastAPI, CORS, lifespan e registro dos routers."""

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api_keys.router import router as api_keys_router
from app.assistant.router import router as assistant_router
from app.auth.router import router as auth_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.redis import close_redis
from app.disciplines.router import router as disciplines_router
from app.feedback.router import router as feedback_router
from app.schedule.router import router as schedule_router
from app.simulator.router import router as simulator_router


@asynccontextmanager
async def _lifespan(app: FastAPI):
    settings = get_settings()
    app.state.suap_http_client = httpx.AsyncClient(
        base_url=settings.suap_base_url,
        timeout=settings.suap_timeout_seconds,
    )
    app.state.gemini_http_client = httpx.AsyncClient(
        base_url=settings.gemini_base_url,
        timeout=settings.gemini_timeout_seconds,
    )
    try:
        yield
    finally:
        await app.state.suap_http_client.aclose()
        await app.state.gemini_http_client.aclose()
        await close_redis()


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(title="Alume API", version="0.1.0", lifespan=_lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def _security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    register_exception_handlers(app)
    app.include_router(auth_router)
    app.include_router(disciplines_router)
    app.include_router(schedule_router)
    app.include_router(simulator_router)
    app.include_router(api_keys_router)
    app.include_router(assistant_router)
    app.include_router(feedback_router)

    @app.get("/health", tags=["infra"])
    async def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
