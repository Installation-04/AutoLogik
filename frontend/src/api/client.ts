import axios from "axios";
import type { Execution, Stats, Variable, Workflow, WorkflowTemplate } from "../types";

const TOKEN_KEY = "autologik_token";

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

const api = axios.create({ baseURL: "/api" });

api.interceptors.request.use((config) => {
  const token = tokenStore.get();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// An expired/invalid token anywhere sends the user back to the login screen.
api.interceptors.response.use(
  (r) => r,
  (err) => {
    const url: string = err?.config?.url ?? "";
    if (err?.response?.status === 401 && !url.startsWith("/auth/")) {
      tokenStore.clear();
      window.dispatchEvent(new Event("autologik:unauthorized"));
    }
    return Promise.reject(err);
  }
);

export function errorMessage(e: unknown, fallback = "Something went wrong"): string {
  const detail = (e as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`).join("\n");
  }
  return fallback;
}

export const authApi = {
  status: () => api.get<{ auth_enabled: boolean; setup_required: boolean }>("/auth/status").then((r) => r.data),
  setup: (username: string, password: string) =>
    api.post<{ access_token: string; username: string }>("/auth/setup", { username, password }).then((r) => r.data),
  login: (username: string, password: string) =>
    api.post<{ access_token: string; username: string }>("/auth/login", { username, password }).then((r) => r.data),
  me: () => api.get<{ username: string }>("/auth/me").then((r) => r.data),
};

export const workflowsApi = {
  list: () => api.get<Workflow[]>("/workflows/").then((r) => r.data),
  get: (id: string) => api.get<Workflow>(`/workflows/${id}`).then((r) => r.data),
  create: (data: Partial<Workflow>) => api.post<Workflow>("/workflows/", data).then((r) => r.data),
  update: (id: string, data: Partial<Workflow>) => api.put<Workflow>(`/workflows/${id}`, data).then((r) => r.data),
  delete: (id: string) => api.delete(`/workflows/${id}`),
  toggle: (id: string) => api.patch(`/workflows/${id}/toggle`).then((r) => r.data),
  duplicate: (id: string) => api.post<Workflow>(`/workflows/${id}/duplicate`).then((r) => r.data),
  export: (id: string) => api.get(`/workflows/${id}/export`).then((r) => r.data),
  rotateWebhook: (id: string) => api.post<Workflow>(`/workflows/${id}/webhook/rotate`).then((r) => r.data),
  run: (id: string, inputData: Record<string, unknown> = {}, wait = false) =>
    api.post<Execution>(`/workflows/${id}/run?wait=${wait}`, { input_data: inputData }).then((r) => r.data),
  executions: (id: string, limit = 50) =>
    api.get<Execution[]>(`/workflows/${id}/executions?limit=${limit}`).then((r) => r.data),
};

export const executionsApi = {
  list: (params: { limit?: number; status?: string; workflow_id?: string } = {}) =>
    api.get<Execution[]>("/executions/", { params: { limit: 100, ...params } }).then((r) => r.data),
  get: (id: string) => api.get<Execution>(`/executions/${id}`).then((r) => r.data),
  cancel: (id: string) => api.post<Execution>(`/executions/${id}/cancel`).then((r) => r.data),
  retry: (id: string) => api.post<Execution>(`/executions/${id}/retry`).then((r) => r.data),
  delete: (id: string) => api.delete(`/executions/${id}`),
};

export const variablesApi = {
  list: () => api.get<Variable[]>("/variables/").then((r) => r.data),
  save: (key: string, value: string | null, is_secret: boolean) =>
    api.put<Variable>(`/variables/${encodeURIComponent(key)}`, { value, is_secret }).then((r) => r.data),
  delete: (key: string) => api.delete(`/variables/${encodeURIComponent(key)}`),
};

export const statsApi = { get: (days = 7) => api.get<Stats>("/stats/", { params: { days } }).then((r) => r.data) };
export const templatesApi = { list: () => api.get<WorkflowTemplate[]>("/templates/").then((r) => r.data) };
