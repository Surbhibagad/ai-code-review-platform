import { Sparkles } from "lucide-react";
import type { AIReviewFeedback, AISuggestionItem } from "../types/api";
import { SeverityBadge } from "./SeverityBadge";
import { InfoBanner } from "./StatusBanners";

interface AIFeedbackPanelProps {
  aiUsed: boolean;
  aiModel: string | null;
  aiFeedback: AIReviewFeedback | null;
  aiNotice: string | null;
}

function SuggestionBlock({
  heading,
  items,
}: {
  heading: string;
  items: AISuggestionItem[];
}) {
  if (items.length === 0) return null;
  return (
    <div style={{ marginTop: "0.9rem" }}>
      <h4 style={{ margin: "0 0 0.5rem", fontSize: "0.9rem" }}>{heading}</h4>
      <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem" }}>
        {items.map((item, idx) => (
          <div
            key={`${item.title}-${idx}`}
            style={{
              border: "1px solid var(--border-subtle)",
              borderRadius: 10,
              padding: "0.75rem 0.9rem",
              background: "var(--bg-elevated)",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", flexWrap: "wrap" }}>
              <SeverityBadge severity={item.severity} />
              <span className="badge badge-ai">Unverified AI Suggestion</span>
              {item.line_number && <span className="muted">Line {item.line_number}</span>}
              <strong>{item.title}</strong>
            </div>
            <p style={{ margin: "0.45rem 0 0.25rem", fontSize: "0.88rem" }}>
              {item.explanation}
            </p>
            <div className="muted">Why it matters: {item.why_it_matters}</div>
            {item.suggested_fix && (
              <pre className="code-block" style={{ marginTop: "0.5rem" }}>
                {item.suggested_fix}
              </pre>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

export function AIFeedbackPanel({
  aiUsed,
  aiModel,
  aiFeedback,
  aiNotice,
}: AIFeedbackPanelProps) {
  return (
    <div className="card">
      <div className="card-title">
        <span>AI-Assisted Code Review</span>
        <span className="badge badge-ai">
          <Sparkles size={12} /> {aiUsed && aiModel ? `Ollama • ${aiModel}` : "Probabilistic"}
        </span>
      </div>

      {aiNotice && <InfoBanner variant="warning" message={aiNotice} />}

      {!aiFeedback ? (
        !aiNotice && (
          <p className="muted" style={{ margin: 0 }}>
            AI review feedback was not generated for this run.
          </p>
        )
      ) : (
        <div>
          <p style={{ margin: "0.25rem 0 0.5rem" }}>{aiFeedback.summary}</p>
          <SuggestionBlock heading="Potential Bugs" items={aiFeedback.potential_bugs} />
          <SuggestionBlock heading="Suggested Improvements" items={aiFeedback.improvements} />

          {aiFeedback.edge_cases.length > 0 && (
            <div style={{ marginTop: "0.9rem" }}>
              <h4 style={{ margin: "0 0 0.4rem", fontSize: "0.9rem" }}>Edge Cases to Consider</h4>
              <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.88rem" }}>
                {aiFeedback.edge_cases.map((ec) => (
                  <li key={ec}>{ec}</li>
                ))}
              </ul>
            </div>
          )}

          <p className="muted" style={{ margin: "0.85rem 0 0" }}>
            {aiFeedback.disclaimer}
          </p>
        </div>
      )}
    </div>
  );
}
