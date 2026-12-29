from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from tests.conftest import FakeLLMClient


def test_full_api_workflow_with_mocked_llm(tmp_path: Path, demo_server_url: str):
    fake_llm = FakeLLMClient(
        payload={
            "test_cases": [
                {
                    "title": "Connexion utilisateur valide",
                    "steps": [
                        {"action": "goto", "value": "/", "description": "Ouvrir l'app"},
                        {"action": "fill", "target": "#username", "value": "Amina"},
                        {"action": "fill", "target": "#password", "value": "secret123"},
                        {"action": "click", "target": "#login-btn"},
                        {"action": "assert_text", "target": "#status", "value": "Bienvenue Amina"},
                    ],
                    "expected_result": "Message de bienvenue affiche",
                }
            ]
        }
    )
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        allowed_hosts=["127.0.0.1", "localhost"],
        reports_dir=tmp_path / "reports",
        headless=True,
        step_timeout_ms=5000,
        test_timeout_seconds=30,
    )
    app = create_app(settings=settings, llm_client=fake_llm)
    with TestClient(app) as client:
        # Reject disallowed host
        bad_proj = client.post("/api/projects", json={"name": "Bad", "url": "https://evil.example.com"})
        assert bad_proj.status_code == 400

        # Create valid project
        proj = client.post("/api/projects", json={"name": "Demo", "url": demo_server_url})
        assert proj.status_code == 201
        project_id = proj.json()["id"]

        projects = client.get("/api/projects")
        assert projects.status_code == 200
        assert any(p["id"] == project_id for p in projects.json())

        # Generate test cases with mocked LLM
        gen = client.post(
            "/api/tests/generate",
            json={"project_id": project_id, "objective": "Tester la connexion", "max_cases": 1},
        )
        assert gen.status_code == 201
        test_cases = gen.json()["test_cases"]
        assert len(test_cases) == 1
        test_id = test_cases[0]["id"]

        # Run test in real Playwright browser
        run = client.post(f"/api/tests/{test_id}/run")
        assert run.status_code == 200
        result = run.json()
        assert result["status"] == "passed"
        assert len(result["steps"]) == 5
        assert len(result["screenshots"]) >= 1
        assert any("Connexion reussie" in c["text"] for c in result["console_logs"])

        # Fetch stored results
        results_resp = client.get(f"/api/tests/{test_id}/results")
        assert results_resp.status_code == 200
        assert len(results_resp.json()) == 1

        # Reports are served safely
        assert client.get(result["report_json_url"]).status_code == 200
        assert client.get(result["report_html_url"]).status_code == 200
        assert client.get(result["screenshots"][0]["relative_url"]).status_code == 200
        assert client.get("/api/reports/../test.db").status_code in {403, 404}
