const API_BASE = "";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });

  if (!response.ok) {
    let detail = `Erreur HTTP ${response.status}`;
    try {
      const data = await response.json();
      if (data && data.detail) {
        detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return response.json();
}

export const api = {
  getLlmStatus: () => request("/api/llm/status"),

  // Web Projects & Playwright Tests
  listProjects: () => request("/api/projects"),
  createProject: (payload) =>
    request("/api/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listTests: (projectId) =>
    request(`/api/tests${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ""}`),
  generateTests: (payload) =>
    request("/api/tests/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  runTest: (testId) =>
    request(`/api/tests/${encodeURIComponent(testId)}/run`, {
      method: "POST",
    }),
  getResults: (testId) =>
    request(`/api/tests/${encodeURIComponent(testId)}/results`),

  // Code Testing (Java / JavaScript)
  getCodeRuntimeStatus: () => request("/api/code/status"),
  generateCodeTests: (payload) =>
    request("/api/code/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  runCodeTests: (payload) =>
    request("/api/code/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // GitHub Public Repo Analyzer
  analyzeGitHubRepo: (payload) =>
    request("/api/github/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  fetchGitHubFile: (payload) =>
    request("/api/github/file", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // TestBot Chatbot
  chatWithTestBot: (payload) =>
    request("/api/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
