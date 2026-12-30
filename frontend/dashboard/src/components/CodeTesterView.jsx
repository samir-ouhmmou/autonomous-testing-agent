import { useEffect, useState } from "react";
import { api } from "../api.js";

const STARTERS = {
  javascript: {
    fn: "addition",
    code: `function addition(a, b) {\n  if (typeof a !== "number" || typeof b !== "number") {\n    throw new Error("Entrees numeriques requises");\n  }\n  return a + b;\n}\n`,
    objective: "Verifier les sommes positives, negatives, zero et les cas limites.",
  },
  java: {
    fn: "",
    code: `import java.util.Scanner;\n\npublic class Main {\n  public static void main(String[] args) {\n    Scanner sc = new Scanner(System.in);\n    int a = sc.nextInt();\n    int b = sc.nextInt();\n    System.out.println(a + b);\n  }\n}\n`,
    objective: "Verifier la somme de deux entiers lus sur stdin (positifs, negatifs, zero).",
  },
};

export default function CodeTesterView({ incomingFile, onClearIncoming, onContextChange }) {
  const [language, setLanguage] = useState("javascript");
  const [code, setCode] = useState(STARTERS.javascript.code);
  const [functionName, setFunctionName] = useState(STARTERS.javascript.fn);
  const [objective, setObjective] = useState(STARTERS.javascript.objective);
  const [maxCases, setMaxCases] = useState(4);
  const [summary, setSummary] = useState("");
  const [cases, setCases] = useState([]);
  const [runResult, setRunResult] = useState(null);
  const [runtimes, setRuntimes] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  useEffect(() => {
    api.getCodeRuntimeStatus().then(setRuntimes).catch(() => {});
  }, []);

  useEffect(() => {
    if (incomingFile) {
      setLanguage(incomingFile.language === "java" ? "java" : "javascript");
      setCode(incomingFile.content || "");
      setFunctionName("");
      setCases([]);
      setRunResult(null);
      setSummary("");
      setInfo(`Fichier GitHub charge : ${incomingFile.path}`);
      onClearIncoming?.();
    }
  }, [incomingFile, onClearIncoming]);

  useEffect(() => {
    const errText = runResult?.compile_error || runResult?.results?.find((r) => !r.passed)?.error || "";
    onContextChange?.(
      `Module Code (${language}). Fonction: ${functionName || "auto"}. ${errText ? `Derniere erreur: ${errText}` : ""}`
    );
  }, [language, functionName, runResult, onContextChange]);

  function handleLanguageSwitch(nextLang) {
    setLanguage(nextLang);
    setCode(STARTERS[nextLang].code);
    setFunctionName(STARTERS[nextLang].fn);
    setObjective(STARTERS[nextLang].objective);
    setCases([]);
    setRunResult(null);
    setSummary("");
    setError("");
    setInfo("");
  }

  async function handleGenerate(e) {
    e.preventDefault();
    setError("");
    setInfo("");
    setBusy("generate");
    try {
      const plan = await api.generateCodeTests({
        language,
        code,
        objective,
        function_name: functionName.trim() || null,
        max_cases: Number(maxCases),
      });
      setSummary(plan.summary || "");
      if (language === "javascript" && plan.detected_function && !functionName.trim()) {
        setFunctionName(plan.detected_function);
      }
      setCases(plan.test_cases || []);
      setRunResult(null);
      setInfo(`${plan.test_cases.length} cas de test genere(s) en JSON.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  async function handleRun() {
    if (cases.length === 0) return;
    setError("");
    setInfo("");
    setBusy("run");
    try {
      const res = await api.runCodeTests({
        language,
        code,
        function_name: language === "javascript" ? functionName.trim() || null : null,
        test_cases: cases,
      });
      setRunResult(res);
      setInfo(
        res.compile_error
          ? "Echec de compilation."
          : `Execution terminee : ${res.passed}/${res.total} reussi(s) (${res.duration_ms} ms).`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  function addManualCase() {
    setCases((prev) => [
      ...prev,
      {
        name: `Test manuel #${prev.length + 1}`,
        description: "Cas personnalise",
        args: language === "javascript" ? [1, 2] : [],
        stdin: language === "java" ? "1\n2\n" : "",
        expected_output: "3",
        match_mode: "contains",
      },
    ]);
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      {error && <div className="alert error">{error}</div>}
      {info && <div className="alert info">{info}</div>}

      <div className="two-col">
        <section className="card">
          <div className="card-head">
            <h2>Code source ({language === "java" ? "Java" : "JavaScript"})</h2>
            <div className="row">
              {runtimes && (
                <span className={`badge ${runtimes[language]?.available ? "ok" : "error"}`}>
                  {runtimes[language]?.available ? "Runtime pret" : "Runtime absent"}
                </span>
              )}
              <button
                type="button"
                className={`btn small ${language === "javascript" ? "" : "secondary"}`}
                onClick={() => handleLanguageSwitch("javascript")}
              >
                JavaScript
              </button>
              <button
                type="button"
                className={`btn small ${language === "java" ? "" : "secondary"}`}
                onClick={() => handleLanguageSwitch("java")}
              >
                Java
              </button>
            </div>
          </div>

          <form className="stack" onSubmit={handleGenerate}>
            <textarea
              className="code-editor"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              spellCheck={false}
              placeholder="Collez votre code Java ou JavaScript ici..."
            />

            <div className="row">
              {language === "javascript" && (
                <label style={{ flex: 1, minWidth: 160 }}>
                  Fonction cible (optionnel)
                  <input
                    value={functionName}
                    onChange={(e) => setFunctionName(e.target.value)}
                    placeholder="ex: addition"
                  />
                </label>
              )}
              <label style={{ width: 120 }}>
                Max cas
                <select value={maxCases} onChange={(e) => setMaxCases(e.target.value)}>
                  {[1, 2, 3, 4, 5, 6].map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <label>
              Objectif de test
              <input
                value={objective}
                onChange={(e) => setObjective(e.target.value)}
                placeholder="Decrivez ce que vous voulez tester..."
              />
            </label>

            <div className="row">
              <button type="submit" className="btn" disabled={busy === "generate" || !code.trim()}>
                {busy === "generate" ? "Generation..." : "Generer des cas (LLM)"}
              </button>
              <button type="button" className="btn secondary" onClick={addManualCase}>
                + Cas manuel
              </button>
              <button
                type="button"
                className="btn"
                disabled={busy === "run" || cases.length === 0}
                onClick={handleRun}
                style={{ marginLeft: "auto" }}
              >
                {busy === "run" ? "Execution..." : `Executer (${cases.length})`}
              </button>
            </div>
          </form>
        </section>

        <section className="card">
          <div className="card-head">
            <h2>Cas de test & Resultats</h2>
            {runResult && (
              <span className={`badge ${runResult.failed === 0 && !runResult.compile_error ? "passed" : "failed"}`}>
                {runResult.passed}/{runResult.total} OK · {runResult.duration_ms} ms
              </span>
            )}
          </div>

          {summary && (
            <div className="alert info" style={{ fontSize: "0.82rem" }}>
              <strong>Analyse IA :</strong> {summary}
            </div>
          )}

          {runResult?.compile_error && (
            <div className="alert error">
              <strong>Erreur de compilation / runtime :</strong>
              <pre className="code-block">{runResult.compile_error}</pre>
            </div>
          )}

          {cases.length === 0 ? (
            <div className="empty-state">
              Generez des cas avec le LLM ou ajoutez un cas manuel pour tester votre code{" "}
              {language === "java" ? "Java" : "JavaScript"}.
            </div>
          ) : (
            <div className="stack">
              {cases.map((tc, idx) => {
                const res = runResult?.results?.[idx];
                return (
                  <div key={idx} className="test-card" style={{ marginBottom: 0 }}>
                    <div className="row" style={{ justifyContent: "space-between" }}>
                      <strong>{tc.name}</strong>
                      <div className="row">
                        {res && (
                          <span className={`badge ${res.status}`}>
                            {res.status} · {res.duration_ms} ms
                          </span>
                        )}
                        <button
                          type="button"
                          className="btn ghost small"
                          onClick={() => setCases((prev) => prev.filter((_, i) => i !== idx))}
                        >
                          Suppr.
                        </button>
                      </div>
                    </div>
                    {tc.description && <div className="muted">{tc.description}</div>}

                    <div className="row" style={{ marginTop: 8 }}>
                      {language === "javascript" ? (
                        <label style={{ flex: 1 }}>
                          Args JSON
                          <input
                            value={JSON.stringify(tc.args)}
                            onChange={(e) => {
                              try {
                                const parsed = JSON.parse(e.target.value);
                                if (Array.isArray(parsed)) {
                                  setCases((prev) =>
                                    prev.map((item, i) => (i === idx ? { ...item, args: parsed } : item))
                                  );
                                }
                              } catch {
                                // ignore partial JSON typing
                              }
                            }}
                          />
                        </label>
                      ) : (
                        <label style={{ flex: 1 }}>
                          Entree stdin
                          <input
                            value={tc.stdin}
                            onChange={(e) =>
                              setCases((prev) =>
                                prev.map((item, i) => (i === idx ? { ...item, stdin: e.target.value } : item))
                              )
                            }
                          />
                        </label>
                      )}
                      <label style={{ flex: 1 }}>
                        Sortie attendue
                        <input
                          value={tc.expected_output}
                          onChange={(e) =>
                            setCases((prev) =>
                              prev.map((item, i) =>
                                i === idx ? { ...item, expected_output: e.target.value } : item
                              )
                            )
                          }
                        />
                      </label>
                    </div>

                    {res && (
                      <div style={{ marginTop: 8 }}>
                        <div className="muted">
                          Obtenu : <code>{res.actual_output?.trim() || "(vide)"}</code>
                        </div>
                        {res.error && (
                          <pre className="code-block" style={{ color: "#fda4af" }}>
                            {res.error}
                          </pre>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
