import { useState } from "react";
import { CircleCheck, CircleHelp, CircleX, ShieldCheck } from "lucide-react";
import { ApiError } from "../api/client";
import type { AlertDetail, ClaimResult, Diagnosis, Signal } from "../api/types";
import { plural, seconds, slugTitle } from "../lib/format";
import { CHECK_TEXT, GROUP_TEXT, VERDICT_TEXT } from "../lib/words";
import { Button } from "./Button";
import { Chip } from "./Chip";
import { Info, Term } from "./Info";
import { Citation } from "./Citation";
import { Panel } from "./Panel";

interface Props {
  alert: AlertDetail;
  diagnosis: Diagnosis | null;
  busy: boolean;
  error: ApiError | null;
  onDiagnose: () => void;
}

const BANNER = {
  supported: { cls: "banner-ok", Icon: CircleCheck },
  partial: { cls: "banner-watch", Icon: CircleHelp },
  abstain: { cls: "banner-alarm", Icon: CircleX },
} as const;

const GROUPS = ["findings", "checks", "actions"] as const;

export function DiagnosisPanel({ alert, diagnosis, busy, error, onDiagnose }: Props) {
  const signals: Record<string, Signal> = Object.fromEntries(alert.evidence.signals.map((s) => [s.feature, s]));
  return (
    <Panel title="Diagnosis" subtitle={diagnosis ? undefined : <>An AI reads the sensor evidence and our library of known faults. A <Term plain="fact check" term="evidence gate" /> then checks every statement it makes before you see it.</>}
      labelledBy="diag-title">
      {!diagnosis ? (
        <div className="diag-empty">
          <ul className="plain-list">
            <li>The AI can only point to sensor readings and library passages that belong to this alert.</li>
            <li>Statements without proof are removed and listed, so you can see what was dropped.</li>
          </ul>
          {error && (
            <p className="inline-error" role="alert">{error.message} <button className="link-btn" onClick={onDiagnose}>Try again</button></p>
          )}
          <Button variant="primary" loading={busy} onClick={onDiagnose} icon={<ShieldCheck size={16} strokeWidth={1.75} aria-hidden="true" />}>
            {busy ? "Diagnosing…" : "Diagnose this alert"}
          </Button>
        </div>
      ) : (
        <DiagnosisBody d={diagnosis} signals={signals} />
      )}
    </Panel>
  );
}

function DiagnosisBody({ d, signals }: { d: Diagnosis; signals: Record<string, Signal> }) {
  const { gated } = d;
  const b = BANNER[d.verdict];
  const mode = gated.failure_mode ? slugTitle(gated.failure_mode) : null;
  const removedOpen = gated.removed.length > 0;
  const [showRemoved, setShowRemoved] = useState(removedOpen);

  return (
    <div className="diag">
      <div className={`banner ${b.cls}`}>
        <b.Icon size={20} strokeWidth={1.75} aria-hidden="true" />
        <div>
          <p className="banner-title">{mode ?? "No fault named"}<span className="banner-verdict">{VERDICT_TEXT[d.verdict]}</span></p>
          <p className="banner-sub">{gated.counts.kept} of {gated.counts.total} statements kept after the fact check. {gated.reason}</p>
        </div>
      </div>

      {GROUPS.map((g) => {
        const items = gated.kept.filter((k) => k.kind === g);
        if (items.length === 0) return null;
        return (
          <section key={g} className="stmt-group" aria-label={GROUP_TEXT[g]}>
            <h3 className="group-title">{GROUP_TEXT[g]}</h3>
            <ul className="stmts">
              {items.map((k, i) => (
                <li key={`${g}-${i}`} className="stmt">
                  <p className="stmt-text">{k.text}</p>
                  <div className="stmt-cites">
                    {k.refs.map((r) => <Citation key={r} refId={r} claim={k.text} signals={signals} passages={d.passages} />)}
                  </div>
                </li>
              ))}
            </ul>
          </section>
        );
      })}

      <section className="removed" aria-label="Removed by the fact check">
        <button className="removed-toggle" aria-expanded={showRemoved} onClick={() => setShowRemoved((s) => !s)}>
          <span>Removed by the <Term plain="fact check" term="evidence gate" /></span>
          <Chip tone={removedOpen ? "watch" : "neutral"}>{removedOpen ? plural(gated.removed.length, "statement") : "None"}</Chip>
        </button>
        {showRemoved && (gated.removed.length === 0 ? (
          <p className="removed-empty">Nothing was removed. Every statement the AI made had evidence behind it.</p>
        ) : (
          <ul className="stmts">{gated.removed.map((r, i) => <RemovedItem key={i} r={r} />)}</ul>
        ))}
      </section>

      <p className="diag-meta">
        Written by {d.provider === "offline" ? "built-in rules (no AI service)" : `${slugTitle(d.provider)} (${d.model.split("/").pop()})`} · answer time {seconds(d.latency_ms)} · looked through {plural(d.retrieved.candidates.length, "fault note")} and {plural(d.retrieved.passage_ids.length, "passage")}
        <Info label="the answer time" align="end">How long the AI took to write the diagnosis. Built-in rules answer almost instantly.</Info>
      </p>
    </div>
  );
}

function RemovedItem({ r }: { r: ClaimResult }) {
  return (
    <li className="stmt stmt-removed">
      <p className="stmt-text"><s>{r.text}</s></p>
      <p className="removed-why"><Chip tone="alarm">{CHECK_TEXT[r.check] ?? r.check}</Chip><span>{r.reason}</span></p>
    </li>
  );
}
