import type {
  HealthResponse,
  IngestCsvResponse,
  PredictRequest,
  PredictResponse,
  RubricResponse,
  RubricUpdateRequest,
  RubricUpdateResponse,
  VectorStoreStatus
} from "../types/api";


function errorMessage(text: string, fallback: string): string {
  const trimmed = text.trim();
  return trimmed || fallback;
}


export class SizerApiClient {
  private readonly baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl.trim().replace(/\/+$/, "");
  }

  private url(path: string): string {
    return this.baseUrl ? `${this.baseUrl}${path}` : path;
  }

  private async request(path: string, init: RequestInit = {}): Promise<Response> {
    return fetch(this.url(path), init);
  }

  async health(): Promise<HealthResponse> {
    const response = await this.request("/health");
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(errorMessage(detail, `Health check failed (${response.status})`));
    }
    return (await response.json()) as HealthResponse;
  }

  async configDump(): Promise<Record<string, unknown>> {
    const response = await this.request("/config");
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(errorMessage(detail, `Config load failed (${response.status})`));
    }
    return (await response.json()) as Record<string, unknown>;
  }

  async vectorStoreStatus(): Promise<VectorStoreStatus> {
    const response = await this.request("/vector_store");
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(errorMessage(detail, `Vector store status failed (${response.status})`));
    }
    return (await response.json()) as VectorStoreStatus;
  }

  async resetVectorStore(): Promise<VectorStoreStatus & { reset: boolean }> {
    const response = await this.request("/vector_store/reset", { method: "POST" });
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(errorMessage(detail, `Vector store reset failed (${response.status})`));
    }
    return (await response.json()) as VectorStoreStatus & { reset: boolean };
  }

  async ingestCsv(file: File, resetStore: boolean): Promise<IngestCsvResponse> {
    const form = new FormData();
    form.append("file", file);
    form.append("reset_store", String(resetStore));
    const response = await this.request("/ingest_csv", {
      method: "POST",
      body: form
    });
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(errorMessage(detail, `CSV ingest failed (${response.status})`));
    }
    return (await response.json()) as IngestCsvResponse;
  }

  async predict(payload: PredictRequest): Promise<PredictResponse> {
    const response = await this.request("/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(errorMessage(detail, `Prediction failed (${response.status})`));
    }
    return (await response.json()) as PredictResponse;
  }

  async getRubric(): Promise<RubricResponse> {
    const response = await this.request("/rubric");
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(errorMessage(detail, `Rubric load failed (${response.status})`));
    }
    return (await response.json()) as RubricResponse;
  }

  async updateRubric(payload: RubricUpdateRequest): Promise<RubricUpdateResponse> {
    const response = await this.request("/rubric", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(errorMessage(detail, `Rubric update failed (${response.status})`));
    }
    return (await response.json()) as RubricUpdateResponse;
  }
}
