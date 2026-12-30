from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request, status

from backend.models.test_case import (
    GenerateTestsRequest,
    GenerateTestsResponse,
    TestCase,
)
from backend.models.test_results import TestResult
from backend.services.database import Database
from backend.services.security import SecurityError

router = APIRouter(prefix="/api/tests", tags=["tests"])


def _get_db(request: Request) -> Database:
    return request.app.state.db


def _get_orchestrator(request: Request):
    orchestrator = getattr(request.app.state, "orchestrator", None)
    if orchestrator is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Orchestrateur non initialise.",
        )
    return orchestrator


@router.get("", response_model=list[TestCase])
def list_tests(
    request: Request,
    project_id: Optional[str] = Query(default=None),
) -> list[TestCase]:
    db = _get_db(request)
    return db.list_test_cases(project_id=project_id)


@router.get("/{test_id}", response_model=TestCase)
def get_test(test_id: str, request: Request) -> TestCase:
    db = _get_db(request)
    test_case = db.get_test_case(test_id)
    if not test_case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cas de test introuvable.")
    return test_case


@router.post("/generate", response_model=GenerateTestsResponse, status_code=status.HTTP_201_CREATED)
async def generate_tests(payload: GenerateTestsRequest, request: Request) -> GenerateTestsResponse:
    orchestrator = _get_orchestrator(request)
    try:
        project, test_cases = await orchestrator.generate_tests(
            project_id=payload.project_id,
            objective=payload.objective,
            max_cases=payload.max_cases,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except SecurityError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return GenerateTestsResponse(project=project, test_cases=test_cases)


@router.post("/{test_id}/run", response_model=TestResult)
async def run_test(test_id: str, request: Request) -> TestResult:
    orchestrator = _get_orchestrator(request)
    try:
        return await orchestrator.run_test(test_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except SecurityError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        detail = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de l'execution du test : {detail}",
        ) from exc


@router.get("/{test_id}/results", response_model=list[TestResult])
def get_test_results(test_id: str, request: Request) -> list[TestResult]:
    db = _get_db(request)
    if not db.get_test_case(test_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cas de test introuvable.")
    return db.list_test_results(test_id)
