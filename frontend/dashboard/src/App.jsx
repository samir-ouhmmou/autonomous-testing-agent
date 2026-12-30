import { useEffect, useState } from "react";
import { api } from "./api.js";
import CodeTesterView from "./components/CodeTesterView.jsx";
import GitHubAnalyzerView from "./components/GitHubAnalyzerView.jsx";
import TestBot from "./components/TestBot.jsx";

export default function App() {
  const [activeNav, setActiveNav] = useState("web"); // web | code | github
  const [llmStatus, setLlmStatus] = useState({ configured: false, provider: "...", model: "..." });
  const [chatOpen, setChatOpen] = useState(false);
  const [chatContext, setChatContext] = useState("");
  const [incomingCodeFile, setIncomingCodeFile] = useState(null);

  // Web testing state
  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [tests, setTests] = useState([]);
  const [selectedTestId, setSelectedTestId] = useState("");
  const [results, setResults] = useState([]);
  const [resultTab, setResultTab] = useState("steps"); // steps | shots | console | network | report

  const [projectName, setProjectName] = useState("");
  const [projectUrl, setProjectUrl] = useState("http://127.0.0.1:8080");
  const [objective, setObjective] = useState("");
  const [maxCases, setMaxCases] = useState(2);

  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  const selectedProject = projects.find((p) => p.id === selectedProjectId) || null;
  const latestResult = results[0] || null;

  useEffect(() => {
    api.getLlmStatus().then(setLlmStatus).catch(() => {});
    loadProjects();
  }, []);

  useEffect(() => {
    if (selectedProjectId) {
      loadTests(selectedProjectId);
    } else {
      setTests([]);
      setSelectedTestId("");
      setResults([]);
    }
  }, [selectedProjectId]);

  useEffect(() => {
    if (selectedTestId) {
      loadResults(selectedTestId);
    } else {
      setResults([]);
    }
  }, [selectedTestId]);

  useEffect(() => {
    if (activeNav === "web" && selectedProject) {
      const errText = latestResult?.error ? `Derniere erreur: ${latestResult.error}` : "";
      setChatContext(`Module Tests Web. Projet: ${selectedProject.name} (${selectedProject.url}). ${errText}`);
    }
  }, [activeNav, selectedProject, latestResult]);

  async function loadProjects() {
    try {
      const list = await api.listProjects();
      setProjects(list);
      if (list.length > 0 && !selectedProjectId) {
        setSelectedProjectId(list[0].id);
      }
    } catch (err) {
      setError(err.message);
    }
  }

  async function loadTests(projectId) {
    try {
      const list = await api.listTests(projectId);
      setTests(list);
      setSelectedTestId((prev) =>
        list.some((t) => t.id === prev) ? prev : list[0]?.id || ""
      );
    } catch (err) {
      setError(err.message);
    }
  }

  async function loadResults(testId) {
    try {
      const list = await api.getResults(testId);
      setResults(list);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCreateProject(event) {
    event.preventDefault();
    setError("");
    setInfo("");
    setBusy("project");
    try {
      const created = await api.createProject({
        name: projectName.trim(),
        url: projectUrl.trim(),
      });
      setProjects((prev) => [created, ...prev]);
      setSelectedProjectId(created.id);
      setProjectName("");
      setInfo(`Projet "${created.name}" cree.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  async function handleGenerateTests(event) {
    event.preventDefault();
    if (!selectedProjectId) return;
    setError("");
    setInfo("");
    setBusy("generate");
    try {
      const res = await api.generateTests({
        project_id: selectedProjectId,
        objective: objective.trim(),
        max_cases: Number(maxCases),
      });
      await loadTests(selectedProjectId);
      if (res.test_cases.length > 0) {
        setSelectedTestId(res.test_cases[0].id);
      }
      setInfo(`${res.test_cases.length} cas de test genere(s).`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  async function handleRunTest(testId) {
    setError("");
    setInfo("");
    setBusy(`run:${testId}`);
    setSelectedTestId(testId);
    try {
      const res = await api.runTest(testId);
      setResults((prev) => [res, ...prev]);
      setResultTab("steps");
      setInfo(`Execution terminee : ${res.status} (${res.duration_ms} ms).`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  function handleLoadGitHubFile(file) {
    setIncomingCodeFile(file);
    setActiveNav("code");
  }

  const pageMeta = {
    web: {
      title: "Tests Web Playwright",
      subtitle: "Generez des scenarios structures avec le LLM, executez-les dans Chromium et inspectez les rapports.",
    },
    code: {
      title: "Testeur de Code (Java / JavaScript)",
      subtitle: "Collez votre code, generez des cas de test structures et executez-les en toute securite.",
    },
    github: {
      title: "Analyse de Depot GitHub",
      subtitle: "Inspectez un depot public, identifiez les risques QA et chargez les fichiers Java/JS a tester.",
    },
  }[activeNav];

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">AT</div>
          <div>
            <div className="brand-title">Autonomous QA</div>
            <div className="brand-sub">Testing Agent Studio</div>
          </div>
        </div>

        <nav className="nav-list" aria-label="Navigation principale">
          <button
            type="button"
            className={`nav-btn ${activeNav === "web" ? "active" : ""}`}
            onClick={() => setActiveNav("web")}
          >
            <span>Tests Web</span>
            <span className="nav-badge">{projects.length}</span>
          </button>
          <button
            type="button"
            className={`nav-btn ${activeNav === "code" ? "active" : ""}`}
            onClick={() => setActiveNav("code")}
          >
            <span>Code Java / JS</span>
            <span className="nav-badge">Unit</span>
          </button>
          <button
            type="button"
            className={`nav-btn ${activeNav === "github" ? "active" : ""}`}
            onClick={() => setActiveNav("github")}
          >
            <span>Repo GitHub</span>
            <span className="nav-badge">Public</span>
          </button>
        </nav>

        <div className="sidebar-footer">
          <div className="llm-pill">
            <span className={`dot ${llmStatus.configured ? "ok" : "warn"}`} />
            <div style={{ overflow: "hidden" }}>
              <div style={{ fontWeight: 600 }}>
                {llmStatus.configured ? llmStatus.provider.toUpperCase() : "LLM non configure"}
              </div>
              <div className="muted" style={{ fontSize: "0.7rem", textOverflow: "ellipsis", overflow: "hidden", whiteSpace: "nowrap" }}>
                {llmStatus.configured ? llmStatus.model : "Verifier .env"}
              </div>
            </div>
          </div>
          <button
            type="button"
            className="btn secondary small"
            onClick={() => setChatOpen(true)}
          >
            Ouvrir TestBot
          </button>
        </div>
      </aside>

      <main className="content">
        <div className="topbar">
          <div>
            <h1>{pageMeta.title}</h1>
            <p>{pageMeta.subtitle}</p>
          </div>
          <div className="row">
            <button
              type="button"
              className="btn ghost small"
              onClick={() => setChatOpen((v) => !v)}
            >
              Demander a TestBot
            </button>
          </div>
        </div>

        {activeNav === "web" && (
          <>
            {error && <div className="alert error">{error}</div>}
            {info && <div className="alert info">{info}</div>}

            <div className="web-grid">
              <div>
                <section className="card">
                  <h2>Nouveau projet</h2>
                  <form className="stack" onSubmit={handleCreateProject} style={{ marginTop: 10 }}>
                    <label>
                      Nom du projet
                      <input
                        required
                        value={projectName}
                        onChange={(e) => setProjectName(e.target.value)}
                        placeholder="Ex: App de demo"
                      />
                    </label>
                    <label>
                      URL (domaine autorise)
                      <input
                        required
                        type="url"
                        value={projectUrl}
                        onChange={(e) => setProjectUrl(e.target.value)}
                        placeholder="http://127.0.0.1:8080"
                      />
                    </label>
                    <button type="submit" className="btn" disabled={busy === "project"}>
                      {busy === "project" ? "Creation..." : "Creer le projet"}
                    </button>
                  </form>
                </section>

                <section className="card">
                  <h2>Projets ({projects.length})</h2>
                  <div className="stack" style={{ marginTop: 10 }}>
                    {projects.length === 0 && (
                      <p className="muted">Aucun projet pour le moment.</p>
                    )}
                    {projects.map((project) => (
                      <button
                        key={project.id}
                        type="button"
                        className={`project-item ${project.id === selectedProjectId ? "active" : ""}`}
                        onClick={() => setSelectedProjectId(project.id)}
                      >
                        <strong>{project.name}</strong>
                        <span className="muted">{project.url}</span>
                      </button>
                    ))}
                  </div>
                </section>
              </div>

              <div>
                {!selectedProject ? (
                  <section className="card empty-state">
                    Creez ou selectionnez un projet a gauche pour generer et lancer vos tests Playwright.
                  </section>
                ) : (
                  <>
                    <section className="card">
                      <div className="card-head">
                        <h2>Generer des tests — {selectedProject.name}</h2>
                        <span className="badge info">{selectedProject.url}</span>
                      </div>
                      <form className="stack" onSubmit={handleGenerateTests}>
                        <label>
                          Objectif en langage naturel
                          <textarea
                            required
                            rows={3}
                            value={objective}
                            onChange={(e) => setObjective(e.target.value)}
                            placeholder="Ex: Verifier le formulaire de connexion et le message de bienvenue."
                          />
                        </label>
                        <div className="row">
                          <label style={{ width: 130 }}>
                            Nb max de cas
                            <select
                              value={maxCases}
                              onChange={(e) => setMaxCases(e.target.value)}
                            >
                              {[1, 2, 3, 4, 5].map((n) => (
                                <option key={n} value={n}>
                                  {n}
                                </option>
                              ))}
                            </select>
                          </label>
                          <button
                            type="submit"
                            className="btn"
                            disabled={busy === "generate"}
                            style={{ marginTop: 18 }}
                          >
                            {busy === "generate" ? "Generation..." : "Generer les tests"}
                          </button>
                        </div>
                      </form>
                    </section>

                    <section className="card">
                      <h2>Cas de test ({tests.length})</h2>
                      <div style={{ marginTop: 10 }}>
                        {tests.length === 0 && (
                          <p className="muted">Aucun cas de test genere pour ce projet.</p>
                        )}
                        {tests.map((testCase) => (
                          <div
                            key={testCase.id}
                            className={`test-card ${testCase.id === selectedTestId ? "selected" : ""}`}
                          >
                            <div className="row" style={{ justifyContent: "space-between" }}>
                              <strong>{testCase.title}</strong>
                              <div className="row">
                                <button
                                  type="button"
                                  className="btn secondary small"
                                  onClick={() => setSelectedTestId(testCase.id)}
                                >
                                  Resultats
                                </button>
                                <button
                                  type="button"
                                  className="btn small"
                                  disabled={busy === `run:${testCase.id}`}
                                  onClick={() => handleRunTest(testCase.id)}
                                >
                                  {busy === `run:${testCase.id}` ? "Execution..." : "Lancer"}
                                </button>
                              </div>
                            </div>
                            <p className="muted" style={{ margin: "6px 0" }}>
                              Attendu : {testCase.expected_result}
                            </p>
                            <ol className="step-list">
                              {testCase.steps.map((step, idx) => (
                                <li key={idx}>
                                  <code>{step.action}</code>
                                  {step.target ? ` → ${step.target}` : ""}
                                  {step.value ? ` = "${step.value}"` : ""}
                                  {step.description ? ` (${step.description})` : ""}
                                </li>
                              ))}
                            </ol>
                          </div>
                        ))}
                      </div>
                    </section>

                    {selectedTestId && (
                      <section className="card">
                        <div className="card-head">
                          <h2>Resultats d'execution ({results.length})</h2>
                          {latestResult && (
                            <div className="row report-links">
                              {latestResult.report_html_url && (
                                <a href={latestResult.report_html_url} target="_blank" rel="noreferrer">
                                  Ouvrir HTML ↗
                                </a>
                              )}
                              {latestResult.report_json_url && (
                                <a href={latestResult.report_json_url} target="_blank" rel="noreferrer">
                                  Ouvrir JSON ↗
                                </a>
                              )}
                            </div>
                          )}
                        </div>

                        {!latestResult ? (
                          <div className="empty-state">Aucune execution pour ce cas de test.</div>
                        ) : (
                          <>
                            <div className="kpi-row">
                              <div className="kpi">
                                <div className="kpi-label">Statut</div>
                                <div className="kpi-value">
                                  <span className={`badge ${latestResult.status}`}>
                                    {latestResult.status}
                                  </span>
                                </div>
                              </div>
                              <div className="kpi">
                                <div className="kpi-label">Duree</div>
                                <div className="kpi-value">{latestResult.duration_ms} ms</div>
                              </div>
                              <div className="kpi">
                                <div className="kpi-label">Etapes</div>
                                <div className="kpi-value">{latestResult.steps.length}</div>
                              </div>
                              <div className="kpi">
                                <div className="kpi-label">Captures</div>
                                <div className="kpi-value">{latestResult.screenshots.length}</div>
                              </div>
                            </div>

                            {latestResult.error && (
                              <div className="alert error">{latestResult.error}</div>
                            )}

                            <div className="tabs">
                              <button
                                type="button"
                                className={`tab-btn ${resultTab === "steps" ? "active" : ""}`}
                                onClick={() => setResultTab("steps")}
                              >
                                Etapes ({latestResult.steps.length})
                              </button>
                              <button
                                type="button"
                                className={`tab-btn ${resultTab === "shots" ? "active" : ""}`}
                                onClick={() => setResultTab("shots")}
                              >
                                Captures ({latestResult.screenshots.length})
                              </button>
                              <button
                                type="button"
                                className={`tab-btn ${resultTab === "console" ? "active" : ""}`}
                                onClick={() => setResultTab("console")}
                              >
                                Console ({latestResult.console_logs.length})
                              </button>
                              <button
                                type="button"
                                className={`tab-btn ${resultTab === "network" ? "active" : ""}`}
                                onClick={() => setResultTab("network")}
                              >
                                Reseau ({latestResult.network_logs.length})
                              </button>
                              {latestResult.report_html_url && (
                                <button
                                  type="button"
                                  className={`tab-btn ${resultTab === "report" ? "active" : ""}`}
                                  onClick={() => setResultTab("report")}
                                >
                                  Rapport HTML
                                </button>
                              )}
                            </div>

                            {resultTab === "steps" && (
                              <div className="table-wrap">
                                <table>
                                  <thead>
                                    <tr>
                                      <th>#</th>
                                      <th>Action</th>
                                      <th>Cible</th>
                                      <th>Valeur</th>
                                      <th>Statut</th>
                                      <th>Duree</th>
                                      <th>Erreur</th>
                                    </tr>
                                  </thead>
                                  <tbody>
                                    {latestResult.steps.map((step) => (
                                      <tr key={step.step_index}>
                                        <td>{step.step_index}</td>
                                        <td><code>{step.action}</code></td>
                                        <td>{step.target || ""}</td>
                                        <td>{step.value || ""}</td>
                                        <td>
                                          <span className={`badge ${step.status}`}>{step.status}</span>
                                        </td>
                                        <td>{step.duration_ms} ms</td>
                                        <td>{step.error || ""}</td>
                                      </tr>
                                    ))}
                                  </tbody>
                                </table>
                              </div>
                            )}

                            {resultTab === "shots" && (
                              <div className="screenshots">
                                {latestResult.screenshots.length === 0 && (
                                  <p className="muted">Aucune capture.</p>
                                )}
                                {latestResult.screenshots.map((shot, idx) => (
                                  <figure key={idx}>
                                    <figcaption className="muted" style={{ marginBottom: 6 }}>
                                      {shot.label}
                                      {shot.step_index ? ` (etape ${shot.step_index})` : ""}
                                    </figcaption>
                                    <img src={shot.relative_url} alt={shot.label} />
                                  </figure>
                                ))}
                              </div>
                            )}

                            {resultTab === "console" && (
                              <ul className="logs">
                                {latestResult.console_logs.length === 0 && (
                                  <li className="muted">Aucun journal console.</li>
                                )}
                                {latestResult.console_logs.map((entry, idx) => (
                                  <li key={idx}>
                                    <strong>[{entry.level}]</strong> {entry.text}
                                  </li>
                                ))}
                              </ul>
                            )}

                            {resultTab === "network" && (
                              <ul className="logs">
                                {latestResult.network_logs.length === 0 && (
                                  <li className="muted">Aucun journal reseau.</li>
                                )}
                                {latestResult.network_logs.map((entry, idx) => (
                                  <li key={idx}>
                                    <strong>{entry.method}</strong> {entry.url} —{" "}
                                    {entry.status ?? entry.error ?? ""}
                                  </li>
                                ))}
                              </ul>
                            )}

                            {resultTab === "report" && latestResult.report_html_url && (
                              <iframe
                                className="report-preview"
                                title="Apercu rapport HTML"
                                sandbox=""
                                src={latestResult.report_html_url}
                              />
                            )}
                          </>
                        )}
                      </section>
                    )}
                  </>
                )}
              </div>
            </div>
          </>
        )}

        {activeNav === "code" && (
          <CodeTesterView
            incomingFile={incomingCodeFile}
            onClearIncoming={() => setIncomingCodeFile(null)}
            onContextChange={setChatContext}
          />
        )}

        {activeNav === "github" && (
          <GitHubAnalyzerView
            onLoadFileToCodeTester={handleLoadGitHubFile}
            onContextChange={setChatContext}
          />
        )}
      </main>

      <TestBot open={chatOpen} setOpen={setChatOpen} contextText={chatContext} />
    </div>
  );
}
