import type { ReactNode } from "react";

export type Tone = "neutral" | "ok" | "watch" | "alarm" | "action";

/** A pill that always carries text, so colour is never the only signal. */
export function Chip({ tone = "neutral", children, dot = false }: { tone?: Tone; children: ReactNode; dot?: boolean }) {
  return (
    <span className={`chip chip-${tone}`}>
      {dot && <span className="chip-dot" aria-hidden="true" />}
      {children}
    </span>
  );
}
