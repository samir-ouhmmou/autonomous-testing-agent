import { useEffect, useState } from "react";
import { api } from "./api.js";

export default function App() {
  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [tests, setTests] = useState([]);
  const [selectedTestId, setSelectedTestId] = useState("");
  const [results, setResults] = useState([]);

  const [projectName, setProjectName] = useState("");
  const [projectUrl, setProjectUrl] = useState("http://127.0.0.1:8080");
  const [objective, setObjective] = useState("");
  const [maxCases, setMaxCases] = useState(2);

  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [showReportPreview, setShowReportPreview] = useState(false);

  const selectedProject = projects.find((p) => p.id === selectedProjectId) || null;
  const latestResult = results[0] || null;

  useEffect(() => {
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
    setShowReportPreview(false);
    if (selectedTestId) {
      loadResults(selectedTestId);
    } else {
      setResults([]);
    }
  }, [selectedTestId]);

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
      setInfo(`Execution terminee : ${res.status} (${res.duration_ms} ms).`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="layout">
      <header>
        <h1>Autonomous Testing Agent</h1>
        <p>Generation de cas de test par LLM, execution Playwright et rapports HTML/JSON.</p>
      </header>

      {error && <div className="alert error">{error}</div>}
      {info && <div className="alert info">{info}</div>}

      <div className="grid">
        <aside>
          <section className="card">
            <h2>Nouveau projet</h2>
            <form className="stack" onSubmit={handleCreateProject}>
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
              <button type="submit" disabled={busy === "project"}>
                {busy === "project" ? "Creation..." : "Creer le projet"}
              </button>
            </form>
          </section>

          <section className="card">
            <h2>Projets ({projects.length})</h2>
            <div className="stack">
              {projects.length === 0 && <p className="muted">Aucun projet pour le moment.</p>}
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
        </aside>

        <main>
          {!selectedProject ? (
            <section className="card">
              <p className="muted">Creez ou selectionnez un projet pour generer des tests.</p>
            </section>
          ) : (
            <>
              <section className="card">
                <h2>Generer des tests — {selectedProject.name}</h2>
                <form className="stack" onSubmit={handleGenerateTests}>
                  <label>
                    Objectif en langage naturel
                    <textarea
                      required
                      rows={3}
                      value={objective}
                      onChange={(e) => setObjective(e.target.value)}
                      placeholder="Ex: Verifier le formulaire de connexion avec un nom valide et le message de bienvenue."
                    />
                  </label>
                  <div className="row">
                    <label style={{ width: 140 }}>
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
                          className="secondary"
                          onClick={() => setSelectedTestId(testCase.id)}
                        >
                          Resultats
                        </button>
                        <button
                          type="button"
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
                    <ol style={{ margin: "6px 0 0", paddingLeft: 18, fontSize: "0.84rem" }}>
                      {testCase.steps.map((step, idx) => (
                        <li key={idx}>
                          <code>{step.action}</code>
                          {step.target ? ` -> ${step.target}` : ""}
                          {step.value ? ` = "${step.value}"` : ""}
                          {step.description ? ` (${step.description})` : ""}
                        </li>
                      ))}
                    </ol>
                  </div>
                ))}
              </section>

              {selectedTestId && (
                <section className="card">
                  <h2>Resultats ({results.length})</h2>
                  {!latestResult ? (
                    <p className="muted">Aucune execution pour ce cas de test.</p>
                  ) : (
                    <>
                      <div className="row" style={{ justifyContent: "space-between", marginBottom: 12 }}>
                        <div className="row">
                          <span className={`badge ${latestResult.status}`}>
                            {latestResult.status}
                          </span>
                          <span>Duree : {latestResult.duration_ms} ms</span>
                        </div>
                        <div className="row report-links">
                          {latestResult.report_html_url && (
                            <>
                              <a
                                href={latestResult.report_html_url}
                                target="_blank"
                                rel="noreferrer"
                              >
                                Rapport HTML
                              </a>
                              <button
                                type="button"
                                className="secondary"
                                onClick={() => setShowReportPreview((v) => !v)}
                              >
                                {showReportPreview ? "Masquer apercu" : "Apercu HTML"}
                              </button>
                            </>
                          )}
                          {latestResult.report_json_url && (
                            <a
                              href={latestResult.report_json_url}
                              target="_blank"
                              rel="noreferrer"
                            >
                              Rapport JSON
                            </a>
                          )}
                        </div>
                      </div>

                      {latestResult.error && (
                        <div className="alert error">{latestResult.error}</div>
                      )}

                      {showReportPreview && latestResult.report_html_url && (
                        <iframe
                          className="report-preview"
                          title="Apercu rapport HTML"
                          sandbox=""
                          src={latestResult.report_html_url}
                        />
                      )}

                      <h3>Etapes</h3>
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

                      <h3 style={{ marginTop: 16 }}>Captures d'ecran</h3>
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

                      <h3 style={{ marginTop: 16 }}>Journaux console</h3>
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

                      <h3 style={{ marginTop: 16 }}>Journaux reseau</h3>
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
                    </>
                  )}
                </section>
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
