import { memo, useMemo } from "react";
import { CartesianGrid, ComposedChart, Line, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { fmtDateTime, fmtDay, fmtClock, hourTicks } from "../../lib/time";
import { niceTicks, paddedDomain } from "./series";
import { ChartTip } from "./Tip";

export interface SensorRow { t: number; [k: string]: number | null }
export interface SensorLine { key: string; label: string; style: "primary" | "secondary" }

interface Props {
  title: string; unit: string; rows: SensorRow[]; lines: SensorLine[];
  xDomain: [number, number]; alert: [number, number]; showXAxis?: boolean; height?: number; digits?: number;
}

export const SensorChart = memo(function SensorChart({ title, unit, rows, lines, xDomain, alert, showXAxis = false, height = 132, digits = 1 }: Props) {
  const { domain, ticks, xTicks, long } = useMemo(() => {
    const vals: (number | null)[] = [];
    for (const r of rows) for (const l of lines) vals.push(r[l.key] ?? null);
    const d = paddedDomain(vals, 0.08);
    const spanH = (xDomain[1] - xDomain[0]) / 3_600_000;
    const step = spanH > 96 ? 24 : spanH > 48 ? 12 : spanH > 24 ? 6 : 3;
    return { domain: d, ticks: niceTicks(d, 4), xTicks: hourTicks(xDomain[0], xDomain[1], step), long: step >= 24 };
  }, [rows, lines, xDomain]);
  const h = showXAxis ? height + 24 : height;

  return (
    <figure className="sensor">
      <figcaption className="sensor-head">
        <span className="sensor-title">{title}</span>
        <span className="sensor-unit">{unit}</span>
        <span className="sensor-legend">
          {lines.map((l) => (
            <span key={l.key} className="legend-item"><span className={`swatch swatch-${l.style === "primary" ? "line" : "muted-line"}`} aria-hidden="true" />{l.label}</span>
          ))}
        </span>
      </figcaption>
      <div className="chart" style={{ height: h }} role="img" aria-label={`Line chart of ${title.toLowerCase()} in ${unit} around the alert. The alert period is shaded.`}>
        <ResponsiveContainer width="100%" height={h}>
          <ComposedChart data={rows} margin={{ top: 4, right: 12, bottom: 0, left: 0 }} syncId="alert-sensors" accessibilityLayer={false}>
            <CartesianGrid stroke="var(--line-2)" vertical={false} />
            <XAxis dataKey="t" type="number" domain={xDomain} ticks={xTicks} hide={!showXAxis} height={showXAxis ? 24 : 0}
              tickFormatter={(t: number) => (t % 86_400_000 === 0 || long ? fmtDay(t) : fmtClock(t))}
              tick={{ fill: "var(--ink-3)", fontSize: 12 }} tickLine={false} axisLine={{ stroke: "var(--line)" }} />
            <YAxis domain={domain} ticks={ticks} width={48} tickFormatter={(v: number) => v.toFixed(digits)}
              tick={{ fill: "var(--ink-3)", fontSize: 12 }} tickLine={false} axisLine={false} />
            <ReferenceArea x1={alert[0]} x2={alert[1]} fill="var(--alarm)" fillOpacity={0.1} stroke="none" ifOverflow="hidden" />
            {[...lines].reverse().map((l) => (
              <Line key={l.key} dataKey={l.key} type="linear" stroke={l.style === "primary" ? "var(--data)" : "var(--ink-3)"}
                strokeWidth={l.style === "primary" ? 1.5 : 1.25} dot={false} isAnimationActive={false} activeDot={{ r: 3 }} connectNulls={false} />
            ))}
            <Tooltip isAnimationActive={false} cursor={{ stroke: "var(--ink-3)", strokeDasharray: "3 3" }}
              content={({ active, payload }) => {
                const r = payload?.[0]?.payload as SensorRow | undefined;
                if (!active || !r) return null;
                return (
                  <ChartTip title={fmtDateTime(r.t)} rows={lines.map((l) => ({
                    label: l.label, value: r[l.key] == null ? "no reading" : `${(r[l.key] as number).toFixed(digits)} ${unit}`,
                    swatch: l.style === "primary" ? "line" as const : "muted" as const,
                  }))} />
                );
              }} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
});
