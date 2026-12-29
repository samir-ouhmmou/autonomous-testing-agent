from __future__ import annotations

import asyncio
import time
from uuid import uuid4

from backend.config import Settings
from backend.models.test_case import Project, TestCase
from backend.models.test_results import ScreenshotRecord, StepResult, TestResult, TestStatus
from backend.services.security import SecurityError, validate_allowed_url
from backend.tools.browser_tool import BrowserTool
from backend.tools.screenshot_tool import ScreenshotTool


class ExecutorAgent:
    """Executes Pydantic-validated TestCases in Playwright with timeouts and captures."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.screenshot_tool = ScreenshotTool(settings.reports_dir)

    async def execute(self, project: Project, test_case: TestCase) -> TestResult:
        validate_allowed_url(project.url, self.settings.allowed_hosts)
        if len(test_case.steps) > self.settings.max_steps_per_test:
            raise ValueError(
                f"Limite d'etapes depassee ({len(test_case.steps)} > "
                f"{self.settings.max_steps_per_test})."
            )

        run_id = uuid4().hex[:12]
        start_total = time.monotonic()
        step_results: list[StepResult] = []
        screenshots: list[ScreenshotRecord] = []
        overall_status = TestStatus.PASSED
        overall_error: str | None = None

        async with BrowserTool(
            allowed_hosts=self.settings.allowed_hosts,
            headless=self.settings.headless,
            step_timeout_ms=self.settings.step_timeout_ms,
        ) as browser:
            async def _run_steps() -> None:
                nonlocal overall_status, overall_error
                for idx, step in enumerate(test_case.steps, start=1):
                    step_start = time.monotonic()
                    try:
                        await browser.execute_step(step, base_url=project.url)
                        duration_ms = int((time.monotonic() - step_start) * 1000)
                        step_results.append(
                            StepResult(
                                step_index=idx,
                                action=step.action.value,
                                target=step.target,
                                value=step.value,
                                description=step.description,
                                status=TestStatus.PASSED,
                                duration_ms=duration_ms,
                            )
                        )
                    except AssertionError as exc:
                        duration_ms = int((time.monotonic() - step_start) * 1000)
                        overall_status = TestStatus.FAILED
                        overall_error = f"Etape {idx} echouee : {exc}"
                        step_results.append(
                            StepResult(
                                step_index=idx,
                                action=step.action.value,
                                target=step.target,
                                value=step.value,
                                description=step.description,
                                status=TestStatus.FAILED,
                                duration_ms=duration_ms,
                                error=str(exc),
                            )
                        )
                        await self._safe_capture(browser, screenshots, run_id, "failure", idx)
                        break
                    except SecurityError as exc:
                        duration_ms = int((time.monotonic() - step_start) * 1000)
                        overall_status = TestStatus.ERROR
                        overall_error = f"Blocage securite a l'etape {idx} : {exc}"
                        step_results.append(
                            StepResult(
                                step_index=idx,
                                action=step.action.value,
                                target=step.target,
                                value=step.value,
                                description=step.description,
                                status=TestStatus.ERROR,
                                duration_ms=duration_ms,
                                error=str(exc),
                            )
                        )
                        await self._safe_capture(browser, screenshots, run_id, "failure", idx)
                        break
                    except Exception as exc:
                        duration_ms = int((time.monotonic() - step_start) * 1000)
                        overall_status = TestStatus.ERROR
                        overall_error = f"Erreur technique a l'etape {idx} : {exc}"
                        step_results.append(
                            StepResult(
                                step_index=idx,
                                action=step.action.value,
                                target=step.target,
                                value=step.value,
                                description=step.description,
                                status=TestStatus.ERROR,
                                duration_ms=duration_ms,
                                error=str(exc),
                            )
                        )
                        await self._safe_capture(browser, screenshots, run_id, "failure", idx)
                        break

            try:
                await asyncio.wait_for(_run_steps(), timeout=self.settings.test_timeout_seconds)
            except asyncio.TimeoutError:
                overall_status = TestStatus.ERROR
                overall_error = f"Delai global du test depasse ({self.settings.test_timeout_seconds}s)."
                await self._safe_capture(browser, screenshots, run_id, "timeout", None)

            await self._safe_capture(browser, screenshots, run_id, "final", None)
            console_logs = list(browser.logs.console_logs)
            network_logs = list(browser.logs.network_logs)

        total_duration_ms = int((time.monotonic() - start_total) * 1000)
        return TestResult(
            id=run_id,
            test_case_id=test_case.id,
            project_id=project.id,
            status=overall_status,
            duration_ms=total_duration_ms,
            error=overall_error,
            steps=step_results,
            screenshots=screenshots,
            console_logs=console_logs,
            network_logs=network_logs,
        )

    async def _safe_capture(
        self,
        browser: BrowserTool,
        screenshots: list[ScreenshotRecord],
        run_id: str,
        label: str,
        step_index: int | None,
    ) -> None:
        if browser.page is None:
            return
        try:
            record = await self.screenshot_tool.capture(
                page=browser.page,
                run_id=run_id,
                label=label,
                step_index=step_index,
            )
            screenshots.append(record)
        except Exception:
            pass
