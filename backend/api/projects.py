from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status

from backend.config import Settings
from backend.models.test_case import Project, ProjectCreate
from backend.services.database import Database
from backend.services.security import SecurityError, validate_allowed_url

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _get_db(request: Request) -> Database:
    return request.app.state.db


def _get_settings(request: Request) -> Settings:
    return request.app.state.settings


@router.post("", response_model=Project, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, request: Request) -> Project:
    settings = _get_settings(request)
    db = _get_db(request)
    try:
        validated_url = validate_allowed_url(payload.url, settings.allowed_hosts)
    except SecurityError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    project = Project(name=payload.name.strip(), url=validated_url)
    return db.create_project(project)


@router.get("", response_model=list[Project])
def list_projects(request: Request) -> list[Project]:
    db = _get_db(request)
    return db.list_projects()


@router.get("/{project_id}", response_model=Project)
def get_project(project_id: str, request: Request) -> Project:
    db = _get_db(request)
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Projet introuvable.")
    return project
