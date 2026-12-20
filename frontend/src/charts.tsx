import {
  CartesianGrid, Line, LineChart, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import type { Point } from "./api";

const tick = (ms: number) =>
  new Date(ms).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", hour12: false });

// Pressures (bar) share the left axis; oil temperature and motor current have their own scales.
const SERIES = [
  { key: "Reservoirs", name: "Reservoir pressure (bar)", color: "var(--c-pressure)", axis: "bar" },
  { key: "TP2", name: "Compressor outlet (bar)", color: "var(--c-pressure-2)", axis: "bar" },
  { key: "Oil_temperature", name: "Oil temperature (°C)", color: "var(--c-heat)", axis: "temp" },
  { key: "Motor_current", name: "Motor current (A)", color: "var(--c-current)", axis: "amp" },
];

export function SensorChart({ points, band }: { points: Point[]; band?: [string, string] }) {
  const data = points.map((p) => ({ ...p, ms: new Date(p.t).getTime() }));
  return (
    <div className="chart-stack">
      {[["bar", "Pressure (bar)"], ["temp", "Oil temperature (°C)"], ["amp", "Motor current (A)"]].map(([axis, label]) => (
        <div key={axis} className="chart-row">
          <span className="chart-label">{label}</span>
          <ResponsiveContainer width="100%" height={axis === "bar" ? 150 : 90}>
            <LineChart data={data} margin={{ top: 4, right: 12, bottom: 0, left: 0 }} syncId="sensors">
              <CartesianGrid stroke="var(--grid)" vertical={false} />
              <XAxis dataKey="ms" type="number" domain={["dataMin", "dataMax"]} tickFormatter={tick}
                     hide={axis !== "amp"} tick={{ fontSize: 11 }} minTickGap={60} />
              <YAxis width={40} tick={{ fontSize: 11 }} domain={["auto", "auto"]} />
              {band && <ReferenceArea x1={new Date(band[0]).getTime()} x2={new Date(band[1]).getTime()}
                                      fill="var(--c-alert)" fillOpacity={0.12} stroke="none" />}
              <Tooltip labelFormatter={(v) => tick(Number(v))} formatter={(v) => Number(v).toFixed(2)} />
              {SERIES.filter((s) => s.axis === axis).map((s) => (
                <Line key={s.key} dataKey={s.key} name={s.name} stroke={s.color} dot={false}
                      strokeWidth={1.4} isAnimationActive={false} connectNulls />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      ))}
    </div>
  );
}

export function ScoreChart({ points, threshold }: { points: { t: string; score: number; flagged: boolean }[]; threshold: number }) {
  const data = points.map((p) => ({ ...p, ms: new Date(p.t).getTime() }));
  return (
    <ResponsiveContainer width="100%" height={150}>
      <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="var(--grid)" vertical={false} />
        <XAxis dataKey="ms" type="number" domain={["dataMin", "dataMax"]} tickFormatter={tick} tick={{ fontSize: 11 }} minTickGap={60} />
        <YAxis width={40} tick={{ fontSize: 11 }} scale="sqrt" domain={[0, "auto"]} />
        <ReferenceLine y={threshold} stroke="var(--c-alert)" strokeDasharray="4 3"
                       label={{ value: "alarm level", position: "insideTopLeft", fontSize: 11, fill: "var(--c-alert)" }} />
        <Tooltip labelFormatter={(v) => tick(Number(v))} formatter={(v) => Number(v).toFixed(2)} />
        <Line dataKey="score" name="Anomaly score" stroke="var(--ink)" dot={false} strokeWidth={1.4} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}
