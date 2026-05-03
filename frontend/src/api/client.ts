import axios from "axios";
import type { Workflow, Execution } from "../types";

const api = axios.create({ baseURL: "/api" });

export const workflowsApi = {
  list: () => api.get<Workflow[]>("/workflows/").then((r) => r.data),
  get: (id: string) => api.get<Workflow>(`/workflows/${id}`).then((r) => r.data),
  create: (data: Partial<Workflow>) => api.post<Workflow>("/workflows/", data).then((r) => r.data),
  update: (id: string, data: Partial<Workflow>) =>
    api.put<Workflow>(`/workflows/${id}`, data).then((r) => r.data),
  delete: (id: string) => api.delete(`/workflows/${id}`),
  toggle: (id: string) => api.patch(`/workflows/${id}/toggle`).then((r) => r.data),
  run: (id: string, inputData: Record<string, unknown> = {}) =>
    api.post<Execution>(`/workflows/${id}/run`, { input_data: inputData }).then((r) => r.data),
  executions: (id: string, limit = 50) =>
    api.get<Execution[]>(`/workflows/${id}/executions?limit=${limit}`).then((r) => r.data),
};

export const executionsApi = {
  list: (limit = 100) => api.get<Execution[]>(`/executions/?limit=${limit}`).then((r) => r.data),
  get: (id: string) => api.get<Execution>(`/executions/${id}`).then((r) => r.data),
};
