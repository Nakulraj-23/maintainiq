import { NavLink } from "react-router-dom";
import { BookOpen, ClipboardList, LayoutDashboard, PanelLeftClose, PanelLeftOpen, ScrollText, ServerCog, TriangleAlert, X } from "lucide-react";
import type { ReactNode } from "react";
import { usePlant } from "../state/plant";
import { useAuth } from "../state/auth";
import { Mark } from "./Mark";

interface Props {
  collapsed: boolean;
  canToggle: boolean;
  onToggle: () => void;
  /** When set, the sidebar is the mobile menu and shows a close button. */
  onClose?: () => void;
}

const ROLE_TEXT = { planner: "Planner", supervisor: "Supervisor", admin: "Admin" } as const;

export function Sidebar({ collapsed, canToggle, onToggle, onClose }: Props) {
  const { status } = usePlant();
  const { session } = useAuth();
  const open = status?.alerts_open ?? 0;
  const pending = status?.pending_approvals ?? 0;

  const items: { to: string; label: string; icon: ReactNode; badge?: number; end?: boolean; badgeLabel?: string }[] = [
    { to: "/", label: "Overview", icon: <LayoutDashboard />, end: true },
    { to: "/alerts", label: "Alerts", icon: <TriangleAlert />, badge: open, badgeLabel: "open" },
    { to: "/work-orders", label: "Work orders", icon: <ClipboardList />, badge: pending, badgeLabel: "waiting for approval" },
    { to: "/library", label: "Library", icon: <BookOpen /> },
    { to: "/audit", label: "Activity log", icon: <ScrollText /> },
    { to: "/system", label: "System", icon: <ServerCog /> },
  ];

  return (
    <aside className={`sidebar ${collapsed ? "is-rail" : ""}`} aria-label="Main">
      <div className="sidebar-brand">
        <Mark size={28} />
        {!collapsed && <span className="brand-word">MaintainIQ</span>}
        {onClose && (
          <button className="icon-btn on-dark sidebar-close" aria-label="Close menu" onClick={onClose}>
            <X size={16} strokeWidth={1.75} aria-hidden="true" />
          </button>
        )}
      </div>
      <nav className="sidebar-nav">
        <ul>
          {items.map((it) => (
            <li key={it.to}>
              <NavLink to={it.to} end={it.end} className="nav-item" title={collapsed ? it.label : undefined} onClick={onClose}>
                <span className="nav-icon" aria-hidden="true">{it.icon}</span>
                {!collapsed && <span className="nav-label">{it.label}</span>}
                {it.badge ? (
                  <span className="nav-badge" aria-label={`${it.badge} ${it.badgeLabel}`}>{it.badge}</span>
                ) : null}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <div className="sidebar-foot">
        {session && !collapsed && (
          <div className="sidebar-user">
            <span className="sidebar-user-name">{session.full_name || session.username}</span>
            <span className="sidebar-user-role">{ROLE_TEXT[session.role]}</span>
          </div>
        )}
        {canToggle && (
          <button className="nav-item nav-toggle" onClick={onToggle} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : undefined}>
            <span className="nav-icon" aria-hidden="true">{collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}</span>
            {!collapsed && <span className="nav-label">Collapse</span>}
          </button>
        )}
      </div>
    </aside>
  );
}
