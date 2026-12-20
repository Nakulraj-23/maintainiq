import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { createPortal } from "react-dom";
import { useDismiss } from "../hooks/useDismiss";

interface Props {
  open: boolean;
  anchorRef: RefObject<HTMLElement | null>;
  onClose: () => void;
  children: ReactNode;
  label: string;
  align?: "start" | "end";
  width?: number;
  role?: "dialog" | "menu";
}

/** A small panel pinned below its anchor. Escape or a press outside closes it and focus returns to the anchor. */
export function FloatingPanel({ open, anchorRef, onClose, children, label, align = "start", width = 360, role = "dialog" }: Props) {
  const panelRef = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null);

  const place = useCallback(() => {
    const a = anchorRef.current;
    if (!a) return;
    const r = a.getBoundingClientRect();
    const w = Math.min(width, window.innerWidth - 16);
    let left = align === "end" ? r.right - w : r.left;
    left = Math.max(8, Math.min(left, window.innerWidth - w - 8));
    const h = panelRef.current?.offsetHeight ?? 0;
    const below = r.bottom + 6;
    const top = below + h > window.innerHeight - 8 && r.top - 6 - h > 8 ? r.top - 6 - h : below;
    setPos({ top, left });
  }, [anchorRef, align, width]);

  useLayoutEffect(() => { if (open) place(); }, [open, place, children]);
  useEffect(() => {
    if (!open) return;
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, { capture: true, passive: true });
    return () => { window.removeEventListener("resize", place); window.removeEventListener("scroll", place, { capture: true }); };
  }, [open, place]);

  const close = useCallback(() => { onClose(); anchorRef.current?.focus(); }, [onClose, anchorRef]);
  useDismiss(open, close, [panelRef, anchorRef]);
  useEffect(() => { if (open && pos) panelRef.current?.focus({ preventScroll: true }); }, [open, pos === null]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!open) return null;
  return createPortal(
    <div
      ref={panelRef}
      className="floating"
      role={role}
      aria-label={label}
      tabIndex={-1}
      style={{ top: pos?.top ?? -9999, left: pos?.left ?? -9999, width }}
    >
      {children}
    </div>,
    document.body,
  );
}
