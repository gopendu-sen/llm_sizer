# Request T-Shirt Sizer Runbook

This runbook is for support teams and operators.
It explains how to start the system, check health, handle common failures, and collect the right information before escalating.

## 1. What This Runbook Covers

Use this document when you need to:

- Start the backend API
- Start the web UI
- Confirm the local LLM service is reachable
- Rebuild the vector store from a CSV file
- Test a prediction
- Validate or save rubric changes
- Troubleshoot common issues

## 2. System Overview

The system has three moving parts.

| Part | Purpose | Default Address |
| --- | --- | --- |
| Local LLM API | Provides chat completions and embeddings | `http://localhost:8000` |
| Backend API | Main application service | `http://localhost:8088` |
| Web UI | Browser interface for users and support | `http://localhost:5173` |

Important dependency chain:

1. The local LLM API must be available.
2. The backend API depends on the local LLM API.
3. The web UI depends on the backend API.

If the web UI is failing, do not start by debugging the browser.
First confirm the backend is healthy.
Then confirm the local LLM endpoints are reachable.

## 3. Important Files

| File | Why It Matters |
| --- | --- |
| [config.yml](/Users/gurukripa/projects/llm_sizer/config.yml) | Main runtime configuration |
| [configs/rubric.yml](/Users/gurukripa/projects/llm_sizer/configs/rubric.yml) | Current sizing rubric |
| [web_ui/](/Users/gurukripa/projects/llm_sizer/web_ui) | Frontend source and dev server |
| [data/sample_records.csv](/Users/gurukripa/projects/llm_sizer/data/sample_records.csv) | Example CSV format |

## 4. Standard Start Procedure

Follow these steps in order.

### Step 1: Open the project root

```bash
cd /Users/gurukripa/projects/llm_sizer
```

### Step 2: Activate the virtual environment

If the virtual environment already exists:

```bash
source .venv/bin/activate
```

If it does not exist yet:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Step 3: Confirm the configured model endpoints

The current defaults in [config.yml](/Users/gurukripa/projects/llm_sizer/config.yml) are:

- Chat endpoint: `http://localhost:8000/v1/chat/completions`
- Embeddings endpoint: `http://localhost:8000/v1/embeddings`
- Chat model: `qwen2.5`
- Embeddings model: `snowflake-embed`

If the local model server changed, update `config.yml` or use CLI overrides before starting the backend.
If the local model server requires authentication, export `LLM_API_KEY` and `EMBED_API_KEY` before starting the backend.

### Step 4: Start the backend API

```bash
source .venv/bin/activate
python -m sizer_core.api
```

Expected result:

- The terminal stays open
- Uvicorn starts listening on port `8088`
- No startup exception is printed

The backend uses:

- `config.yml` for primary settings
- `.chroma` for the default vector-store directory
- `configs/rubric.yml` for sizing rules

### Step 5: Check backend health

Open another terminal and run:

```bash
curl http://localhost:8088/health
```

Expected output characteristics:

- JSON response
- `"status":"ok"`
- The returned `llm_endpoint` should point to `localhost:8000`
- The returned `embeddings_endpoint` should point to `localhost:8000`

### Step 6: Start the web UI

In a second terminal:

```bash
cd /Users/gurukripa/projects/llm_sizer/web_ui
npm install
npm run dev
```

Expected result:

- The dev server starts successfully
- The UI is available at `http://localhost:5173`

### Step 7: Open the browser

Open:

```text
http://localhost:5173
```

The first card in the UI should show runtime status from the backend.

## 5. Standard Stop Procedure

To stop the services:

1. Go to the terminal running the web UI and press `Ctrl+C`
2. Go to the terminal running the backend API and press `Ctrl+C`

If the local LLM service was started manually, stop it using its own process instructions.

## 6. First-Line Health Checks

These checks should be used before deeper troubleshooting.

### Backend health

```bash
curl http://localhost:8088/health
```

### Effective config

```bash
curl http://localhost:8088/config
```

Use this when you need to confirm:

- Which config file was loaded
- Which endpoints are active
- Which model names are active
- Which collection and Chroma directory are active

### Vector store status

```bash
curl http://localhost:8088/vector_store
```

Use this when you need to confirm:

- Which collection is active
- How many examples are indexed

### Local chat endpoint health check

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen2.5","messages":[{"role":"user","content":"Reply with OK"}]}'
```

Expected result:

- JSON response from the local LLM server
- No connection error

### Local embeddings endpoint health check

```bash
curl -X POST http://localhost:8000/v1/embeddings \
  -H "Content-Type: application/json" \
  -d '{"model":"snowflake-embed","input":"health check"}'
```

Expected result:

- JSON response with embedding data
- No connection error

If either of the model endpoint checks fails, the root problem is outside the main app.
If the model server requires authentication, add the correct `Authorization: Bearer ...` header to both health-check calls.

## 7. Standard Operating Tasks

### Task A: Rebuild the vector store from a CSV file in the GUI

Use this when:

- A new example CSV is provided
- The existing examples are outdated
- The vector store count is zero
- Search results appear stale

Steps:

1. Open the web UI
2. Go to `CSV Ingest / Rebuild Vector Store`
3. Select the CSV file
4. Enable `Reset store before ingest`
5. Click `Ingest CSV`
6. Wait for the success message
7. Confirm the vector count in the runtime status panel

Expected result:

- The ingest response shows how many rows were ingested
- The vector-store count increases

### Task B: Rebuild the vector store using the API

```bash
curl -X POST http://localhost:8088/ingest_csv \
  -F "file=@data/sample_records.csv" \
  -F "reset_store=true"
```

Expected result:

- JSON response with `ingested_rows`
- JSON response with `vector_store_count`

### Task C: Reset the vector store only

Use this carefully.
This removes all indexed examples from the active collection.

```bash
curl -X POST http://localhost:8088/vector_store/reset
```

Expected result:

- JSON response indicating reset completed

### Task D: Test a prediction

```bash
curl -X POST http://localhost:8088/predict \
  -H "Content-Type: application/json" \
  -d '{"raw_text":"Implement a moderate multi-system enhancement with testing and dependency coordination."}'
```

Expected result:

- JSON response containing a `decision`
- Optional `reason`
- `estimation_trace` with supporting details

### Task E: Load the current rubric

```bash
curl http://localhost:8088/rubric
```

Expected result:

- JSON containing `path`
- JSON containing `yaml_text`

### Task F: Validate a rubric without saving

```bash
curl -X PUT http://localhost:8088/rubric \
  -H "Content-Type: application/json" \
  -d '{"yaml_text":"rubric:\n  title: Request T-Shirt Sizing Rubric\n  sizes:\n    - size: S\n      summary: test","validate_only":true}'
```

Expected result:

- JSON containing `"valid": true`

### Task G: Save a rubric

Send the full rubric YAML text through the same endpoint, but use `validate_only:false`.

Important behavior:

- A valid rubric is written to disk
- The backend refreshes rubric content in memory immediately
- A full backend restart is not required for rubric-only changes

## 8. CSV Rules For Support

The CSV must contain these exact columns:

- `record_id`
- `raw_text`
- `label_size`

Rules:

- The file must have a header row
- The file must be UTF-8 encoded
- Empty rows are skipped
- Rows missing required values are skipped
- If all rows are invalid, the request fails

Minimal valid example:

```csv
record_id,raw_text,label_size
REQ-1001,"Minor change in one existing system plus regression testing",XS
REQ-1002,"New capability across multiple systems with dependency coordination",M
```

## 9. Incident Playbooks

### Incident 1: Web UI does not open

Checks:

1. Confirm the backend API is healthy
2. Confirm you are running `npm run dev` inside `web_ui`
3. Confirm `npm install` was run successfully
4. Confirm the browser is opening `http://localhost:5173`

Useful command:

```bash
cd /Users/gurukripa/projects/llm_sizer/web_ui
npm run dev
```

If the backend runs on a different port:

```bash
cd /Users/gurukripa/projects/llm_sizer/web_ui
VITE_API_BASE_URL=http://127.0.0.1:8090 npm run dev
```

### Incident 2: Backend API will not start

Checks:

1. Confirm the virtual environment is active
2. Confirm dependencies are installed
3. Confirm `config.yml` exists
4. Confirm the configured model endpoints are valid
5. Read the startup error in the terminal

Start command:

```bash
source .venv/bin/activate
python -m sizer_core.api
```

### Incident 3: `/health` works but prediction fails

This usually means:

- The backend is alive
- The local model server is not answering properly
- The embeddings or chat endpoint is timing out

Checks:

1. Run the direct chat endpoint test
2. Run the direct embeddings endpoint test
3. Confirm the returned model names match `config.yml`
4. Retry prediction after model health is restored

### Incident 4: CSV ingest fails

Most common causes:

- Wrong column names
- File is not UTF-8 encoded
- Blank required fields
- Empty file

What to collect:

- The file name
- The header row
- The returned API error

### Incident 5: Vector store count is zero after ingest

Checks:

1. Run `curl http://localhost:8088/vector_store`
2. Confirm the active collection name
3. Confirm the active Chroma directory
4. Confirm the CSV ingest returned non-zero `ingested_rows`

If the count stays zero:

- Re-run ingest with `reset_store=true`
- Confirm the backend did not change collections or directories through config overrides

### Incident 6: Rubric validation or save fails

Checks:

1. Confirm the YAML is valid
2. Confirm there is a top-level `rubric` object
3. Confirm `rubric.sizes` exists and is not empty
4. Retry validation before saving

### Incident 7: Results look wrong after updating examples

Most common cause:

- The support user updated the CSV file but did not rebuild the vector store

Resolution:

1. Re-run CSV ingest
2. Enable `Reset store before ingest`
3. Confirm the new vector count
4. Re-test a known sample request

## 10. Change Management

### If `config.yml` changes

Examples:

- LLM endpoint changed
- Embeddings endpoint changed
- Model name changed
- Chroma directory changed
- Collection changed

Required action:

1. Save the config file
2. Restart the backend API
3. Re-run `/health`
4. Confirm the new values are active

### If only the rubric changes

Required action:

- No full backend restart is required when changed through the API or GUI

Recommended validation:

1. Validate the rubric
2. Save the rubric
3. Run one known prediction

### If the example CSV changes

Required action:

1. Rebuild the vector store
2. Confirm vector count
3. Re-test a known request

## 11. Useful Override Commands

### Start backend on another port

```bash
python -m sizer_core.api --port 8090
```

### Override the chat endpoint

```bash
python -m sizer_core.api --llm_endpoint http://localhost:8000/v1/chat/completions
```

### Override the embeddings endpoint

```bash
python -m sizer_core.api --embeddings_endpoint http://localhost:8000/v1/embeddings
```

### Override the Chroma directory

```bash
python -m sizer_core.api --chroma_dir .chroma
```

### Point the web UI at a non-default backend

```bash
cd /Users/gurukripa/projects/llm_sizer/web_ui
VITE_API_BASE_URL=http://127.0.0.1:8090 npm run dev
```

## 12. What To Capture Before Escalating

Collect all of the following:

1. Timestamp of the issue
2. Exact user action that failed
3. Screenshot or copied error message
4. Output of `curl http://localhost:8088/health`
5. Output of `curl http://localhost:8088/vector_store`
6. Whether the local LLM endpoint check passed
7. Whether the embeddings endpoint check passed
8. The CSV file name used, if ingest was involved
9. Whether the rubric was changed recently
10. Any recent edits to `config.yml`

## 13. Validation Commands

Use these when you need a quick confidence check after a change.

Backend tests:

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```

Frontend build:

```bash
cd /Users/gurukripa/projects/llm_sizer/web_ui
npm run build
```

## 14. Plain-English Summary For Support

If you need the shortest possible operating model, remember this:

1. The local LLM server on `localhost:8000` must be running.
2. The backend API on `localhost:8088` must be healthy.
3. The web UI on `localhost:5173` is only a front end to the backend.
4. Updating the CSV requires rebuilding the vector store.
5. Updating the rubric changes how future estimates are judged.
6. If prediction fails, check the model endpoints before checking the browser.
