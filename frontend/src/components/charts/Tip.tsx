import type { ReactNode } from "react";

interface Row { label: string; value: string; swatch?: "line" | "band" | "alarm" | "watch" | "muted" }

export function ChartTip({ title, rows, note }: { title: string; rows: Row[]; note?: ReactNode }) {
  return (
    <div className="chart-tip">
      <p className="chart-tip-title">{title}</p>
      {rows.map((r) => (
        <p key={r.label} className="chart-tip-row">
          {r.swatch && <span className={`swatch swatch-${r.swatch}`} aria-hidden="true" />}
          <span className="chart-tip-label">{r.label}</span>
          <span className="chart-tip-value">{r.value}</span>
        </p>
      ))}
      {note && <p className="chart-tip-note">{note}</p>}
    </div>
  );
}
