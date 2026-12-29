from __future__ import annotations

import html
import json
from pathlib import Path

from backend.models.test_case import Project, TestCase
from backend.models.test_results import TestResult
from backend.services.security import safe_filename_part


class ReportingAgent:
    """Generates escaped HTML and structured JSON reports inside reports/."""

    def __init__(self, reports_dir: Path) -> None:
        self.reports_dir = reports_dir
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def generate_reports(
        self,
        project: Project,
        test_case: TestCase,
        result: TestResult,
    ) -> tuple[str, str]:
        safe_id = safe_filename_part(result.id, "result")
        json_name = f"report_{safe_id}.json"
        html_name = f"report_{safe_id}.html"

        json_url = f"/api/reports/{json_name}"
        html_url = f"/api/reports/{html_name}"

        payload = {
            "project": project.model_dump(mode="json"),
            "test_case": test_case.model_dump(mode="json"),
            "result": result.model_copy(
                update={"report_json_url": json_url, "report_html_url": html_url}
            ).model_dump(mode="json"),
        }

        json_path = self.reports_dir / json_name
        json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

        html_path = self.reports_dir / html_name
        html_path.write_text(self._render_html(project, test_case, result), encoding="utf-8")

        return json_url, html_url

    def _render_html(self, project: Project, test_case: TestCase, result: TestResult) -> str:
        esc = html.escape
        status_class = esc(result.status.value)

        step_rows = "\n".join(
            f"<tr>"
            f"<td>{step.step_index}</td>"
            f"<td><code>{esc(step.action)}</code></td>"
            f"<td>{esc(step.target or '')}</td>"
            f"<td>{esc(step.value or '')}</td>"
            f"<td><span class='badge {esc(step.status.value)}'>{esc(step.status.value)}</span></td>"
            f"<td>{step.duration_ms} ms</td>"
            f"<td>{esc(step.error or '')}</td>"
            f"</tr>"
            for step in result.steps
        )

        screenshot_items = "\n".join(
            f"<figure>"
            f"<figcaption>{esc(s.label)}"
            f"{f' (etape {s.step_index})' if s.step_index else ''}</figcaption>"
            f"<img src='{esc(s.relative_url)}' alt='{esc(s.label)}' />"
            f"</figure>"
            for s in result.screenshots
        ) or "<p>Aucune capture.</p>"

        console_rows = "\n".join(
            f"<li><strong>[{esc(c.level)}]</strong> {esc(c.text)}</li>"
            for c in result.console_logs
        ) or "<li>Aucun journal console.</li>"

        network_rows = "\n".join(
            f"<li><strong>{esc(n.method)}</strong> {esc(n.url)} — "
            f"{esc(str(n.status) if n.status is not None else n.error or '')}</li>"
            for n in result.network_logs
        ) or "<li>Aucun journal reseau.</li>"

        error_block = (
            f"<div class='error'><strong>Erreur :</strong> {esc(result.error)}</div>"
            if result.error
            else ""
        )

        return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="utf-8" />
  <title>Rapport de test — {esc(test_case.title)}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 24px; color: #1f2937; background: #f9fafb; }}
    .card {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 8px; padding: 16px 20px; margin-bottom: 16px; }}
    .badge {{ padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: 600; text-transform: uppercase; }}
    .passed {{ background: #dcfce7; color: #166534; }}
    .failed {{ background: #fee2e2; color: #991b1b; }}
    .error {{ background: #fef3c7; color: #92400e; padding: 10px 12px; border-radius: 6px; margin-top: 12px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
    th, td {{ border-bottom: 1px solid #e5e7eb; padding: 8px; text-align: left; vertical-align: top; }}
    figure {{ margin: 12px 0; }}
    img {{ max-width: 100%; border: 1px solid #d1d5db; border-radius: 6px; }}
    ul {{ max-height: 260px; overflow-y: auto; padding-left: 20px; font-size: 13px; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>{esc(test_case.title)}</h1>
    <p><strong>Projet :</strong> {esc(project.name)} ({esc(project.url)})</p>
    <p><strong>Statut :</strong> <span class="badge {status_class}">{status_class}</span> |
       <strong>Duree :</strong> {result.duration_ms} ms |
       <strong>Date :</strong> {esc(result.created_at)}</p>
    <p><strong>Resultat attendu :</strong> {esc(test_case.expected_result)}</p>
    {error_block}
  </div>

  <div class="card">
    <h2>Etapes</h2>
    <table>
      <thead>
        <tr><th>#</th><th>Action</th><th>Cible</th><th>Valeur</th><th>Statut</th><th>Duree</th><th>Erreur</th></tr>
      </thead>
      <tbody>{step_rows}</tbody>
    </table>
  </div>

  <div class="card">
    <h2>Captures d'ecran</h2>
    {screenshot_items}
  </div>

  <div class="card">
    <h2>Journaux console</h2>
    <ul>{console_rows}</ul>
  </div>

  <div class="card">
    <h2>Journaux reseau</h2>
    <ul>{network_rows}</ul>
  </div>
</body>
</html>
"""
