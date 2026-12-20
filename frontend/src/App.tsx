import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Link, NavLink, Route, Routes, useNavigate, useParams } from "react-router-dom";
import {
  api, fmtTime, getSession, inr, num, post, setSession,
  type AlertDetail, type AlertSummary, type AuditEvent, type Diagnosis, type Point, type Session, type Status,
  type WorkOrder,
} from "./api";
import { ScoreChart, SensorChart } from "./charts";

/* ---------- sign in ---------- */

function Login({ onDone }: { onDone: (s: Session) => void }) {
  const [username, setU] = useState("planner");
  const [password, setP] = useState("");
  const [error, setError] = useState("");
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const s = await post<Session>("/auth/login", { username, password });
      setSession(s);
      onDone(s);
    } catch (err) { setError((err as Error).message); }
  };
  return (
    <main className="login">
      <form onSubmit={submit} className="login-card">
        <h1 className="brand">Maintain<span>IQ</span></h1>
        <p className="muted">Compressor health desk. Sign in with your role.</p>
        <label>Username<input value={username} onChange={(e) => setU(e.target.value)} autoComplete="username" /></label>
        <label>Password<input type="password" value={password} onChange={(e) => setP(e.target.value)} autoComplete="current-password" /></label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" type="submit">Sign in</button>
        <p className="hint">Demo users: planner, supervisor, admin</p>
      </form>
    </main>
  );
}

/* ---------- shell: replay clock + navigation ---------- */

function useStatus() {
  const [status, setStatus] = useState<Status | null>(null);
  const [error, setError] = useState("");
  const refresh = useCallback(() => api<Status>("/status").then(setStatus).catch((e) => setError(e.message)), []);
  useEffect(() => { refresh(); }, [refresh]);
  return { status, error, refresh };
}

function ReplayBar({ status, onStep, busy }: { status: Status; onStep: (h: number | "alert") => void; busy: boolean }) {
  const r = status.replay;
  const total = new Date(r.end).getTime() - new Date(r.start).getTime();
  const done = new Date(r.cursor).getTime() - new Date(r.start).getTime();
  return (
    <div className="replay">
      <div className="clock" aria-live="polite">
        <span className="clock-label">Plant time</span>
        <strong>{fmtTime(r.cursor)}</strong>
      </div>
      <div className="track" title={`${Math.round((done / total) * 100)}% of the recording replayed`}>
        <div className="track-fill" style={{ width: `${(done / total) * 100}%` }} />
      </div>
      <div className="step-buttons">
        <button disabled={busy || r.status === "done"} onClick={() => onStep(1)}>+1 h</button>
        <button disabled={busy || r.status === "done"} onClick={() => onStep(6)}>+6 h</button>
        <button disabled={busy || r.status === "done"} onClick={() => onStep(24)}>+1 day</button>
        <button className="primary" disabled={busy || r.status === "done"} onClick={() => onStep("alert")}>
          {busy ? "Replaying…" : "Run to next alert"}
        </button>
      </div>
    </div>
  );
}

function Shell({ session, onLogout }: { session: Session; onLogout: () => void }) {
  const { status, error, refresh } = useStatus();
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);
  const [toast, setToast] = useState("");
  const navigate = useNavigate();

  const step = async (h: number | "alert") => {
    setBusy(true);
    try {
      const r = await post<{ alerts: AlertSummary[] }>("/replay/step", h === "alert" ? { until_alert: true } : { hours: h });
      const fresh = r.alerts.filter((a) => a.status === "open");
      if (h === "alert" && fresh.length) navigate(`/alerts/${fresh[0].id}`);
      else if (h === "alert") setToast("No new alert before the end of the recording.");
      await refresh();
      setTick((t) => t + 1);
    } catch (e) { setToast((e as Error).message); } finally { setBusy(false); }
  };
  useEffect(() => { if (toast) { const t = setTimeout(() => setToast(""), 5000); return () => clearTimeout(t); } }, [toast]);

  if (error) return <main className="page"><p className="error">{error}</p></main>;
  if (!status) return <main className="page"><p className="muted">Loading…</p></main>;
  return (
    <div className="app">
      <header className="top">
        <Link to="/" className="brand small">Maintain<span>IQ</span></Link>
        <div className="asset">
          <strong>{status.asset.code}</strong> {status.asset.name}
          {status.asset.data_source === "fixture" && <span className="tag warn">Synthetic test data</span>}
        </div>
        <div className="user">{session.full_name} <button className="link" onClick={onLogout}>Sign out</button></div>
      </header>
      <ReplayBar status={status} onStep={step} busy={busy} />
      <nav className="tabs" aria-label="Sections">
        <NavLink to="/" end>Live</NavLink>
        <NavLink to="/alerts">Alerts {status.alerts_open > 0 && <b className="count">{status.alerts_open}</b>}</NavLink>
        <NavLink to="/workorders">Work orders {status.pending_approvals > 0 && <b className="count">{status.pending_approvals}</b>}</NavLink>
        <NavLink to="/audit">Audit log</NavLink>
      </nav>
      {toast && <div className="toast" role="status">{toast}</div>}
      <Routes>
        <Route path="/" element={<Live tick={tick} status={status} />} />
        <Route path="/alerts" element={<AlertList tick={tick} />} />
        <Route path="/alerts/:id" element={<AlertPage session={session} onChange={refresh} />} />
        <Route path="/workorders" element={<WorkOrders session={session} onChange={refresh} />} />
        <Route path="/audit" element={<Audit />} />
      </Routes>
    </div>
  );
}

/* ---------- live ---------- */

function Live({ tick, status }: { tick: number; status: Status }) {
  const [points, setPoints] = useState<Point[]>([]);
  const [scores, setScores] = useState<{ threshold: number; points: { t: string; score: number; flagged: boolean }[] } | null>(null);
  const [alerts, setAlerts] = useState<AlertSummary[]>([]);
  useEffect(() => {
    api<{ points: Point[] }>("/readings?hours=48").then((r) => setPoints(r.points));
    api<typeof scores>("/scores?hours=168").then(setScores);
    api<AlertSummary[]>("/alerts").then(setAlerts);
  }, [tick]);
  return (
    <main className="page live">
      <section className="panel wide">
        <h2>Last 48 hours of sensor readings</h2>
        {points.length ? <SensorChart points={points} /> : <p className="muted">No readings yet. Step the replay forward.</p>}
      </section>
      <section className="panel wide">
        <h2>How unusual each hour looks</h2>
        <p className="muted small">
          Anomaly score per hour, compared with normal behaviour at the same time of day. Above the line counts as unusual;
          two unusual hours in a row open an alert. Trained on {fmtTime(status.watcher.trained_from)} to {fmtTime(status.watcher.trained_to)}.
        </p>
        {scores?.points.length ? <ScoreChart points={scores.points} threshold={scores.threshold} /> : <p className="muted">No hours scored yet.</p>}
      </section>
      <section className="panel side">
        <h2>Alerts</h2>
        <AlertItems alerts={alerts.slice(0, 6)} />
      </section>
    </main>
  );
}

function AlertItems({ alerts }: { alerts: AlertSummary[] }) {
  if (!alerts.length) return <p className="muted">No alerts. The compressor is behaving as usual.</p>;
  return (
    <ul className="alert-items">
      {alerts.map((a) => (
        <li key={a.id}>
          <Link to={`/alerts/${a.id}`}>
            <span className={`dot ${a.status}`} aria-hidden />
            <span>
              <strong>Alert {a.id}</strong> <span className="muted">from {fmtTime(a.start)}</span>
              <br /><span className="small">{a.top_signals.join(", ")}</span>
            </span>
            <span className={`status ${a.status}`}>{a.status}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

function AlertList({ tick }: { tick: number }) {
  const [alerts, setAlerts] = useState<AlertSummary[] | null>(null);
  useEffect(() => { api<AlertSummary[]>("/alerts").then(setAlerts); }, [tick]);
  return <main className="page"><section className="panel"><h2>All alerts</h2>{alerts ? <AlertItems alerts={alerts} /> : <p className="muted">Loading…</p>}</section></main>;
}

/* ---------- alert: evidence, diagnosis, plan ---------- */

function AlertPage({ session, onChange }: { session: Session; onChange: () => void }) {
  const { id } = useParams();
  const [a, setA] = useState<AlertDetail | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const load = useCallback(() => api<AlertDetail>(`/alerts/${id}`).then(setA).catch((e) => setError(e.message)), [id]);
  useEffect(() => { load(); }, [load]);
  const act = async (label: string, fn: () => Promise<unknown>) => {
    setBusy(label); setError("");
    try { await fn(); await load(); onChange(); } catch (e) { setError((e as Error).message); } finally { setBusy(""); }
  };
  if (error && !a) return <main className="page"><p className="error">{error}</p></main>;
  if (!a) return <main className="page"><p className="muted">Loading…</p></main>;
  const d = a.diagnoses[0];
  const wo = a.work_orders[0];
  return (
    <main className="page alert-page">
      <section className="panel wide">
        <h2>Alert {a.id}: {fmtTime(a.start)} to {fmtTime(a.end)}</h2>
        <SensorChart points={a.readings} band={[a.start, a.end]} />
      </section>
      <section className="panel">
        <h2>What changed</h2>
        <p className="muted small">Each signal compared with its normal value at the same time of day.</p>
        <table className="evidence">
          <thead><tr><th>Signal</th><th>Now</th><th>Normal</th><th>How far from normal</th></tr></thead>
          <tbody>
            {a.evidence.signals.map((s) => (
              <tr key={s.feature}>
                <td>{s.label}</td>
                <td className="numcell">{num(s.observed)} <span className="unit">{s.unit}</span></td>
                <td className="numcell">{num(s.normal)}</td>
                <td><ZBar z={s.z} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section className="panel">
        <h2>Diagnosis</h2>
        {error && <p className="error" role="alert">{error}</p>}
        {!d && (
          <>
            <p className="muted">The diagnoser searches the failure-mode library for this pattern and proposes a cause. Every statement is then checked against the evidence.</p>
            <button className="primary" disabled={!!busy} onClick={() => act("diag", () => post(`/alerts/${a.id}/diagnose`))}>
              {busy === "diag" ? "Diagnosing…" : "Diagnose this alert"}</button>
          </>
        )}
        {d && <DiagnosisView d={d} />}
        {d && !wo && d.verdict !== "abstain" && (
          <button className="primary" disabled={!!busy} onClick={() => act("plan", () => post(`/diagnoses/${d.id}/plan`))}>
            {busy === "plan" ? "Planning…" : "Draft a work order"}</button>
        )}
        {d && d.verdict === "abstain" && <p className="notice">The system could not support a diagnosis. A technician should inspect the unit.</p>}
      </section>
      {wo && <section className="panel wide"><WorkOrderView wo={wo} session={session} onDone={() => { load(); onChange(); }} /></section>}
    </main>
  );
}

function ZBar({ z }: { z: number }) {
  const w = Math.min(Math.abs(z) / 20, 1) * 100;
  return (
    <span className="zbar" title={`${z.toFixed(1)} typical deviations from normal`}>
      <span className={z > 0 ? "up" : "down"} style={{ width: `${Math.max(w, 2)}%` }} />
      <em>{z > 0 ? "+" : ""}{z.toFixed(1)}σ</em>
    </span>
  );
}

const VERDICT: Record<string, string> = {
  supported: "Every statement is backed by evidence",
  partial: "Some statements were removed",
  abstain: "No supported diagnosis",
};
const KIND: Record<string, string> = { findings: "Why", checks: "Check first", actions: "Fix" };

function DiagnosisView({ d }: { d: Diagnosis }) {
  const g = d.gated;
  const groups = ["findings", "checks", "actions"] as const;
  return (
    <div className="diagnosis">
      <div className={`verdict ${g.verdict}`}>
        <strong>{g.failure_mode ? g.failure_mode.replace(/-/g, " ") : "Unknown cause"}</strong>
        <span>{VERDICT[g.verdict]}: {g.counts.kept} of {g.counts.total} statements kept</span>
      </div>
      {groups.map((k) => {
        const kept = g.kept.filter((c) => c.kind === k);
        return kept.length ? (
          <div key={k} className="claims">
            <h3>{KIND[k]}</h3>
            <ul>{kept.map((c, i) => <li key={i}>{c.text} <span className="refs">{c.refs.join(" ")}</span></li>)}</ul>
          </div>
        ) : null;
      })}
      {g.removed.length > 0 && (
        <div className="claims removed">
          <h3>Removed by the evidence gate</h3>
          <ul>{g.removed.map((c, i) => <li key={i}><s>{c.text}</s><span className="why">{c.reason}</span></li>)}</ul>
        </div>
      )}
      <p className="meta">Written by {d.provider} ({d.model}) in {(d.latency_ms / 1000).toFixed(1)} s. Library documents considered: {d.retrieved.candidates.join(", ")}.</p>
    </div>
  );
}

/* ---------- work orders ---------- */

function WorkOrderView({ wo, session, onDone }: { wo: WorkOrder; session: Session; onDone: () => void }) {
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const decide = async (approve: boolean) => {
    setError("");
    try { await post(`/workorders/${wo.id}/decision`, { approve, note }); onDone(); } catch (e) { setError((e as Error).message); }
  };
  const c = wo.plan.cost;
  const canDecide = wo.status === "pending_approval" && (session.role === "supervisor" || session.role === "admin");
  return (
    <div className="workorder">
      <div className="wo-head">
        <h2>Work order {wo.id}: {wo.title}</h2>
        <span className={`status ${wo.status}`}>{wo.status.replace("_", " ")}</span>
      </div>
      <div className="wo-grid">
        <div>
          <h3>Parts and cost</h3>
          <table className="evidence">
            <tbody>
              {c.lines.map((l) => <tr key={l.part_no}><td>{l.part_no} × {l.qty}</td><td className="numcell">{inr(l.cost_inr)}</td></tr>)}
              <tr><td>Labour {wo.plan.labour_hours} h at {inr(c.labour_rate_inr)}/h (assumed rate)</td><td className="numcell">{inr(c.labour_inr)}</td></tr>
              <tr className="total"><td>Total</td><td className="numcell">{inr(c.total_inr)}</td></tr>
            </tbody>
          </table>
          <p className="small">Downtime window: {wo.slot ? `${fmtTime(wo.slot.start)} to ${fmtTime(wo.slot.end)}` : "none found"}</p>
          {wo.plan.notes.map((n, i) => <p key={i} className="small">{n.text}</p>)}
          {wo.plan.problems.map((p, i) => <p key={i} className="notice small">{p}</p>)}
        </div>
        <div>
          <h3>How the planner got here</h3>
          <ol className="toolcalls">
            {wo.plan.tool_calls.map((t, i) => (
              <li key={i}><code>{t.tool}</code>{t.error ? <span className="error"> {t.error}</span> : <span className="muted small"> returned {Object.keys(t.result ?? {}).join(", ")}</span>}</li>
            ))}
          </ol>
          <p className="meta">Drafted by {wo.created_by}. Cost recomputed by the system, not the model.</p>
        </div>
      </div>
      {canDecide && (
        <div className="decision">
          <label>Note for the record<textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} placeholder="Required when rejecting" /></label>
          {error && <p className="error" role="alert">{error}</p>}
          <div className="row">
            <button className="primary" onClick={() => decide(true)}>Approve work order</button>
            <button onClick={() => decide(false)}>Reject</button>
          </div>
        </div>
      )}
      {wo.status === "pending_approval" && !canDecide && <p className="muted small">Waiting for a supervisor to approve.</p>}
      {wo.decided_by && <p className="meta">{wo.status === "approved" ? "Approved" : "Rejected"} by {wo.decided_by}{wo.decision_note && `: "${wo.decision_note}"`}</p>}
    </div>
  );
}

function WorkOrders({ session, onChange }: { session: Session; onChange: () => void }) {
  const [list, setList] = useState<WorkOrder[] | null>(null);
  const load = useCallback(() => api<WorkOrder[]>("/workorders").then(setList), []);
  useEffect(() => { load(); }, [load]);
  if (!list) return <main className="page"><p className="muted">Loading…</p></main>;
  return (
    <main className="page">
      {!list.length && <section className="panel"><p className="muted">No work orders yet. Diagnose an alert, then draft one.</p></section>}
      {list.map((wo) => (
        <section className="panel" key={wo.id}>
          <WorkOrderView wo={wo} session={session} onDone={() => { load(); onChange(); }} />
          <Link to={`/alerts/${wo.alert_id}`} className="small">Open alert {wo.alert_id}</Link>
        </section>
      ))}
    </main>
  );
}

function Audit() {
  const [rows, setRows] = useState<AuditEvent[]>([]);
  useEffect(() => { api<AuditEvent[]>("/audit?limit=200").then(setRows); }, []);
  return (
    <main className="page">
      <section className="panel">
        <h2>Audit log</h2>
        <p className="muted small">Every action, in order. Entries are only ever added, never changed.</p>
        <table className="evidence audit">
          <thead><tr><th>When</th><th>Who</th><th>What</th><th>Details</th></tr></thead>
          <tbody>{rows.map((e) => (
            <tr key={e.id}><td>{fmtTime(e.ts)}</td><td>{e.actor}</td><td>{e.action} {e.entity} {e.entity_id}</td>
              <td className="small">{Object.entries(e.details).map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : v}`).join("; ")}</td></tr>
          ))}</tbody>
        </table>
      </section>
    </main>
  );
}

export default function App() {
  const [session, setS] = useState<Session | null>(getSession());
  return (
    <BrowserRouter>
      {session ? <Shell session={session} onLogout={() => { setSession(null); setS(null); }} /> : <Login onDone={setS} />}
    </BrowserRouter>
  );
}
