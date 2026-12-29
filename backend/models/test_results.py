from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class TestStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"


class StepResult(BaseModel):
    step_index: int
    action: str
    target: Optional[str] = None
    value: Optional[str] = None
    description: str = ""
    status: TestStatus
    duration_ms: int = 0
    error: Optional[str] = None


class ConsoleLogEntry(BaseModel):
    level: str
    text: str
    timestamp: str = Field(default_factory=utc_now_iso)


class NetworkLogEntry(BaseModel):
    method: str
    url: str
    status: Optional[int] = None
    error: Optional[str] = None
    timestamp: str = Field(default_factory=utc_now_iso)


class ScreenshotRecord(BaseModel):
    label: str
    path: str
    relative_url: str
    step_index: Optional[int] = None


class TestResult(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    test_case_id: str
    project_id: str
    status: TestStatus
    duration_ms: int = 0
    error: Optional[str] = None
    steps: list[StepResult] = Field(default_factory=list)
    screenshots: list[ScreenshotRecord] = Field(default_factory=list)
    console_logs: list[ConsoleLogEntry] = Field(default_factory=list)
    network_logs: list[NetworkLogEntry] = Field(default_factory=list)
    report_json_url: Optional[str] = None
    report_html_url: Optional[str] = None
    created_at: str = Field(default_factory=utc_now_iso)
