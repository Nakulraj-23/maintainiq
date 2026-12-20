import { Check } from "lucide-react";

export interface TrackerStep { label: string; state: "done" | "current" | "todo"; note?: string }

/** Four sequential steps. Done steps are filled, the current one is outlined. */
export function Tracker({ steps }: { steps: TrackerStep[] }) {
  return (
    <ol className="tracker" aria-label="Progress of this alert">
      {steps.map((s, i) => (
        <li key={s.label} className={`track-step track-${s.state}`} aria-current={s.state === "current" ? "step" : undefined}>
          <span className="track-dot" aria-hidden="true">{s.state === "done" ? <Check size={12} strokeWidth={2.5} /> : i + 1}</span>
          <span className="track-text">
            <span className="track-label">{s.label}</span>
            {s.note && <span className="track-note">{s.note}</span>}
          </span>
          <span className="sr-only">{s.state === "done" ? " (done)" : s.state === "current" ? " (next)" : " (not yet)"}</span>
        </li>
      ))}
    </ol>
  );
}
