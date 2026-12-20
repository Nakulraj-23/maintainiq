import { useEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";

interface Props { open: boolean; onClose: () => void; title: string; subtitle?: string; children: ReactNode; returnFocusTo?: HTMLElement | null }

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/** Slides in from the right. Focus is kept inside while open, Escape closes, focus goes back to where it came from. */
export function Drawer({ open, onClose, title, subtitle, children, returnFocusTo }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const opener = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    opener.current = (returnFocusTo ?? document.activeElement) as HTMLElement | null;
    ref.current?.querySelector<HTMLElement>(".drawer-close")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.stopPropagation(); onClose(); return; }
      if (e.key !== "Tab" || !ref.current) return;
      const items = [...ref.current.querySelectorAll<HTMLElement>(FOCUSABLE)];
      if (items.length === 0) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    };
    document.addEventListener("keydown", onKey);
    const prev = opener.current;
    return () => { document.removeEventListener("keydown", onKey); prev?.focus?.(); };
  }, [open, onClose, returnFocusTo]);

  if (!open) return null;
  return createPortal(
    <div className="drawer-layer">
      <div className="drawer-scrim" onClick={onClose} aria-hidden="true" />
      <div className="drawer" role="dialog" aria-modal="true" aria-label={title} ref={ref}>
        <header className="drawer-head">
          <div>
            <h2 className="panel-title">{title}</h2>
            {subtitle && <p className="panel-sub">{subtitle}</p>}
          </div>
          <button className="icon-btn drawer-close" aria-label="Close" onClick={onClose}>
            <X size={16} strokeWidth={1.75} aria-hidden="true" />
          </button>
        </header>
        <div className="drawer-body">{children}</div>
      </div>
    </div>,
    document.body,
  );
}
