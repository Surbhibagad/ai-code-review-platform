import { ShieldCheck } from "lucide-react";
import type { AnalysisFinding } from "../types/api";
import { SeverityBadge } from "./SeverityBadge";

interface FindingsListProps {
  findings: AnalysisFinding[];
  limitations?: string[];
}

export function FindingsList({ findings, limitations }: FindingsListProps) {
  return (
    <div className="card">
      <div className="card-title">
        <span>Static Analysis Findings ({findings.length})</span>
        <span className="badge badge-deterministic">
          <ShieldCheck size={12} /> Deterministic
        </span>
      </div>

      {findings.length === 0 ? (
        <p className="muted" style={{ margin: 0 }}>
          No static analysis issues detected by the executed deterministic checks.
        </p>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
          {findings.map((finding, idx) => (
            <div
              key={`${finding.source_tool}-${finding.rule_id ?? idx}-${finding.line_number ?? 0}-${idx}`}
              style={{
                border: "1px solid var(--border-subtle)",
                borderRadius: 10,
                padding: "0.75rem 0.9rem",
                background: "var(--bg-elevated)",
              }}
            >
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "0.5rem",
                  flexWrap: "wrap",
                  marginBottom: "0.35rem",
                }}
              >
                <SeverityBadge severity={finding.severity} />
                <span className="badge badge-info">{finding.category}</span>
                <span className="muted">
                  {finding.source_tool}
                  {finding.rule_id ? ` • ${finding.rule_id}` : ""}
                  {finding.line_number ? ` • Line ${finding.line_number}` : ""}
                </span>
              </div>
              <div style={{ fontWeight: 500 }}>{finding.message}</div>
              {finding.suggestion && (
                <div className="muted" style={{ marginTop: "0.35rem" }}>
                  Suggestion: {finding.suggestion}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {limitations && limitations.length > 0 && (
        <div style={{ marginTop: "0.9rem", borderTop: "1px solid var(--border-subtle)", paddingTop: "0.75rem" }}>
          <div className="muted" style={{ fontWeight: 600, marginBottom: "0.25rem" }}>
            Static Analysis Scope & Limitations
          </div>
          <ul className="muted" style={{ margin: 0, paddingLeft: "1.15rem" }}>
            {limitations.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
