import type { FeatureKey, Signal } from "../api/types";

export interface SignalSpec {
  title: string;       // what the instrument tile is called
  unit: string;        // unit printed next to numbers
  scale: number;       // multiply the stored value by this before printing (duty cycle is stored as 0-1)
  digits: number;
  rest: string;        // one line of help under the tile name, in plain words
}

export const KEY_ORDER: FeatureKey[] = [
  "duty_cycle", "starts", "rest_drop_rate", "Oil_temperature_mean", "Motor_current_mean", "Reservoirs_mean",
];

export const SIGNALS: Record<FeatureKey, SignalSpec> = {
  duty_cycle: { title: "Duty cycle", unit: "%", scale: 100, digits: 0, rest: "Share of the hour the compressor ran" },
  starts: { title: "Compressor starts", unit: "per hour", scale: 1, digits: 0, rest: "How often it switched on" },
  rest_drop_rate: { title: "Pressure fall at rest", unit: "bar/min", scale: 1, digits: 3, rest: "Pressure lost while stopped" },
  Oil_temperature_mean: { title: "Oil temperature", unit: "°C", scale: 1, digits: 1, rest: "Average over the hour" },
  Motor_current_mean: { title: "Motor current", unit: "A", scale: 1, digits: 1, rest: "Average over the hour" },
  Reservoirs_mean: { title: "Reservoir pressure", unit: "bar", scale: 1, digits: 2, rest: "Average over the hour" },
};

/** Short names for the labels the backend sends with evidence, for lists and chips. */
const SHORT_BY_LABEL: Record<string, string> = {
  "Share of time the compressor was running": "Duty cycle",
  "Compressor starts in the window": "Compressor starts",
  "Pressure fall rate while the compressor rests": "Pressure fall rate",
  "Average reservoir pressure": "Reservoir pressure",
  "Variation in pneumatic panel pressure": "Panel pressure variation",
  "Average oil temperature": "Oil temperature",
  "Average motor current": "Motor current",
  "Average compressor outlet pressure": "Outlet pressure",
  "Average cyclonic separator pressure": "Separator pressure",
  "Average air dryer discharge pressure": "Dryer discharge pressure",
};
export const shortLabel = (label: string): string => SHORT_BY_LABEL[label] ?? label;

export function isKeyFeature(k: string): k is FeatureKey {
  return k in SIGNALS;
}

const UNIT_TEXT: Record<string, string> = { "deg C": "°C", fraction: "%", count: "starts" };
export const unitText = (u: string): string => UNIT_TEXT[u] ?? u;

/** Value of an evidence signal in the unit people read (fractions become percent). */
export function displayValue(s: Pick<Signal, "unit">, v: number): { text: string; unit: string } {
  if (s.unit === "fraction") return { text: `${Math.round(v * 100)}`, unit: "%" };
  const abs = Math.abs(v);
  const digits = abs >= 100 ? 0 : abs >= 10 ? 1 : abs >= 1 ? 2 : 3;
  return { text: v.toFixed(digits), unit: unitText(s.unit) };
}

export function fmtValue(spec: SignalSpec, v: number | null): string {
  if (v === null) return "–";
  return (v * spec.scale).toFixed(spec.digits);
}

/** "9 to 52 %" without collapsing to "2 to 2": adds a digit when both ends round to the same number. */
export function fmtRange(spec: SignalSpec, lo: number, hi: number): string {
  let d = spec.digits;
  while (d < spec.digits + 2 && (lo * spec.scale).toFixed(d) === (hi * spec.scale).toFixed(d)) d++;
  return `${(lo * spec.scale).toFixed(d)} to ${(hi * spec.scale).toFixed(d)}`;
}

export type Severity = "ok" | "watch" | "alarm";
/** Colour only for abnormal values: |z| of 2 is watch, 4 is alarm. */
export function severityOfZ(z: number | null | undefined): Severity {
  if (z === null || z === undefined || Number.isNaN(z)) return "ok";
  const a = Math.abs(z);
  return a >= 4 ? "alarm" : a >= 2 ? "watch" : "ok";
}
