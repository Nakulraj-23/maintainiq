import { Component, type ErrorInfo, type ReactNode } from "react";
import { RefreshCw } from "lucide-react";

interface State { error: Error | null }

/** Last line of defence: a render error shows a way back instead of a blank page. */
export class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  override state: State = { error: null };

  static getDerivedStateFromError(error: Error): State { return { error }; }

  override componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("Unhandled interface error", error, info.componentStack);
  }

  override render(): ReactNode {
    if (!this.state.error) return this.props.children;
    return (
      <div className="fatal" role="alert">
        <h1>Something went wrong on this screen</h1>
        <p>Your work on the server is safe. Reload to continue, or go back to the overview.</p>
        <div className="fatal-actions">
          <button className="btn btn-primary btn-md" onClick={() => window.location.reload()}>
            <RefreshCw size={16} strokeWidth={1.75} aria-hidden="true" />Reload
          </button>
          <a className="btn btn-secondary btn-md" href="/">Go to overview</a>
        </div>
        <details><summary>Technical detail</summary><pre>{this.state.error.message}</pre></details>
      </div>
    );
  }
}
