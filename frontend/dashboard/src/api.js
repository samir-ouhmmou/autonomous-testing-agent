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
};
