import { useState, type ChangeEvent } from "react";
import { Link } from "react-router-dom";
import { AIFeedbackPanel } from "../components/AIFeedbackPanel";
import { CodeEditorField } from "../components/CodeEditorField";
import { ComplexityPanel } from "../components/ComplexityPanel";
import { FindingsList } from "../components/FindingsList";
import { ErrorBanner, InfoBanner } from "../components/StatusBanners";
import type { ThemeMode } from "../hooks/useTheme";
import { apiClient } from "../services/apiClient";
import type {
  CodeAnalysisResponse,
  ReviewDetailResponse,
  SupportedLanguage,
} from "../types/api";

const DEFAULT_PYTHON_SNIPPET = `def find_duplicates(nums, seen=[]):
    duplicates = []
    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            if nums[i] == nums[j]:
                duplicates.append(nums[i])
    return duplicates
`;

export function CodeReviewPage({ theme }: { theme: ThemeMode }) {
  const [sourceCode, setSourceCode] = useState(DEFAULT_PYTHON_SNIPPET);
  const [language, setLanguage] = useState<SupportedLanguage>("python");
  const [filename, setFilename] = useState("duplicates.py");
  const [projectName, setProjectName] = useState("");
  const [loadingMode, setLoadingMode] = useState<"static" | "review" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [staticResult, setStaticResult] = useState<CodeAnalysisResponse | null>(null);
  const [reviewResult, setReviewResult] = useState<ReviewDetailResponse | null>(null);

  const handleFileUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    if (!file.name.endsWith(".py")) {
      setError("Currently only .py Python files are supported for analysis.");
      return;
    }
    const text = await file.text();
    setSourceCode(text);
    setFilename(file.name);
  };

  const runStaticAnalysis = async () => {
    setLoadingMode("static");
    setError(null);
    setReviewResult(null);
    try {
      const data = await apiClient.analyzeCode({
        source_code: sourceCode,
        language,
        filename: filename || undefined,
      });
      setStaticResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Static analysis failed.");
    } finally {
      setLoadingMode(null);
    }
  };

  const runFullReview = async () => {
    setLoadingMode("review");
    setError(null);
    setStaticResult(null);
    try {
      const data = await apiClient.createCodeReview({
        source_code: sourceCode,
        language,
        filename: filename || undefined,
        project_name: projectName || undefined,
        use_ai: true,
      });
      setReviewResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Code review failed.");
    } finally {
      setLoadingMode(null);
    }
  };

  const activeFindings = reviewResult?.findings ?? staticResult?.findings;
  const activeComplexity = reviewResult?.complexity ?? staticResult?.complexity;
  const activeLimitations = reviewResult?.limitations ?? staticResult?.limitations;
  const activeTools = reviewResult?.tools ?? staticResult?.tools;

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Intelligent Code Review</h1>
          <p className="page-subtitle">
            Combine deterministic AST, Ruff, Semgrep, and complexity checks with optional local AI review.
          </p>
        </div>
        {reviewResult && (
          <Link to={`/reviews/${reviewResult.review_id}`} className="btn">
            Open Saved Review
          </Link>
        )}
      </div>

      <div className="card" style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
        <div className="form-row">
          <div className="field">
            <label htmlFor="review-language">Language</label>
            <select
              id="review-language"
              className="select"
              value={language}
              onChange={(e) => setLanguage(e.target.value as SupportedLanguage)}
            >
              <option value="python">Python (Supported)</option>
              <option value="java">Java (Planned)</option>
              <option value="cpp">C++ (Planned)</option>
            </select>
          </div>

          <div className="field">
            <label htmlFor="review-filename">Filename</label>
            <input
              id="review-filename"
              className="input"
              value={filename}
              onChange={(e) => setFilename(e.target.value)}
              placeholder="example.py"
            />
          </div>

          <div className="field">
            <label htmlFor="review-project">Project (Optional)</label>
            <input
              id="review-project"
              className="input"
              value={projectName}
              onChange={(e) => setProjectName(e.target.value)}
              placeholder="dsa-practice"
            />
          </div>

          <div className="field">
            <label htmlFor="review-file-upload">Upload .py File</label>
            <input
              id="review-file-upload"
              type="file"
              accept=".py"
              className="input"
              onChange={(e) => void handleFileUpload(e)}
            />
          </div>
        </div>

        <CodeEditorField
          id="review-source-editor"
          label="Source Code"
          value={sourceCode}
          onChange={setSourceCode}
          language={language === "cpp" ? "cpp" : language}
          height="280px"
          theme={theme}
        />

        <div className="form-row">
          <button
            type="button"
            className="btn"
            disabled={loadingMode !== null}
            onClick={() => void runStaticAnalysis()}
          >
            {loadingMode === "static" ? "Analyzing..." : "Analyze (Static Only)"}
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={loadingMode !== null}
            onClick={() => void runFullReview()}
          >
            {loadingMode === "review" ? "Running Review..." : "Run AI + Static Review & Save"}
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {activeTools && (
        <div className="card">
          <div className="card-title">Analyzer Execution Status</div>
          <div className="status-strip">
            {activeTools.map((tool) => (
              <span className="status-pill" key={tool.tool_name} title={tool.note ?? undefined}>
                <span className={`status-dot ${tool.executed ? "ok" : "warn"}`} />
                {tool.tool_name}: {tool.executed ? `${tool.findings_count} findings` : "skipped"}
              </span>
            ))}
          </div>
        </div>
      )}

      {reviewResult && (
        <AIFeedbackPanel
          aiUsed={reviewResult.ai_used}
          aiModel={reviewResult.ai_model}
          aiFeedback={reviewResult.ai_feedback}
          aiNotice={reviewResult.ai_notice}
        />
      )}

      {staticResult && (
        <InfoBanner
          variant="info"
          message="Stateless static analysis completed. Click 'Run AI + Static Review & Save' to persist to review history and request AI feedback."
        />
      )}

      {activeFindings && (
        <FindingsList findings={activeFindings} limitations={activeLimitations} />
      )}

      {activeComplexity && <ComplexityPanel complexity={activeComplexity} />}
    </>
  );
}
