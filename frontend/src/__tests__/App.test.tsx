import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";

function mockJsonResponse(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("AI-Assisted Code Review Platform Frontend", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    window.localStorage.clear();
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  function setupDefaultTopbarMocks(extraHandler?: (url: string, init?: RequestInit) => Response | null) {
    fetchMock.mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/health")) {
        return mockJsonResponse({
          status: "healthy",
          app_name: "AI-Assisted Code Review & Debugging Platform",
          version: "0.1.0",
          environment: "testing",
          timestamp: "2026-12-07T08:00:00Z",
          checks: {
            api: "ok",
            database: "ok",
            ai_mode: "disabled",
            sandbox_mode: "disabled",
          },
        });
      }
      if (url.endsWith("/api/v1/ai/status")) {
        return mockJsonResponse({
          enabled: true,
          provider: "ollama",
          configured_model: "qwen2.5-coder:1.5b",
          base_url: "http://localhost:11434",
          reachable: false,
          model_available: false,
          available_models: [],
          detail: "Ollama unreachable",
        });
      }
      if (extraHandler) {
        const res = extraHandler(url, init);
        if (res) return res;
      }
      return mockJsonResponse({ message: "Not mocked" }, 404);
    });
  }

  it("renders dashboard metrics from real backend API and toggles theme", async () => {
    const user = userEvent.setup();
    setupDefaultTopbarMocks((url) => {
      if (url.endsWith("/api/v1/dashboard/metrics")) {
        return mockJsonResponse({
          total_reviews: 3,
          total_submissions: 3,
          total_issues: 7,
          critical_findings: 1,
          high_findings: 2,
          medium_findings: 2,
          low_findings: 2,
          info_findings: 0,
          language_breakdown: { python: 3 },
          recent_reviews: [
            {
              review_id: "rev-1",
              submission_id: "sub-1",
              filename: "two_sum.py",
              language: "python",
              project_name: "dsa",
              status: "completed",
              syntax_valid: true,
              ai_used: false,
              ai_model: null,
              total_findings: 2,
              critical_count: 1,
              high_count: 0,
              medium_count: 1,
              low_count: 0,
              info_count: 0,
              highest_severity: "critical",
              created_at: "2026-12-07T08:00:00Z",
            },
          ],
          daily_trends: [{ date: "2026-12-07", review_count: 3, issue_count: 7 }],
        });
      }
      return null;
    });

    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText("two_sum.py")).toBeInTheDocument();
    expect(screen.getByText(/Static Fallback Mode/i)).toBeInTheDocument();
    expect(screen.getByText("Total Issues Detected")).toBeInTheDocument();

    const themeBtn = screen.getByRole("button", { name: /toggle color theme/i });
    await user.click(themeBtn);
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
  });

  it("runs static analysis and full review with AI fallback notice on Code Review page", async () => {
    const user = userEvent.setup();
    setupDefaultTopbarMocks((url) => {
      if (url.endsWith("/api/v1/code/review")) {
        return mockJsonResponse(
          {
            review_id: "rev-99",
            submission_id: "sub-99",
            filename: "duplicates.py",
            language: "python",
            project_name: null,
            source_code: "def f(x=[]): return x",
            code_hash: "abc",
            line_count: 1,
            byte_size: 20,
            status: "completed",
            syntax_valid: true,
            ai_used: false,
            ai_model: null,
            ai_summary: null,
            ai_feedback: null,
            ai_notice: "AI service unavailable. Deterministic static analysis completed.",
            total_findings: 1,
            severity_counts: { critical: 0, high: 1, medium: 0, low: 0, info: 0 },
            findings: [
              {
                source_tool: "python_ast",
                category: "bug_risk",
                severity: "high",
                line_number: 1,
                column_number: null,
                end_line_number: null,
                rule_id: "AST-MUTABLE-DEFAULT",
                message: "Function 'f' uses a mutable default argument.",
                suggestion: "Use None default.",
                is_deterministic: true,
              },
            ],
            complexity: {
              total_functions: 1,
              max_cyclomatic_complexity: 3,
              average_cyclomatic_complexity: 3.0,
              maintainability_index: 82.5,
              functions: [
                {
                  name: "find_duplicates",
                  line_number: 1,
                  end_line_number: 7,
                  cyclomatic_complexity: 3,
                  complexity_rank: "A",
                  max_loop_depth: 2,
                  has_recursion: false,
                  recursive_call_count: 0,
                  estimated_time_complexity: "O(n^2) (heuristic)",
                  estimated_space_complexity: "O(n) (heuristic)",
                  is_heuristic: true,
                  assumptions: ["Assumes linear bounds"],
                  inefficient_patterns: ["Nested loop structure (depth 2)"],
                },
              ],
              disclaimer: "Heuristic estimate.",
            },
            tools: [
              {
                tool_name: "python_ast",
                available: true,
                executed: true,
                findings_count: 1,
                note: null,
              },
            ],
            limitations: ["Cannot detect every logical bug."],
            generated_tests: [],
            created_at: "2026-12-07T08:00:00Z",
            updated_at: "2026-12-07T08:00:00Z",
          },
          201
        );
      }
      return null;
    });

    render(
      <MemoryRouter initialEntries={["/review"]}>
        <App />
      </MemoryRouter>
    );

    const runBtn = screen.getByRole("button", { name: /Run AI \+ Static Review & Save/i });
    await user.click(runBtn);

    expect(
      await screen.findByText(/Function 'f' uses a mutable default argument/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/O\(n\^2\) \(heuristic\)/i)).toBeInTheDocument();
    expect(
      screen.getByText(/AI service unavailable\. Deterministic static analysis completed/i)
    ).toBeInTheDocument();
  });

  it("explains errors on the Debugging Assistant page", async () => {
    const user = userEvent.setup();
    setupDefaultTopbarMocks((url) => {
      if (url.endsWith("/api/v1/debug/explain")) {
        return mockJsonResponse({
          session_id: "dbg-1",
          language: "python",
          error_type: "ZeroDivisionError",
          error_message: "ZeroDivisionError: division by zero",
          frames: [
            {
              filename: "metrics.py",
              line_number: 3,
              function_name: "average",
              code_line: "return sum(nums) / len(nums)",
            },
          ],
          origin_line: 3,
          origin_context: ">    3 |     return sum(nums) / len(nums)",
          explanation: "Division denominator was zero.",
          likely_root_cause: "Empty nums list.",
          suggested_fixes: ["Check `if not nums: return 0.0`."],
          corrected_code: null,
          change_explanation: null,
          ai_used: false,
          ai_model: null,
          ai_notice: "Showing deterministic error analysis.",
          is_deterministic: true,
          disclaimer: "Verify before applying.",
          created_at: "2026-12-07T08:00:00Z",
        });
      }
      return null;
    });

    render(
      <MemoryRouter initialEntries={["/debug"]}>
        <App />
      </MemoryRouter>
    );

    await user.click(screen.getByRole("button", { name: /Explain Error/i }));

    expect(await screen.findByText(/Division denominator was zero\./i)).toBeInTheDocument();
    expect(screen.getByText(/Empty nums list\./i)).toBeInTheDocument();
  });

  it("generates and validates unit tests on Test Generator page", async () => {
    const user = userEvent.setup();
    setupDefaultTopbarMocks((url) => {
      if (url.endsWith("/api/v1/tests/generate")) {
        return mockJsonResponse(
          {
            generated_test_id: "gt-1",
            submission_id: "sub-1",
            language: "python",
            filename: "search.py",
            detected_functions: ["binary_search"],
            suggested_cases: [
              {
                name: "test_binary_search_normal_case",
                category: "normal",
                target_function: "binary_search",
                description: "Finds present element",
                sample_input: "binary_search([1, 2, 3], 2)",
                expected_behavior: "Returns index 1",
                is_deterministic: true,
              },
            ],
            pytest_code: "def test_binary_search_normal_case():\n    assert True\n",
            syntax_valid: true,
            ai_used: false,
            ai_model: null,
            ai_notice: "Generated deterministic AST-based Pytest suite.",
            validation_status: "pending",
            created_at: "2026-12-07T08:00:00Z",
          },
          201
        );
      }
      if (url.endsWith("/api/v1/tests/validate")) {
        return mockJsonResponse({
          generated_test_id: "gt-1",
          source_syntax_valid: true,
          test_syntax_valid: true,
          test_structure_valid: true,
          discovered_test_functions: ["test_binary_search_normal_case"],
          validation_errors: [],
          validation_status: "syntax_valid",
          execution_report: {
            sandbox_enabled: false,
            docker_available: false,
            executed: false,
            timed_out: false,
            exit_code: null,
            passed_count: 0,
            failed_count: 0,
            error_count: 0,
            stdout: null,
            stderr: null,
            security_controls: ["--network=none"],
            notice: "Sandbox disabled; static validation only.",
          },
          validated_at: "2026-12-07T08:00:00Z",
        });
      }
      return null;
    });

    render(
      <MemoryRouter initialEntries={["/tests"]}>
        <App />
      </MemoryRouter>
    );

    await user.click(screen.getByRole("button", { name: /Generate Pytest Cases/i }));
    expect(await screen.findByText("test_binary_search_normal_case")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Validate Generated Tests/i }));
    expect(await screen.findByText("syntax_valid")).toBeInTheDocument();
    expect(screen.getByText(/Sandbox disabled; static validation only/i)).toBeInTheDocument();
  });

  it("loads and deletes a review on Review History page", async () => {
    const user = userEvent.setup();
    let deleted = false;
    setupDefaultTopbarMocks((url, init) => {
      if (url.includes("/api/v1/reviews") && init?.method === "DELETE") {
        deleted = true;
        return mockJsonResponse({ deleted: true, review_id: "rev-1" });
      }
      if (url.includes("/api/v1/reviews?")) {
        return mockJsonResponse({
          items: deleted
            ? []
            : [
                {
                  review_id: "rev-1",
                  submission_id: "sub-1",
                  filename: "legacy.py",
                  language: "python",
                  project_name: null,
                  status: "completed",
                  syntax_valid: true,
                  ai_used: false,
                  ai_model: null,
                  total_findings: 1,
                  critical_count: 0,
                  high_count: 0,
                  medium_count: 1,
                  low_count: 0,
                  info_count: 0,
                  highest_severity: "medium",
                  created_at: "2026-12-07T08:00:00Z",
                },
              ],
          total: deleted ? 0 : 1,
          page: 1,
          page_size: 10,
          total_pages: deleted ? 0 : 1,
        });
      }
      return null;
    });

    render(
      <MemoryRouter initialEntries={["/history"]}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText("legacy.py")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^Delete$/i }));

    await waitFor(() => {
      expect(screen.getByText(/No matching reviews found/i)).toBeInTheDocument();
    });
  });

  it("renders stored code, findings, AI suggestion, and tests on Review Details page", async () => {
    setupDefaultTopbarMocks((url) => {
      if (url.endsWith("/api/v1/reviews/rev-detail-1")) {
        return mockJsonResponse({
          review_id: "rev-detail-1",
          submission_id: "sub-1",
          filename: "sort_algo.py",
          language: "python",
          project_name: "algos",
          source_code: "def bubble_sort(arr):\n    return arr\n",
          code_hash: "hash123",
          line_count: 2,
          byte_size: 35,
          status: "completed",
          syntax_valid: true,
          ai_used: true,
          ai_model: "qwen2.5-coder:1.5b",
          ai_summary: "Algorithm is currently a stub.",
          ai_feedback: {
            summary: "Algorithm is currently a stub.",
            potential_bugs: [],
            improvements: [
              {
                title: "Implement comparison loop",
                severity: "medium",
                category: "logic",
                line_number: 1,
                explanation: "Returns unsorted input directly.",
                why_it_matters: "Does not sort elements.",
                suggested_fix: "arr.sort()",
                is_deterministic: false,
                verification_status: "unverified_suggestion",
              },
            ],
            edge_cases: ["Empty array []"],
            disclaimer: "Unverified AI feedback.",
          },
          ai_notice: null,
          total_findings: 0,
          severity_counts: { critical: 0, high: 0, medium: 0, low: 0, info: 0 },
          findings: [],
          complexity: {
            total_functions: 1,
            max_cyclomatic_complexity: 1,
            average_cyclomatic_complexity: 1.0,
            maintainability_index: 90.0,
            functions: [
              {
                name: "bubble_sort",
                line_number: 1,
                end_line_number: 2,
                cyclomatic_complexity: 1,
                complexity_rank: "A",
                max_loop_depth: 0,
                has_recursion: false,
                recursive_call_count: 0,
                estimated_time_complexity: "O(1) (heuristic)",
                estimated_space_complexity: "O(1) (heuristic)",
                is_heuristic: true,
                assumptions: [],
                inefficient_patterns: [],
              },
            ],
            disclaimer: "Heuristic estimate.",
          },
          tools: [],
          limitations: ["Static scope"],
          generated_tests: [
            {
              id: "gt-10",
              test_code: "def test_sort():\n    assert True\n",
              validation_status: "syntax_valid",
              execution_report: null,
              created_at: "2026-12-07T08:00:00Z",
            },
          ],
          created_at: "2026-12-07T08:00:00Z",
          updated_at: "2026-12-07T08:00:00Z",
        });
      }
      return null;
    });

    render(
      <MemoryRouter initialEntries={["/reviews/rev-detail-1"]}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText(/Review Details: sort_algo\.py/i)).toBeInTheDocument();
    expect(screen.getByText(/Implement comparison loop/i)).toBeInTheDocument();
    expect(screen.getByText(/Unverified AI Suggestion/i)).toBeInTheDocument();
    expect(screen.getByText(/Status: syntax_valid/i)).toBeInTheDocument();
  });
});
