from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from backend.services.code_tester import (
    CodeLanguage,
    CodeRunResponse,
    CodeTestCase,
    LLMCodePlan,
    generate_code_tests,
    get_runtime_status,
    run_code_tests,
)

router = APIRouter(prefix="/api/code", tags=["code"])


class GenerateCodeTestsRequest(BaseModel):
    language: CodeLanguage
    code: str = Field(min_length=1, max_length=20000)
    objective: str = Field(default="Verifier le bon fonctionnement et les cas limites", max_length=1500)
    function_name: Optional[str] = Field(default=None, max_length=64)
    max_cases: int = Field(default=4, ge=1, le=8)


class RunCodeTestsRequest(BaseModel):
    language: CodeLanguage
    code: str = Field(min_length=1, max_length=20000)
    function_name: Optional[str] = Field(default=None, max_length=64)
    test_cases: list[CodeTestCase] = Field(min_length=1, max_length=10)


@router.get("/status")
def code_runtime_status() -> dict:
    return get_runtime_status()


@router.post("/generate", response_model=LLMCodePlan)
async def api_generate_code_tests(payload: GenerateCodeTestsRequest, request: Request) -> LLMCodePlan:
    llm_client = getattr(request.app.state, "llm_client", None)
    if llm_client is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Client LLM non initialise.")
    try:
        return await generate_code_tests(
            llm_client=llm_client,
            language=payload.language,
            code=payload.code,
            objective=payload.objective,
            function_name=payload.function_name,
            max_cases=payload.max_cases,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Plan invalide : {exc}") from exc


@router.post("/run", response_model=CodeRunResponse)
async def api_run_code_tests(payload: RunCodeTestsRequest, request: Request) -> CodeRunResponse:
    settings = request.app.state.settings
    return await run_code_tests(
        language=payload.language,
        code=payload.code,
        test_cases=payload.test_cases,
        settings=settings,
        function_name=payload.function_name,
    )
