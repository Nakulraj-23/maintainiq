import { useMemo } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { api } from "../api/endpoints";
import type { WorkOrder } from "../api/types";
import { PageHeader } from "../components/PageHeader";
import { EmptyState, ErrorState, SkeletonBlock } from "../components/States";
import { WorkOrderChip } from "../components/StatusChips";
import { WorkOrderDetail } from "../components/WorkOrderDetail";
import { useResource } from "../hooks/useResource";
import { inr, slugTitle } from "../lib/format";
import { usePlant } from "../state/plant";

type Filter = "pending" | "approved" | "rejected" | "all";
const FILTERS: { id: Filter; label: string }[] = [
  { id: "pending", label: "Waiting" }, { id: "approved", label: "Approved" }, { id: "rejected", label: "Rejected" }, { id: "all", label: "All" },
];
const MATCH: Record<Filter, (w: WorkOrder) => boolean> = {
  pending: (w) => w.status === "pending_approval", approved: (w) => w.status === "approved", rejected: (w) => w.status === "rejected", all: () => true,
};

export default function WorkOrders() {
  const { id } = useParams();
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const { tick, refresh } = usePlant();
  const res = useResource(() => api.workOrders(), [tick]);
  const raw = params.get("filter");
  const filter: Filter = FILTERS.some((f) => f.id === raw) ? (raw as Filter) : "all";
  const all = res.data ?? [];
  const list = useMemo(() => all.filter(MATCH[filter]), [all, filter]);
  const selectedId = id ? Number(id) : null;
  const selected = all.find((w) => w.id === selectedId) ?? (selectedId === null ? list[0] : undefined);
  const counts = useMemo(() => Object.fromEntries(FILTERS.map((f) => [f.id, all.filter(MATCH[f.id]).length])) as Record<Filter, number>, [all]);

  const setFilter = (f: Filter) => setParams(f === "all" ? {} : { filter: f }, { replace: true });

  return (
    <>
      <PageHeader title="Work orders" subtitle="Repair jobs drafted by the planning assistant. Nothing is booked until a supervisor approves." />
      {res.error && !res.data ? <ErrorState error={res.error} onRetry={res.reload} />
        : res.loading ? <div className="master-detail"><SkeletonBlock height={420} label="Loading work orders" /><SkeletonBlock height={420} label="Loading detail" /></div>
        : all.length === 0 ? (
          <div className="panel"><EmptyState title="No work orders yet">Diagnose an alert, then choose “Draft work order” on its page.</EmptyState></div>
        ) : (
          <div className="master-detail" data-mode={id ? "detail" : "list"}>
            <aside className="master" aria-label="Work order list">
              <div className="toolbar toolbar-wrap" role="group" aria-label="Filter by status">
                {FILTERS.map((f) => (
                  <button key={f.id} className={`filter ${filter === f.id ? "is-on" : ""}`} aria-pressed={filter === f.id} onClick={() => setFilter(f.id)}>
                    {f.label} <span className="filter-count">{counts[f.id]}</span>
                  </button>
                ))}
              </div>
              {list.length === 0 ? <EmptyState title={filter === "pending" ? "No work orders waiting" : `No ${filter} work orders`}>Choose another filter.</EmptyState> : (
                <ul className="wo-list">
                  {list.map((w) => (
                    <li key={w.id}>
                      <Link to={{ pathname: `/work-orders/${w.id}`, search: params.toString() }} className={`wo-item ${selected?.id === w.id ? "is-selected" : ""}`} aria-current={selected?.id === w.id ? "true" : undefined}>
                        <span className="wo-item-top"><span className="wo-item-title">{w.title}</span></span>
                        <span className="wo-item-mid"><WorkOrderChip status={w.status} /><span className="num">{inr(w.cost_inr)}</span></span>
                        <span className="wo-item-meta">Alert {w.alert_id} · {slugTitle(w.plan.failure_mode ?? "unknown")} · drafted by {w.created_by}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </aside>
            <div className="detail">
              <button className="back-link detail-back" onClick={() => navigate({ pathname: "/work-orders", search: params.toString() })}><ArrowLeft size={14} strokeWidth={1.75} aria-hidden="true" />All work orders</button>
              {selected ? <WorkOrderDetail key={selected.id} wo={selected} onChanged={() => { refresh(); navigate({ pathname: `/work-orders/${selected.id}`, search: params.toString() }, { replace: true }); }} />
                : <div className="panel"><EmptyState title={selectedId === null ? "No work orders to show" : "Work order not found"}>{selectedId === null ? "Choose another filter to see the rest." : "It may have been removed. Pick one from the list."}</EmptyState></div>}
            </div>
          </div>
        )}
    </>
  );
}
