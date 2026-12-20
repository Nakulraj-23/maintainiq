import { useCallback, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, FastForward } from "lucide-react";
import { api } from "../api/endpoints";
import type { AlertSummary, FeatureKey, FeaturesResponse, Status } from "../api/types";
import { Button } from "../components/Button";
import { BandChart } from "../components/charts/BandChart";
import { bandSeries } from "../components/charts/series";
import { ScoreChart } from "../components/charts/ScoreChart";
import { Chip } from "../components/Chip";
import { Drawer } from "../components/Drawer";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { SignalTile } from "../components/SignalTile";
import { EmptyState, ErrorState, Skeleton, SkeletonBlock } from "../components/States";
import { AlertStatusChip } from "../components/StatusChips";
import { useResource } from "../hooks/useResource";
import { plural } from "../lib/format";
import { KEY_ORDER, shortLabel, SIGNALS, fmtValue, fmtRange } from "../lib/signals";
import { fmtDateTime, fmtDuration, toMs } from "../lib/time";
import { usePlant } from "../state/plant";

type Health = "normal" | "watch" | "alarm";

function healthOf(score: number, threshold: number): Health {
  return score >= threshold ? "alarm" : score >= 0.7 * threshold ? "watch" : "normal";
}
const HEALTH_TEXT: Record<Health, string> = { normal: "Normal", watch: "Watch", alarm: "Alarm" };
const HEALTH_TONE = { normal: "ok", watch: "watch", alarm: "alarm" } as const;

export default function Overview() {
  const { status, alerts, tick, stepping, stepBy } = usePlant();
  const features = useResource(() => api.features(168), [tick]);
  const [openKey, setOpenKey] = useState<FeatureKey | null>(null);
  const opener = useRef<HTMLElement | null>(null);

  const onOpen = useCallback((key: FeatureKey, el: HTMLElement) => { opener.current = el; setOpenKey(key); }, []);
  const onClose = useCallback(() => setOpenKey(null), []);

  const f = features.data;
  const hasData = !!f && f.points.length > 0 && f.threshold !== null;

  return (
    <>
      <PageHeader title="Overview" subtitle="Air production unit, as of the plant time above. Shaded areas show what is normal for the hour of day." />
      {features.error && !f ? (
        <ErrorState error={features.error} onRetry={features.reload} title="Could not load the readings" />
      ) : features.loading || !status ? (
        <OverviewSkeleton />
      ) : !hasData ? (
        <Panel>
          <EmptyState title="No readings have been scored yet"
            action={<Button variant="primary" loading={stepping === "hours"} icon={<FastForward size={16} strokeWidth={1.75} aria-hidden="true" />} onClick={() => void stepBy(24)}>Move forward 1 day</Button>}>
            Move plant time forward and the watcher will score each hour against what is normal for it.
          </EmptyState>
        </Panel>
      ) : (
        <div className="stack">
          <HealthStrip status={status} f={f} alerts={alerts} />
          <Panel title="Signals" subtitle="Last 48 hours, one point per hour. Select a signal for the last 7 days." labelledBy="signals-title">
            <div className="tiles">
              {KEY_ORDER.map((k) => <SignalTile key={k} featureKey={k} points={f.points} z={f.latest?.z[k]} onOpen={onOpen} />)}
            </div>
          </Panel>
          <div className="split-23">
            <Panel title="Anomaly score, last 7 days" subtitle="How far the two most unusual signals are from normal. Red areas are alerts." labelledBy="score-title">
              <ScoreChart points={f.points} threshold={f.threshold ?? 1} alerts={alerts} />
              <div className="legend">
                <span className="legend-item"><span className="swatch swatch-line" aria-hidden="true" />Anomaly score, per hour</span>
                <span className="legend-item"><span className="swatch swatch-dash" aria-hidden="true" />Alarm level {(f.threshold ?? 0).toFixed(1)}</span>
                <span className="legend-item"><span className="swatch swatch-span" aria-hidden="true" />Alert period</span>
              </div>
            </Panel>
            <AlertFeed alerts={alerts} />
          </div>
        </div>
      )}
      <Drawer open={openKey !== null} onClose={onClose} returnFocusTo={opener.current}
        title={openKey ? SIGNALS[openKey].title : ""} subtitle={openKey ? `${SIGNALS[openKey].rest}. Last 7 days, one point per hour.` : undefined}>
        {openKey && f && <SignalDrawer featureKey={openKey} f={f} />}
      </Drawer>
    </>
  );
}

function HealthStrip({ status, f, alerts }: { status: Status; f: FeaturesResponse; alerts: AlertSummary[] }) {
  const threshold = f.threshold ?? 1;
  const score = f.latest?.score ?? 0;
  const health = healthOf(score, threshold);
  const max = Math.max(threshold * 1.5, score * 1.05);
  const open = alerts.filter((a) => a.status !== "closed").length;
  const last = status.last_diagnosis;
  return (
    <section className="health" aria-label="Asset health">
      <div className="health-cell health-main">
        <span className="health-label">Asset status</span>
        <span className="health-status"><Chip tone={HEALTH_TONE[health]} dot>{HEALTH_TEXT[health]}</Chip></span>
        <span className="health-note">{f.latest ? `Latest full hour: ${fmtDateTime(toMs(f.latest.t))}` : ""}</span>
      </div>
      <div className="health-cell health-score">
        <span className="health-label">Anomaly score</span>
        <span className="health-score-line">
          <span className="kpi">{score.toFixed(2)}</span>
          <span className="health-note">alarm at {threshold.toFixed(2)}</span>
        </span>
        <div className="meter" role="img" aria-label={`Anomaly score ${score.toFixed(2)} against an alarm level of ${threshold.toFixed(2)}`}>
          <span className={`meter-fill meter-${health}`} style={{ width: `${Math.min(100, (score / max) * 100)}%` }} />
          <span className="meter-mark" style={{ left: `${(threshold / max) * 100}%` }} />
        </div>
      </div>
      <Link to="/alerts" className="health-cell health-link">
        <span className="health-label">Open alerts</span>
        <span className="kpi">{open}</span>
        <span className="health-note">{open === 0 ? "Nothing needs attention" : "Not yet closed"}</span>
      </Link>
      <Link to="/work-orders?filter=pending" className="health-cell health-link">
        <span className="health-label">Waiting for approval</span>
        <span className="kpi">{status.pending_approvals}</span>
        <span className="health-note">{plural(status.pending_approvals, "work order")}</span>
      </Link>
      <div className="health-cell">
        <span className="health-label">Last diagnosis by</span>
        <span className="health-provider">{last ? providerText(last.provider, last.model) : "None yet"}</span>
        <span className="health-note">{last ? `Alert ${last.alert_id}` : "Diagnose an alert to see"}</span>
      </div>
    </section>
  );
}

function providerText(provider: string, model: string): string {
  if (provider === "offline") return "Offline rules";
  const name = provider.charAt(0).toUpperCase() + provider.slice(1);
  return `${name} · ${model.split("/").pop()}`;
}

function AlertFeed({ alerts }: { alerts: AlertSummary[] }) {
  const recent = alerts.slice(0, 6);
  return (
    <Panel title="Alerts" labelledBy="feed-title" flush
      actions={alerts.length > 0 ? <Link to="/alerts" className="link-arrow">All alerts <ArrowRight size={14} strokeWidth={1.75} aria-hidden="true" /></Link> : undefined}>
      {recent.length === 0 ? (
        <EmptyState title="No alerts yet">Alerts appear here when the score stays above the alarm level for two hours in a row. Use “Run to next alert” to find the next one.</EmptyState>
      ) : (
        <ul className="feed">
          {recent.map((a) => (
            <li key={a.id}>
              <Link to={`/alerts/${a.id}`} className="feed-item">
                <span className="feed-top">
                  <span className="feed-title">Alert {a.id}</span>
                  <AlertStatusChip status={a.status} />
                </span>
                <span className="feed-when">{fmtDateTime(toMs(a.start))} · {fmtDuration(toMs(a.end) - toMs(a.start))}</span>
                <span className="feed-sig">{a.top_signals.slice(0, 2).map(shortLabel).join(", ") || "No signals recorded"}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function SignalDrawer({ featureKey, f }: { featureKey: FeatureKey; f: FeaturesResponse }) {
  const spec = SIGNALS[featureKey];
  const data = useMemo(() => bandSeries(f.points, featureKey), [f.points, featureKey]);
  const last = f.points[f.points.length - 1];
  const band = last?.band[featureKey];
  return (
    <div className="drawer-content">
      <p className="drawer-now">
        <span className="kpi">{fmtValue(spec, last?.features[featureKey] ?? null)}</span> <span className="tile-unit">{spec.unit}</span>
        {band && <span className="muted"> · normal {fmtRange(spec, band[0], band[1])} {spec.unit} for this hour</span>}
      </p>
      <p className="axis-title">{spec.title} ({spec.unit})</p>
      <BandChart data={data} featureKey={featureKey} />
      <div className="legend">
        <span className="legend-item"><span className="swatch swatch-line" aria-hidden="true" />Hourly value</span>
        <span className="legend-item"><span className="swatch swatch-band" aria-hidden="true" />Normal for the hour of day</span>
        <span className="legend-item"><span className="swatch swatch-watch" aria-hidden="true" />Outside normal</span>
        <span className="legend-item"><span className="swatch swatch-alarm" aria-hidden="true" />Far outside</span>
      </div>
    </div>
  );
}

function OverviewSkeleton() {
  return (
    <div className="stack" aria-busy="true">
      <SkeletonBlock height={92} label="Loading asset health" />
      <Panel title="Signals"><div className="tiles">{KEY_ORDER.map((k) => <div key={k} className="tile tile-skel"><Skeleton w="50%" /><Skeleton w="40%" h={28} /><Skeleton w="70%" /><Skeleton h={52} /></div>)}</div></Panel>
      <div className="split-23"><SkeletonBlock height={340} label="Loading score chart" /><SkeletonBlock height={340} label="Loading alerts" /></div>
    </div>
  );
}
