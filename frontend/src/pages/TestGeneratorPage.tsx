import { useState } from "react";
import { CodeEditorField } from "../components/CodeEditorField";
import { ErrorBanner, InfoBanner } from "../components/StatusBanners";
import type { ThemeMode } from "../hooks/useTheme";
import { apiClient } from "../services/apiClient";
import type {
  SupportedLanguage,
  TestGenerateResponse,
  TestValidateResponse,
} from "../types/api";

const SAMPLE_CODE = `def binary_search(arr: list[int], target: int) -> int:
    left, right = 0, len(arr) - 1
    while left <= right:
        mid = (left + right) // 2
        if arr[mid] == target:
            return mid
        if arr[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    return -1
`;

export function TestGeneratorPage({ theme }: { theme: ThemeMode }) {
  const [sourceCode, setSourceCode] = useState(SAMPLE_CODE);
  const [filename, setFilename] = useState("search.py");
  const [language, setLanguage] = useState<SupportedLanguage>("python");
  const [testCode, setTestCode] = useState("");
  const [generated, setGenerated] = useState<TestGenerateResponse | null>(null);
  const [validation, setValidation] = useState<TestValidateResponse | null>(null);
  const [generating, setGenerating] = useState(false);
  const [validating, setValidating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleGenerate = async () => {
    setGenerating(true);
    setError(null);
    setValidation(null);
    try {
      const data = await apiClient.generateTests({
        source_code: sourceCode,
        language,
        filename: filename || undefined,
        use_ai: true,
      });
      setGenerated(data);
      setTestCode(data.pytest_code);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate tests.");
    } finally {
      setGenerating(false);
    }
  };

  const handleValidate = async () => {
    if (!testCode.trim()) return;
    setValidating(true);
    setError(null);
    try {
      const data = await apiClient.validateTests({
        source_code: sourceCode,
        test_code: testCode,
        language,
        generated_test_id: generated?.generated_test_id ?? null,
        run_in_sandbox: true,
      });
      setValidation(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to validate tests.");
    } finally {
      setValidating(false);
    }
  };

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Automated Unit Test Generator & Validator</h1>
          <p className="page-subtitle">
            Generate normal, boundary, and invalid-input Pytest suites, inspect the code, and validate safely.
          </p>
        </div>
      </div>

      <div className="card" style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
        <div className="form-row">
          <div className="field">
            <label htmlFor="testgen-language">Language</label>
            <select
              id="testgen-language"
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
            <label htmlFor="testgen-filename">Module Filename</label>
            <input
              id="testgen-filename"
              className="input"
              value={filename}
              onChange={(e) => setFilename(e.target.value)}
            />
          </div>
        </div>

        <CodeEditorField
          id="testgen-source-code"
          label="Source Code Under Test"
          value={sourceCode}
          onChange={setSourceCode}
          language={language === "cpp" ? "cpp" : language}
          height="240px"
          theme={theme}
        />

        <div className="form-row">
          <button
            type="button"
            className="btn btn-primary"
            disabled={generating}
            onClick={() => void handleGenerate()}
          >
            {generating ? "Generating Tests..." : "Generate Pytest Cases"}
          </button>
          <button
            type="button"
            className="btn"
            disabled={validating || !testCode.trim()}
            onClick={() => void handleValidate()}
          >
            {validating ? "Validating..." : "Validate Generated Tests"}
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {generated && (
        <>
          {generated.ai_notice && (
            <InfoBanner variant="warning" message={generated.ai_notice} />
          )}

          <div className="card">
            <div className="card-title">
              <span>Suggested Test Cases ({generated.suggested_cases.length})</span>
              <span
                className={`badge ${
                  generated.ai_used ? "badge-ai" : "badge-deterministic"
                }`}
              >
                {generated.ai_used ? `AI • ${generated.ai_model}` : "AST Scaffold"}
              </span>
            </div>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Test Name</th>
                    <th>Category</th>
                    <th>Target</th>
                    <th>Input</th>
                    <th>Expected Behavior</th>
                  </tr>
                </thead>
                <tbody>
                  {generated.suggested_cases.map((tc) => (
                    <tr key={tc.name}>
                      <td>
                        <code>{tc.name}</code>
                      </td>
                      <td>
                        <span className="badge badge-info">{tc.category}</span>
                      </td>
                      <td>
                        <code>{tc.target_function}</code>
                      </td>
                      <td>
                        <code>{tc.sample_input}</code>
                      </td>
                      <td>{tc.expected_behavior}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card">
            <CodeEditorField
              id="testgen-preview-code"
              label="Pytest Preview (Editable Before Validation)"
              value={testCode}
              onChange={setTestCode}
              language="python"
              height="260px"
              theme={theme}
            />
          </div>
        </>
      )}

      {validation && (
        <div className="card" style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
          <div className="card-title">
            <span>Validation Results</span>
            <span
              className={`badge ${
                validation.validation_status === "passed" ||
                validation.validation_status === "syntax_valid"
                  ? "badge-deterministic"
                  : "badge-critical"
              }`}
            >
              {validation.validation_status}
            </span>
          </div>

          <div className="status-strip">
            <span className="status-pill">
              Source Syntax: {validation.source_syntax_valid ? "Valid" : "Invalid"}
            </span>
            <span className="status-pill">
              Test Syntax: {validation.test_syntax_valid ? "Valid" : "Invalid"}
            </span>
            <span className="status-pill">
              AST Structure: {validation.test_structure_valid ? "Valid" : "Invalid"}
            </span>
            <span className="status-pill">
              Tests Found: {validation.discovered_test_functions.length}
            </span>
          </div>

          {validation.validation_errors.length > 0 && (
            <ul style={{ margin: 0, paddingLeft: "1.2rem", color: "var(--danger)" }}>
              {validation.validation_errors.map((err) => (
                <li key={err}>{err}</li>
              ))}
            </ul>
          )}

          {validation.execution_report.notice && (
            <InfoBanner variant="info" message={validation.execution_report.notice} />
          )}

          {validation.execution_report.executed && (
            <div className="status-strip">
              <span className="badge badge-deterministic">
                Passed: {validation.execution_report.passed_count}
              </span>
              <span className="badge badge-critical">
                Failed: {validation.execution_report.failed_count}
              </span>
              <span className="badge badge-medium">
                Errors: {validation.execution_report.error_count}
              </span>
            </div>
          )}

          {validation.execution_report.stdout && (
            <pre className="code-block">{validation.execution_report.stdout}</pre>
          )}
        </div>
      )}
    </>
  );
}
