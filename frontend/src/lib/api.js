// The only place the frontend talks to the backend. The session cookie is HttpOnly,
// so JavaScript never sees it; the browser attaches it because of `credentials`.
const BASE = `${(import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "")}/api/v1`;

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data || {};
  }
}

let onSignedOut = () => {};
export const setSignedOutHandler = (handler) => {
  onSignedOut = handler;
};

export function query(params = {}) {
  const entries = Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined);
  return entries.length ? `?${new URLSearchParams(entries)}` : "";
}

async function send(path, { method = "GET", body, form } = {}) {
  let response;
  try {
    response = await fetch(BASE + path, {
      method,
      credentials: "include",
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: form ?? (body ? JSON.stringify(body) : undefined),
    });
  } catch {
    throw new ApiError("Cannot reach the server. Check that the backend is running.", 0);
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    if (response.status === 401 && path !== "/auth/login") onSignedOut();
    const message = typeof data.detail === "string" ? data.detail : "Something went wrong. Please try again.";
    throw new ApiError(message, response.status, data);
  }
  return response;
}

const json = async (path, options) => {
  const response = await send(path, options);
  return response.status === 204 ? null : response.json();
};

export const api = {
  get: (path, params) => json(path + query(params)),
  post: (path, body = {}) => json(path, { method: "POST", body }),
  put: (path, body) => json(path, { method: "PUT", body }),
  patch: (path, body) => json(path, { method: "PATCH", body }),
  delete: (path) => json(path, { method: "DELETE" }),
  upload: (path, form) => json(path, { method: "POST", form }),
  async download(path, params, filename) {
    const blob = await (await send(path + query(params))).blob();
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = filename;
    link.click();
    URL.revokeObjectURL(link.href);
  },
};
