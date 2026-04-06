from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.redis_util import close_redis, get_redis, init_redis
from app.core.exceptions import AppError
from app.core.logging import configure_logging, get_logger
from app.db.session import engine
from sqlalchemy import text

configure_logging()
log = get_logger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    init_redis(settings.redis_url)
    yield
    await close_redis()
    await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Bodha LMS API", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; img-src 'self' data: https://lh3.googleusercontent.com; "
            "connect-src 'self'"
        )
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
        return response

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        import uuid

        rid = str(uuid.uuid4())
        request.state.request_id = rid
        response = await call_next(request)
        response.headers["X-Request-Id"] = rid
        return response

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": {"code": exc.code, "message": exc.message},
            },
        )

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        log.error("unhandled_error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred"},
            },
        )

    @app.get("/health")
    async def health():
        db_ok = False
        redis_ok = False
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            db_ok = True
        except Exception:
            pass
        try:
            await get_redis().ping()
            redis_ok = True
        except Exception:
            pass
        status_code = 200 if db_ok and redis_ok else 503
        return JSONResponse(
            status_code=status_code,
            content={
                "success": status_code == 200,
                "data": {"database": db_ok, "redis": redis_ok},
            },
        )

    # Routers registered after creation to avoid circular imports
    from app.routers import (
        admin,
        ask,
        auth,
        awards,
        learn,
        leaderboard,
        pomodoro,
        quiz,
        resources,
        search,
        topics,
    )

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(topics.router, prefix="/api/v1")
    app.include_router(resources.router, prefix="/api/v1")
    app.include_router(admin.router, prefix="/api/v1")
    app.include_router(ask.router, prefix="/api/v1")
    app.include_router(learn.router, prefix="/api/v1")
    app.include_router(quiz.router, prefix="/api/v1")
    app.include_router(search.router, prefix="/api/v1")
    app.include_router(leaderboard.router, prefix="/api/v1")
    app.include_router(awards.router, prefix="/api/v1")
    app.include_router(pomodoro.router, prefix="/api/v1")

    return app


app = create_app()
