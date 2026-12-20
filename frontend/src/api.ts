// Small typed wrapper around the backend API. The token lives in sessionStorage
// so closing the tab signs the user out.
export type Role = "planner" | "supervisor" | "admin";
export interface Session { token: string; username: string; full_name: string; role: Role }

export interface Signal {
  feature: string; label: string; unit: string; observed: number; normal: number;
  z: number; direction: "higher" | "lower"; key: boolean;
}
export interface AlertSummary { id: number; start: string; end: string; peak_score: number; status: string; top_signals: string[] }
export interface ClaimResult { kind: string; text: string; refs: string[]; kept: boolean; check: string; reason: string; support: number }
export interface Gated {
  verdict: "supported" | "partial" | "abstain"; reason: string; failure_mode: string | null;
  kept: ClaimResult[]; removed: ClaimResult[]; counts: { total: number; kept: number; removed: number };
}
export interface Diagnosis {
  id: number; alert_id: number; provider: string; model: string; verdict: Gated["verdict"];
  latency_ms: number; gated: Gated; retrieved: { candidates: string[]; hits: { doc_slug: string; section: string; score: number }[] };
}
export interface ToolCall { tool: string; args: Record<string, unknown>; result?: Record<string, unknown>; error?: string }
export interface WorkOrder {
  id: number; alert_id: number; diagnosis_id: number; status: string; title: string; cost_inr: number;
  slot: { start: string; end: string } | null; created_by: string; decided_by: string | null;
  decided_at: string | null; decision_note: string; created_at: string | null;
  plan: {
    failure_mode: string; actions: string[]; parts: { part_no: string; qty: number }[]; labour_hours: number;
    cost: { lines: { part_no: string; qty: number; cost_inr: number }[]; parts_inr: number; labour_inr: number;
            labour_rate_inr: number; total_inr: number };
    notes: { text: string; refs: string[] }[]; tool_calls: ToolCall[]; problems: string[]; providers: string[];
  };
}
export type Point = { t: string } & Record<string, number | null | string>;
export interface AlertDetail extends AlertSummary {
  evidence: { signals: Signal[]; windows: { start: string; score: number }[]; threshold: number; method: string };
  readings: Point[]; diagnoses: Diagnosis[]; work_orders: WorkOrder[];
}
export interface Status {
  asset: { id: number; code: string; name: string; data_source: string };
  replay: { start: string; end: string; cursor: string; status: string };
  watcher: { threshold: number; trained_from: string; trained_to: string; method: string };
  alerts_open: number; pending_approvals: number; library_passages: number;
}
export interface AuditEvent { id: number; ts: string; actor: string; action: string; entity: string; entity_id: number; details: Record<string, unknown> }

const KEY = "maintainiq.session";
export const getSession = (): Session | null => {
  const raw = sessionStorage.getItem(KEY);
  return raw ? (JSON.parse(raw) as Session) : null;
};
export const setSession = (s: Session | null) =>
  s ? sessionStorage.setItem(KEY, JSON.stringify(s)) : sessionStorage.removeItem(KEY);

export class ApiError extends Error { constructor(public status: number, message: string) { super(message); } }

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const s = getSession();
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(s ? { Authorization: `Bearer ${s.token}` } : {}), ...init.headers },
  });
  if (res.status === 401 && path !== "/auth/login") { setSession(null); location.reload(); }
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try { const j = await res.json(); if (typeof j.detail === "string") msg = j.detail; } catch { /* not JSON */ }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}
export const post = <T,>(path: string, body: unknown = {}) => api<T>(path, { method: "POST", body: JSON.stringify(body) });

export const fmtTime = (iso: string) =>
  new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false });
export const inr = (n: number) => n.toLocaleString("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
export const num = (n: number) => (Math.abs(n) >= 100 ? n.toFixed(0) : Math.abs(n) >= 10 ? n.toFixed(1) : n.toFixed(3));
