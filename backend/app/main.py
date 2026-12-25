"""FastAPI application factory and lifespan orchestration."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api import ask, auth, chat, matches, platform, predictions
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.db.seed import seed_initial_data
from app.db.session import create_all_tables, get_engine, init_db, session_scope
from app.realtime.infra import RealtimeInfra
from app.realtime.manager import ConnectionManager
from app.realtime.websocket import router as ws_router
from app.schemas.contracts import HealthResponse
from app.services.ai.provider import LLMClient, NoOpLLMClient, build_llm_client
from app.workers.ai_worker import AIWorker
from app.workers.outbox import OutboxPublisher
from app.workers.simulator import MatchSimulator

logger = logging.getLogger(__name__)


def create_app(override_settings: Settings | None = None) -> FastAPI:
    settings = override_settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(settings.database_url)
        if settings.is_sqlite or settings.app_env == "test":
            create_all_tables()
        with session_scope() as db:
            seed_initial_data(db, settings)

        infra = RealtimeInfra(settings.redis_url)
        ws_manager = ConnectionManager()
        llm = build_llm_client(settings)
        if not settings.ai_background_enabled:
            bg_llm: LLMClient = NoOpLLMClient()
        elif settings.ai_background_provider:
            bg_llm = build_llm_client(settings, provider=settings.ai_background_provider)
        else:
            bg_llm = llm
        outbox = OutboxPublisher(infra)
        ai_worker = AIWorker(bg_llm, outbox)
        simulators: dict[str, MatchSimulator] = {}

        def simulator_for(match_id: str) -> MatchSimulator:
            if match_id not in simulators:
                simulators[match_id] = MatchSimulator(
                    match_id=match_id,
                    infra=infra,
                    outbox=outbox,
                    ai_worker=ai_worker,
                    interval_seconds=settings.simulator_ball_interval_seconds,
                )
            return simulators[match_id]

        infra.subscribe_local(ws_manager.broadcast)
        await infra.start()
        outbox.start()
        ai_worker.start()

        app.state.settings = settings
        app.state.infra = infra
        app.state.ws_manager = ws_manager
        app.state.gemini = llm
        app.state.llm = llm
        app.state.outbox = outbox
        app.state.ai_worker = ai_worker
        app.state.simulator_for = simulator_for

        if settings.simulator_enabled:
            demo_sim = simulator_for(settings.demo_match_id)
            demo_sim.start()

        logger.info(
            "Krikbuzz Live backend ready",
            extra={
                "fields": {
                    "env": settings.app_env,
                    "db_dialect": get_engine().dialect.name,
                    "redis_connected": infra.is_redis_connected,
                    "ai_provider": llm.provider_label if llm.is_configured else "deterministic",
                    "ai_background_provider": (
                        bg_llm.provider_label if bg_llm.is_configured else "deterministic"
                    ),
                    "simulator_enabled": settings.simulator_enabled,
                }
            },
        )
        try:
            yield
        finally:
            for sim in list(simulators.values()):
                await sim.stop()
            await ai_worker.stop()
            await outbox.stop()
            await infra.stop()
            if bg_llm is not llm:
                await bg_llm.aclose()
            await llm.aclose()
            logger.info("Krikbuzz Live backend shut down cleanly")

    app = FastAPI(
        title="Krikbuzz Live API",
        version="1.0.0",
        description="Real-time AI-powered cricket match centre",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health", response_model=HealthResponse, tags=["health"])
    def health() -> HealthResponse:
        # Strict contract: returns EXACTLY {"status": "ok"}
        return HealthResponse(status="ok")

    @app.get("/api/health/ready", tags=["health"])
    async def health_ready() -> dict:
        db_ok = False
        try:
            with session_scope() as db:
                db.execute(text("SELECT 1"))
            db_ok = True
        except Exception:
            db_ok = False
        infra: RealtimeInfra = app.state.infra
        ws_manager: ConnectionManager = app.state.ws_manager
        return {
            "status": "ready" if db_ok else "degraded",
            "database": "ok" if db_ok else "error",
            "pubsub": "redis/valkey" if infra.is_redis_connected else "in_memory_fallback",
            "ai_provider": (
                app.state.llm.provider_label
                if app.state.llm.is_configured
                else "deterministic_fallback"
            ),
            "ws_clients": await ws_manager.client_count(),
        }

    app.include_router(auth.router)
    app.include_router(platform.router)
    app.include_router(matches.router)
    app.include_router(predictions.router)
    app.include_router(chat.router)
    app.include_router(ask.router)
    app.include_router(ws_router)

    return app


app = create_app()
