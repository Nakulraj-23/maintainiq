import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, ClipboardPlus, ExternalLink } from "lucide-react";
import { ApiError } from "../api/client";
import { api } from "../api/endpoints";
import type { AlertDetail as AlertDetailT } from "../api/types";
import { Button } from "../components/Button";
import { SensorChart, type SensorRow } from "../components/charts/SensorChart";
import { ZBars } from "../components/charts/ZBars";
import { DiagnosisPanel } from "../components/DiagnosisPanel";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { EmptyState, ErrorState, SkeletonBlock } from "../components/States";
import { AlertStatusChip, WorkOrderChip } from "../components/StatusChips";
import { Tooltip } from "../components/Tooltip";
import { Tracker, type TrackerStep } from "../components/Tracker";
import { useResource } from "../hooks/useResource";
import { inr } from "../lib/format";
import { fmtDateTime, fmtDuration, toMs } from "../lib/time";
import { usePlant } from "../state/plant";
import { useToast } from "../state/toast";

function steps(a: AlertDetailT): TrackerStep[] {
  const diagnosed = a.diagnoses.length > 0;
  const drafted = a.work_orders.length > 0;
  const wo = a.work_orders[0];
  const approved = wo?.status === "approved";
  const flags = [true, diagnosed, drafted, approved];
  const firstTodo = flags.findIndex((f) => !f);
  const labels = ["Detected", "Diagnosed", "Work order drafted", wo?.status === "rejected" ? "Rejected" : "Approved"];
  return labels.map((label, i) => ({
    label, state: flags[i] ? "done" : i === firstTodo ? "current" : "todo",
    note: i === 0 ? fmtDateTime(toMs(a.start)) : undefined,
  }));
}

export default function AlertDetail() {
  const { id } = useParams();
  const alertId = Number(id);
  const { tick, refresh } = usePlant();
  const toast = useToast();
  const res = useResource(() => api.alert(alertId), [alertId, tick]);
  const [diagBusy, setDiagBusy] = useState(false);
  const [diagError, setDiagError] = useState<ApiError | null>(null);
  const [woBusy, setWoBusy] = useState(false);
  const [woError, setWoError] = useState<string | null>(null);
  const a = res.data;

  const { rows, xDomain } = useMemo(() => {
    const rs: SensorRow[] = (a?.readings ?? []).map((r) => ({ t: toMs(r.t), TP2: r.TP2, TP3: r.TP3, Reservoirs: r.Reservoirs, Oil_temperature: r.Oil_temperature, Motor_current: r.Motor_current }));
    return { rows: rs, xDomain: [rs[0]?.t ?? 0, rs[rs.length - 1]?.t ?? 1] as [number, number] };
  }, [a?.readings]);

  if (!Number.isFinite(alertId)) return <ErrorState error={new Error("That alert number is not valid.")} title="Alert not found" />;
  if (res.error && !a) return (
    <>
      <PageHeader title="Alert" back={<BackLink />} />
      <ErrorState error={res.error} onRetry={res.reload} title={res.error.status === 404 ? "Alert not found" : "Could not load this alert"} />
    </>
  );
  if (!a) return (
    <>
      <PageHeader title={`Alert ${alertId}`} back={<BackLink />} />
      <div className="split-75"><SkeletonBlock height={520} label="Loading evidence" /><SkeletonBlock height={420} label="Loading diagnosis" /></div>
    </>
  );

  const diagnosis = a.diagnoses[0] ?? null;
  const wo = a.work_orders[0] ?? null;

  async function diagnose() {
    setDiagBusy(true); setDiagError(null);
    try { await api.diagnose(alertId); refresh(); }
    catch (e) { setDiagError(e instanceof ApiError ? e : new ApiError(0, "The diagnosis could not run.")); }
    finally { setDiagBusy(false); }
  }
  async function draft() {
    if (!diagnosis) return;
    setWoBusy(true); setWoError(null);
    try { const w = await api.draftPlan(diagnosis.id); toast.push(`Work order ${w.id} drafted and waiting for approval.`, "ok"); refresh(); }
    catch (e) { setWoError(e instanceof ApiError ? e.message : "The work order could not be drafted."); }
    finally { setWoBusy(false); }
  }

  const abstain = diagnosis?.verdict === "abstain";
  const hint = !diagnosis ? "Diagnose the alert first." : abstain ? "The diagnosis did not hold up, so a person has to investigate before planning work." : "";

  return (
    <>
      <PageHeader back={<BackLink />} title={<>Alert {a.id} <span className="title-sub">· Air production unit</span></>}
        subtitle={<>{fmtDateTime(toMs(a.start))} to {fmtDateTime(toMs(a.end))} · {fmtDuration(toMs(a.end) - toMs(a.start))} · peak score {a.peak_score.toFixed(2)}</>}
        actions={<AlertStatusChip status={a.status} />} />
      <Panel className="tracker-panel"><Tracker steps={steps(a)} /></Panel>

      <div className="split-75">
        <div className="stack">
          <Panel title="What changed" subtitle="How far each signal moved from its normal value during the alert. The shaded middle is normal. Bars use a compressed scale; the number is the true distance." labelledBy="changed-title">
            {a.evidence.signals.length === 0 ? <EmptyState title="No signal evidence recorded" /> : <ZBars signals={a.evidence.signals} />}
          </Panel>
          <Panel title="Sensor readings around the alert" subtitle="From 12 hours before to 12 hours after, never past plant time. The red band is the alert." labelledBy="sensors-title">
            {rows.length === 0 ? <EmptyState title="No readings in this period" /> : (
              <div className="sensors">
                <SensorChart title="Reservoir pressure" unit="bar" rows={rows} xDomain={xDomain} alert={[toMs(a.start), toMs(a.end)]} digits={2}
                  lines={[{ key: "Reservoirs", label: "Reservoir", style: "primary" }]} />
                <SensorChart title="Oil temperature" unit="°C" rows={rows} xDomain={xDomain} alert={[toMs(a.start), toMs(a.end)]} digits={0}
                  lines={[{ key: "Oil_temperature", label: "Oil", style: "primary" }]} />
                <SensorChart title="Motor current" unit="A" rows={rows} xDomain={xDomain} alert={[toMs(a.start), toMs(a.end)]} showXAxis digits={1}
                  lines={[{ key: "Motor_current", label: "Motor", style: "primary" }]} />
              </div>
            )}
          </Panel>
        </div>

        <div className="stack">
          <DiagnosisPanel key={diagnosis?.id ?? "none"} alert={a} diagnosis={diagnosis} busy={diagBusy} error={diagError} onDiagnose={() => void diagnose()} />
          <Panel title="Work order" labelledBy="wo-panel-title">
            {wo ? (
              <div className="wo-card">
                <div className="wo-card-top"><strong>{wo.title}</strong><WorkOrderChip status={wo.status} /></div>
                <p className="muted">Work order {wo.id} · {inr(wo.cost_inr)} · drafted by {wo.created_by}</p>
                <Link className="btn btn-secondary btn-md" to={`/work-orders/${wo.id}`}><ExternalLink size={16} strokeWidth={1.75} aria-hidden="true" />Open work order</Link>
              </div>
            ) : (
              <>
                <p className="muted">The planner checks parts stock, finds a maintenance window and adds up the cost. A supervisor approves before anything happens.</p>
                {woError && <p className="inline-error" role="alert">{woError}</p>}
                <Tooltip text={hint} active={!diagnosis || abstain}>
                  <Button variant="primary" disabled={!diagnosis || abstain} loading={woBusy} onClick={() => void draft()}
                    icon={<ClipboardPlus size={16} strokeWidth={1.75} aria-hidden="true" />}>{woBusy ? "Drafting…" : "Draft work order"}</Button>
                </Tooltip>
                {hint && <p className="hint">{hint}</p>}
              </>
            )}
          </Panel>
        </div>
      </div>
    </>
  );
}

function BackLink() {
  return <Link to="/alerts" className="back-link"><ArrowLeft size={14} strokeWidth={1.75} aria-hidden="true" />All alerts</Link>;
}
