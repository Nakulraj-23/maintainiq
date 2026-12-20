import { createBrowserRouter, Navigate, useLocation, useRouteError } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { ErrorState } from "./components/States";
import { Mark } from "./components/Mark";
import { useAuth } from "./state/auth";

function RequireAuth() {
  const { session } = useAuth();
  const location = useLocation();
  if (!session) return <Navigate to="/signin" replace state={{ from: location.pathname }} />;
  return <AppShell />;
}

function RouteError() {
  const err = useRouteError();
  return (
    <div className="fatal">
      <ErrorState error={err instanceof Error ? err : new Error("This page could not be shown.")} title="This page could not be shown" onRetry={() => window.location.reload()} />
    </div>
  );
}

const page = (load: () => Promise<{ default: React.ComponentType }>) => async () => ({ Component: (await load()).default });

function Splash() {
  return <div className="splash" role="status"><Mark size={36} /><span className="sr-only">Loading MaintainIQ</span></div>;
}

export const router = createBrowserRouter([
  {
    errorElement: <RouteError />,
    hydrateFallbackElement: <Splash />,
    children: [
      { path: "/signin", lazy: page(() => import("./pages/SignIn")) },
      {
        element: <RequireAuth />,
        children: [
          { index: true, lazy: page(() => import("./pages/Overview")) },
          { path: "alerts", lazy: page(() => import("./pages/Alerts")) },
          { path: "alerts/:id", lazy: page(() => import("./pages/AlertDetail")) },
          { path: "work-orders/:id?", lazy: page(() => import("./pages/WorkOrders")) },
          { path: "library/:slug?", lazy: page(() => import("./pages/Library")) },
          { path: "audit", lazy: page(() => import("./pages/Audit")) },
          { path: "system", lazy: page(() => import("./pages/System")) },
          { path: "*", lazy: page(() => import("./pages/NotFound")) },
        ],
      },
    ],
  },
]);
