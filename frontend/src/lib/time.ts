// The dataset is from 2020 and the backend sends naive ISO strings. They are read as plant time:
// parsed as UTC and printed with UTC getters, so the browser's own time zone never shifts them.

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const HAS_ZONE = /(?:[zZ]|[+-]\d{2}:?\d{2})$/;
const HOUR = 3_600_000;
export const DAY = 24 * HOUR;

export function toMs(iso: string): number {
  return Date.parse(HAS_ZONE.test(iso) ? iso : `${iso}Z`);
}

const p2 = (n: number) => String(n).padStart(2, "0");

export function fmtDay(ms: number): string {
  const d = new Date(ms);
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`;
}
export function fmtDate(ms: number): string {
  return `${fmtDay(ms)} ${new Date(ms).getUTCFullYear()}`;
}
export function fmtClock(ms: number): string {
  const d = new Date(ms);
  return `${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}`;
}
/** "18 Apr 2020, 14:00" */
export function fmtDateTime(ms: number): string {
  return `${fmtDate(ms)}, ${fmtClock(ms)}`;
}
/** "18 Apr, 14:00" for places where the year is obvious from context. */
export function fmtShort(ms: number): string {
  return `${fmtDay(ms)}, ${fmtClock(ms)}`;
}

export function fmtDuration(ms: number): string {
  const totalH = Math.max(0, Math.round(ms / HOUR));
  if (totalH < 24) return `${totalH} h`;
  const d = Math.floor(totalH / 24);
  const h = totalH % 24;
  return h ? `${d} d ${h} h` : `${d} d`;
}

/** Midnight (plant time) tick positions between two instants, thinned to at most `max` ticks. */
export function dayTicks(from: number, to: number, max = 8): number[] {
  const first = Math.ceil(from / DAY) * DAY;
  const all: number[] = [];
  for (let t = first; t <= to; t += DAY) all.push(t);
  const every = Math.max(1, Math.ceil(all.length / max));
  return all.filter((_, i) => i % every === 0);
}

/** Tick positions every `stepH` hours, aligned to the clock. */
export function hourTicks(from: number, to: number, stepH: number): number[] {
  const step = stepH * HOUR;
  const out: number[] = [];
  for (let t = Math.ceil(from / step) * step; t <= to; t += step) out.push(t);
  return out;
}
