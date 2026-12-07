import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { SeverityBadge } from "../components/SeverityBadge";
import { EmptyState, ErrorBanner, LoadingCard } from "../components/StatusBanners";
import { apiClient } from "../services/apiClient";
import type { ReviewHistoryResponse } from "../types/api";

export function ReviewHistoryPage() {
  const [history, setHistory] = useState<ReviewHistoryResponse | null>(null);
  const [page, setPage] = useState(1);
  const [language, setLanguage] = useState("");
  const [severity, setSeverity] = useState("");
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.listReviews({
        page,
        page_size: 10,
        language: language || undefined,
        severity: severity || undefined,
      });
      setHistory(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load review history.");
    } finally {
      setLoading(false);
    }
  }, [page, language, severity]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const handleDelete = async (reviewId: string) => {
    setDeletingId(reviewId);
    setError(null);
    try {
      await apiClient.deleteReview(reviewId);
      await loadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete review.");
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Review History</h1>
          <p className="page-subtitle">
            Browse, filter, inspect, or delete previously stored code reviews.
          </p>
        </div>
        <Link to="/review" className="btn btn-primary">
          New Review
        </Link>
      </div>

      <div className="card">
        <div className="form-row">
          <div className="field">
            <label htmlFor="hist-lang">Language</label>
            <select
              id="hist-lang"
              className="select"
              value={language}
              onChange={(e) => {
                setPage(1);
                setLanguage(e.target.value);
              }}
            >
              <option value="">All Languages</option>
              <option value="python">Python</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="hist-sev">Minimum/Present Severity</label>
            <select
              id="hist-sev"
              className="select"
              value={severity}
              onChange={(e) => {
                setPage(1);
                setSeverity(e.target.value);
              }}
            >
              <option value="">All Severities</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>
        </div>
      </div>

      {loading && <LoadingCard label="Loading review history..." />}
      {error && <ErrorBanner message={error} onRetry={() => void loadHistory()} />}

      {history && history.items.length === 0 && (
        <EmptyState
          title="No matching reviews found"
          description="Try clearing filters or run a new code review to see records here."
          action={
            <Link to="/review" className="btn btn-primary">
              Run Code Review
            </Link>
          }
        />
      )}

      {history && history.items.length > 0 && (
        <div className="card">
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Filename</th>
                  <th>Language</th>
                  <th>Issues</th>
                  <th>Severity</th>
                  <th>Status</th>
                  <th>AI</th>
                  <th>Date</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {history.items.map((item) => (
                  <tr key={item.review_id}>
                    <td>
                      <Link
                        to={`/reviews/${item.review_id}`}
                        style={{ color: "var(--accent)", fontWeight: 600 }}
                      >
                        {item.filename}
                      </Link>
                    </td>
                    <td>{item.language}</td>
                    <td>{item.total_findings}</td>
                    <td>
                      <SeverityBadge severity={item.highest_severity} />
                    </td>
                    <td>{item.status}</td>
                    <td>{item.ai_used ? item.ai_model ?? "Yes" : "Static Only"}</td>
                    <td className="muted">
                      {new Date(item.created_at).toLocaleString()}
                    </td>
                    <td>
                      <div style={{ display: "flex", gap: "0.45rem" }}>
                        <Link to={`/reviews/${item.review_id}`} className="btn btn-sm">
                          Open
                        </Link>
                        <button
                          type="button"
                          className="btn btn-sm btn-danger"
                          disabled={deletingId === item.review_id}
                          onClick={() => void handleDelete(item.review_id)}
                        >
                          {deletingId === item.review_id ? "Deleting..." : "Delete"}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginTop: "1rem",
            }}
          >
            <span className="muted">
              Page {history.page} of {Math.max(1, history.total_pages)} ({history.total} total)
            </span>
            <div style={{ display: "flex", gap: "0.5rem" }}>
              <button
                type="button"
                className="btn btn-sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={page >= history.total_pages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
