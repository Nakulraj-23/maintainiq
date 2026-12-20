import { get, post } from "./client";
import type {
  AlertDetail, AlertSummary, AuditEvent, Diagnosis, FeaturesResponse, LibraryNote, LlmCallRow, Role,
  SearchResponse, StepResult, Status, SystemInfo, WorkOrder,
} from "./types";

export const api = {
  login: (username: string, password: string) =>
    post<{ token: string; username: string; full_name: string; role: Role }>("/auth/login", { username, password }),
  status: () => get<Status>("/status"),
  features: (hours: number) => get<FeaturesResponse>(`/features?hours=${hours}`),
  alerts: () => get<AlertSummary[]>("/alerts"),
  alert: (id: number) => get<AlertDetail>(`/alerts/${id}`),
  diagnose: (alertId: number) => post<Diagnosis>(`/alerts/${alertId}/diagnose`),
  draftPlan: (diagnosisId: number) => post<WorkOrder>(`/diagnoses/${diagnosisId}/plan`),
  workOrders: () => get<WorkOrder[]>("/workorders"),
  decide: (id: number, approve: boolean, note: string) =>
    post<WorkOrder>(`/workorders/${id}/decision`, { approve, note }),
  audit: (limit = 500) => get<AuditEvent[]>(`/audit?limit=${limit}`),
  llmCalls: () => get<{ by_provider: LlmCallRow[] }>("/llm-calls"),
  library: () => get<LibraryNote[]>("/library"),
  search: (q: string, k = 6) => get<SearchResponse>(`/library/search?q=${encodeURIComponent(q)}&k=${k}`),
  system: () => get<SystemInfo>("/system"),
  step: (hours: number) => post<StepResult>("/replay/step", { hours }),
  runToNextAlert: () => post<StepResult>("/replay/step", { until_alert: true }),
};
