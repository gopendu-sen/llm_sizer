export interface HealthResponse {
  status: string;
  config_path: string;
  config_version: string;
  collection: string;
  chroma_dir: string;
  llm_endpoint: string;
  llm_model: string;
  embeddings_endpoint: string;
  embeddings_model: string;
}

export interface VectorStoreStatus {
  collection: string;
  count: number;
  chroma_dir: string;
}

export interface IngestCsvResponse {
  filename?: string;
  ingested_rows: number;
  skipped_rows: number;
  reset_store: boolean;
  collection: string;
  vector_store_count: number;
}

export interface RubricResponse {
  path: string;
  yaml_text: string;
}

export interface RubricUpdateRequest {
  yaml_text: string;
  validate_only?: boolean;
}

export interface RubricUpdateResponse {
  valid?: boolean;
  saved?: boolean;
  path?: string;
  title?: string;
  size_count?: number;
}

export interface PredictRequest {
  raw_text: string;
}

export interface PredictDecision {
  action: string;
  predicted_size: string;
  reason?: string;
  top2?: string;
}

export interface PredictResponse {
  decision: PredictDecision;
  ensemble: Record<string, unknown>;
  estimation_trace?: Record<string, unknown>;
  [key: string]: unknown;
}
