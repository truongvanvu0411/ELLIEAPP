const API_BASE = import.meta.env.VITE_API_BASE || "/api";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });
  const contentType = response.headers.get("content-type") || "";

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    try {
      if (contentType.includes("application/json")) {
        const payload = await response.json();
        message = payload.detail || message;
      } else {
        const body = await response.text();
        message = body.startsWith("<!doctype") || body.startsWith("<html")
          ? "Server returned HTML instead of JSON. Restart the backend and try again."
          : body || message;
      }
    } catch {
      // Ignore non-JSON error bodies.
    }
    throw new Error(message);
  }

  if (response.status === 204) {
    return null;
  }
  if (!contentType.includes("application/json")) {
    const body = await response.text();
    throw new Error(
      body.startsWith("<!doctype") || body.startsWith("<html")
        ? "Server returned HTML instead of JSON. Restart the backend and try again."
        : "Server returned an unexpected response format.",
    );
  }
  return response.json();
}

export const api = {
  getBootstrap: () => request("/bootstrap"),
  getDashboard: () => request("/dashboard"),
  getMasterData: () => request("/master-data"),
  getUsers: () => request("/users"),
  getOpportunities: () => request("/opportunities"),
  getOpportunity: (id) => request(`/opportunities/${id}`),
  createOpportunity: (payload) =>
    request("/opportunities", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateOpportunity: (id, payload) =>
    request(`/opportunities/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteOpportunity: (id) =>
    request(`/opportunities/${id}`, {
      method: "DELETE",
    }),
  createStage: (payload) =>
    request("/stages", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  createTask: (payload) =>
    request("/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateTask: (taskId, payload) =>
    request(`/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  createMasterValue: (category, payload) =>
    request(`/master-data/${category}`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateMasterValue: (category, valueId, payload) =>
    request(`/master-data/${category}/${valueId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deactivateMasterValue: (category, valueId) =>
    request(`/master-data/${category}/${valueId}`, {
      method: "DELETE",
    }),
  createUser: (payload) =>
    request("/users", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateUser: (userId, payload) =>
    request(`/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deactivateUser: (userId) =>
    request(`/users/${userId}`, {
      method: "DELETE",
    }),
  updateTaskStatus: (taskId, manualStatus) =>
    request(`/tasks/${taskId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ manual_status: manualStatus }),
    }),
  getTaskBoard: (params) =>
    request(`/task-board?${new URLSearchParams(params).toString()}`),
  uploadWorkbook: async (file, sheetName) => {
    const body = new FormData();
    body.append("file", file);
    if (sheetName) {
      body.append("sheet_name", sheetName);
    }
    const response = await fetch(`${API_BASE}/imports/excel`, {
      method: "POST",
      body,
    });
    if (!response.ok) {
      let message = `Upload failed with status ${response.status}`;
      try {
        const payload = await response.json();
        message = payload.detail || message;
      } catch {
        // Ignore non-JSON error bodies.
      }
      throw new Error(message);
    }
    return response.json();
  },
};
