import { createContext, use, useCallback, useMemo, useState, type ReactNode } from "react";
import { ApiError } from "../api/client";
import { api } from "../api/endpoints";
import type { AlertSummary, Status } from "../api/types";
import { useResource } from "../hooks/useResource";
import { plural } from "../lib/format";
import { useToast } from "./toast";

interface PlantValue {
  status: Status | null;
  alerts: AlertSummary[];
  statusError: ApiError | null;
  /** Increases after every change on the server; pages put it in their fetch deps to refresh. */
  tick: number;
  stepping: "hours" | "alert" | null;
  stepBy: (hours: number) => Promise<void>;
  runToNextAlert: () => Promise<void>;
  /** Call after any action that changes server data (diagnose, draft, approve). */
  refresh: () => void;
}

const PlantContext = createContext<PlantValue | null>(null);

export function PlantProvider({ children }: { children: ReactNode }) {
  const [tick, setTick] = useState(0);
  const [stepping, setStepping] = useState<PlantValue["stepping"]>(null);
  const toast = useToast();
  const status = useResource(() => api.status(), [tick]);
  const alerts = useResource(() => api.alerts(), [tick]);

  const refresh = useCallback(() => setTick((n) => n + 1), []);

  const run = useCallback(async (kind: "hours" | "alert", call: () => ReturnType<typeof api.step>) => {
    setStepping(kind);
    try {
      const res = await call();
      if (res.alerts.length > 0) {
        const ids = res.alerts.map((a) => a.id).join(", ");
        toast.push(`${plural(res.alerts.length, "alert")} opened or updated: ${ids}.`, "alarm");
      } else if (kind === "alert") {
        toast.push("No new alert before the end of the recording.", "info");
      }
      setTick((n) => n + 1);
    } catch (e) {
      toast.push(e instanceof ApiError ? e.message : "The replay could not move forward.", "alarm");
    } finally {
      setStepping(null);
    }
  }, [toast]);

  const stepBy = useCallback((hours: number) => run("hours", () => api.step(hours)), [run]);
  const runToNextAlert = useCallback(() => run("alert", () => api.runToNextAlert()), [run]);

  const value = useMemo<PlantValue>(() => ({
    status: status.data, alerts: alerts.data ?? [], statusError: status.error, tick, stepping, stepBy, runToNextAlert, refresh,
  }), [status.data, alerts.data, status.error, tick, stepping, stepBy, runToNextAlert, refresh]);

  return <PlantContext value={value}>{children}</PlantContext>;
}

export function usePlant(): PlantValue {
  const v = use(PlantContext);
  if (!v) throw new Error("usePlant must be used inside PlantProvider");
  return v;
}
