from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from playwright.async_api import Page

from backend.models.test_results import ScreenshotRecord
from backend.services.security import safe_filename_part


class ScreenshotTool:
    """Captures PNG screenshots into reports/screenshots/ with safe filenames."""

    def __init__(self, reports_dir: Path) -> None:
        self.reports_dir = reports_dir
        self.screenshots_dir = reports_dir / "screenshots"
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)

    async def capture(
        self,
        page: Page,
        run_id: str,
        label: str,
        step_index: Optional[int] = None,
    ) -> ScreenshotRecord:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        safe_run = safe_filename_part(run_id, "run")
        safe_label = safe_filename_part(label, "capture")
        step_part = f"step{step_index}_" if step_index is not None else ""
        filename = f"{safe_run}_{step_part}{safe_label}_{ts}.png"
        output_path = self.screenshots_dir / filename

        await page.screenshot(path=str(output_path), full_page=True, timeout=10000)
        return ScreenshotRecord(
            label=label,
            path=str(output_path),
            relative_url=f"/api/reports/screenshots/{filename}",
            step_index=step_index,
        )
