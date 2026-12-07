import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { SeverityBadge } from "../components/SeverityBadge";
import { EmptyState, ErrorBanner, LoadingCard } from "../components/StatusBanners";
import { apiClient } from "../services/apiClient";
import type { DashboardMetricsResponse } from "../types/api";

export function DashboardPage() {
  const [metrics, setMetrics] = useState<DashboardMetricsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadMetrics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getDashboardMetrics();
      setMetrics(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard metrics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadMetrics();
  }, [loadMetrics]);

  const maxSeverityCount = metrics
    ? Math.max(
        1,
        metrics.critical_findings,
        metrics.high_findings,
        metrics.medium_findings,
        metrics.low_findings,
        metrics.info_findings
      )
    : 1;

  const severityBars = metrics
    ? [
        { label: "Critical", count: metrics.critical_findings, color: "var(--danger)" },
        { label: "High", count: metrics.high_findings, color: "#fb923c" },
        { label: "Medium", count: metrics.medium_findings, color: "var(--warning)" },
        { label: "Low", count: metrics.low_findings, color: "var(--info)" },
        { label: "Info", count: metrics.info_findings, color: "var(--text-muted)" },
      ]
    : [];

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Code Quality Dashboard</h1>
          <p className="page-subtitle">
            Live quality metrics calculated from stored code reviews and static analysis findings.
          </p>
        </div>
        <Link to="/review" className="btn btn-primary">
          New Code Review
        </Link>
      </div>

      {loading && <LoadingCard label="Loading dashboard metrics..." />}
      {error && <ErrorBanner message={error} onRetry={() => void loadMetrics()} />}

      {metrics && (
        <>
          <div className="grid-4">
            <div className="card">
              <div className="metric-label">Total Reviews</div>
              <div className="metric-value">{metrics.total_reviews}</div>
            </div>
            <div className="card">
              <div className="metric-label">Total Issues Detected</div>
              <div className="metric-value">{metrics.total_issues}</div>
            </div>
            <div className="card">
              <div className="metric-label">Critical Findings</div>
              <div className="metric-value" style={{ color: "var(--danger)" }}>
                {metrics.critical_findings}
              </div>
            </div>
            <div className="card">
              <div className="metric-label">High-Severity Findings</div>
              <div className="metric-value" style={{ color: "#fb923c" }}>
                {metrics.high_findings}
              </div>
            </div>
          </div>

          {metrics.total_reviews === 0 ? (
            <EmptyState
              title="No code reviews stored yet"
              description="Submit your first Python file or snippet on the Code Review page to populate real analytics and trends."
              action={
                <Link to="/review" className="btn btn-primary">
                  Start Your First Review
                </Link>
              }
            />
          ) : (
            <div className="grid-2">
              <div className="card">
                <h2 className="card-title">Severity Distribution</h2>
                <div style={{ display: "flex", flexDirection: "column", gap: "0.7rem" }}>
                  {severityBars.map((bar) => (
                    <div className="bar-row" key={bar.label}>
                      <span>{bar.label}</span>
                      <div className="bar-track">
                        <div
                          className="bar-fill"
                          style={{
                            width: `${Math.round((bar.count / maxSeverityCount) * 100)}%`,
                            backgroundColor: bar.color,
                          }}
                        />
                      </div>
                      <strong style={{ textAlign: "right" }}>{bar.count}</strong>
                    </div>
                  ))}
                </div>
              </div>

              <div className="card">
                <h2 className="card-title">Daily Review & Issue Trends</h2>
                {metrics.daily_trends.length === 0 ? (
                  <p className="muted">No trend data available yet.</p>
                ) : (
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Date</th>
                          <th>Reviews</th>
                          <th>Issues Found</th>
                        </tr>
                      </thead>
                      <tbody>
                        {metrics.daily_trends.map((row) => (
                          <tr key={row.date}>
                            <td>{row.date}</td>
                            <td>{row.review_count}</td>
                            <td>{row.issue_count}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {metrics.recent_reviews.length > 0 && (
            <div className="card">
              <div className="card-title">
                <span>Recent Code Reviews</span>
                <Link to="/history" className="btn btn-sm">
                  View All
                </Link>
              </div>
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>File</th>
                      <th>Language</th>
                      <th>Issues</th>
                      <th>Highest Severity</th>
                      <th>Status</th>
                      <th>Date</th>
                    </tr>
                  </thead>
                  <tbody>
                    {metrics.recent_reviews.map((rev) => (
                      <tr key={rev.review_id}>
                        <td>
                          <Link
                            to={`/reviews/${rev.review_id}`}
                            style={{ color: "var(--accent)", fontWeight: 600 }}
                          >
                            {rev.filename}
                          </Link>
                        </td>
                        <td>{rev.language}</td>
                        <td>{rev.total_findings}</td>
                        <td>
                          <SeverityBadge severity={rev.highest_severity} />
                        </td>
                        <td>{rev.status}</td>
                        <td className="muted">
                          {new Date(rev.created_at).toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </>
  );
}
