import { Suspense, useCallback, useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { useMediaQuery } from "../hooks/useMediaQuery";
import { PlantProvider } from "../state/plant";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
import { SkeletonBlock } from "./States";

const KEY = "maintainiq.ui.v1";

function readCollapsed(): boolean {
  try { return (JSON.parse(localStorage.getItem(KEY) ?? "{}") as { collapsed?: boolean }).collapsed === true; } catch { return false; }
}
function writeCollapsed(collapsed: boolean): void {
  try { localStorage.setItem(KEY, JSON.stringify({ collapsed })); } catch { /* private mode: the choice just is not remembered */ }
}

export function AppShell() {
  const compact = useMediaQuery("(max-width: 1099px)");
  const mobile = useMediaQuery("(max-width: 759px)");
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();

  const toggle = useCallback(() => setCollapsed((c) => { writeCollapsed(!c); return !c; }), []);
  useEffect(() => { setMenuOpen(false); }, [location.pathname]);
  useEffect(() => { document.getElementById("main")?.focus({ preventScroll: true }); window.scrollTo(0, 0); }, [location.pathname]);

  const rail = !mobile && (compact || collapsed);
  return (
    <PlantProvider>
      <a className="skip-link" href="#main">Skip to content</a>
      <div className={`shell ${rail ? "shell-rail" : ""}`}>
        {!mobile && <Sidebar collapsed={rail} canToggle={!compact} onToggle={toggle} />}
        {mobile && menuOpen && (
          <div className="mobile-menu">
            <div className="drawer-scrim" onClick={() => setMenuOpen(false)} aria-hidden="true" />
            <Sidebar collapsed={false} canToggle={false} onToggle={toggle} onClose={() => setMenuOpen(false)} />
          </div>
        )}
        <div className="shell-main">
          <Topbar onMenu={mobile ? () => setMenuOpen(true) : undefined} />
          <main id="main" tabIndex={-1} className="page">
            <Suspense fallback={<SkeletonBlock height={480} label="Loading page" />}>
              <Outlet />
            </Suspense>
          </main>
        </div>
      </div>
    </PlantProvider>
  );
}
