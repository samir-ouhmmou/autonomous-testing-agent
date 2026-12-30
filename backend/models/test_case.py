from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class TestAction(str, Enum):
    GOTO = "goto"
    CLICK = "click"
    FILL = "fill"
    PRESS = "press"
    SELECT = "select"
    WAIT = "wait"
    ASSERT_TEXT = "assert_text"
    ASSERT_VISIBLE = "assert_visible"
    ASSERT_URL = "assert_url"
    ASSERT_TITLE = "assert_title"


class TestStep(BaseModel):
    action: TestAction
    target: Optional[str] = Field(default=None, max_length=500)
    value: Optional[str] = Field(default=None, max_length=2000)
    description: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def validate_required_fields(self) -> "TestStep":
        if self.action == TestAction.GOTO and not (self.value or self.target):
            raise ValueError("L'action 'goto' requiert une URL dans 'value' ou 'target'.")
        if self.action in {
            TestAction.CLICK,
            TestAction.FILL,
            TestAction.SELECT,
            TestAction.ASSERT_VISIBLE,
        } and not self.target:
            raise ValueError(f"L'action '{self.action.value}' requiert un selecteur dans 'target'.")
        if self.action in {
            TestAction.FILL,
            TestAction.PRESS,
            TestAction.SELECT,
            TestAction.ASSERT_TEXT,
            TestAction.ASSERT_URL,
            TestAction.ASSERT_TITLE,
        } and self.value is None:
            raise ValueError(f"L'action '{self.action.value}' requiert une valeur dans 'value'.")
        return self


class LLMTestCaseDraft(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    steps: list[TestStep] = Field(min_length=1, max_length=30)
    expected_result: str = Field(
        default="Toutes les etapes et verifications reussissent.",
        max_length=1000,
    )


class LLMPlanPayload(BaseModel):
    test_cases: list[LLMTestCaseDraft] = Field(min_length=1, max_length=10)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    url: str = Field(min_length=1, max_length=1000)


class Project(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    name: str
    url: str
    created_at: str = Field(default_factory=utc_now_iso)


class TestCase(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    project_id: str
    title: str = Field(min_length=1, max_length=200)
    objective: str = Field(default="", max_length=2000)
    steps: list[TestStep] = Field(min_length=1)
    expected_result: str = Field(min_length=1, max_length=1000)
    created_at: str = Field(default_factory=utc_now_iso)


class GenerateTestsRequest(BaseModel):
    project_id: str = Field(min_length=1)
    objective: str = Field(min_length=1, max_length=2000)
    max_cases: int = Field(default=3, ge=1, le=5)


class GenerateTestsResponse(BaseModel):
    project: Project
    test_cases: list[TestCase]
