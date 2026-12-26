import axios from "axios";

const API_BASE = "/api/v1";

export const api = axios.create({
  baseURL: API_BASE,
  headers: { "Content-Type": "application/json" },
});

export function getStoredTokens() {
  return {
    access: localStorage.getItem("omni_access"),
    refresh: localStorage.getItem("omni_refresh"),
  };
}

export function setStoredTokens(access: string, refresh?: string) {
  localStorage.setItem("omni_access", access);
  if (refresh) localStorage.setItem("omni_refresh", refresh);
}

export function clearStoredTokens() {
  localStorage.removeItem("omni_access");
  localStorage.removeItem("omni_refresh");
}

api.interceptors.request.use((config) => {
  const { access } = getStoredTokens();
  if (access) {
    config.headers.Authorization = `Bearer ${access}`;
  }
  return config;
});

let isRefreshing = false;
let failedQueue: Array<{ resolve: (t: string) => void; reject: (err: unknown) => void }> = [];

function processQueue(error: unknown, token: string | null = null) {
  failedQueue.forEach((p) => {
    if (error) p.reject(error);
    else if (token) p.resolve(token);
  });
  failedQueue = [];
}

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config;
    if (error.response?.status === 401 && !original._retry && !original.url?.includes("/auth/login/")) {
      const { refresh } = getStoredTokens();
      if (!refresh) {
        clearStoredTokens();
        return Promise.reject(error);
      }
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({
            resolve: (token: string) => {
              original.headers.Authorization = `Bearer ${token}`;
              resolve(api(original));
            },
            reject,
          });
        });
      }
      original._retry = true;
      isRefreshing = true;
      try {
        const res = await axios.post(`${API_BASE}/auth/refresh/`, { refresh });
        const newAccess = res.data.access;
        setStoredTokens(newAccess, res.data.refresh || refresh);
        processQueue(null, newAccess);
        original.headers.Authorization = `Bearer ${newAccess}`;
        return api(original);
      } catch (refreshErr) {
        processQueue(refreshErr, null);
        clearStoredTokens();
        window.location.href = "/login";
        return Promise.reject(refreshErr);
      } finally {
        isRefreshing = false;
      }
    }
    return Promise.reject(error);
  }
);

export function extractApiError(err: unknown, fallback = "An unexpected error occurred."): string {
  const error = err as {
    message?: string;
    response?: { data?: Record<string, unknown> };
  };
  const data = error.response?.data;
  const apiErr = data?.error as { message?: string } | undefined;
  if (apiErr?.message) return apiErr.message;
  if (data?.detail) return String(data.detail);
  if (data) {
    const validationError = Object.entries(data).find(
      ([, value]) => typeof value === "string" || Array.isArray(value)
    );
    if (validationError) {
      const [field, value] = validationError;
      const message = Array.isArray(value) ? value.join(" ") : value;
      return `${field}: ${message}`;
    }
  }
  return error.message || fallback;
}

export async function downloadProtectedFile(urlPath: string, filename: string) {
  const res = await api.get(urlPath, { responseType: "blob" });
  const blobUrl = window.URL.createObjectURL(new Blob([res.data]));
  const link = document.createElement("a");
  link.href = blobUrl;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}
