import type {
  AIStatusResponse,
  CodeAnalysisResponse,
  DashboardMetricsResponse,
  DebugExplainResponse,
  HealthResponse,
  ReviewDetailResponse,
  ReviewHistoryResponse,
  SupportedLanguage,
  TestGenerateResponse,
  TestValidateResponse,
} from "../types/api";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";

export class ApiClientError extends Error {
  status: number;
  errorCode: string;

  constructor(message: string, status = 500, errorCode = "API_ERROR") {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.errorCode = errorCode;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });
  } catch (err) {
    throw new ApiClientError(
      err instanceof Error
        ? `Network error reaching backend API: ${err.message}`
        : "Network error reaching backend API.",
      0,
      "NETWORK_ERROR"
    );
  }

  const text = await response.text();
  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = null;
    }
  }

  if (!response.ok) {
    const errObj =
      parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : {};
    const msg =
      typeof errObj.message === "string"
        ? errObj.message
        : `Request failed with HTTP ${response.status}`;
    const code =
      typeof errObj.error_code === "string" ? errObj.error_code : "HTTP_ERROR";
    throw new ApiClientError(msg, response.status, code);
  }

  return parsed as T;
}

export const apiClient = {
  getHealth(): Promise<HealthResponse> {
    return requestJson<HealthResponse>("/health");
  },

  getAiStatus(): Promise<AIStatusResponse> {
    return requestJson<AIStatusResponse>("/api/v1/ai/status");
  },

  getDashboardMetrics(): Promise<DashboardMetricsResponse> {
    return requestJson<DashboardMetricsResponse>("/api/v1/dashboard/metrics");
  },

  analyzeCode(payload: {
    source_code: string;
    language: SupportedLanguage;
    filename?: string;
    include_ruff?: boolean;
    include_semgrep?: boolean;
  }): Promise<CodeAnalysisResponse> {
    return requestJson<CodeAnalysisResponse>("/api/v1/code/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  createCodeReview(payload: {
    source_code: string;
    language: SupportedLanguage;
    filename?: string;
    project_name?: string;
    include_ruff?: boolean;
    include_semgrep?: boolean;
    use_ai?: boolean;
  }): Promise<ReviewDetailResponse> {
    return requestJson<ReviewDetailResponse>("/api/v1/code/review", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  listReviews(params: {
    page?: number;
    page_size?: number;
    language?: string;
    severity?: string;
  }): Promise<ReviewHistoryResponse> {
    const qs = new URLSearchParams();
    if (params.page) qs.set("page", String(params.page));
    if (params.page_size) qs.set("page_size", String(params.page_size));
    if (params.language) qs.set("language", params.language);
    if (params.severity) qs.set("severity", params.severity);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<ReviewHistoryResponse>(`/api/v1/reviews${suffix}`);
  },

  getReviewDetail(reviewId: string): Promise<ReviewDetailResponse> {
    return requestJson<ReviewDetailResponse>(`/api/v1/reviews/${reviewId}`);
  },

  deleteReview(reviewId: string): Promise<{ deleted: boolean; review_id: string }> {
    return requestJson<{ deleted: boolean; review_id: string }>(
      `/api/v1/reviews/${reviewId}`,
      { method: "DELETE" }
    );
  },

  explainDebugError(payload: {
    error_message: string;
    stack_trace?: string;
    language: SupportedLanguage;
    source_code?: string;
    use_ai?: boolean;
  }): Promise<DebugExplainResponse> {
    return requestJson<DebugExplainResponse>("/api/v1/debug/explain", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  generateTests(payload: {
    source_code: string;
    language: SupportedLanguage;
    filename?: string;
    use_ai?: boolean;
  }): Promise<TestGenerateResponse> {
    return requestJson<TestGenerateResponse>("/api/v1/tests/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  validateTests(payload: {
    source_code: string;
    test_code: string;
    language: SupportedLanguage;
    generated_test_id?: string | null;
    run_in_sandbox?: boolean;
  }): Promise<TestValidateResponse> {
    return requestJson<TestValidateResponse>("/api/v1/tests/validate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
};
