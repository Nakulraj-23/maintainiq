// Shapes returned by the FastAPI backend. Kept in one file so a change in the API shows up as one diff.

export type Role = "planner" | "supervisor" | "admin";
export interface Session { token: string; username: string; full_name: string; role: Role }

export type FeatureKey =
  | "duty_cycle" | "starts" | "rest_drop_rate"
  | "Oil_temperature_mean" | "Motor_current_mean" | "Reservoirs_mean";

export type AlertStatus = "open" | "diagnosed" | "closed";
export type Verdict = "supported" | "partial" | "abstain";
export type WorkOrderStatus = "pending_approval" | "approved" | "rejected";

export interface Status {
  asset: { id: number; code: string; name: string; data_source: string };
  last_diagnosis: { provider: string; model: string; alert_id: number } | null;
  replay: { start: string; end: string; cursor: string; status: "running" | "done" };
  watcher: { threshold: number | null; trained_from: string | null; trained_to: string | null; method: string | null };
  alerts_open: number;
  pending_approvals: number;
  library_passages: number;
}

export interface FeatureMeta { key: FeatureKey; label: string; unit: string }
export interface FeaturePoint {
  t: string;
  score: number;
  flagged: boolean;
  features: Record<FeatureKey, number | null>;
  band: Record<FeatureKey, [number, number]>;
}
export interface FeaturesResponse {
  threshold: number | null;
  window_minutes: number;
  cursor: string;
  meta: FeatureMeta[];
  points: FeaturePoint[];
  latest: { t: string; score: number; z: Record<FeatureKey, number | null> } | null;
}

export interface AlertSummary {
  id: number; start: string; end: string; peak_score: number; status: AlertStatus; top_signals: string[];
  verdict?: Verdict | null;
  work_order?: { id: number; status: WorkOrderStatus } | null;
}

export interface Signal {
  feature: string; label: string; unit: string; observed: number; normal: number;
  z: number; direction: "higher" | "lower"; key: boolean;
}

export interface ClaimResult {
  kind: "findings" | "checks" | "actions";
  text: string; refs: string[]; kept: boolean; check: string; reason: string; support: number;
}
export interface Gated {
  verdict: Verdict; reason: string; failure_mode: string | null;
  kept: ClaimResult[]; removed: ClaimResult[];
  counts: { total: number; kept: number; removed: number };
}
export interface Passage { id: number; doc_slug: string; doc_title: string; section: string; text: string; source: string }
export interface Diagnosis {
  id: number; alert_id: number; provider: string; model: string; verdict: Verdict; latency_ms: number;
  gated: Gated;
  retrieved: { candidates: string[]; passage_ids: number[] };
  passages: Record<string, Passage>;
  created_at: string | null;
}

export interface ToolCall { tool: string; args: Record<string, unknown>; result?: Record<string, unknown>; error?: string }
export interface StockLine {
  part_no: string; found: boolean; name: string | null; stock_qty: number; unit_cost_inr: number | null; lead_days: number | null;
}
export interface WorkOrder {
  id: number; alert_id: number; diagnosis_id: number; status: WorkOrderStatus; title: string; cost_inr: number;
  slot: { start: string; end: string } | null;
  created_by: string; decided_by: string | null; decided_at: string | null; decision_note: string; created_at: string | null;
  plan: {
    failure_mode: string | null; actions: string[]; parts: { part_no: string; qty: number }[]; labour_hours: number;
    cost: {
      lines: { part_no: string; qty: number; cost_inr: number }[];
      parts_inr: number; labour_hours: number; labour_rate_inr: number; labour_inr: number; total_inr: number;
    };
    notes: { text: string; refs: string[] }[];
    tool_calls: ToolCall[]; problems: string[]; steps: number; providers: string[];
  };
}

export interface ReadingPoint { t: string; TP2: number | null; TP3: number | null; Reservoirs: number | null; Oil_temperature: number | null; Motor_current: number | null }
export interface AlertDetail extends AlertSummary {
  evidence: { signals: Signal[]; windows: { start: string; score: number }[]; threshold: number; method: string };
  readings: ReadingPoint[];
  diagnoses: Diagnosis[];
  work_orders: WorkOrder[];
}

export interface AuditEvent {
  id: number; ts: string; actor: string; action: string; entity: string; entity_id: number; details: Record<string, unknown>;
}

export interface LibrarySection { heading: string; text: string; chunk_id: number | null }
export interface LibraryNote {
  slug: string; title: string; parts: string[]; labour_hours: number; sources: string; sources_todo: boolean;
  sections: LibrarySection[];
}
export interface SearchHit {
  chunk_id: number; doc_slug: string; doc_title: string; section: string; text: string;
  score: number; vector_rank: number | null; keyword_rank: number | null;
}
export interface SearchResponse { query: string; hits: SearchHit[] }

export interface LlmCallRow { provider: string; ok: boolean; calls: number; avg_latency_ms: number; tokens: number }

interface MethodResult { alerts: number; caught: number; of: number; false_alerts: number; false_alerts_per_week: number }
export interface DetectorEval {
  source: string; train_end: string; test_windows: number;
  events: { start: string; end: string; verified?: boolean }[];
  regime_robust_z: MethodResult;
  isolation_forest: MethodResult;
}
export interface GateStress {
  injected: number; caught: number; catch_rate: number;
  correct_statements_checked: number; correct_wrongly_removed: number; note: string;
}
export interface LlmEvalSide {
  alerts: number; statements_total: number; statements_removed: number; removed_pct: number;
  verdicts: { supported: number; partial: number; abstain: number };
  avg_latency_ms: number; providers: Record<string, number>; failed_checks: Record<string, number>;
}
export interface LlmEval { date: string; llm_mode: string | null; data_source: string | null; configured: LlmEvalSide; offline: LlmEvalSide }
export interface SystemInfo {
  asset: { code: string; name: string; data_source: string };
  watcher: {
    method: string | null; quantile: number | null; trained_from: string; trained_to: string; threshold: number;
    window_minutes: number; training_windows: number | null; regimes: [number, number][] | null;
  } | null;
  llm: { mode: string; chain: string[]; providers: { name: string; model: string; configured: boolean; in_chain: boolean }[] };
  embedder: { name: string; dim: number };
  evaluation: {
    detector_metropt3: DetectorEval | null;
    detector_fixture: DetectorEval | null;
    gate_stress: GateStress | null;
    llm_eval: LlmEval | null;
    functional_checks: { run_date: string; passed: number; total: number } | null;
  };
  carbon: {
    timestamp: string | null; duration_s: number | null; energy_kwh: number | null; emissions_kg: number | null;
    country: string | null; codecarbon_version: string | null; machine: string | null;
    pytest_result: string | null; runs_recorded: number;
  } | null;
}

export interface StepResult { cursor: string; status: "running" | "done"; alerts: AlertSummary[] }
