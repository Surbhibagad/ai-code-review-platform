import type { ComplexitySummary } from "../types/api";

export function ComplexityPanel({ complexity }: { complexity: ComplexitySummary }) {
  return (
    <div className="card">
      <div className="card-title">
        <span>Algorithm & Complexity Analysis</span>
        <span className="badge badge-medium">AST Heuristic</span>
      </div>

      <div className="grid-4" style={{ marginBottom: "1rem" }}>
        <div>
          <div className="metric-label">Functions</div>
          <div className="metric-value">{complexity.total_functions}</div>
        </div>
        <div>
          <div className="metric-label">Max Cyclomatic</div>
          <div className="metric-value">{complexity.max_cyclomatic_complexity}</div>
        </div>
        <div>
          <div className="metric-label">Avg Cyclomatic</div>
          <div className="metric-value">{complexity.average_cyclomatic_complexity}</div>
        </div>
        <div>
          <div className="metric-label">Maintainability</div>
          <div className="metric-value">
            {complexity.maintainability_index !== null
              ? complexity.maintainability_index
              : "N/A"}
          </div>
        </div>
      </div>

      {complexity.functions.length === 0 ? (
        <p className="muted" style={{ margin: 0 }}>
          No top-level or nested Python functions found to profile.
        </p>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Function</th>
                <th>Lines</th>
                <th>CC (Rank)</th>
                <th>Loop Depth</th>
                <th>Recursion</th>
                <th>Est. Time</th>
                <th>Est. Space</th>
              </tr>
            </thead>
            <tbody>
              {complexity.functions.map((fn) => (
                <tr key={`${fn.name}-${fn.line_number}`}>
                  <td>
                    <code>{fn.name}</code>
                  </td>
                  <td>
                    {fn.line_number}–{fn.end_line_number}
                  </td>
                  <td>
                    {fn.cyclomatic_complexity} ({fn.complexity_rank})
                  </td>
                  <td>{fn.max_loop_depth}</td>
                  <td>{fn.has_recursion ? `Yes (${fn.recursive_call_count}x)` : "No"}</td>
                  <td>{fn.estimated_time_complexity}</td>
                  <td>{fn.estimated_space_complexity}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <p className="muted" style={{ margin: "0.75rem 0 0" }}>
        {complexity.disclaimer}
      </p>
    </div>
  );
}
