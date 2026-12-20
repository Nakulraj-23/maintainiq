import { createContext, use, useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { setUnauthorizedHandler, loadSession, saveSession } from "../api/client";
import { api } from "../api/endpoints";
import type { Session } from "../api/types";

interface AuthValue {
  session: Session | null;
  /** Shown once on the sign-in page after the server ended the session. */
  endedNotice: boolean;
  signIn: (username: string, password: string) => Promise<void>;
  signOut: () => void;
  clearNotice: () => void;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(loadSession);
  const [endedNotice, setEndedNotice] = useState(false);

  const signOut = useCallback(() => { saveSession(null); setSession(null); }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => { saveSession(null); setSession(null); setEndedNotice(true); });
    return () => setUnauthorizedHandler(null);
  }, []);

  const signIn = useCallback(async (username: string, password: string) => {
    const s = await api.login(username.trim(), password);
    saveSession(s);
    setEndedNotice(false);
    setSession(s);
  }, []);

  const clearNotice = useCallback(() => setEndedNotice(false), []);
  const value = useMemo(() => ({ session, endedNotice, signIn, signOut, clearNotice }),
    [session, endedNotice, signIn, signOut, clearNotice]);
  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth(): AuthValue {
  const v = use(AuthContext);
  if (!v) throw new Error("useAuth must be used inside AuthProvider");
  return v;
}
