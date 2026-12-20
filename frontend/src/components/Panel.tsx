import type { ReactNode } from "react";

interface Props {
  title?: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  /** Remove body padding for tables and lists that run edge to edge. */
  flush?: boolean;
  as?: "section" | "div";
  labelledBy?: string;
}

export function Panel({ title, subtitle, actions, children, className = "", flush = false, as: Tag = "section", labelledBy }: Props) {
  return (
    <Tag className={`panel ${className}`} aria-labelledby={labelledBy}>
      {(title || actions) && (
        <header className="panel-head">
          <div className="panel-heading">
            {title && <h2 className="panel-title" id={labelledBy}>{title}</h2>}
            {subtitle && <p className="panel-sub">{subtitle}</p>}
          </div>
          {actions && <div className="panel-actions">{actions}</div>}
        </header>
      )}
      <div className={flush ? "panel-body panel-body-flush" : "panel-body"}>{children}</div>
    </Tag>
  );
}
