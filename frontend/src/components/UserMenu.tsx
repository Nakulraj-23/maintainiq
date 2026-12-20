import { useRef, useState } from "react";
import { ChevronDown, LogOut } from "lucide-react";
import { useAuth } from "../state/auth";
import { Chip } from "./Chip";
import { FloatingPanel } from "./FloatingPanel";

const ROLE_TEXT = { planner: "Planner", supervisor: "Supervisor", admin: "Admin" } as const;

export function UserMenu() {
  const { session, signOut } = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLButtonElement>(null);
  if (!session) return null;
  const name = session.full_name || session.username;
  return (
    <>
      <button ref={ref} className="user-btn" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        <span className="avatar" aria-hidden="true">{name.charAt(0).toUpperCase()}</span>
        <span className="user-btn-name">{session.username}</span>
        <ChevronDown size={14} strokeWidth={1.75} aria-hidden="true" />
      </button>
      <FloatingPanel open={open} anchorRef={ref} onClose={() => setOpen(false)} label="Account" align="end" width={248} role="menu">
        <div className="menu-head">
          <p className="menu-name">{name}</p>
          <Chip tone="neutral">{ROLE_TEXT[session.role]}</Chip>
        </div>
        <button className="menu-item" role="menuitem" onClick={signOut}>
          <LogOut size={16} strokeWidth={1.75} aria-hidden="true" />Sign out
        </button>
      </FloatingPanel>
    </>
  );
}
