import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function GitHubAnalyzerView({ onLoadFileToCodeTester, onContextChange }) {
  const [repoUrl, setRepoUrl] = useState("");
  const [objective, setObjective] = useState("Proposer un plan de test et identifier les risques majeurs");
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState("");
  const [loadingFile, setLoadingFile] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (data?.repo) {
      onContextChange?.(
        `Depot GitHub: ${data.repo.full_name} (${data.repo.language}). Resume: ${data.analysis.summary}`
      );
    }
  }, [data, onContextChange]);

  async function handleAnalyze(e) {
    e.preventDefault();
    setError("");
    setBusy("analyze");
    try {
      const res = await api.analyzeGitHubRepo({
        repo_url: repoUrl.trim(),
        objective: objective.trim() || null,
      });
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  async function handleOpenFile(filePath) {
    setError("");
    setLoadingFile(filePath);
    try {
      const file = await api.fetchGitHubFile({
        repo_url: data.repo.html_url,
        path: filePath,
      });
      onLoadFileToCodeTester?.(file);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingFile("");
    }
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      {error && <div className="alert error">{error}</div>}

      <section className="card">
        <h2>Analyser un depot GitHub public</h2>
        <p className="muted" style={{ marginTop: 4 }}>
          Collez l'URL publique (<code>https://github.com/owner/repo</code>) pour generer un plan QA et charger les fichiers Java/JS dans le testeur.
        </p>
        <form className="stack" onSubmit={handleAnalyze} style={{ marginTop: 12 }}>
          <div className="row">
            <label style={{ flex: 2, minWidth: 260 }}>
              URL du depot public GitHub
              <input
                required
                type="url"
                value={repoUrl}
                onChange={(e) => setRepoUrl(e.target.value)}
                placeholder="https://github.com/owner/repo"
              />
            </label>
            <label style={{ flex: 2, minWidth: 240 }}>
              Objectif QA (optionnel)
              <input
                value={objective}
                onChange={(e) => setObjective(e.target.value)}
              />
            </label>
            <button type="submit" className="btn" disabled={busy === "analyze"} style={{ marginTop: 18 }}>
              {busy === "analyze" ? "Analyse..." : "Analyser le depot"}
            </button>
          </div>
        </form>
      </section>

      {data && (
        <>
          <div className="kpi-row">
            <div className="kpi">
              <div className="kpi-label">Depot</div>
              <div className="kpi-value" style={{ fontSize: "0.95rem" }}>{data.repo.full_name}</div>
            </div>
            <div className="kpi">
              <div className="kpi-label">Langage</div>
              <div className="kpi-value">{data.repo.language}</div>
            </div>
            <div className="kpi">
              <div className="kpi-label">Etoiles</div>
              <div className="kpi-value">★ {data.repo.stars}</div>
            </div>
            <div className="kpi">
              <div className="kpi-label">Branche</div>
              <div className="kpi-value">{data.repo.default_branch}</div>
            </div>
          </div>

          <div className="two-col">
            <section className="card">
              <h2>Analyse QA & Risques</h2>
              <p style={{ fontSize: "0.9rem", lineHeight: 1.5 }}>{data.analysis.summary}</p>
              <h3>Points de risque</h3>
              <ul className="logs">
                {data.analysis.risks.length === 0 && <li className="muted">Aucun risque remonte.</li>}
                {data.analysis.risks.map((risk, idx) => (
                  <li key={idx}>{risk}</li>
                ))}
              </ul>

              <h3 style={{ marginTop: 16 }}>Tests recommandes ({data.analysis.suggested_tests.length})</h3>
              <div className="stack">
                {data.analysis.suggested_tests.map((test, idx) => (
                  <div key={idx} className="test-card" style={{ marginBottom: 0 }}>
                    <div className="row" style={{ justifyContent: "space-between" }}>
                      <strong>{test.title}</strong>
                      <div className="row">
                        <span className={`badge ${test.type}`}>{test.type}</span>
                        <span className={`badge ${test.priority}`}>{test.priority}</span>
                      </div>
                    </div>
                    <div className="muted" style={{ marginTop: 6 }}>{test.description}</div>
                  </div>
                ))}
              </div>
            </section>

            <section className="card">
              <div className="card-head">
                <h2>Fichiers Java / JS testables ({data.testable_files.length})</h2>
                <a
                  href={data.repo.html_url}
                  target="_blank"
                  rel="noreferrer"
                  style={{ color: "var(--accent)", fontSize: "0.82rem", textDecoration: "none" }}
                >
                  Ouvrir sur GitHub ↗
                </a>
              </div>
              {data.testable_files.length === 0 ? (
                <div className="empty-state">Aucun fichier .java ou .js detecte dans l'arborescence.</div>
              ) : (
                <div className="file-grid">
                  {data.testable_files.map((path) => (
                    <div key={path} className="file-chip">
                      <span title={path}>{path}</span>
                      <button
                        type="button"
                        className="btn secondary small"
                        disabled={loadingFile === path}
                        onClick={() => handleOpenFile(path)}
                      >
                        {loadingFile === path ? "..." : "Tester"}
                      </button>
                    </div>
                  ))}
                </div>
              )}

              <h3 style={{ marginTop: 16 }}>Apercu arborescence ({data.files.length})</h3>
              <pre className="code-block" style={{ maxHeight: 220, overflowY: "auto" }}>
                {data.files.join("\n")}
              </pre>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
