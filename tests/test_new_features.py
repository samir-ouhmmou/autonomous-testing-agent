from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from backend.services.github_service import parse_github_repo_url
from backend.services.llm_service import detect_provider, resolve_model_for_provider
from backend.services.security import SecurityError
from tests.conftest import FakeLLMClient


def _make_app(tmp_path: Path, fake_llm: FakeLLMClient):
    settings = Settings(
        llm_provider="auto",
        llm_api_key="gsk_fake_test_key",
        llm_model="gemini-2.5-flash",
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        allowed_hosts=["127.0.0.1", "localhost"],
        reports_dir=tmp_path / "reports",
        headless=True,
        code_timeout_seconds=8,
    )
    return create_app(settings=settings, llm_client=fake_llm)


def test_llm_provider_auto_detection():
    s_groq = Settings(llm_provider="auto", llm_api_key="gsk_example", llm_model="gemini-2.5-flash")
    assert detect_provider(s_groq) == "groq"
    assert resolve_model_for_provider("groq", s_groq.llm_model) == "openai/gpt-oss-20b"

    s_gem = Settings(llm_provider="auto", llm_api_key="AIza_example", llm_model="gemini-2.5-flash")
    assert detect_provider(s_gem) == "gemini"
    assert resolve_model_for_provider("gemini", s_gem.llm_model) == "gemini-2.5-flash"

    s_oai = Settings(llm_provider="auto", llm_api_key="sk-example", llm_model="gemini-2.5-flash")
    assert detect_provider(s_oai) == "openai"
    assert resolve_model_for_provider("openai", s_oai.llm_model) == "gpt-4o-mini"


def test_github_url_validation():
    assert parse_github_repo_url("https://github.com/fastapi/fastapi") == ("fastapi", "fastapi")
    assert parse_github_repo_url("https://github.com/owner/repo.git") == ("owner", "repo")

    for bad in [
        "http://github.com/owner/repo",
        "https://evil.example.com/owner/repo",
        "https://github.com/onlyowner",
        "https://user:pass@github.com/owner/repo",
    ]:
        with pytest.raises(SecurityError):
            parse_github_repo_url(bad)


def test_code_runner_javascript(tmp_path: Path):
    fake_llm = FakeLLMClient(
        payload={
            "summary": "Fonction d'addition",
            "detected_function": "add",
            "test_cases": [
                {"name": "Positifs", "args": [2, 3], "expected_output": "5", "match_mode": "exact"},
                {"name": "Echec attendu", "args": [2, 2], "expected_output": "5", "match_mode": "exact"},
            ],
        }
    )
    app = _make_app(tmp_path, fake_llm)
    with TestClient(app) as client:
        code = "function add(a, b) { return a + b; }"
        gen = client.post(
            "/api/code/generate",
            json={"language": "javascript", "code": code, "objective": "Tester add"},
        )
        assert gen.status_code == 200
        plan = gen.json()
        assert plan["detected_function"] == "add"

        run = client.post(
            "/api/code/run",
            json={
                "language": "javascript",
                "code": code,
                "function_name": "add",
                "test_cases": plan["test_cases"],
            },
        )
        assert run.status_code == 200
        data = run.json()
        assert data["total"] == 2
        assert data["passed"] == 1
        assert data["failed"] == 1


def test_code_runner_java(tmp_path: Path):
    app = _make_app(tmp_path, FakeLLMClient(payload={}))
    with TestClient(app) as client:
        status_resp = client.get("/api/code/status").json()
        if not status_resp["java"]["available"]:
            pytest.skip("JDK not available")

        code = (
            "import java.util.Scanner;\n"
            "public class Main {\n"
            "  public static void main(String[] args) {\n"
            "    Scanner sc = new Scanner(System.in);\n"
            "    int a = sc.nextInt();\n"
            "    int b = sc.nextInt();\n"
            "    System.out.println(a + b);\n"
            "  }\n"
            "}\n"
        )
        run = client.post(
            "/api/code/run",
            json={
                "language": "java",
                "code": code,
                "test_cases": [
                    {"name": "Somme 4+6", "stdin": "4\n6\n", "expected_output": "10", "match_mode": "exact"},
                ],
            },
        )
        assert run.status_code == 200
        data = run.json()
        assert data["compile_error"] is None
        assert data["passed"] == 1
        assert data["failed"] == 0


def test_testbot_chat_and_llm_status(tmp_path: Path):
    fake_llm = FakeLLMClient(responder=lambda sys, usr: "Bonjour, je suis TestBot !")
    app = _make_app(tmp_path, fake_llm)
    with TestClient(app) as client:
        status_resp = client.get("/api/llm/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["configured"] is True

        chat_resp = client.post(
            "/api/chat",
            json={
                "messages": [{"role": "user", "content": "Salut TestBot"}],
                "context": "Module Code JS",
            },
        )
        assert chat_resp.status_code == 200
        assert "TestBot" in chat_resp.json()["reply"]
        assert "<untrusted_context>" in fake_llm.calls[0][0]
