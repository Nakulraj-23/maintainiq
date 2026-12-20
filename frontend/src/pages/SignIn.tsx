import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { Eye, EyeOff, LogIn } from "lucide-react";
import { ApiError } from "../api/client";
import { Button } from "../components/Button";
import { Mark } from "../components/Mark";
import { useAuth } from "../state/auth";

function BandArt() {
  // A signal inside its normal band that leaves the band at the right edge and turns red.
  return (
    <svg className="art" viewBox="0 0 400 220" role="img" aria-label="A line stays inside a shaded band, then leaves it and turns red">
      <rect x="0" y="82" width="400" height="64" fill="#C9D2DA" opacity=".16" />
      <line x1="0" y1="82" x2="400" y2="82" stroke="#C9D2DA" strokeOpacity=".3" strokeDasharray="2 5" />
      <line x1="0" y1="146" x2="400" y2="146" stroke="#C9D2DA" strokeOpacity=".3" strokeDasharray="2 5" />
      <polyline fill="none" stroke="#E4E7EA" strokeWidth="2.25" strokeLinejoin="round" strokeLinecap="round"
        points="0,118 28,108 56,124 84,112 112,128 140,110 168,121 196,106 224,126 252,114 280,120 304,112" />
      <polyline fill="none" stroke="#FF6B5A" strokeWidth="2.75" strokeLinejoin="round" strokeLinecap="round"
        points="304,112 328,96 352,66 376,42 398,22" />
      <circle cx="398" cy="22" r="5" fill="#FF6B5A" />
    </svg>
  );
}

export default function SignIn() {
  const { session, signIn, endedNotice, clearNotice } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (session) return <Navigate to="/" replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!username.trim() || !password) { setError("Enter your username and password."); return; }
    setBusy(true); setError(null); clearNotice();
    try { await signIn(username, password); }
    catch (err) { setError(err instanceof ApiError ? err.message : "Sign in failed. Try again."); setBusy(false); }
  }

  return (
    <div className="signin">
      <section className="signin-art" aria-label="About MaintainIQ">
        <div className="brand-row"><Mark size={32} /><span className="brand-word brand-word-lg">MaintainIQ</span></div>
        <div className="signin-pitch">
          <h2>Maintenance decisions you can check, line by line.</h2>
          <p>Watches a train’s air compressor, explains what changed, and shows the proof behind every statement.</p>
        </div>
        <BandArt />
        <p className="signin-foot">Research prototype. It replays recorded sensor data from a Porto metro train (the MetroPT-3 data set).</p>
      </section>
      <main className="signin-form-side" id="main">
        <form className="signin-card" onSubmit={(e) => void submit(e)} noValidate>
          <h1>Sign in</h1>
          {endedNotice && <p className="notice notice-watch" role="status">Your session ended. Sign in again.</p>}
          <div className="field">
            <label className="field-label" htmlFor="username">Username</label>
            <input id="username" className="input" autoComplete="username" autoFocus value={username} onChange={(e) => setUsername(e.target.value)} />
          </div>
          <div className="field">
            <label className="field-label" htmlFor="password">Password</label>
            <div className="input-wrap">
              <input id="password" className="input" type={show ? "text" : "password"} autoComplete="current-password" value={password}
                onChange={(e) => setPassword(e.target.value)} aria-describedby={error ? "signin-error" : undefined} />
              <button type="button" className="icon-btn input-toggle" aria-label={show ? "Hide password" : "Show password"} aria-pressed={show} onClick={() => setShow((s) => !s)}>
                {show ? <EyeOff size={16} strokeWidth={1.75} aria-hidden="true" /> : <Eye size={16} strokeWidth={1.75} aria-hidden="true" />}
              </button>
            </div>
          </div>
          {error && <p id="signin-error" className="inline-error" role="alert">{error}</p>}
          <Button type="submit" variant="primary" loading={busy} className="btn-block" icon={<LogIn size={16} strokeWidth={1.75} aria-hidden="true" />}>
            {busy ? "Signing in…" : "Sign in"}
          </Button>
          <p className="signin-demo">Demo accounts: planner (drafts work orders), supervisor (approves them), admin</p>
        </form>
      </main>
    </div>
  );
}
