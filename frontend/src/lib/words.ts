import type { AlertStatus, AuditEvent, ToolCall, Verdict, WorkOrderStatus } from "../api/types";
import { inr } from "./format";

export const ALERT_STATUS_TEXT: Record<AlertStatus, string> = { open: "Open", diagnosed: "Diagnosed", closed: "Closed" };
export const VERDICT_TEXT: Record<Verdict, string> = {
  supported: "All statements backed by evidence",
  partial: "Some statements removed for lack of evidence",
  abstain: "Not enough evidence: a technician should inspect",
};
export const VERDICT_SHORT: Record<Verdict, string> = { supported: "All backed by evidence", partial: "Some statements removed", abstain: "Not enough evidence" };
export const WO_STATUS_TEXT: Record<WorkOrderStatus, string> = {
  pending_approval: "Waiting for approval", approved: "Approved", rejected: "Rejected",
};

/** Why the fact check removed a statement, in a few plain words. */
export const CHECK_TEXT: Record<string, string> = {
  has_ref: "No evidence given",
  ref_exists: "Cited a source that does not exist",
  direction: "Said up when it went down (or the reverse)",
  numbers: "Number not in the evidence",
  support: "Not backed by the cited text",
  relevance: "Cited text is about something else",
};

export const GROUP_TEXT = { findings: "What we found", checks: "What to check first", actions: "How to fix it" } as const;

export const AUDIT_GROUPS = ["Sign-in", "Detector", "Diagnosis", "Work orders", "Simulation"] as const;
export type AuditGroup = (typeof AUDIT_GROUPS)[number];

export function auditGroup(action: string): AuditGroup | "Other" {
  if (action.startsWith("user.")) return "Sign-in";
  if (action.startsWith("watcher.") || action === "alert.opened") return "Detector";
  if (action === "alert.diagnosed") return "Diagnosis";
  if (action.startsWith("workorder.")) return "Work orders";
  if (action.startsWith("replay.")) return "Simulation";
  return "Other";
}

const ACTORS: Record<string, string> = {
  planner: "Planner", supervisor: "Supervisor", admin: "Admin", watcher: "Detector",
  setup: "Setup script", reset: "Reset script", system: "System", "evaluate-llm": "AI test script",
};
export const actorName = (actor: string): string => ACTORS[actor] ?? actor.charAt(0).toUpperCase() + actor.slice(1);

/** "Planner signed in", "Detector opened alert 3", "Supervisor approved work order 2". */
export function auditSentence(e: Pick<AuditEvent, "action" | "entity_id" | "actor">): string {
  const id = e.entity_id;
  const who = actorName(e.actor);
  switch (e.action) {
    case "user.login": return `${who} signed in`;
    case "watcher.trained": return `${who} taught the detector what normal looks like (model ${id})`;
    case "alert.opened": return `${who} opened alert ${id}`;
    case "alert.diagnosed": return `${who} diagnosed alert ${id}`;
    case "workorder.drafted": return `${who} drafted work order ${id}`;
    case "workorder.approved": return `${who} approved work order ${id}`;
    case "workorder.rejected": return `${who} rejected work order ${id}`;
    case "replay.started": return `${who} restarted the simulation`;
    default: {
      const s = e.action.replace(/[._]/g, " ");
      return `${who}: ${s}`;
    }
  }
}

const DETAIL_VALUE: Record<string, string> = {
  offline: "built-in rules", supported: "all backed by evidence", partial: "some statements removed", abstain: "not enough evidence",
};
export const detailValue = (v: unknown): string => DETAIL_VALUE[String(v)] ?? String(v);

/** Plain names for the labels in an audit entry's details. */
export const DETAIL_KEY: Record<string, string> = {
  diagnosis_id: "diagnosis", verdict: "result", provider: "AI service", failure_mode: "fault", removed: "statements removed",
  start: "from", end: "to", windows: "hours of data", threshold: "alert line",
  cost_inr: "cost (₹)", slot_id: "time slot", alert_id: "alert", peak: "highest score", steps: "planning steps", note: "note",
};

const TOOL_TEXT: Record<string, string> = {
  check_parts_stock: "Checked parts stock",
  find_downtime_slot: "Looked for a maintenance window",
  estimate_cost: "Estimated the cost",
};
export const toolTitle = (tool: string): string => TOOL_TEXT[tool] ?? tool.replace(/_/g, " ");

const asNum = (v: unknown): number | null => (typeof v === "number" ? v : null);

/** One line each for what the planner asked and what it got back. */
export function toolSummary(call: ToolCall): { asked: string; got: string } {
  const a = call.args;
  const r = call.result;
  if (call.error) return { asked: "", got: `Failed: ${call.error}` };
  switch (call.tool) {
    case "check_parts_stock": {
      const parts = Array.isArray(a.part_nos) ? a.part_nos.map(String) : [];
      const rows = Array.isArray(r?.parts) ? (r.parts as { found: boolean; stock_qty: number; part_no: string }[]) : [];
      const ok = rows.filter((p) => p.found && p.stock_qty > 0).length;
      return { asked: `${parts.length} part${parts.length === 1 ? "" : "s"}`, got: `${ok} of ${rows.length} in stock` };
    }
    case "find_downtime_slot": {
      const h = asNum(a.hours);
      const hours = asNum(r?.hours);
      return {
        asked: h === null ? "" : `At least ${h} hours`,
        got: r?.slot_id ? `Found a ${hours ?? "?"}-hour window` : String(r?.message ?? "No window found"),
      };
    }
    case "estimate_cost": {
      const total = asNum((r as { total_inr?: unknown } | undefined)?.total_inr);
      const lh = asNum(a.labour_hours);
      return { asked: lh === null ? "" : `${lh} labour hours`, got: total === null ? "" : `Total ${inr(total)}` };
    }
    default:
      return { asked: "", got: "" };
  }
}
