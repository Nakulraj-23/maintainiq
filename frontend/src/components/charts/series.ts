import type { FeatureKey, FeaturePoint } from "../../api/types";
import { SIGNALS, severityOfZ, type Severity } from "../../lib/signals";
import { toMs } from "../../lib/time";

export interface BandPoint {
  t: number;
  v: number | null;
  band: [number, number] | null;
  /** The value again where the line is outside its band, so a second line can colour just those stretches. */
  watch: number | null;
  alarm: number | null;
  sev: Severity;
}

const RANK: Record<Severity, number> = { ok: 0, watch: 1, alarm: 2 };

/** Series for one feature, in the unit people read, with where the line leaves its normal band. */
export function bandSeries(points: FeaturePoint[], key: FeatureKey): BandPoint[] {
  const k = SIGNALS[key].scale;
  const base = points.map((p) => {
    const raw = p.features[key];
    const [lo, hi] = p.band[key];
    const half = (hi - lo) / 2;
    const z = raw === null || half <= 0 ? null : (raw - (lo + hi) / 2) / (half / 2);
    return {
      t: toMs(p.t), v: raw === null ? null : raw * k,
      band: [lo * k, hi * k] as [number, number], sev: severityOfZ(z),
    };
  });
  return base.map((p, i) => {
    const near = (min: number) => [i - 1, i, i + 1].some((j) => j >= 0 && j < base.length && p.v !== null && base[j].v !== null && RANK[base[j].sev] >= min);
    return { ...p, watch: near(1) ? p.v : null, alarm: near(2) ? p.v : null };
  });
}

/** [min, max] of everything drawn, padded, so a flat line does not fill the whole height. */
export function paddedDomain(values: (number | null)[], pad = 0.1): [number, number] {
  const xs = values.filter((v): v is number => v !== null && Number.isFinite(v));
  if (xs.length === 0) return [0, 1];
  const lo = Math.min(...xs), hi = Math.max(...xs);
  const span = hi - lo || Math.abs(hi) * 0.1 || 1;
  return [lo - span * pad, hi + span * pad];
}

/** Round tick values so axes read 0, 5, 10 rather than 4.8731. */
export function niceTicks([lo, hi]: [number, number], count = 4): number[] {
  const span = hi - lo;
  if (span <= 0) return [lo];
  const rough = span / count;
  const mag = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= rough) ?? rough;
  const out: number[] = [];
  for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9; t += step) out.push(Number(t.toFixed(10)));
  return out;
}
