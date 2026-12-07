import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AIFeedbackPanel } from "../components/AIFeedbackPanel";
import { CodeEditorField } from "../components/CodeEditorField";
import { ComplexityPanel } from "../components/ComplexityPanel";
import { FindingsList } from "../components/FindingsList";
import { ErrorBanner, LoadingCard } from "../components/StatusBanners";
import type { ThemeMode } from "../hooks/useTheme";
import { apiClient } from "../services/apiClient";
import type { ReviewDetailResponse } from "../types/api";

export function ReviewDetailPage({ theme }: { theme: ThemeMode }) {
  const { reviewId } = useParams<{ reviewId: string }>();
  const navigate = useNavigate();
  const [detail, setDetail] = useState<ReviewDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const loadDetail = useCallback(async () => {
    if (!reviewId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getReviewDetail(reviewId);
      setDetail(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load review details.");
    } finally {
      setLoading(false);
    }
  }, [reviewId]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const handleDelete = async () => {
    if (!reviewId) return;
    setDeleting(true);
    try {
      await apiClient.deleteReview(reviewId);
      navigate("/history");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete review.");
      setDeleting(false);
    }
  };

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">
            Review Details{detail ? `: ${detail.filename}` : ""}
          </h1>
          <p className="page-subtitle">
            Stored source snapshot, deterministic findings, AI suggestions, complexity metrics, and tests.
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          <Link to="/history" className="btn">
            Back to History
          </Link>
          {detail && (
            <button
              type="button"
              className="btn btn-danger"
              disabled={deleting}
              onClick={() => void handleDelete()}
            >
              {deleting ? "Deleting..." : "Delete Review"}
            </button>
          )}
        </div>
      </div>

      {loading && <LoadingCard label="Loading review details..." />}
      {error && <ErrorBanner message={error} onRetry={() => void loadDetail()} />}

      {detail && (
        <>
          <div className="card">
            <div className="status-strip" style={{ marginBottom: "0.9rem" }}>
              <span className="status-pill">Language: {detail.language}</span>
              <span className="status-pill">Lines: {detail.line_count}</span>
              <span className="status-pill">Bytes: {detail.byte_size}</span>
              <span className="status-pill">Status: {detail.status}</span>
              <span className="status-pill">
                Created: {new Date(detail.created_at).toLocaleString()}
              </span>
            </div>

            <CodeEditorField
              id="detail-source-code"
              label="Submitted Source Code (Read-Only)"
              value={detail.source_code}
              language={detail.language}
              height="240px"
              readOnly
              theme={theme}
            />
          </div>

          <AIFeedbackPanel
            aiUsed={detail.ai_used}
            aiModel={detail.ai_model}
            aiFeedback={detail.ai_feedback}
            aiNotice={detail.ai_notice}
          />

          <FindingsList findings={detail.findings} limitations={detail.limitations} />

          <ComplexityPanel complexity={detail.complexity} />

          <div className="card">
            <div className="card-title">
              <span>Attached Generated Tests ({detail.generated_tests.length})</span>
            </div>
            {detail.generated_tests.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>
                No unit tests have been linked to this review yet.
              </p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
                {detail.generated_tests.map((test) => (
                  <div key={test.id}>
                    <div style={{ marginBottom: "0.4rem" }}>
                      <span className="badge badge-info">Status: {test.validation_status}</span>
                    </div>
                    <pre className="code-block">{test.test_code}</pre>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </>
  );
}
