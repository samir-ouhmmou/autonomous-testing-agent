from __future__ import annotations

from typing import Any, Optional

from backend.agents.executor_agent import ExecutorAgent
from backend.agents.planner_agent import PlannerAgent
from backend.agents.reporting_agent import ReportingAgent
from backend.config import Settings
from backend.models.test_case import Project, TestCase
from backend.models.test_results import TestResult
from backend.services.database import Database
from backend.services.llm_service import LLMClient
from backend.services.security import SecurityError, validate_allowed_url
from backend.tools.browser_tool import BrowserTool


class TestingOrchestrator:
    """Coordinates planning, execution, persistence, and reporting."""

    def __init__(
        self,
        db: Database,
        settings: Settings,
        llm_client: LLMClient,
    ) -> None:
        self.db = db
        self.settings = settings
        self.planner = PlannerAgent(llm_client=llm_client, settings=settings)
        self.executor = ExecutorAgent(settings=settings)
        self.reporter = ReportingAgent(reports_dir=settings.reports_dir)

    async def _collect_snapshot(self, url: str) -> Optional[dict[str, Any]]:
        try:
            async with BrowserTool(
                allowed_hosts=self.settings.allowed_hosts,
                headless=self.settings.headless,
                step_timeout_ms=min(self.settings.step_timeout_ms, 8000),
            ) as browser:
                await browser.open(url)
                return await browser.extract_page_snapshot()
        except SecurityError:
            raise
        except Exception:
            return None

    async def generate_tests(
        self,
        project_id: str,
        objective: str,
        max_cases: int = 3,
    ) -> tuple[Project, list[TestCase]]:
        project = self.db.get_project(project_id)
        if not project:
            raise LookupError("Projet introuvable.")

        validate_allowed_url(project.url, self.settings.allowed_hosts)
        snapshot = await self._collect_snapshot(project.url)
        test_cases = await self.planner.plan_tests(
            project=project,
            objective=objective,
            max_cases=max_cases,
            page_snapshot=snapshot,
        )
        for test_case in test_cases:
            self.db.create_test_case(test_case)
        return project, test_cases

    async def run_test(self, test_id: str) -> TestResult:
        test_case = self.db.get_test_case(test_id)
        if not test_case:
            raise LookupError("Cas de test introuvable.")

        project = self.db.get_project(test_case.project_id)
        if not project:
            raise LookupError("Projet associe introuvable.")

        result = await self.executor.execute(project=project, test_case=test_case)
        json_url, html_url = self.reporter.generate_reports(
            project=project,
            test_case=test_case,
            result=result,
        )
        result = result.model_copy(
            update={"report_json_url": json_url, "report_html_url": html_url}
        )
        return self.db.save_test_result(result)
