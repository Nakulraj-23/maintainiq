import { api } from "../api/endpoints";
import type { DetectorEval, LlmCallRow, SystemInfo } from "../api/types";
import { Chip } from "../components/Chip";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { ErrorState, SkeletonBlock } from "../components/States";
import { useResource } from "../hooks/useResource";
import { fixed, plural, seconds, slugTitle } from "../lib/format";
import { fmtDate, toMs } from "../lib/time";
import { usePlant } from "../state/plant";

interface ProviderStats { calls: number; ok: number; latencyTotal: number; tokens: number }

function aggregate(rows: LlmCallRow[]): Map<string, ProviderStats> {
  const m = new Map<string, ProviderStats>();
  for (const r of rows) {
    const s = m.get(r.provider) ?? { calls: 0, ok: 0, latencyTotal: 0, tokens: 0 };
    s.calls += r.calls; s.ok += r.ok ? r.calls : 0; s.latencyTotal += r.avg_latency_ms * r.calls; s.tokens += r.tokens;
    m.set(r.provider, s);
  }
  return m;
}

export default function System() {
  const { tick } = usePlant();
  const sys = useResource(() => api.system(), [tick]);
  const calls = useResource(() => api.llmCalls(), [tick]);

  return (
    <>
      <PageHeader title="System" subtitle="How the watcher was trained, how well it and the evidence gate perform on test data, and which AI services are in use." />
      {sys.error && !sys.data ? <ErrorState error={sys.error} onRetry={sys.reload} />
        : !sys.data ? <div className="grid-2"><SkeletonBlock height={260} /><SkeletonBlock height={260} /><SkeletonBlock height={320} /><SkeletonBlock height={320} /></div>
        : (
          <div className="stack">
            <div className="grid-2">
              <WatcherPanel s={sys.data} />
              <ProvidersPanel s={sys.data} rows={calls.data?.by_provider ?? []} error={calls.error?.message} />
            </div>
            <EvaluationPanel s={sys.data} />
            <CarbonPanel s={sys.data} />
          </div>
        )}
    </>
  );
}

function Facts({ items }: { items: [string, React.ReactNode][] }) {
  return <dl className="facts facts-col">{items.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>;
}

function WatcherPanel({ s }: { s: SystemInfo }) {
  const w = s.watcher;
  return (
    <Panel title="Watcher model" subtitle="Learns what is normal for each time of day, then scores every hour against it." labelledBy="watcher-title">
      {!w ? <p className="muted">No model has been trained yet.</p> : (
        <Facts items={[
          ["Method", "Normal range per time of day, scored by the two most unusual signals"],
          ["Trained on", `${fmtDate(toMs(w.trained_from))} to ${fmtDate(toMs(w.trained_to))}`],
          ["Training hours", w.training_windows === null ? "Not recorded" : String(w.training_windows)],
          ["Alarm level", `${w.threshold.toFixed(2)} (reached by ${w.quantile ? `${((1 - w.quantile) * 100).toFixed(1)}%` : "a small share"} of normal hours)`],
          ["Time-of-day groups", w.regimes ? w.regimes.map(([a, b]) => `${String(a).padStart(2, "0")}–${String(b).padStart(2, "0")} h`).join(", ") : "Not recorded"],
          ["Data", <Chip key="d" tone={s.asset.data_source === "metropt3" ? "neutral" : "watch"}>{s.asset.data_source === "metropt3" ? "MetroPT-3 real data" : "Synthetic test data"}</Chip>],
        ]} />
      )}
    </Panel>
  );
}

function ProvidersPanel({ s, rows, error }: { s: SystemInfo; rows: LlmCallRow[]; error?: string }) {
  const stats = aggregate(rows);
  return (
    <Panel title="AI providers" subtitle={`Tried in this order: ${s.llm.chain.join(", then ")}. Mode: ${s.llm.mode}.`} labelledBy="providers-title" flush>
      <table className="tbl tbl-tight">
        <caption className="sr-only">AI providers and their usage</caption>
        <thead><tr><th scope="col">Provider</th><th scope="col">Key</th><th scope="col" className="num">Calls</th><th scope="col" className="num">Succeeded</th><th scope="col" className="num">Avg time</th><th scope="col" className="num">Tokens</th></tr></thead>
        <tbody>
          {s.llm.providers.map((p) => {
            const st = stats.get(p.name);
            return (
              <tr key={p.name}>
                <td>{slugTitle(p.name)}<span className="cell-sub">{p.model}{p.in_chain ? "" : " · not in use"}</span></td>
                <td>{p.name === "offline" || p.name === "ollama" ? <span className="muted">Not needed</span> : p.configured ? <Chip tone="ok">Key set</Chip> : <Chip>No key</Chip>}</td>
                <td className="num">{st ? st.calls : 0}</td>
                <td className="num">{st && st.calls ? `${Math.round((st.ok / st.calls) * 100)}%` : "–"}</td>
                <td className="num">{st && st.calls ? seconds(Math.round(st.latencyTotal / st.calls)) : "–"}</td>
                <td className="num">{st ? st.tokens.toLocaleString("en-IN") : "–"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {error && <p className="inline-error pad">{error}</p>}
      <p className="panel-foot">Search uses the “{s.embedder.name}” embedder ({s.embedder.dim} dimensions).</p>
    </Panel>
  );
}

const METHODS = [["regime_robust_z", "Normal-range watcher (this system)"], ["isolation_forest", "Isolation Forest (standard baseline)"]] as const;

function DetectorTable({ d, title, note }: { d: DetectorEval; title: string; note: string }) {
  return (
    <div className="eval-block">
      <h3 className="group-title">{title}</h3>
      <p className="muted">{plural(d.events.length, "failure")} to find across {d.test_windows.toLocaleString("en-IN")} test hours, after training until {fmtDate(toMs(d.train_end.replace(" ", "T")))}.</p>
      <table className="tbl tbl-tight">
        <caption className="sr-only">{title}</caption>
        <thead><tr><th scope="col">Method</th><th scope="col" className="num">Failures caught</th><th scope="col" className="num">False alerts per week</th></tr></thead>
        <tbody>
          {METHODS.map(([k, label]) => {
            const r = d[k];
            return <tr key={k}><td>{label}</td><td className="num">{r.caught} of {r.of}</td><td className="num">{fixed(r.false_alerts_per_week, 1)}</td></tr>;
          })}
        </tbody>
      </table>
      <p className="honest">{note}</p>
    </div>
  );
}

function EvaluationPanel({ s }: { s: SystemInfo }) {
  const ev = s.evaluation;
  const g = ev.gate_stress;
  return (
    <Panel title="Evaluation results" subtitle="Read from the saved result files in docs/results. They are not recomputed here." labelledBy="eval-title">
      <div className="grid-2 eval-grid">
        {ev.detector_metropt3 && <DetectorTable d={ev.detector_metropt3} title="Detector on MetroPT-3 real data"
          note={`Only ${ev.detector_metropt3.events.length} labelled failures exist, so one extra catch changes the result a lot. Treat the comparison as indicative.`} />}
        {ev.detector_fixture && <DetectorTable d={ev.detector_fixture} title="Detector on synthetic test data"
          note="Synthetic data shows the method works as designed. It says little about a real plant." />}
        {g && (
          <div className="eval-block">
            <h3 className="group-title">Evidence gate stress test</h3>
            <p className="muted">Synthetic errors were injected into a correct diagnosis to see if the gate removes them.</p>
            <dl className="facts facts-col">
              <div><dt>Errors removed</dt><dd>{g.caught} of {g.injected}</dd></div>
              <div><dt>Correct statements wrongly removed</dt><dd>{g.correct_wrongly_removed} of {g.correct_statements_checked}</dd></div>
            </dl>
            <p className="honest">{g.note}</p>
          </div>
        )}
        {ev.functional_checks && (
          <div className="eval-block">
            <h3 className="group-title">Functional checks</h3>
            <dl className="facts facts-col"><div><dt>Passed</dt><dd>{ev.functional_checks.passed} of {ev.functional_checks.total}</dd></div><div><dt>Run on</dt><dd>{fmtDate(toMs(ev.functional_checks.run_date))}</dd></div></dl>
            <p className="honest">Checks of the running API, including sign-in rules and the rule that no data after plant time is shown.</p>
          </div>
        )}
      </div>
    </Panel>
  );
}

function CarbonPanel({ s }: { s: SystemInfo }) {
  const c = s.carbon;
  return (
    <Panel title="Carbon cost of testing" subtitle="Measured with CodeCarbon around one run of the backend test suite." labelledBy="carbon-title">
      {!c ? <p className="muted">No carbon measurement has been recorded yet.</p> : (
        <>
          <dl className="facts facts-row">
            <div><dt>Energy</dt><dd>{c.energy_kwh === null ? "–" : `${(c.energy_kwh * 1000).toFixed(3)} Wh`}</dd></div>
            <div><dt>Emissions</dt><dd>{c.emissions_kg === null ? "–" : `${(c.emissions_kg * 1000).toFixed(3)} g CO2eq`}</dd></div>
            <div><dt>Duration</dt><dd>{c.duration_s === null ? "–" : `${c.duration_s.toFixed(1)} s`}</dd></div>
            <div><dt>Test result</dt><dd>{c.pytest_result ?? "–"}</dd></div>
          </dl>
          <p className="honest">Estimate for one run on {c.machine ?? "an unknown machine"} using the average grid intensity for {c.country ?? "the region"}; it is modelled, not read from a power meter. {plural(c.runs_recorded, "run")} recorded.</p>
        </>
      )}
    </Panel>
  );
}
