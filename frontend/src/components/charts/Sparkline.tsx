import { memo, useMemo } from "react";
import { Area, ComposedChart, Line, ReferenceDot, ResponsiveContainer, XAxis, YAxis } from "recharts";
import type { BandPoint } from "./series";
import { paddedDomain } from "./series";

/** Tiny hourly trace with its normal band behind it. No axes: the tile text carries the numbers. */
export const Sparkline = memo(function Sparkline({ data, height = 52 }: { data: BandPoint[]; height?: number }) {
  const { domain, xDomain, last } = useMemo(() => {
    const vals: (number | null)[] = [];
    for (const p of data) { vals.push(p.v); if (p.band) vals.push(p.band[0], p.band[1]); }
    const lastPoint = [...data].reverse().find((p) => p.v !== null) ?? null;
    return { domain: paddedDomain(vals, 0.08), xDomain: [data[0]?.t ?? 0, data[data.length - 1]?.t ?? 1] as [number, number], last: lastPoint };
  }, [data]);

  return (
    <div className="spark" style={{ height }} aria-hidden="true">
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={data} margin={{ top: 3, right: 5, bottom: 3, left: 0 }} accessibilityLayer={false}>
          <XAxis dataKey="t" type="number" domain={xDomain} hide />
          <YAxis domain={domain} hide />
          <Area dataKey="band" type="stepAfter" stroke="none" fill="var(--band)" fillOpacity={0.55} isAnimationActive={false} activeDot={false} />
          <Line dataKey="v" type="linear" stroke="var(--data)" strokeWidth={1.5} dot={false} isAnimationActive={false} activeDot={false} />
          <Line dataKey="watch" type="linear" stroke="var(--watch-fill)" strokeWidth={2} dot={false} isAnimationActive={false} activeDot={false} />
          <Line dataKey="alarm" type="linear" stroke="var(--alarm)" strokeWidth={2} dot={false} isAnimationActive={false} activeDot={false} />
          {last && last.v !== null && (
            <ReferenceDot x={last.t} y={last.v} r={3} ifOverflow="visible"
              fill={last.sev === "alarm" ? "var(--alarm)" : last.sev === "watch" ? "var(--watch-fill)" : "var(--data)"} stroke="var(--surface)" strokeWidth={1.5} />
          )}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
});
