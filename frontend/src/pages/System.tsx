import { api } from "../api/endpoints";
import type { DetectorEval, LlmCallRow, LlmEvalSide, SystemInfo } from "../api/types";
import { Chip } from "../components/Chip";
import { Info, Term } from "../components/Info";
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
      <PageHeader title="System" subtitle="How the detector learned what is normal, how well it and the fact check work on test data, and which AI services are used." />
      {sys.error && !sys.data ? <ErrorState error={sys.error} onRetry={sys.reload} />
        : !sys.data ? <div className="grid-2"><SkeletonBlock height={260} /><SkeletonBlock height={260} /><SkeletonBlock height={320} /><SkeletonBlock height={320} /></div>
        : (
          <div className="stack">
            <div className="grid-2">
              <WatcherPanel s={sys.data} />
              <ProvidersPanel s={sys.data} rows={calls.data?.by_provider ?? []} error={calls.error?.message} />
            </div>
            <EvaluationPanel s={sys.data} />
            <RealAiPanel s={sys.data} />
            <CarbonPanel s={sys.data} />
          </div>
        )}
    </>
  );
}

function Facts({ items }: { items: [React.ReactNode, React.ReactNode][] }) {
  return <dl className="facts facts-col">{items.map(([k, v], i) => <div key={i}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>;
}

function WatcherPanel({ s }: { s: SystemInfo }) {
  const w = s.watcher;
  return (
    <Panel title="How the detector learned normal" subtitle="It learned what each sensor reading looks like at each time of day when nothing was wrong, then scores every hour against that." labelledBy="watcher-title">
      {!w ? <p className="muted">The detector has not learned from any data yet.</p> : (
        <Facts items={[
          ["How it works", "Learns a normal range for each time-of-day group, then scores each hour by how far its two most unusual readings are outside it"],
          ["Learned from", `${fmtDate(toMs(w.trained_from))} to ${fmtDate(toMs(w.trained_to))}`],
          ["Hours of normal data used to learn", w.training_windows === null ? "Not recorded" : w.training_windows.toLocaleString("en-IN")],
          [<>Alert line<Info label="the alert line">An alert opens when the unusual-behaviour score stays above this line for two hours in a row. It is set so that only a small share of normal hours cross it.</Info></>,
            `${w.threshold.toFixed(2)} (only ${w.quantile ? `${((1 - w.quantile) * 100).toFixed(1)}%` : "a small share"} of normal hours go above it)`],
          ["Time-of-day groups", w.regimes ? w.regimes.map(([a, b]) => `${String(a).padStart(2, "0")}:00–${String(b).padStart(2, "0")}:00`).join(", ") : "Not recorded"],
          ["Data", <Chip key="d" tone={s.asset.data_source === "metropt3" ? "neutral" : "watch"}>{s.asset.data_source === "metropt3" ? <>Real sensor data <span className="term">(MetroPT-3)</span></> : "Made-up test data"}</Chip>],
        ]} />
      )}
    </Panel>
  );
}

function ProvidersPanel({ s, rows, error }: { s: SystemInfo; rows: LlmCallRow[]; error?: string }) {
  const stats = aggregate(rows);
  return (
    <Panel title="AI services used" subtitle={`Tried in this order: ${s.llm.chain.map(providerName).join(", then ")}. Mode: ${MODE_TEXT[s.llm.mode] ?? s.llm.mode}.`} labelledBy="providers-title" flush>
      <table className="tbl tbl-tight">
        <caption className="sr-only">AI services and how much each was used</caption>
        <thead><tr><th scope="col">Service</th><th scope="col">Access key</th><th scope="col" className="num">Times asked</th><th scope="col" className="num">Answered</th><th scope="col" className="num">Average answer time</th><th scope="col" className="num">AI text used (tokens)</th></tr></thead>
        <tbody>
          {s.llm.providers.map((p) => {
            const st = stats.get(p.name);
            return (
              <tr key={p.name}>
                <td>{providerName(p.name)}<span className="cell-sub">{p.name === "offline" ? "Simple rules, no AI service" : p.model}{p.in_chain ? "" : " · not in use"}</span></td>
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
      <p className="panel-foot">Tokens are the small pieces of text an AI reads and writes; more tokens means more cost. Library search turns text into {s.embedder.dim} numbers per passage (the “{s.embedder.name}” embedder) to match by meaning.</p>
    </Panel>
  );
}

const MODE_TEXT: Record<string, string> = {
  live: "live (asks the AI service each time)", record: "record (asks and saves each answer)", replay: "replay (reuses saved answers, no internet needed)",
};
const providerName = (n: string): string => (n === "offline" ? "Built-in rules" : slugTitle(n));

const METHODS = [["regime_robust_z", "Our detector (normal range for each time of day)"], ["isolation_forest", <>Standard comparison method <span className="term">(Isolation Forest)</span></>]] as const;

function DetectorTable({ d, title, note }: { d: DetectorEval; title: string; note: string }) {
  return (
    <div className="eval-block">
      <h3 className="group-title">{title}</h3>
      <p className="muted">{plural(d.events.length, "real failure")} to find across {d.test_windows.toLocaleString("en-IN")} test hours, after learning from data up to {fmtDate(toMs(d.train_end.replace(" ", "T")))}. A good detector catches every failure with few false alerts.</p>
      <table className="tbl tbl-tight">
        <caption className="sr-only">{title}</caption>
        <thead><tr><th scope="col">Method</th><th scope="col" className="num">Failures caught</th><th scope="col" className="num">False alarms per week (fewer is better)</th></tr></thead>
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
    <Panel title="How well it works (test results)" subtitle="Read from the saved result files in docs/results. They are not recomputed here." labelledBy="eval-title">
      <div className="grid-2 eval-grid">
        {ev.detector_metropt3 && <DetectorTable d={ev.detector_metropt3} title="Detector tested on real data (MetroPT-3)"
          note={`Only ${ev.detector_metropt3.events.length} labelled failures exist, so one extra catch changes the result a lot. Treat the comparison as indicative.`} />}
        {ev.detector_fixture && <DetectorTable d={ev.detector_fixture} title="Detector tested on made-up test data"
          note="Made-up data shows the method works as designed. It says little about a real train." />}
        {g && (
          <div className="eval-block">
            <h3 className="group-title"><Term plain="Fact check stress test" term="evidence gate" /></h3>
            <p className="muted">We planted deliberate mistakes in a correct diagnosis to see whether the fact check removes them, and whether it wrongly removes correct statements.</p>
            <dl className="facts facts-col">
              <div><dt>Planted mistakes removed (higher is better)</dt><dd>{g.caught} of {g.injected}</dd></div>
              <div><dt>Correct statements wrongly removed (lower is better)</dt><dd>{g.correct_wrongly_removed} of {g.correct_statements_checked}</dd></div>
            </dl>
            <p className="honest">{g.note}</p>
          </div>
        )}
        {ev.functional_checks && (
          <div className="eval-block">
            <h3 className="group-title">Functional checks</h3>
            <dl className="facts facts-col"><div><dt>Passed</dt><dd>{ev.functional_checks.passed} of {ev.functional_checks.total}</dd></div><div><dt>Run on</dt><dd>{fmtDate(toMs(ev.functional_checks.run_date))}</dd></div></dl>
            <p className="honest">Checks of the running system, including sign-in rules and the rule that no data after the simulated time is ever shown.</p>
          </div>
        )}
      </div>
    </Panel>
  );
}

function CarbonPanel({ s }: { s: SystemInfo }) {
  const c = s.carbon;
  return (
    <Panel title="Energy and carbon cost of testing" subtitle="Measured with a tool called CodeCarbon around one run of the automatic tests." labelledBy="carbon-title">
      {!c ? <p className="muted">No carbon measurement has been recorded yet.</p> : (
        <>
          <dl className="facts facts-row">
            <div><dt>Electricity used</dt><dd>{c.energy_kwh === null ? "–" : `${(c.energy_kwh * 1000).toFixed(3)} Wh`}</dd></div>
            <div><dt>Carbon emitted</dt><dd>{c.emissions_kg === null ? "–" : `${(c.emissions_kg * 1000).toFixed(3)} g of CO₂ equivalent`}</dd></div>
            <div><dt>How long it took</dt><dd>{c.duration_s === null ? "–" : `${c.duration_s.toFixed(1)} s`}</dd></div>
            <div><dt>Tests passed</dt><dd>{c.pytest_result ?? "–"}</dd></div>
          </dl>
          <p className="honest">Estimate for one run on {c.machine ?? "an unknown machine"} using the average carbon footprint of electricity in {c.country ?? "the region"}. It is an estimate, not read from a power meter. {plural(c.runs_recorded, "run")} recorded.</p>
        </>
      )}
    </Panel>
  );
}

const pct = (n: number) => `${Number.isInteger(n) ? n : n.toFixed(1)}%`;

function EvalColumn({ title, d }: { title: string; d: LlmEvalSide }) {
  const who = Object.keys(d.providers).join(", ") || "none";
  return (
    <div className="eval-block">
      <h3 className="group-title">{title}</h3>
      <dl className="facts facts-col">
        <div><dt>Alerts diagnosed</dt><dd>{d.alerts}</dd></div>
        <div><dt>Statements removed by the fact check (lower is better)</dt><dd>{d.statements_removed} of {d.statements_total} ({pct(d.removed_pct)})</dd></div>
        <div><dt>Diagnoses fully backed by evidence</dt><dd>{d.verdicts.supported} of {d.alerts}</dd></div>
        <div><dt>Some statements removed</dt><dd>{d.verdicts.partial}</dd></div>
        <div><dt>Not enough evidence, so a technician should inspect</dt><dd>{d.verdicts.abstain}</dd></div>
        <div><dt>Average answer time</dt><dd>{seconds(d.avg_latency_ms)}</dd></div>
        <div><dt>Answered by</dt><dd>{who}</dd></div>
      </dl>
    </div>
  );
}

function RealAiPanel({ s }: { s: SystemInfo }) {
  const r = s.evaluation.llm_eval;
  return (
    <Panel title="Real AI test" labelledBy="realai-title"
      subtitle="The same alerts were diagnosed by the real AI services and by the simple built-in rules, and the fact check marked both.">
      {!r ? (
        <p className="muted">Not run yet. On a computer with AI keys, run <code>python -m app.cli evaluate-llm</code> and the result appears here.</p>
      ) : (
        <>
          <p className="muted">Run on {fmtDate(toMs(r.date))}. Each alert was replayed from the recording, then diagnosed twice.</p>
          <div className="grid-2 eval-grid">
            <EvalColumn title="Real AI services" d={r.configured} />
            <EvalColumn title="Built-in rules (for comparison)" d={r.offline} />
          </div>
          <p className="honest">A removed statement is one the AI wrote that the fact check could not back with evidence. The more a method gets removed, the less it can be trusted without the check.</p>
        </>
      )}
    </Panel>
  );
}
