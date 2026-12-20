import { useState } from "react";
import { Check, X } from "lucide-react";
import { Link } from "react-router-dom";
import { ApiError } from "../api/client";
import { api } from "../api/endpoints";
import type { WorkOrder } from "../api/types";
import { fixed, inr, slugTitle } from "../lib/format";
import { fmtDateTime, fmtDuration, toMs } from "../lib/time";
import { toolSummary, toolTitle } from "../lib/words";
import { useAuth } from "../state/auth";
import { useToast } from "../state/toast";
import { Button } from "./Button";
import { Panel } from "./Panel";
import { Tooltip } from "./Tooltip";
import { WorkOrderChip } from "./StatusChips";
import type { StockLine } from "../api/types";

export function WorkOrderDetail({ wo, onChanged }: { wo: WorkOrder; onChanged: () => void }) {
  const { plan } = wo;
  const stock = new Map<string, StockLine>();
  for (const c of plan.tool_calls) {
    if (c.tool === "check_parts_stock" && Array.isArray(c.result?.parts)) for (const p of c.result.parts as StockLine[]) stock.set(p.part_no, p);
  }
  const costByPart = new Map(plan.cost.lines.map((l) => [l.part_no, l.cost_inr]));
  const slot = wo.slot;

  return (
    <div className="wo-detail">
      <Panel>
        <div className="wo-head">
          <div>
            <h2 className="wo-title">{wo.title}</h2>
            <p className="wo-sub">
              <Link to={`/alerts/${wo.alert_id}`}>Alert {wo.alert_id}</Link>
              {plan.failure_mode && <> · {slugTitle(plan.failure_mode)}</>} · Drafted by {wo.created_by}
            </p>
          </div>
          <WorkOrderChip status={wo.status} />
        </div>
        {wo.status !== "pending_approval" && (
          <p className="wo-decision">
            {wo.status === "approved" ? "Approved" : "Rejected"} by {wo.decided_by}
            {wo.decision_note ? <>: “{wo.decision_note}”</> : "."}
          </p>
        )}
      </Panel>

      <Panel title="What to do" labelledBy="wo-actions">
        {plan.actions.length === 0 ? <p className="muted">The diagnosis kept no repair steps.</p> : (
          <ol className="actions-list">{plan.actions.map((a, i) => <li key={i}>{a}</li>)}</ol>
        )}
      </Panel>

      <Panel title="Parts and cost" subtitle="Prices are in Indian rupees (₹)." labelledBy="wo-cost" flush>
        <table className="tbl tbl-tight">
          <caption className="sr-only">Parts, labour and total cost</caption>
          <thead><tr><th scope="col">Part</th><th scope="col" className="num">Quantity</th><th scope="col" className="num">In stock</th><th scope="col" className="num">Cost</th></tr></thead>
          <tbody>
            {plan.parts.length === 0 && <tr><td colSpan={4} className="muted">No parts needed.</td></tr>}
            {plan.parts.map((p) => {
              const s = stock.get(p.part_no);
              const low = s !== undefined && s.stock_qty < p.qty;
              return (
                <tr key={p.part_no}>
                  <td>{s?.name ?? p.part_no}<span className="cell-sub">{p.part_no}</span></td>
                  <td className="num">{p.qty}</td>
                  <td className={`num ${low ? "sev-watch" : ""}`}>{s ? (low ? `${s.stock_qty} (short)` : s.stock_qty) : "–"}</td>
                  <td className="num">{inr(costByPart.get(p.part_no) ?? 0)}</td>
                </tr>
              );
            })}
            <tr>
              <td>Labour<span className="cell-sub">Assumed rate {inr(plan.cost.labour_rate_inr)} per hour</span></td>
              <td className="num">{fixed(plan.cost.labour_hours, 1)} h</td><td className="num">–</td>
              <td className="num">{inr(plan.cost.labour_inr)}</td>
            </tr>
          </tbody>
          <tfoot><tr><th scope="row" colSpan={3}>Total</th><td className="num total">{inr(wo.cost_inr)}</td></tr></tfoot>
        </table>
      </Panel>

      <Panel title="When the work can happen" subtitle="A period when the train is out of service anyway." labelledBy="wo-slot">
        {slot ? (
          <p className="slot">
            <strong>{fmtDateTime(toMs(slot.start))}</strong> to <strong>{fmtDateTime(toMs(slot.end))}</strong>
            <span className="muted"> · {fmtDuration(toMs(slot.end) - toMs(slot.start))} long</span>
          </p>
        ) : <p className="muted">No maintenance window was found. A person needs to arrange one.</p>}
      </Panel>

      <Panel title="How the planning assistant built this" subtitle="Each step only looks something up: parts stock, free time slots, cost. Nothing is booked or ordered until a supervisor approves." labelledBy="wo-steps">
        {plan.problems.length > 0 && (
          <ul className="notices">{plan.problems.map((p, i) => <li key={i} className="notice notice-watch">{p}</li>)}</ul>
        )}
        <ol className="steps">
          {plan.tool_calls.map((c, i) => {
            const t = toolSummary(c);
            return (
              <li key={i} className="step">
                <span className="step-dot" aria-hidden="true" />
                <p className="step-title">{toolTitle(c.tool)}</p>
                <p className="step-body">{[t.asked, t.got].filter(Boolean).join(" → ")}</p>
              </li>
            );
          })}
        </ol>
        {plan.notes.length > 0 && (
          <ul className="plain-list plan-notes">{plan.notes.map((n, i) => <li key={i}>{n.text}</li>)}</ul>
        )}
      </Panel>

      <DecisionBar wo={wo} onChanged={onChanged} />
    </div>
  );
}

function DecisionBar({ wo, onChanged }: { wo: WorkOrder; onChanged: () => void }) {
  const { session } = useAuth();
  const toast = useToast();
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<"approve" | "reject" | null>(null);
  const [error, setError] = useState<string | null>(null);
  if (wo.status !== "pending_approval") return null;

  const canDecide = session?.role === "supervisor" || session?.role === "admin";
  const isAuthor = session?.username === wo.created_by;
  const block = !canDecide ? "Needs a supervisor." : isAuthor ? "You drafted this order, so another supervisor must approve it." : null;

  async function decide(approve: boolean) {
    if (!approve && !note.trim()) { setError("Write a reason before rejecting."); return; }
    setBusy(approve ? "approve" : "reject");
    setError(null);
    try {
      await api.decide(wo.id, approve, note.trim());
      toast.push(approve ? `Work order ${wo.id} approved.` : `Work order ${wo.id} rejected.`, "ok");
      setNote("");
      onChanged();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The decision could not be saved.");
    } finally { setBusy(null); }
  }

  return (
    <Panel title="Decision" labelledBy="wo-decision" className="decision">
      {block ? <p className="muted decision-block">{block}</p> : (
        <>
          <label className="field-label" htmlFor="decision-note">Note <span className="muted">(required to reject)</span></label>
          <textarea id="decision-note" className="textarea" rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Why you are approving or rejecting" />
        </>
      )}
      {error && <p className="inline-error" role="alert">{error}</p>}
      <div className="decision-actions">
        <Tooltip text={block ?? ""} active={block !== null}>
          <Button variant="primary" disabled={block !== null || busy !== null} loading={busy === "approve"} icon={<Check size={16} strokeWidth={1.75} aria-hidden="true" />} onClick={() => void decide(true)}>Approve</Button>
        </Tooltip>
        <Tooltip text={block ?? ""} active={block !== null}>
          <Button disabled={block !== null || busy !== null} loading={busy === "reject"} icon={<X size={16} strokeWidth={1.75} aria-hidden="true" />} onClick={() => void decide(false)}>Reject</Button>
        </Tooltip>
      </div>
    </Panel>
  );
}
