import { useId, useMemo, useRef, useState, type ReactNode } from "react";
import { BookOpen, Gauge } from "lucide-react";
import type { Passage, Signal } from "../api/types";
import { slugTitle } from "../lib/format";
import { displayValue, severityOfZ, shortLabel, zWords } from "../lib/signals";
import { FloatingPanel } from "./FloatingPanel";

interface Props {
  refId: string;
  claim: string;
  signals: Record<string, Signal>;
  passages: Record<string, Passage>;
}

const STOP = new Set(["that", "than", "with", "from", "this", "when", "while", "were", "have", "into", "also", "more", "most", "does", "which", "their", "them", "then"]);
const stem = (w: string) => w.toLowerCase().replace(/(ing|ed|es|s)$/, "");

/** Wraps words of `text` that also appear in `claim`, so the reader sees what the statement leans on. */
function highlight(text: string, claim: string): ReactNode[] {
  const wanted = new Set(claim.toLowerCase().match(/[a-z]{4,}/g)?.filter((w) => !STOP.has(w)).map(stem) ?? []);
  return text.split(/([A-Za-z]+)/).map((part, i) =>
    i % 2 === 1 && part.length >= 4 && wanted.has(stem(part)) ? <mark key={i}>{part}</mark> : part);
}

export function chipLabel(refId: string, signals: Record<string, Signal>, passages: Record<string, Passage>): { text: string; kind: "signal" | "chunk" | "other" } {
  const [kind, val = ""] = refId.split(":");
  if (kind === "signal") return { text: shortLabel(signals[val]?.label ?? val), kind: "signal" };
  if (kind === "chunk") {
    const p = passages[val];
    return { text: p ? `${slugTitle(p.doc_slug)} › ${p.section}` : "Library passage", kind: "chunk" };
  }
  return { text: refId, kind: "other" };
}

/** A citation chip. Pressing it opens the exact evidence the statement was checked against. */
export function Citation({ refId, claim, signals, passages }: Props) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  const [kind, val = ""] = refId.split(":");
  const label = chipLabel(refId, signals, passages);
  const signal = kind === "signal" ? signals[val] : undefined;
  const passage = kind === "chunk" ? passages[val] : undefined;
  const highlighted = useMemo(() => (passage ? highlight(passage.text, claim) : null), [passage, claim]);

  return (
    <>
      <button ref={ref} className={`cite cite-${label.kind}`} aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        {label.kind === "signal" ? <Gauge size={13} strokeWidth={1.75} aria-hidden="true" /> : <BookOpen size={13} strokeWidth={1.75} aria-hidden="true" />}
        <span>{label.text}</span>
      </button>
      <FloatingPanel open={open} anchorRef={ref} onClose={() => setOpen(false)} label={`Evidence: ${label.text}`} width={392}>
        <div className="evidence" aria-labelledby={titleId}>
          <p className="evidence-kicker">{signal ? "Sensor reading" : "Library of known faults"}</p>
          <h3 className="evidence-title" id={titleId}>{label.text}</h3>
          {signal && <SignalEvidence s={signal} />}
          {passage && highlighted && (
            <>
              <p className="evidence-text">{highlighted}</p>
              <p className="evidence-foot">Highlighted words also appear in the statement. {passage.source && !passage.source.startsWith("TODO") ? `Source: ${passage.source}` : "Source: team notes; references still to be added."}</p>
            </>
          )}
          {!signal && !passage && <p className="evidence-text">This reference is not available any more.</p>}
        </div>
      </FloatingPanel>
    </>
  );
}

function SignalEvidence({ s }: { s: Signal }) {
  const obs = displayValue(s, s.observed);
  const nor = displayValue(s, s.normal);
  const sev = severityOfZ(s.z);
  const zw = zWords(s.z);
  return (
    <>
      <dl className="evidence-grid">
        <div><dt>Measured during the alert</dt><dd className={`sev-${sev}`}>{obs.text} <span>{obs.unit}</span></dd></div>
        <div><dt>Usual value</dt><dd>{nor.text} <span>{nor.unit}</span></dd></div>
        <div><dt>How far from normal</dt><dd className={`sev-${sev}`}>{zw.words}<span className="evidence-size">{zw.size}</span></dd></div>
      </dl>
      <p className="evidence-foot">
        {shortLabel(s.label)} was {s.direction} than normal across the alert. Up to about 2 times its usual variation counts as normal; beyond 2 is outside normal and beyond 4 is far outside normal.
      </p>
    </>
  );
}
