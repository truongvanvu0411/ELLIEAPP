const API_BASE = import.meta.env.VITE_API_BASE || "/api";

function buildQuery(params = {}) {
  const entries = Object.entries(params).filter(([, value]) => {
    if (value === null || value === undefined) {
      return false;
    }
    if (typeof value === "string") {
      return value.trim() !== "";
    }
    return true;
  });
  const query = new URLSearchParams(entries).toString();
  return query ? `?${query}` : "";
}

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

async function upload(path, file) {
  const body = new FormData();
  body.append("file", file);
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    body,
  });
  const contentType = response.headers.get("content-type") || "";
  if (!response.ok) {
    let message = `Upload failed with status ${response.status}`;
    try {
      if (contentType.includes("application/json")) {
        const payload = await response.json();
        message = payload.detail || message;
      } else {
        message = (await response.text()) || message;
      }
    } catch {
      // Ignore parse failures.
    }
    throw new Error(message);
  }
  return response.json();
}

export const api = {
  getBootstrap: () => request("/bootstrap"),
  getDashboard: () => request("/dashboard"),
  getForecastDashboard: (params = {}) => request(`/forecast/dashboard${buildQuery(params)}`),
  getForecastOpportunity: (opportunityId) => request(`/forecast/opportunities/${opportunityId}`),
  getMasterData: () => request("/master-data"),
  getUsers: () => request("/users"),
  searchPeople: (query = "", role = "pic") => request(`/people${buildQuery({ q: query, role })}`),
  getCustomers: () => request("/customers"),
  getCustomer: (customerId) => request(`/customers/${customerId}`),
  getAiSettings: () => request("/settings/ai"),
  getSystemSettings: () => request("/settings/system"),
  getAttachments: (entityType, entityId) => request(`/attachments/${entityType}/${entityId}`),
  getOpportunities: () => request("/opportunities"),
  getOpportunity: (id) => request(`/opportunities/${id}`),
  getTask: (taskId) => request(`/tasks/${taskId}`),
  getMindmap: (entityType, entityId) => request(`/mindmap/${entityType}/${entityId}`),
  saveMindmap: (entityType, entityId, payload) =>
    request(`/mindmap/${entityType}/${entityId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  aiExpandMindmap: (entityType, entityId, payload, options = {}) =>
    request(`/mindmap/${entityType}/${entityId}/ai-expand`, {
      method: "POST",
      body: JSON.stringify(payload),
      ...options,
    }),
  aiPolishMindmap: (entityType, entityId, payload, options = {}) =>
    request(`/mindmap/${entityType}/${entityId}/ai-polish`, {
      method: "POST",
      body: JSON.stringify(payload),
      ...options,
    }),
  aiSmartCreateMindmap: (entityType, entityId, payload = {}, options = {}) =>
    request(`/mindmap/${entityType}/${entityId}/ai-smart-create`, {
      method: "POST",
      body: JSON.stringify(payload),
      ...options,
    }),
  aiConvertMindmapTasks: (entityType, entityId, payload = {}, options = {}) =>
    request(`/mindmap/${entityType}/${entityId}/ai-convert-tasks`, {
      method: "POST",
      body: JSON.stringify(payload),
      ...options,
    }),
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
  deleteTask: (taskId) =>
    request(`/tasks/${taskId}`, {
      method: "DELETE",
    }),
  updateForecastRecord: (recordId, payload) =>
    request(`/forecast/records/${recordId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  promoteForecastContract: (recordId) =>
    request(`/forecast/records/${recordId}/promote-contract`, {
      method: "POST",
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
  createCustomer: (payload) =>
    request("/customers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateUser: (userId, payload) =>
    request(`/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  updateAiSettings: (payload) =>
    request("/settings/ai", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  updateSystemSettings: (payload) =>
    request("/settings/system", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  updateCustomer: (customerId, payload) =>
    request(`/customers/${customerId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deactivateUser: (userId) =>
    request(`/users/${userId}`, {
      method: "DELETE",
    }),
  deleteCustomer: (customerId) =>
    request(`/customers/${customerId}`, {
      method: "DELETE",
    }),
  uploadAttachment: (entityType, entityId, file) =>
    upload(`/attachments/${entityType}/${entityId}`, file),
  deleteAttachment: (attachmentId) =>
    request(`/attachments/${attachmentId}`, {
      method: "DELETE",
    }),
  attachmentDownloadUrl: (attachmentId) => `${API_BASE}/attachments/${attachmentId}/download`,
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
  previewForecastWorkbook: async (file, sheetName) => {
    const body = new FormData();
    body.append("file", file);
    body.append("sheet_name", sheetName);
    const response = await fetch(`${API_BASE}/forecast/import/preview`, { method: "POST", body });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.detail || `Preview failed with status ${response.status}`);
    }
    return response.json();
  },
  commitForecastWorkbook: async (file, sheetName, resetWorkspace = false) => {
    const body = new FormData();
    body.append("file", file);
    body.append("sheet_name", sheetName);
    body.append("reset_workspace", resetWorkspace ? "true" : "false");
    const response = await fetch(`${API_BASE}/forecast/import/commit`, { method: "POST", body });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.detail || `Import failed with status ${response.status}`);
    }
    return response.json();
  },
  aiPolish: (payload, options = {}) =>
    request("/ai/polish", { method: "POST", body: JSON.stringify(payload), ...options }),
  aiSummarize: (payload, options = {}) =>
    request("/ai/summarize", { method: "POST", body: JSON.stringify(payload), ...options }),
  aiNextAction: (payload) =>
    request("/ai/next-action", { method: "POST", body: JSON.stringify(payload) }),
  createMindmapNode: (entityType, entityId, payload) =>
    request(`/mindmap/${entityType}/${entityId}/nodes`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateMindmapNode: (nodeId, payload) =>
    request(`/mindmap/nodes/${nodeId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteMindmapNode: (nodeId) =>
    request(`/mindmap/nodes/${nodeId}`, { method: "DELETE" }),
  createMindmapEdge: (entityType, entityId, payload) =>
    request(`/mindmap/${entityType}/${entityId}/edges`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteMindmapEdge: (edgeId) =>
    request(`/mindmap/edges/${edgeId}`, { method: "DELETE" }),
};
