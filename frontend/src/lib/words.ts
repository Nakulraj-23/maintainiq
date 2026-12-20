import type { AlertStatus, AuditEvent, ToolCall, Verdict, WorkOrderStatus } from "../api/types";
import { inr } from "./format";

export const ALERT_STATUS_TEXT: Record<AlertStatus, string> = { open: "Open", diagnosed: "Diagnosed", closed: "Closed" };
export const VERDICT_TEXT: Record<Verdict, string> = { supported: "Supported", partial: "Partly supported", abstain: "Not enough evidence" };
export const WO_STATUS_TEXT: Record<WorkOrderStatus, string> = {
  pending_approval: "Pending approval", approved: "Approved", rejected: "Rejected",
};

/** The failed check, in a few plain words. */
export const CHECK_TEXT: Record<string, string> = {
  has_ref: "No evidence cited",
  ref_exists: "Invented reference",
  direction: "Wrong direction",
  numbers: "Invented number",
  support: "Weak support",
  relevance: "Passage does not match",
};

export const GROUP_TEXT = { findings: "Why", checks: "Check first", actions: "Fix" } as const;

export const AUDIT_GROUPS = ["Sign-in", "Watcher", "Diagnosis", "Work orders", "Replay"] as const;
export type AuditGroup = (typeof AUDIT_GROUPS)[number];

export function auditGroup(action: string): AuditGroup | "Other" {
  if (action.startsWith("user.")) return "Sign-in";
  if (action.startsWith("watcher.") || action === "alert.opened") return "Watcher";
  if (action === "alert.diagnosed") return "Diagnosis";
  if (action.startsWith("workorder.")) return "Work orders";
  if (action.startsWith("replay.")) return "Replay";
  return "Other";
}

export function auditSentence(e: Pick<AuditEvent, "action" | "entity_id">): string {
  const id = e.entity_id;
  switch (e.action) {
    case "user.login": return "Signed in";
    case "watcher.trained": return `Trained watcher model ${id}`;
    case "alert.opened": return `Opened alert ${id}`;
    case "alert.diagnosed": return `Diagnosed alert ${id}`;
    case "workorder.drafted": return `Drafted work order ${id}`;
    case "workorder.approved": return `Approved work order ${id}`;
    case "workorder.rejected": return `Rejected work order ${id}`;
    case "replay.started": return "Started a replay";
    default: {
      const s = e.action.replace(/[._]/g, " ");
      return s.charAt(0).toUpperCase() + s.slice(1);
    }
  }
}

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
        asked: h === null ? "" : `At least ${h} h`,
        got: r?.slot_id ? `Window of ${hours ?? "?"} h found` : String(r?.message ?? "No window found"),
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
