import { useMemo, useState } from "react";
import { api } from "../api/endpoints";
import type { AlertStatus, AlertSummary } from "../api/types";
import { Chip } from "../components/Chip";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { EmptyState, ErrorState, SkeletonBlock } from "../components/States";
import { AlertStatusChip, VerdictChip, WorkOrderChip } from "../components/StatusChips";
import { DataTable, type Column } from "../components/Table";
import { useResource } from "../hooks/useResource";
import { shortLabel } from "../lib/signals";
import { fmtDateTime, fmtDuration, toMs } from "../lib/time";
import { usePlant } from "../state/plant";

type Filter = "all" | AlertStatus;
const FILTERS: { id: Filter; label: string }[] = [
  { id: "all", label: "All" }, { id: "open", label: "Open" }, { id: "diagnosed", label: "Diagnosed" }, { id: "closed", label: "Closed" },
];

const COLUMNS: Column<AlertSummary>[] = [
  { key: "id", header: "Alert", primary: true, render: (a) => <strong>Alert {a.id}</strong> },
  { key: "start", header: "Started", render: (a) => fmtDateTime(toMs(a.start)) },
  { key: "dur", header: "Duration", render: (a) => fmtDuration(toMs(a.end) - toMs(a.start)) },
  { key: "peak", header: "Highest unusual-behaviour score", align: "right", render: (a) => a.peak_score.toFixed(2) },
  { key: "sig", header: "Readings that changed most", render: (a) => a.top_signals.slice(0, 2).map(shortLabel).join(", ") || "None recorded" },
  { key: "verdict", header: "Fact-checked diagnosis", render: (a) => <VerdictChip verdict={a.verdict} /> },
  { key: "wo", header: "Work order", render: (a) => <WorkOrderChip status={a.work_order?.status} /> },
  { key: "status", header: "Status", render: (a) => <AlertStatusChip status={a.status} /> },
];

export default function Alerts() {
  const { tick } = usePlant();
  const res = useResource(() => api.alerts(), [tick]);
  const [filter, setFilter] = useState<Filter>("all");
  const rows = useMemo(() => (res.data ?? []).filter((a) => filter === "all" || a.status === filter), [res.data, filter]);
  const counts = useMemo(() => {
    const c: Record<Filter, number> = { all: 0, open: 0, diagnosed: 0, closed: 0 };
    for (const a of res.data ?? []) { c.all++; c[a.status]++; }
    return c;
  }, [res.data]);

  return (
    <>
      <PageHeader title="Alerts" subtitle="Each alert is a stretch of time when the compressor behaved unlike its normal self. The score is 0 for normal behaviour and rises the more unusual it gets." />
      <Panel flush>
        <div className="toolbar" role="group" aria-label="Filter by status">
          {FILTERS.map((f) => (
            <button key={f.id} className={`filter ${filter === f.id ? "is-on" : ""}`} aria-pressed={filter === f.id} onClick={() => setFilter(f.id)}>
              {f.label} <span className="filter-count">{counts[f.id]}</span>
            </button>
          ))}
        </div>
        {res.error && !res.data ? <div className="pad"><ErrorState error={res.error} onRetry={res.reload} /></div>
          : res.loading ? <div className="pad"><SkeletonBlock height={220} label="Loading alerts" /></div>
          : rows.length === 0 ? (
            <EmptyState title={filter === "all" ? "No alerts yet" : `No ${filter} alerts`}>
              {filter === "all" ? "Use “Run to next alert” in the top bar to replay the recording until the detector raises one." : "Choose another filter to see the rest."}
            </EmptyState>
          ) : <DataTable columns={COLUMNS} rows={rows} rowKey={(a) => a.id} rowHref={(a) => `/alerts/${a.id}`} caption="Alerts, newest first" />}
      </Panel>
      {res.data && res.data.length > 0 && <p className="foot-note"><Chip tone="neutral">Tip</Chip> Select a row to see what changed and to get a diagnosis.</p>}
    </>
  );
}
