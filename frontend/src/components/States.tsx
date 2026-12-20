import type { ReactNode } from "react";
import { CircleAlert, Inbox } from "lucide-react";
import type { ApiError } from "../api/client";
import { Button } from "./Button";

export function Skeleton({ w, h = 14, className = "" }: { w?: number | string; h?: number | string; className?: string }) {
  return <span className={`skeleton ${className}`} style={{ width: w ?? "100%", height: h }} aria-hidden="true" />;
}

/** A block the size of the content it stands in for, so nothing jumps when data arrives. */
export function SkeletonBlock({ height, label = "Loading" }: { height: number | string; label?: string }) {
  return (
    <div className="skeleton skeleton-block" style={{ height }} role="status" aria-label={label}>
      <span className="sr-only">{label}…</span>
    </div>
  );
}

export function ErrorState({ error, onRetry, title = "Could not load this" }: { error: ApiError | Error | null; onRetry?: () => void; title?: string }) {
  return (
    <div className="state state-error" role="alert">
      <CircleAlert size={20} strokeWidth={1.75} aria-hidden="true" />
      <div className="state-text">
        <p className="state-title">{title}</p>
        <p className="state-body">{error?.message ?? "Something went wrong."}</p>
      </div>
      {onRetry && <Button size="sm" onClick={onRetry}>Try again</Button>}
    </div>
  );
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="state state-empty">
      <Inbox size={20} strokeWidth={1.75} aria-hidden="true" />
      <div className="state-text">
        <p className="state-title">{title}</p>
        {children && <p className="state-body">{children}</p>}
      </div>
      {action}
    </div>
  );
}
