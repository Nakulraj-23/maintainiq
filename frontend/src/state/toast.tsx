import { createContext, use, useCallback, useMemo, useRef, useState, type ReactNode } from "react";
import { CheckCircle2, CircleAlert, Info, X } from "lucide-react";

export type ToastTone = "ok" | "alarm" | "info";
interface Toast { id: number; tone: ToastTone; text: string }
interface ToastValue { push: (text: string, tone?: ToastTone) => void }

const ToastContext = createContext<ToastValue | null>(null);
const ICON = { ok: CheckCircle2, alarm: CircleAlert, info: Info } as const;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const next = useRef(1);

  const dismiss = useCallback((id: number) => setToasts((t) => t.filter((x) => x.id !== id)), []);
  const push = useCallback((text: string, tone: ToastTone = "info") => {
    const id = next.current++;
    setToasts((t) => [...t.slice(-1), { id, tone, text }]);
    window.setTimeout(() => dismiss(id), 4500);
  }, [dismiss]);
  const value = useMemo(() => ({ push }), [push]);

  return (
    <ToastContext value={value}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {toasts.map((t) => {
          const Icon = ICON[t.tone];
          return (
            <div key={t.id} className={`toast toast-${t.tone}`}>
              <Icon size={16} strokeWidth={1.75} aria-hidden="true" />
              <span>{t.text}</span>
              <button className="icon-btn" aria-label="Dismiss message" onClick={() => dismiss(t.id)}>
                <X size={14} strokeWidth={1.75} aria-hidden="true" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext>
  );
}

export function useToast(): ToastValue {
  const v = use(ToastContext);
  if (!v) throw new Error("useToast must be used inside ToastProvider");
  return v;
}
