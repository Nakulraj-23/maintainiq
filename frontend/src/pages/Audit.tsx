import { useMemo, useState } from "react";
import { api } from "../api/endpoints";
import type { AuditEvent } from "../api/types";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { EmptyState, ErrorState, SkeletonBlock } from "../components/States";
import { DataTable, type Column } from "../components/Table";
import { useResource } from "../hooks/useResource";
import { fmtDateTime, toMs } from "../lib/time";
import { Term } from "../components/Info";
import { actorName, AUDIT_GROUPS, auditGroup, auditSentence, DETAIL_KEY, detailValue } from "../lib/words";
import { usePlant } from "../state/plant";

function details(d: Record<string, unknown>) {
  const entries = Object.entries(d).filter(([, v]) => v !== null && v !== "" && typeof v !== "object");
  if (entries.length === 0) return <span className="muted">No extra details</span>;
  return <span className="kv">{entries.map(([k, v]) => <span key={k} className="kv-item"><span className="kv-key">{DETAIL_KEY[k] ?? k.replace(/_/g, " ")}</span> <code>{detailValue(v)}</code></span>)}</span>;
}

const COLUMNS: Column<AuditEvent>[] = [
  { key: "ts", header: "Recorded", width: "150px", render: (e) => <span className="nowrap">{fmtDateTime(toMs(e.ts))}</span> },
  { key: "actor", header: "Who", width: "130px", render: (e) => actorName(e.actor) },
  { key: "action", header: "What happened", width: "240px", render: (e) => <strong className="plain">{auditSentence(e)}</strong> },
  { key: "details", header: "Details", render: (e) => details(e.details) },
];

export default function Audit() {
  const { tick } = usePlant();
  const res = useResource(() => api.audit(500), [tick]);
  const [group, setGroup] = useState<string>("All");
  const [actor, setActor] = useState("all");
  const [shown, setShown] = useState(50);
  const data = res.data ?? [];
  const actors = useMemo(() => [...new Set(data.map((e) => e.actor))].sort(), [data]);
  const rows = useMemo(() => data.filter((e) => (group === "All" || auditGroup(e.action) === group) && (actor === "all" || e.actor === actor)), [data, group, actor]);

  return (
    <>
      <PageHeader title={<Term plain="Activity log" term="audit log" />} subtitle="Every action is recorded here and can never be edited. Times are real clock times, not simulated time." />
      <Panel flush>
        <div className="toolbar toolbar-wrap">
          <div role="group" aria-label="Filter by kind of action" className="toolbar-group">
            {["All", ...AUDIT_GROUPS].map((g) => (
              <button key={g} className={`filter ${group === g ? "is-on" : ""}`} aria-pressed={group === g} onClick={() => setGroup(g)}>{g}</button>
            ))}
          </div>
          <label className="select-label">Who did it
            <select className="select" value={actor} onChange={(e) => setActor(e.target.value)}>
              <option value="all">Everyone</option>
              {actors.map((a) => <option key={a} value={a}>{actorName(a)}</option>)}
            </select>
          </label>
        </div>
        {res.error && !res.data ? <div className="pad"><ErrorState error={res.error} onRetry={res.reload} /></div>
          : res.loading ? <div className="pad"><SkeletonBlock height={300} label="Loading activity log" /></div>
          : rows.length === 0 ? <EmptyState title="No entries match">Clear a filter to see more of the log.</EmptyState>
          : <>
            <DataTable columns={COLUMNS} rows={rows.slice(0, shown)} rowKey={(e) => e.id} caption="Activity log, newest first" />
            <div className="table-foot">
              <span className="muted">Showing {Math.min(shown, rows.length)} of {rows.length} entries</span>
              {rows.length > shown && <button className="btn btn-secondary btn-sm" onClick={() => setShown((n) => n + 50)}>Show 50 more</button>}
            </div>
          </>}
      </Panel>
    </>
  );
}
