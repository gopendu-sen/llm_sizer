import { ChangeEvent, useEffect, useMemo, useState } from "react";

import { SizerApiClient } from "./api/client";
import type {
  HealthResponse,
  IngestCsvResponse,
  PredictResponse,
  RubricResponse,
  VectorStoreStatus
} from "./types/api";


function resolveApiBaseUrl(): string {
  return (import.meta.env.VITE_API_BASE_URL ?? "").trim();
}

function pretty(value: unknown): string {
  return JSON.stringify(value, null, 2);
}

function parseDetail(error: unknown): string {
  if (error instanceof Error) {
    return error.message;
  }
  return String(error);
}

export default function App() {
  const client = useMemo(() => new SizerApiClient(resolveApiBaseUrl()), []);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [configDump, setConfigDump] = useState<Record<string, unknown> | null>(null);
  const [store, setStore] = useState<VectorStoreStatus | null>(null);
  const [rubric, setRubric] = useState<RubricResponse | null>(null);
  const [rubricText, setRubricText] = useState("");

  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [resetOnCsvIngest, setResetOnCsvIngest] = useState(true);
  const [csvResult, setCsvResult] = useState<IngestCsvResponse | null>(null);

  const [predictInput, setPredictInput] = useState("");
  const [predictResult, setPredictResult] = useState<PredictResponse | null>(null);

  const [statusMessage, setStatusMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");

  const [loadingStatus, setLoadingStatus] = useState(false);
  const [uploadingCsv, setUploadingCsv] = useState(false);
  const [resettingStore, setResettingStore] = useState(false);
  const [predicting, setPredicting] = useState(false);
  const [loadingRubric, setLoadingRubric] = useState(false);
  const [validatingRubric, setValidatingRubric] = useState(false);
  const [savingRubric, setSavingRubric] = useState(false);

  const refreshStatus = async () => {
    setLoadingStatus(true);
    setErrorMessage("");
    try {
      const [healthPayload, configPayload, storePayload] = await Promise.all([
        client.health(),
        client.configDump(),
        client.vectorStoreStatus()
      ]);
      setHealth(healthPayload);
      setConfigDump(configPayload);
      setStore(storePayload);
    } catch (error) {
      setErrorMessage(parseDetail(error));
    } finally {
      setLoadingStatus(false);
    }
  };

  const loadRubric = async () => {
    setLoadingRubric(true);
    setErrorMessage("");
    try {
      const payload = await client.getRubric();
      setRubric(payload);
      setRubricText(payload.yaml_text);
    } catch (error) {
      setErrorMessage(parseDetail(error));
    } finally {
      setLoadingRubric(false);
    }
  };

  useEffect(() => {
    void (async () => {
      await refreshStatus();
      await loadRubric();
    })();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const onCsvFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] ?? null;
    setCsvFile(file);
  };

  const ingestCsv = async () => {
    if (!csvFile) {
      setErrorMessage("Select a CSV file first.");
      return;
    }
    setUploadingCsv(true);
    setErrorMessage("");
    setStatusMessage("");
    try {
      const result = await client.ingestCsv(csvFile, resetOnCsvIngest);
      setCsvResult(result);
      setStatusMessage(
        `CSV ingested: ${result.ingested_rows} rows (skipped ${result.skipped_rows}), vector count=${result.vector_store_count}.`
      );
      setStore({
        collection: result.collection,
        count: result.vector_store_count,
        chroma_dir: store?.chroma_dir ?? health?.chroma_dir ?? ""
      });
      await refreshStatus();
    } catch (error) {
      setErrorMessage(parseDetail(error));
    } finally {
      setUploadingCsv(false);
    }
  };

  const resetStore = async () => {
    setResettingStore(true);
    setErrorMessage("");
    setStatusMessage("");
    try {
      const payload = await client.resetVectorStore();
      setStore(payload);
      setStatusMessage(`Vector store reset complete. Collection=${payload.collection}, count=${payload.count}.`);
    } catch (error) {
      setErrorMessage(parseDetail(error));
    } finally {
      setResettingStore(false);
    }
  };

  const runPrediction = async () => {
    if (!predictInput.trim()) {
      setErrorMessage("Enter intake request text before prediction.");
      return;
    }
    setPredicting(true);
    setErrorMessage("");
    setStatusMessage("");
    try {
      const payload = await client.predict({ raw_text: predictInput });
      setPredictResult(payload);
      const decision = payload.decision;
      setStatusMessage(
        `Decision: action=${decision.action}, predicted_size=${decision.predicted_size}` +
          (decision.reason ? `, reason=${decision.reason}` : "")
      );
    } catch (error) {
      setErrorMessage(parseDetail(error));
    } finally {
      setPredicting(false);
    }
  };

  const validateRubric = async () => {
    setValidatingRubric(true);
    setErrorMessage("");
    setStatusMessage("");
    try {
      const result = await client.updateRubric({ yaml_text: rubricText, validate_only: true });
      setStatusMessage(
        `Rubric valid. title=${result.title ?? "(none)"}, sizes=${result.size_count ?? 0}.`
      );
    } catch (error) {
      setErrorMessage(parseDetail(error));
    } finally {
      setValidatingRubric(false);
    }
  };

  const saveRubric = async () => {
    setSavingRubric(true);
    setErrorMessage("");
    setStatusMessage("");
    try {
      const result = await client.updateRubric({ yaml_text: rubricText, validate_only: false });
      setStatusMessage(`Rubric saved at ${result.path ?? "(unknown path)"}.`);
      await loadRubric();
    } catch (error) {
      setErrorMessage(parseDetail(error));
    } finally {
      setSavingRubric(false);
    }
  };

  const importRubricFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    const text = await file.text();
    setRubricText(text);
    setStatusMessage(`Loaded rubric from ${file.name}.`);
    event.target.value = "";
  };

  const exportRubricFile = () => {
    const blob = new Blob([rubricText], { type: "application/x-yaml" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "rubric.yml";
    anchor.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="page">
      <header className="header">
        <h1>Request T-Shirt Sizer</h1>
        <p>CSV ingest, vector store rebuild, sizing estimation, and rubric criteria updates.</p>
      </header>

      {errorMessage ? <div className="banner banner-error">{errorMessage}</div> : null}
      {statusMessage ? <div className="banner banner-ok">{statusMessage}</div> : null}

      <section className="card">
        <div className="card-head">
          <h2>Runtime Status</h2>
          <button type="button" onClick={() => void refreshStatus()} disabled={loadingStatus}>
            {loadingStatus ? "Refreshing..." : "Refresh"}
          </button>
        </div>
        <div className="status-grid">
          <div><strong>API:</strong> {health?.status ?? "unknown"}</div>
          <div><strong>Config:</strong> {health?.config_path ?? "n/a"}</div>
          <div><strong>Collection:</strong> {store?.collection ?? health?.collection ?? "n/a"}</div>
          <div><strong>Vector Count:</strong> {store?.count ?? "n/a"}</div>
          <div><strong>LLM:</strong> {health?.llm_model ?? "n/a"} @ {health?.llm_endpoint ?? "n/a"}</div>
          <div><strong>Embeddings:</strong> {health?.embeddings_model ?? "n/a"} @ {health?.embeddings_endpoint ?? "n/a"}</div>
        </div>
        <details>
          <summary>Effective Config JSON</summary>
          <pre>{configDump ? pretty(configDump) : "{}"}</pre>
        </details>
      </section>

      <section className="card">
        <div className="card-head">
          <h2>CSV Ingest / Rebuild Vector Store</h2>
          <button type="button" onClick={() => void resetStore()} disabled={resettingStore}>
            {resettingStore ? "Resetting..." : "Reset Store"}
          </button>
        </div>
        <div className="form-row">
          <input type="file" accept=".csv,text/csv" onChange={onCsvFileChange} />
          <label className="checkbox">
            <input
              type="checkbox"
              checked={resetOnCsvIngest}
              onChange={(event) => setResetOnCsvIngest(event.target.checked)}
            />
            Reset store before ingest
          </label>
          <button type="button" onClick={() => void ingestCsv()} disabled={uploadingCsv || !csvFile}>
            {uploadingCsv ? "Uploading..." : "Ingest CSV"}
          </button>
        </div>
        <p className="muted">Required columns: `record_id`, `raw_text`, `label_size`.</p>
        {csvResult ? (
          <pre>{pretty(csvResult)}</pre>
        ) : null}
      </section>

      <section className="card">
        <h2>T-Shirt Estimation</h2>
        <textarea
          value={predictInput}
          onChange={(event) => setPredictInput(event.target.value)}
          rows={10}
          placeholder="Paste intake request text here..."
        />
        <div className="form-row">
          <button type="button" onClick={() => void runPrediction()} disabled={predicting || !predictInput.trim()}>
            {predicting ? "Estimating..." : "Estimate Size"}
          </button>
        </div>
        {predictResult ? (
          <>
            <div className="decision">
              <strong>Action:</strong> {predictResult.decision.action} |{" "}
              <strong>Predicted Size:</strong> {predictResult.decision.predicted_size}
              {predictResult.decision.reason ? (
                <>
                  {" "} | <strong>Reason:</strong> {predictResult.decision.reason}
                </>
              ) : null}
            </div>
            <details>
              <summary>Estimation Trace</summary>
              <pre>{pretty(predictResult.estimation_trace ?? {})}</pre>
            </details>
            <details>
              <summary>Full Prediction JSON</summary>
              <pre>{pretty(predictResult)}</pre>
            </details>
          </>
        ) : null}
      </section>

      <section className="card">
        <div className="card-head">
          <h2>Rubric Criteria</h2>
          <div className="button-group">
            <button type="button" onClick={() => void loadRubric()} disabled={loadingRubric}>
              {loadingRubric ? "Loading..." : "Reload"}
            </button>
            <button type="button" onClick={() => void validateRubric()} disabled={validatingRubric || !rubricText.trim()}>
              {validatingRubric ? "Validating..." : "Validate"}
            </button>
            <button type="button" onClick={() => void saveRubric()} disabled={savingRubric || !rubricText.trim()}>
              {savingRubric ? "Saving..." : "Save"}
            </button>
            <label className="button-like">
              Import
              <input type="file" accept=".yml,.yaml,text/yaml,text/plain" onChange={(event) => void importRubricFile(event)} />
            </label>
            <button type="button" onClick={exportRubricFile} disabled={!rubricText.trim()}>
              Export
            </button>
          </div>
        </div>
        <p className="muted">Rubric path: {rubric?.path ?? "unknown"}</p>
        <textarea
          value={rubricText}
          onChange={(event) => setRubricText(event.target.value)}
          rows={16}
          placeholder="Rubric YAML..."
        />
      </section>
    </div>
  );
}
