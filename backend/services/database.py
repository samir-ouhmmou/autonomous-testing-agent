from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Optional

from backend.models.test_case import Project, TestCase, TestStep
from backend.models.test_results import (
    ConsoleLogEntry,
    NetworkLogEntry,
    ScreenshotRecord,
    StepResult,
    TestResult,
    TestStatus,
)


class Database:
    """Lightweight SQLite persistence layer for projects, test cases, and results."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            parent = Path(db_path).parent
            if str(parent) and str(parent) != ".":
                parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON;")
        self.init_schema()

    def close(self) -> None:
        self._conn.close()

    def init_schema(self) -> None:
        with self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    url TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS test_cases (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    objective TEXT NOT NULL DEFAULT '',
                    steps_json TEXT NOT NULL,
                    expected_result TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS test_results (
                    id TEXT PRIMARY KEY,
                    test_case_id TEXT NOT NULL,
                    project_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    error TEXT,
                    steps_json TEXT NOT NULL,
                    screenshots_json TEXT NOT NULL,
                    console_logs_json TEXT NOT NULL,
                    network_logs_json TEXT NOT NULL,
                    report_json_url TEXT,
                    report_html_url TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (test_case_id) REFERENCES test_cases(id) ON DELETE CASCADE,
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
                );
                """
            )

    def create_project(self, project: Project) -> Project:
        with self._conn:
            self._conn.execute(
                "INSERT INTO projects (id, name, url, created_at) VALUES (?, ?, ?, ?)",
                (project.id, project.name, project.url, project.created_at),
            )
        return project

    def list_projects(self) -> list[Project]:
        rows = self._conn.execute(
            "SELECT id, name, url, created_at FROM projects ORDER BY created_at DESC"
        ).fetchall()
        return [Project(**dict(row)) for row in rows]

    def get_project(self, project_id: str) -> Optional[Project]:
        row = self._conn.execute(
            "SELECT id, name, url, created_at FROM projects WHERE id = ?",
            (project_id,),
        ).fetchone()
        return Project(**dict(row)) if row else None

    def create_test_case(self, test_case: TestCase) -> TestCase:
        steps_json = json.dumps([step.model_dump(mode="json") for step in test_case.steps], ensure_ascii=False)
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO test_cases (id, project_id, title, objective, steps_json, expected_result, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    test_case.id,
                    test_case.project_id,
                    test_case.title,
                    test_case.objective,
                    steps_json,
                    test_case.expected_result,
                    test_case.created_at,
                ),
            )
        return test_case

    def list_test_cases(self, project_id: Optional[str] = None) -> list[TestCase]:
        if project_id:
            rows = self._conn.execute(
                """
                SELECT id, project_id, title, objective, steps_json, expected_result, created_at
                FROM test_cases WHERE project_id = ? ORDER BY created_at DESC
                """,
                (project_id,),
            ).fetchall()
        else:
            rows = self._conn.execute(
                """
                SELECT id, project_id, title, objective, steps_json, expected_result, created_at
                FROM test_cases ORDER BY created_at DESC
                """
            ).fetchall()
        return [self._row_to_test_case(row) for row in rows]

    def get_test_case(self, test_id: str) -> Optional[TestCase]:
        row = self._conn.execute(
            """
            SELECT id, project_id, title, objective, steps_json, expected_result, created_at
            FROM test_cases WHERE id = ?
            """,
            (test_id,),
        ).fetchone()
        return self._row_to_test_case(row) if row else None

    def save_test_result(self, result: TestResult) -> TestResult:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO test_results (
                    id, test_case_id, project_id, status, duration_ms, error,
                    steps_json, screenshots_json, console_logs_json, network_logs_json,
                    report_json_url, report_html_url, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.id,
                    result.test_case_id,
                    result.project_id,
                    result.status.value,
                    result.duration_ms,
                    result.error,
                    json.dumps([s.model_dump(mode="json") for s in result.steps], ensure_ascii=False),
                    json.dumps([s.model_dump(mode="json") for s in result.screenshots], ensure_ascii=False),
                    json.dumps([c.model_dump(mode="json") for c in result.console_logs], ensure_ascii=False),
                    json.dumps([n.model_dump(mode="json") for n in result.network_logs], ensure_ascii=False),
                    result.report_json_url,
                    result.report_html_url,
                    result.created_at,
                ),
            )
        return result

    def list_test_results(self, test_case_id: str) -> list[TestResult]:
        rows = self._conn.execute(
            """
            SELECT id, test_case_id, project_id, status, duration_ms, error,
                   steps_json, screenshots_json, console_logs_json, network_logs_json,
                   report_json_url, report_html_url, created_at
            FROM test_results
            WHERE test_case_id = ?
            ORDER BY created_at DESC
            """,
            (test_case_id,),
        ).fetchall()
        return [self._row_to_test_result(row) for row in rows]

    @staticmethod
    def _row_to_test_case(row: sqlite3.Row) -> TestCase:
        steps = [TestStep.model_validate(item) for item in json.loads(row["steps_json"])]
        return TestCase(
            id=row["id"],
            project_id=row["project_id"],
            title=row["title"],
            objective=row["objective"],
            steps=steps,
            expected_result=row["expected_result"],
            created_at=row["created_at"],
        )

    @staticmethod
    def _row_to_test_result(row: sqlite3.Row) -> TestResult:
        return TestResult(
            id=row["id"],
            test_case_id=row["test_case_id"],
            project_id=row["project_id"],
            status=TestStatus(row["status"]),
            duration_ms=row["duration_ms"],
            error=row["error"],
            steps=[StepResult.model_validate(s) for s in json.loads(row["steps_json"])],
            screenshots=[ScreenshotRecord.model_validate(s) for s in json.loads(row["screenshots_json"])],
            console_logs=[ConsoleLogEntry.model_validate(c) for c in json.loads(row["console_logs_json"])],
            network_logs=[NetworkLogEntry.model_validate(n) for n in json.loads(row["network_logs_json"])],
            report_json_url=row["report_json_url"],
            report_html_url=row["report_html_url"],
            created_at=row["created_at"],
        )
