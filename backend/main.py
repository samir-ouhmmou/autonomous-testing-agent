from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from backend.api.projects import router as projects_router
from backend.api.tests import router as tests_router
from backend.config import Settings, get_settings
from backend.services.database import Database
from backend.services.security import SecurityError, safe_resolve_under


def create_app(
    settings: Optional[Settings] = None,
    llm_client: Optional[object] = None,
    orchestrator: Optional[object] = None,
) -> FastAPI:
    resolved_settings = settings or get_settings()
    resolved_settings.reports_dir.mkdir(parents=True, exist_ok=True)
    (resolved_settings.reports_dir / "screenshots").mkdir(parents=True, exist_ok=True)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        yield
        application.state.db.close()

    application = FastAPI(
        title="Autonomous Testing Agent API",
        version="1.0.0",
        lifespan=lifespan,
    )

    application.state.settings = resolved_settings
    application.state.db = Database(resolved_settings.sqlite_path)

    if orchestrator is not None:
        application.state.orchestrator = orchestrator
    else:
        try:
            from backend.services.llm_service import build_llm_client
            from backend.services.orchestrator import TestingOrchestrator

            resolved_llm = llm_client or build_llm_client(resolved_settings)
            application.state.orchestrator = TestingOrchestrator(
                db=application.state.db,
                settings=resolved_settings,
                llm_client=resolved_llm,
            )
        except ModuleNotFoundError:
            application.state.orchestrator = None

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    application.include_router(projects_router)
    application.include_router(tests_router)

    @application.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/api/reports/{file_path:path}", tags=["reports"])
    def get_report_file(file_path: str) -> FileResponse:
        try:
            target = safe_resolve_under(resolved_settings.reports_dir, file_path)
        except SecurityError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        if not target.is_file():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fichier introuvable.")
        return FileResponse(target)

    return application


app = create_app()
