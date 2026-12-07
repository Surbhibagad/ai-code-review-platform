import { useState, type FormEvent } from "react";
import { CodeEditorField } from "../components/CodeEditorField";
import { ErrorBanner, InfoBanner } from "../components/StatusBanners";
import type { ThemeMode } from "../hooks/useTheme";
import { apiClient } from "../services/apiClient";
import type { DebugExplainResponse, SupportedLanguage } from "../types/api";

export function DebuggerPage({ theme }: { theme: ThemeMode }) {
  const [errorMessage, setErrorMessage] = useState("ZeroDivisionError: division by zero");
  const [stackTrace, setStackTrace] = useState(
    'Traceback (most recent call last):\n  File "metrics.py", line 3, in average\n    return sum(nums) / len(nums)\nZeroDivisionError: division by zero'
  );
  const [sourceCode, setSourceCode] = useState(
    "def average(nums):\n    # Fails when nums is empty\n    return sum(nums) / len(nums)\n"
  );
  const [language, setLanguage] = useState<SupportedLanguage>("python");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<DebugExplainResponse | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.explainDebugError({
        error_message: errorMessage,
        stack_trace: stackTrace.trim() || undefined,
        source_code: sourceCode.trim() || undefined,
        language,
        use_ai: true,
      });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to analyze error.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Debugging Assistant</h1>
          <p className="page-subtitle">
            Parse Python stack traces, pinpoint originating lines, and inspect root cause & fix suggestions.
          </p>
        </div>
      </div>

      <form
        className="card"
        onSubmit={(e) => void handleSubmit(e)}
        style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}
      >
        <div className="form-row">
          <div className="field">
            <label htmlFor="debug-language">Language</label>
            <select
              id="debug-language"
              className="select"
              value={language}
              onChange={(e) => setLanguage(e.target.value as SupportedLanguage)}
            >
              <option value="python">Python (Supported)</option>
              <option value="java">Java (Planned)</option>
              <option value="cpp">C++ (Planned)</option>
            </select>
          </div>
          <div className="field field-grow">
            <label htmlFor="debug-error-msg">Error Message</label>
            <input
              id="debug-error-msg"
              className="input"
              required
              value={errorMessage}
              onChange={(e) => setErrorMessage(e.target.value)}
              placeholder="e.g., TypeError: unsupported operand type(s)..."
            />
          </div>
        </div>

        <div className="field">
          <label htmlFor="debug-stack-trace">Stack Trace (Optional)</label>
          <textarea
            id="debug-stack-trace"
            className="textarea code-font"
            value={stackTrace}
            onChange={(e) => setStackTrace(e.target.value)}
            placeholder="Paste full Python traceback..."
          />
        </div>

        <CodeEditorField
          id="debug-source-code"
          label="Related Source Code (Optional)"
          value={sourceCode}
          onChange={setSourceCode}
          language={language === "cpp" ? "cpp" : language}
          height="210px"
          theme={theme}
        />

        <div>
          <button type="submit" className="btn btn-primary" disabled={loading}>
            {loading ? "Analyzing Error..." : "Explain Error"}
          </button>
        </div>
      </form>

      {error && <ErrorBanner message={error} />}

      {result && (
        <div className="card" style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
          <div className="card-title">
            <span>
              {result.error_type}: Root Cause Analysis
            </span>
            <span className={`badge ${result.ai_used ? "badge-ai" : "badge-deterministic"}`}>
              {result.ai_used ? `AI • ${result.ai_model}` : "Deterministic"}
            </span>
          </div>

          {result.ai_notice && <InfoBanner variant="warning" message={result.ai_notice} />}

          <div>
            <strong>Explanation</strong>
            <p style={{ margin: "0.3rem 0 0" }}>{result.explanation}</p>
          </div>

          <div>
            <strong>Likely Root Cause</strong>
            <p style={{ margin: "0.3rem 0 0" }}>{result.likely_root_cause}</p>
          </div>

          {result.origin_context && (
            <div>
              <strong>Originating Context (Line {result.origin_line})</strong>
              <pre className="code-block" style={{ marginTop: "0.35rem" }}>
                {result.origin_context}
              </pre>
            </div>
          )}

          {result.frames.length > 0 && (
            <div>
              <strong>Parsed Stack Frames</strong>
              <ul style={{ margin: "0.35rem 0 0", paddingLeft: "1.2rem", fontSize: "0.86rem" }}>
                {result.frames.map((frame, i) => (
                  <li key={`${frame.filename}-${frame.line_number}-${i}`}>
                    <code>
                      {frame.filename}:{frame.line_number}
                    </code>{" "}
                    in <code>{frame.function_name}</code>
                    {frame.code_line ? ` — ${frame.code_line}` : ""}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div>
            <strong>Suggested Fixes</strong>
            <ul style={{ margin: "0.35rem 0 0", paddingLeft: "1.2rem", fontSize: "0.88rem" }}>
              {result.suggested_fixes.map((fix) => (
                <li key={fix}>{fix}</li>
              ))}
            </ul>
          </div>

          {result.corrected_code && (
            <div>
              <strong>Suggested Corrected Code (Review Before Applying)</strong>
              <pre className="code-block" style={{ marginTop: "0.35rem" }}>
                {result.corrected_code}
              </pre>
              {result.change_explanation && (
                <p className="muted" style={{ margin: "0.35rem 0 0" }}>
                  {result.change_explanation}
                </p>
              )}
            </div>
          )}

          <p className="muted" style={{ margin: 0 }}>
            {result.disclaimer}
          </p>
        </div>
      )}
    </>
  );
}
