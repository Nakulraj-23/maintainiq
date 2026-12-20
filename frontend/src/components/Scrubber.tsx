import { memo, useMemo } from "react";
import type { AlertSummary } from "../api/types";
import { fmtDateTime, toMs } from "../lib/time";

interface Props { start: string; end: string; cursor: string; alerts: AlertSummary[] }

/** Replay progress from the first to the last reading, with a red tick where each alert opened. */
export const Scrubber = memo(function Scrubber({ start, end, cursor, alerts }: Props) {
  const { pct, ticks } = useMemo(() => {
    const a = toMs(start), b = toMs(end), c = toMs(cursor);
    const span = Math.max(1, b - a);
    return {
      pct: Math.min(100, Math.max(0, ((c - a) / span) * 100)),
      ticks: alerts.map((al) => ({ id: al.id, at: Math.min(100, Math.max(0, ((toMs(al.start) - a) / span) * 100)) })),
    };
  }, [start, end, cursor, alerts]);

  return (
    <div className="scrub" role="img"
      aria-label={`Replay is ${Math.round(pct)} percent through the recording, from ${fmtDateTime(toMs(start))} to ${fmtDateTime(toMs(end))}. ${alerts.length} alerts opened so far.`}>
      <div className="scrub-track">
        <div className="scrub-fill" style={{ width: `${pct}%` }} />
        {ticks.map((t) => <span key={t.id} className="scrub-tick" style={{ left: `${t.at}%` }} title={`Alert ${t.id} opened`} />)}
        <span className="scrub-head" style={{ left: `${pct}%` }} />
      </div>
    </div>
  );
});
