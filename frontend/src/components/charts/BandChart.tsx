import { memo, useMemo } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { FeatureKey } from "../../api/types";
import { SIGNALS } from "../../lib/signals";
import { dayTicks, fmtDay, fmtDateTime } from "../../lib/time";
import type { BandPoint } from "./series";
import { niceTicks, paddedDomain } from "./series";
import { ChartTip } from "./Tip";

interface Props { data: BandPoint[]; featureKey: FeatureKey; height?: number }

/** One feature over days with its normal band; the big version used in the drawer. */
export const BandChart = memo(function BandChart({ data, featureKey, height = 300 }: Props) {
  const spec = SIGNALS[featureKey];
  const { domain, ticks, xDomain, xTicks } = useMemo(() => {
    const vals: (number | null)[] = [];
    for (const p of data) { vals.push(p.v); if (p.band) vals.push(p.band[0], p.band[1]); }
    const d = paddedDomain(vals, 0.06);
    const x: [number, number] = [data[0]?.t ?? 0, data[data.length - 1]?.t ?? 1];
    return { domain: d, ticks: niceTicks(d, 4), xDomain: x, xTicks: dayTicks(x[0], x[1], 7) };
  }, [data]);
  const fmt = (v: number) => v.toFixed(spec.digits);

  return (
    <div className="chart" style={{ height }} role="img" aria-label={`Line chart of ${spec.title.toLowerCase()} in ${spec.unitWords} over the last 7 days, with the normal range for each time of day shaded behind it.`}>
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={data} margin={{ top: 8, right: 12, bottom: 4, left: 0 }} accessibilityLayer={false}>
          <CartesianGrid stroke="var(--line-2)" vertical={false} />
          <XAxis dataKey="t" type="number" domain={xDomain} ticks={xTicks} tickFormatter={(t: number) => fmtDay(t)}
            tick={{ fill: "var(--ink-3)", fontSize: 12 }} tickLine={false} axisLine={{ stroke: "var(--line)" }} />
          <YAxis domain={domain} ticks={ticks} tickFormatter={fmt} width={48} tick={{ fill: "var(--ink-3)", fontSize: 12 }} tickLine={false} axisLine={false} />
          <Area dataKey="band" type="stepAfter" stroke="none" fill="var(--band)" fillOpacity={0.55} isAnimationActive={false} activeDot={false} />
          <Line dataKey="v" type="linear" stroke="var(--data)" strokeWidth={1.75} dot={false} isAnimationActive={false} activeDot={{ r: 3 }} />
          <Line dataKey="watch" type="linear" stroke="var(--watch-fill)" strokeWidth={2.25} dot={false} isAnimationActive={false} activeDot={false} />
          <Line dataKey="alarm" type="linear" stroke="var(--alarm)" strokeWidth={2.25} dot={false} isAnimationActive={false} activeDot={false} />
          <Tooltip isAnimationActive={false} cursor={{ stroke: "var(--ink-3)", strokeDasharray: "3 3" }}
            content={({ active, payload }) => {
              const p = payload?.[0]?.payload as BandPoint | undefined;
              if (!active || !p) return null;
              return (
                <ChartTip title={fmtDateTime(p.t)} rows={[
                  { label: spec.title, value: p.v === null ? "no reading" : `${fmt(p.v)} ${spec.unit}`, swatch: p.sev === "alarm" ? "alarm" : p.sev === "watch" ? "watch" : "line" },
                  ...(p.band ? [{ label: "Normal for this time of day", value: `${fmt(p.band[0])} to ${fmt(p.band[1])} ${spec.unit}`, swatch: "band" as const }] : []),
                ]} />
              );
            }} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
});
