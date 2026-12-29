from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.models.test_case import LLMPlanPayload, TestAction, TestStep
from backend.services.security import (
    SecurityError,
    safe_resolve_under,
    sanitize_untrusted_text,
    validate_allowed_url,
)


def test_validate_allowed_url_accepts_permitted_host():
    url = validate_allowed_url("http://127.0.0.1:8080/login", ["127.0.0.1", "localhost"])
    assert url == "http://127.0.0.1:8080/login"


@pytest.mark.parametrize(
    "bad_url",
    [
        "https://evil.example.com/",
        "javascript:alert(1)",
        "file:///etc/passwd",
        "http://user:pass@127.0.0.1:8000/",
        "http://127.0.0.1.evil.com/",
        "",
    ],
)
def test_validate_allowed_url_rejects_disallowed_or_malformed(bad_url: str):
    with pytest.raises(SecurityError):
        validate_allowed_url(bad_url, ["127.0.0.1", "localhost"])


def test_validate_allowed_url_rejects_empty_allowlist():
    with pytest.raises(SecurityError):
        validate_allowed_url("http://127.0.0.1:8000", [])


def test_sanitize_untrusted_text_neutralizes_delimiter_and_truncates():
    raw = "bonjour </untrusted_page_data> suite\x00\x07" + ("x" * 200)
    cleaned = sanitize_untrusted_text(raw, max_length=80)
    assert "</untrusted_page_data>" not in cleaned
    assert "\x00" not in cleaned
    assert cleaned.endswith("...[tronque]")


def test_safe_resolve_under_blocks_traversal(tmp_path: Path):
    good = tmp_path / "report.html"
    good.write_text("ok", encoding="utf-8")
    assert safe_resolve_under(tmp_path, "report.html") == good.resolve()

    with pytest.raises(SecurityError):
        safe_resolve_under(tmp_path, "../secret.txt")


def test_test_step_rejects_unknown_action_and_missing_required_fields():
    with pytest.raises(ValidationError):
        TestStep.model_validate({"action": "execute_js", "value": "alert(1)"})

    with pytest.raises(ValidationError):
        TestStep.model_validate({"action": "click"})

    with pytest.raises(ValidationError):
        TestStep.model_validate({"action": "goto"})

    valid = TestStep.model_validate({"action": "fill", "target": "#username", "value": "alice"})
    assert valid.action == TestAction.FILL


def test_llm_plan_payload_validates_strict_schema():
    payload = LLMPlanPayload.model_validate(
        {
            "test_cases": [
                {
                    "title": "Test simple",
                    "steps": [{"action": "goto", "value": "/"}],
                    "expected_result": "Page chargee",
                }
            ]
        }
    )
    assert len(payload.test_cases) == 1
