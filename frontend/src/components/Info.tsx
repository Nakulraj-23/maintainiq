import { useId, type ReactNode } from "react";
import { Info as InfoIcon } from "lucide-react";

/** A small "i" button. The explanation shows on hover and on keyboard focus, and is read out by screen readers. */
export function Info({ label, children, align = "start" }: { label: string; children: ReactNode; align?: "start" | "end" }) {
  const id = useId();
  return (
    <span className={`info info-${align}`}>
      <button type="button" className="info-btn" aria-label={`What this means: ${label}`} aria-describedby={id}>
        <InfoIcon size={14} strokeWidth={1.75} aria-hidden="true" />
      </button>
      <span role="tooltip" id={id} className="info-bubble">{children}</span>
    </span>
  );
}

/** Plain phrase first, the technical term second in lighter text: "Fact check (evidence gate)". */
export function Term({ plain, term }: { plain: string; term: string }) {
  return <>{plain} <span className="term">({term})</span></>;
}
