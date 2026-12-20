import { memo, useMemo } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { AlertSummary, FeaturePoint } from "../../api/types";
import { dayTicks, fmtDateTime, fmtDay, toMs } from "../../lib/time";
import { niceTicks } from "./series";
import { ChartTip } from "./Tip";

interface Props { points: FeaturePoint[]; threshold: number; alerts: AlertSummary[]; height?: number }
interface Row { t: number; score: number; hot: number | null }

export const ScoreChart = memo(function ScoreChart({ points, threshold, alerts, height = 264 }: Props) {
  const { rows, xDomain, xTicks, yDomain, yTicks, spans } = useMemo(() => {
    const rs: Row[] = points.map((p, i) => {
      const near = p.flagged || points[i - 1]?.flagged || points[i + 1]?.flagged;
      return { t: toMs(p.t), score: p.score, hot: near ? p.score : null };
    });
    const x: [number, number] = [rs[0]?.t ?? 0, rs[rs.length - 1]?.t ?? 1];
    const top = Math.max(threshold * 1.25, ...rs.map((r) => r.score)) * 1.05;
    const y: [number, number] = [0, top];
    const sp = alerts
      .map((a) => ({ id: a.id, x1: Math.max(toMs(a.start), x[0]), x2: Math.min(toMs(a.end), x[1]) }))
      .filter((s) => s.x2 > s.x1);
    return { rows: rs, xDomain: x, xTicks: dayTicks(x[0], x[1], 8), yDomain: y, yTicks: niceTicks(y, 4), spans: sp };
  }, [points, threshold, alerts]);

  return (
    <div className="chart" style={{ height }} role="img"
      aria-label={`Line chart of the hourly unusual-behaviour score over the last 7 days. The alert line is ${threshold.toFixed(1)}. ${spans.length} alert periods are shaded.`}>
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={rows} margin={{ top: 12, right: 16, bottom: 4, left: 0 }} accessibilityLayer={false}>
          <CartesianGrid stroke="var(--line-2)" vertical={false} />
          <XAxis dataKey="t" type="number" domain={xDomain} ticks={xTicks} tickFormatter={(t: number) => fmtDay(t)}
            tick={{ fill: "var(--ink-3)", fontSize: 12 }} tickLine={false} axisLine={{ stroke: "var(--line)" }} />
          <YAxis domain={yDomain} ticks={yTicks} width={36} tick={{ fill: "var(--ink-3)", fontSize: 12 }} tickLine={false} axisLine={false} />
          {spans.map((s) => <ReferenceArea key={s.id} x1={s.x1} x2={s.x2} fill="var(--alarm)" fillOpacity={0.1} stroke="none" ifOverflow="hidden" />)}
          <Area dataKey="score" type="linear" stroke="none" fill="var(--data)" fillOpacity={0.08} isAnimationActive={false} activeDot={false} />
          <Line dataKey="score" type="linear" stroke="var(--data)" strokeWidth={1.5} dot={false} isAnimationActive={false} activeDot={{ r: 3 }} />
          <Line dataKey="hot" type="linear" stroke="var(--alarm)" strokeWidth={2} dot={false} isAnimationActive={false} activeDot={false} />
          <ReferenceLine y={threshold} stroke="var(--alarm)" strokeDasharray="5 4" strokeWidth={1.25} />
          <Tooltip isAnimationActive={false} cursor={{ stroke: "var(--ink-3)", strokeDasharray: "3 3" }}
            content={({ active, payload }) => {
              const r = payload?.[0]?.payload as Row | undefined;
              if (!active || !r) return null;
              return (
                <ChartTip title={fmtDateTime(r.t)} rows={[
                  { label: "Unusual-behaviour score", value: r.score.toFixed(2), swatch: r.score >= threshold ? "alarm" : "line" },
                  { label: "Alert line", value: threshold.toFixed(2), swatch: "muted" },
                ]} />
              );
            }} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
});
