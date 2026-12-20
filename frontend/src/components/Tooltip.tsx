import { useId, type ReactNode } from "react";

/** Shows `text` on hover and keyboard focus. The wrapper is focusable so it works around disabled buttons. */
export function Tooltip({ text, children, active = true }: { text: string; children: ReactNode; active?: boolean }) {
  const id = useId();
  if (!active) return <>{children}</>;
  return (
    <span className="tip" tabIndex={0} aria-describedby={id}>
      {children}
      <span role="tooltip" id={id} className="tip-bubble">{text}</span>
    </span>
  );
}
