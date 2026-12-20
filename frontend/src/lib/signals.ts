import type { FeatureKey, Signal } from "../api/types";

export interface SignalSpec {
  title: string;       // what the instrument tile is called
  unit: string;        // unit printed next to numbers
  unitWords: string;   // the unit spoken aloud
  scale: number;       // multiply the stored value by this before printing (duty cycle is stored as 0-1)
  digits: number;
  rest: string;        // one line of help under the tile name, in plain words
  meaning: string;     // what the reading is, in one sentence
  bad: string;         // what a worrying value looks like
}

export const KEY_ORDER: FeatureKey[] = [
  "duty_cycle", "starts", "rest_drop_rate", "Oil_temperature_mean", "Motor_current_mean", "Reservoirs_mean",
];

export const SIGNALS: Record<FeatureKey, SignalSpec> = {
  duty_cycle: {
    title: "Time the compressor was running", unit: "%", unitWords: "percent of the hour", scale: 100, digits: 0,
    rest: "Share of each hour it was switched on",
    meaning: "How much of the hour the compressor had to run to keep the air pressure up.",
    bad: "Much higher than normal often means air is leaking and the compressor is working overtime.",
  },
  starts: {
    title: "Times the compressor switched on", unit: "per hour", unitWords: "times per hour", scale: 1, digits: 0,
    rest: "How often it started in the hour",
    meaning: "The compressor switches on each time air pressure dips too low.",
    bad: "Many more starts than normal means pressure is dropping quickly, which points to a leak.",
  },
  rest_drop_rate: {
    title: "Pressure drop while the compressor is off", unit: "bar per minute", unitWords: "bar per minute", scale: 1, digits: 3,
    rest: "How fast air pressure falls at rest",
    meaning: "With the compressor off, the air tank should hold its pressure.",
    bad: "A faster drop than normal usually means air is leaking.",
  },
  Oil_temperature_mean: {
    title: "Oil temperature", unit: "°C", unitWords: "degrees Celsius", scale: 1, digits: 1,
    rest: "Average over the hour",
    meaning: "How hot the compressor oil is. Working harder makes it hotter.",
    bad: "Much hotter than normal means the compressor is overworked or not cooling well.",
  },
  Motor_current_mean: {
    title: "Motor power draw", unit: "amps", unitWords: "amps", scale: 1, digits: 1,
    rest: "Electric current the motor uses",
    meaning: "How much electric current the compressor motor uses. More current means more effort.",
    bad: "Much higher than normal suggests the motor is struggling.",
  },
  Reservoirs_mean: {
    title: "Air tank pressure", unit: "bar", unitWords: "bar", scale: 1, digits: 2,
    rest: "Pressure of the stored air",
    meaning: "Pressure of the stored air that the train's brakes and doors draw on.",
    bad: "Too low can mean a leak or a weak compressor; too high can mean a stuck valve.",
  },
};

/** Said once on the pages that show pressures. */
export const BAR_NOTE = "bar is a unit of air pressure (1 bar ≈ normal atmospheric pressure)";

/** Names the backend used before the plain-language pass (old saved alerts still carry them). */
const LEGACY_LABEL: Record<string, string> = {
  "Share of time the compressor was running": "Time the compressor was running",
  "Compressor starts in the window": "Times the compressor switched on",
  "Pressure fall rate while the compressor rests": "Pressure drop while the compressor is off",
  "Average reservoir pressure": "Air tank pressure",
  "Variation in pneumatic panel pressure": "Pressure variation at the air panel",
  "Average oil temperature": "Oil temperature",
  "Average motor current": "Motor power draw",
  "Average compressor outlet pressure": "Compressor output pressure",
  "Average cyclonic separator pressure": "Oil separator pressure",
  "Average air dryer discharge pressure": "Air dryer pressure",
};
export const shortLabel = (label: string): string => LEGACY_LABEL[label] ?? label;

export function isKeyFeature(k: string): k is FeatureKey {
  return k in SIGNALS;
}

const UNIT_TEXT: Record<string, string> = { "deg C": "°C", fraction: "%", count: "per hour", A: "amps", "bar/min": "bar per minute" };
export const unitText = (u: string): string => UNIT_TEXT[u] ?? u;

/** Value of an evidence signal in the unit people read (fractions become percent). */
export function displayValue(s: Pick<Signal, "unit">, v: number): { text: string; unit: string } {
  if (s.unit === "fraction") return { text: `${Math.round(v * 100)}`, unit: "%" };
  const abs = Math.abs(v);
  if (v === 0) return { text: "0", unit: unitText(s.unit) };
  const digits = abs >= 100 ? 0 : abs >= 10 ? 1 : abs >= 1 ? 2 : 3;
  return { text: v.toFixed(digits), unit: unitText(s.unit) };
}

export function fmtValue(spec: SignalSpec, v: number | null): string {
  if (v === null) return "–";
  if (v === 0) return "0";
  return (v * spec.scale).toFixed(spec.digits);
}

/** "9 to 52 %" without collapsing to "2 to 2": adds a digit when both ends round to the same number. */
export function fmtRange(spec: SignalSpec, lo: number, hi: number): string {
  let d = spec.digits;
  while (d < spec.digits + 2 && (lo * spec.scale).toFixed(d) === (hi * spec.scale).toFixed(d)) d++;
  return `${(lo * spec.scale).toFixed(d)} to ${(hi * spec.scale).toFixed(d)}`;
}

export type Severity = "ok" | "watch" | "alarm";

/** How far from normal, in everyday words, with the size in "times its usual variation". */
export function zWords(z: number): { words: string; size: string } {
  const a = Math.abs(z);
  const dir = z >= 0 ? "higher" : "lower";
  const words = a >= 4 ? `Far ${dir} than normal` : a >= 2 ? `${dir[0].toUpperCase()}${dir.slice(1)} than normal` : "Close to normal";
  const n = a >= 10 ? Math.round(a).toLocaleString("en-IN") : a.toFixed(1);
  return { words, size: `${n} times its usual variation` };
}
/** Colour only for abnormal values: |z| of 2 is watch, 4 is alarm. */
export function severityOfZ(z: number | null | undefined): Severity {
  if (z === null || z === undefined || Number.isNaN(z)) return "ok";
  const a = Math.abs(z);
  return a >= 4 ? "alarm" : a >= 2 ? "watch" : "ok";
}
