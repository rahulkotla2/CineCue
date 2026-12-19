import type { CreateJobBody, Job, JobEvent, ScheduleJobBody } from "../types/job";

const API = "/api";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = (data as { detail?: unknown }).detail;
    throw new Error(
      typeof detail === "string" ? detail : JSON.stringify(detail) || res.statusText
    );
  }
  return data as T;
}

export const api = {
  listJobs: () => request<Job[]>("/jobs"),
  getJob: (id: string) => request<Job>(`/jobs/${id}`),
  getJobEvents: (id: string) => request<JobEvent[]>(`/jobs/${id}/events`),
  createJob: (body: CreateJobBody) =>
    request<Job>("/jobs", { method: "POST", body: JSON.stringify(body) }),
  scheduleJob: (id: string, body: ScheduleJobBody = {}) =>
    request<Job>(`/jobs/${id}/schedule`, { method: "POST", body: JSON.stringify(body) }),
  stopJob: (id: string) => request<Job>(`/jobs/${id}/stop`, { method: "POST" }),
  checkNow: (id: string) => request<Job>(`/jobs/${id}/check-now`, { method: "POST" }),
  deleteJob: (id: string) => request<{ status: string }>(`/jobs/${id}`, { method: "DELETE" }),
};
