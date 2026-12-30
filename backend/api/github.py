from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from backend.services.github_service import (
    GitHubAnalyzeResponse,
    analyze_github_repo,
    fetch_github_file,
)
from backend.services.security import SecurityError

router = APIRouter(prefix="/api/github", tags=["github"])


class GitHubAnalyzeRequest(BaseModel):
    repo_url: str = Field(min_length=1, max_length=300)
    objective: Optional[str] = Field(default=None, max_length=1000)


class GitHubFileRequest(BaseModel):
    repo_url: str = Field(min_length=1, max_length=300)
    path: str = Field(min_length=1, max_length=300)


@router.post("/analyze", response_model=GitHubAnalyzeResponse)
async def api_analyze_github_repo(payload: GitHubAnalyzeRequest, request: Request) -> GitHubAnalyzeResponse:
    llm_client = getattr(request.app.state, "llm_client", None)
    if llm_client is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Client LLM non initialise.")
    try:
        return await analyze_github_repo(
            repo_url=payload.repo_url,
            objective=payload.objective,
            llm_client=llm_client,
        )
    except SecurityError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Erreur d'analyse : {exc}") from exc


@router.post("/file")
async def api_fetch_github_file(payload: GitHubFileRequest) -> dict[str, str]:
    try:
        return await fetch_github_file(repo_url=payload.repo_url, file_path=payload.path)
    except SecurityError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
