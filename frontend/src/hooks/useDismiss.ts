import { useEffect, type RefObject } from "react";

/** Calls `onDismiss` on Escape, and on a press outside `refs` (the panel and the thing that opened it). */
export function useDismiss(open: boolean, onDismiss: () => void, refs: RefObject<HTMLElement | null>[]): void {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); onDismiss(); } };
    const onDown = (e: PointerEvent) => {
      const target = e.target as Node;
      if (refs.some((r) => r.current?.contains(target))) return;
      onDismiss();
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onDown);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- refs are stable objects
  }, [open, onDismiss]);
}
