import { AlertTriangle, Info, Loader2 } from "lucide-react";
import type { ReactNode } from "react";

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="banner banner-error" role="alert">
      <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
      <div style={{ flex: 1 }}>{message}</div>
      {onRetry && (
        <button type="button" className="btn btn-sm" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}

export function InfoBanner({
  message,
  variant = "info",
}: {
  message: string;
  variant?: "info" | "warning";
}) {
  return (
    <div className={`banner banner-${variant}`} role="status">
      <Info size={18} style={{ flexShrink: 0, marginTop: 2 }} />
      <div>{message}</div>
    </div>
  );
}

export function LoadingCard({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="card" style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
      <Loader2 size={18} className="spin" />
      <span>{label}</span>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="card" style={{ textAlign: "center", padding: "2rem 1.25rem" }}>
      <h3 style={{ margin: "0 0 0.4rem" }}>{title}</h3>
      <p className="muted" style={{ margin: "0 0 1rem" }}>
        {description}
      </p>
      {action}
    </div>
  );
}
