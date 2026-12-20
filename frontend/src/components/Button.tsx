import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Loader2 } from "lucide-react";

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost";
  size?: "md" | "sm";
  loading?: boolean;
  icon?: ReactNode;
}

/** A button stays disabled while its own request runs; `loading` shows the spinner and keeps the label. */
export function Button({ variant = "secondary", size = "md", loading = false, icon, children, className = "", disabled, ...rest }: Props) {
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={`btn btn-${variant} btn-${size} ${className}`}
    >
      {loading ? <Loader2 size={16} strokeWidth={1.75} className="spin" aria-hidden="true" /> : icon}
      {children}
    </button>
  );
}
