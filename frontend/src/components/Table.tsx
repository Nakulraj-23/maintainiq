import type { ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
  align?: "left" | "right";
  width?: string;
  /** The cell that holds the keyboard-reachable link for the row. */
  primary?: boolean;
}

interface Props<T> {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string | number;
  rowHref?: (row: T) => string;
  caption: string;
  selectedKey?: string | number;
}

/** Whole rows are clickable for the mouse; the `primary` cell carries a real link for keyboard and screen readers. */
export function DataTable<T>({ columns, rows, rowKey, rowHref, caption, selectedKey }: Props<T>) {
  const navigate = useNavigate();
  return (
    <div className="table-wrap">
      <table className="tbl">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} scope="col" className={c.align === "right" ? "num" : undefined} style={c.width ? { width: c.width } : undefined}>{c.header}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const href = rowHref?.(row);
            const k = rowKey(row);
            return (
              <tr key={k} className={`${href ? "tbl-click" : ""} ${selectedKey === k ? "is-selected" : ""}`}
                onClick={href ? () => navigate(href) : undefined}>
                {columns.map((c) => (
                  <td key={c.key} className={c.align === "right" ? "num" : undefined}>
                    {c.primary && href ? <Link to={href} className="row-link" onClick={(e) => e.stopPropagation()}>{c.render(row)}</Link> : c.render(row)}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
