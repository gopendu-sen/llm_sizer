# Request T-Shirt Sizer

This application helps a team estimate delivery work using T-shirt sizes such as `XS`, `S`, `M`, and `L`.
It does that by combining three things:

1. A local LLM service running on `localhost:8000`
2. A vector store built from past examples in a CSV file
3. A rubric file that explains what each size means

The project has two main parts:

- A backend API that does the actual estimation
- A web UI that support users can use in a browser

This guide is written for non-technical users, support teams, and anyone who needs to operate the system without reading the source code.

## What The System Does

In plain language, the system works like this:

1. You provide historical examples in a CSV file.
2. The system stores those examples in a searchable vector store.
3. A user enters a new request.
4. The system finds similar past examples.
5. The system compares the new request against the sizing rubric.
6. The LLM produces a recommended size and supporting trace information.

Important clarification:

- The system does not fine-tune or retrain the LLM model itself.
- When people say "retrain" in this project, what really happens is "rebuild the vector store from new examples."

## Who Should Read This

- Business users who want to understand what the application does
- Support engineers who need to start, stop, check, or recover the app
- Project owners who need to change endpoints, models, or rubric rules

## Default System Layout

By default, the project expects these services and ports:

| Component | Purpose | Default Address |
| --- | --- | --- |
| Local LLM API | Chat completions and embeddings | `http://localhost:8000` |
| Backend API | Main application logic | `http://localhost:8088` |
| Web UI | Browser-based interface | `http://localhost:5173` |

The backend reads the LLM and embeddings endpoints from [config.yml](/Users/gurukripa/projects/llm_sizer/config.yml).

The current defaults are:

- Chat completions: `http://localhost:8000/v1/chat/completions`
- Embeddings: `http://localhost:8000/v1/embeddings`

## Files That Matter Most

| File | Why It Matters |
| --- | --- |
| [config.yml](/Users/gurukripa/projects/llm_sizer/config.yml) | Main runtime configuration for endpoints, models, storage, and thresholds |
| [configs/rubric.yml](/Users/gurukripa/projects/llm_sizer/configs/rubric.yml) | The sizing rubric that explains what each T-shirt size means |
| [data/sample_records.csv](/Users/gurukripa/projects/llm_sizer/data/sample_records.csv) | Sample training-example CSV format |
| [RUNBOOK.md](/Users/gurukripa/projects/llm_sizer/RUNBOOK.md) | Step-by-step support and recovery guide |
| [web_ui/](/Users/gurukripa/projects/llm_sizer/web_ui) | Browser-based GUI |

## Quick Start For Most Users

If you only need the system running locally, follow these steps in order.

### 1. Open the project folder

Run all commands from:

```bash
cd /Users/gurukripa/projects/llm_sizer
```

### 2. Make sure the local LLM service is available

This project expects an OpenAI-compatible API on `localhost:8000`.

The current `config.yml` points to:

- `http://localhost:8000/v1/chat/completions`
- `http://localhost:8000/v1/embeddings`

If your local model server is not running, prediction and vector-store creation will fail.

If your local model server requires authentication, set these environment variables before starting the backend:

- `LLM_API_KEY`
- `EMBED_API_KEY`

### 3. Create and activate a Python virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 4. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 5. Install web UI dependencies

```bash
cd web_ui
npm install
cd ..
```

Node `18+` is recommended for the web UI.

### 6. Start the backend API

In one terminal:

```bash
source .venv/bin/activate
python -m sizer_core.api
```

What this does:

- Loads [config.yml](/Users/gurukripa/projects/llm_sizer/config.yml)
- Connects to the local LLM API
- Opens or creates the Chroma vector store
- Starts the backend on port `8088`

### 7. Start the web UI

In a second terminal:

```bash
cd web_ui
npm run dev
```

Then open:

```text
http://localhost:5173
```

### 8. Confirm the system is healthy

In a third terminal:

```bash
curl http://localhost:8088/health
```

Expected result:

- A JSON response with `status: ok`
- The active config path
- The active LLM and embeddings endpoints
- The active Chroma collection name

## What You See In The Web UI

The web UI is organized into four functional areas.

### 1. Runtime Status

This section shows:

- Whether the backend API is reachable
- Which config file is loaded
- Which model and embeddings endpoints are active
- Which Chroma collection is in use
- How many records are currently in the vector store

This is the first place support should look when diagnosing an issue.

### 2. CSV Ingest / Rebuild Vector Store

This section is used to load historical examples into the system.

Support should understand the difference between these two actions:

- `Ingest CSV`
  - Reads the CSV file and adds examples into the vector store
- `Reset Store`
  - Deletes the current vector-store contents for the active collection

The checkbox `Reset store before ingest` means:

- Clear the current vector store
- Rebuild it entirely from the uploaded CSV

This is the safest option when replacing the example set.

### 3. T-Shirt Estimation

This section accepts raw request text and returns:

- The recommended size
- The decision action
- The reason, if present
- A detailed `estimation_trace`

The `estimation_trace` is especially useful for support and auditing because it shows how the result was reached.

### 4. Rubric Criteria

This section is used to view, validate, edit, import, export, and save the sizing rubric.

Changing the rubric changes how the system interprets the meaning of each size.

This does not rebuild the model itself, but it does change future predictions.

## CSV Format

The CSV file must contain these exact columns:

- `record_id`
- `raw_text`
- `label_size`

### Required column meaning

| Column | Meaning |
| --- | --- |
| `record_id` | Unique ID for the historical example |
| `raw_text` | The full text of the historical work request |
| `label_size` | The known size for that example, such as `XS`, `S`, `M`, or `L` |

### Minimal example

```csv
record_id,raw_text,label_size
REQ-1001,"Add support for one new shared-platform flow in an existing application with minor code and regression testing",XS
REQ-1002,"Integrate multiple systems and add a new capability with cross-team coordination",M
```

### CSV rules

- The file must be UTF-8 encoded.
- The header row must exist.
- Blank rows are ignored.
- Rows missing `record_id`, `raw_text`, or `label_size` are skipped.
- If every row is invalid, the upload will fail.

## Exact Estimation Flow

This section explains exactly how the estimation happens.

### Plain-language version

1. The system reads the new request text.
2. It tries to pull out structured details such as scope and work signals.
3. It turns the request into embedding queries.
4. It searches the vector store for similar past examples.
5. It creates several curated example packs.
6. It asks the LLM to estimate a size using those packs plus the rubric.
7. It combines the pack results into one final answer.
8. It checks confidence thresholds.
9. If confidence is high enough, it returns a size.
10. If confidence is too low or the request looks too large, it can route to manual review.

### Technical step-by-step version

For each prediction, the backend performs these stages:

1. `extract_request`
   - The system first tries deterministic field extraction.
   - If required details are missing, it uses the LLM to extract them.
2. `derive_rubric_features`
   - The LLM converts the request into normalized rubric-oriented features.
3. `retrieve_candidates`
   - The system builds embeddings for multiple query views such as `full`, `scope`, and `meta`.
   - It queries the Chroma vector store for each view.
   - It aggregates the scores using the configured method.
4. `curate_example_packs`
   - The system creates multiple packs such as nearest, balanced, boundary, rubric-focused, and risk-focused packs.
5. `run_llm_classifiers`
   - The LLM evaluates the request once per pack.
6. `ensemble_probabilities`
   - The pack outputs are combined into one set of probabilities.
7. `apply_gating`
   - Confidence rules are checked.
   - Out-of-scope and manual-routing rules are applied.
8. `return_result`
   - The API returns the final decision and the `estimation_trace`.

### What the confidence gate does

The gate helps prevent the system from sounding more certain than it should.

The current config checks:

- Top result probability
- Margin between the first and second result
- Agreement across pack-level classifiers

If the confidence is too low, the system can return a fallback action instead of a direct size assignment.

## Understanding The Rubric

The rubric lives in [configs/rubric.yml](/Users/gurukripa/projects/llm_sizer/configs/rubric.yml).

It currently defines:

- `XXS`
- `XS`
- `S`
- `M`
- `L`
- Out-of-scope handling for `XL` and `XXL`
- A `MANUAL` bucket for cases that should not be auto-sized

In plain language:

- Smaller sizes describe more limited work
- Larger sizes describe broader, riskier, or more cross-system work
- Very large or unclear work is routed to manual review

### When to change the rubric

Change the rubric when:

- The business definition of `XS`, `S`, `M`, or `L` changes
- The team wants different examples of what each size means
- The support team needs to adjust out-of-scope routing behavior

### When not to change the rubric

Do not change the rubric just because one prediction looked wrong.

In that case, first check:

- Whether the example CSV is current
- Whether the vector store was rebuilt after example changes
- Whether the local LLM is reachable
- Whether the request text itself was incomplete

## Configuration Guide In Plain English

All important runtime settings come from [config.yml](/Users/gurukripa/projects/llm_sizer/config.yml).

Below is what each section means in business language.

| Config Section | Meaning |
| --- | --- |
| `sizes` | Which size labels exist and which ones can be auto-estimated |
| `llm` | Where the chat/completions model lives and how it should be called |
| `embeddings` | Where the embeddings model lives and how it should be called |
| `prompts` | Which prompt and rubric files the app uses |
| `storage` | Where the Chroma vector data is stored |
| `indexing` | Which text views are embedded for historical examples |
| `retrieval` | How example search works |
| `curation` | How the app selects and formats examples before asking the LLM |
| `classifiers` | Which pack strategies are used for independent sizing opinions |
| `ensemble` | How those opinions are combined |
| `gating` | Confidence and manual-routing rules |
| `cache` | Whether cached intermediate outputs are stored locally |

### Most commonly changed settings

These are the fields support or administrators are most likely to change.

| Setting | Current Value | Why You Might Change It |
| --- | --- | --- |
| `tshirt_sizer.llm.endpoint` | `http://localhost:8000/v1/chat/completions` | The local LLM server moved or changed port |
| `tshirt_sizer.llm.model` | `qwen2.5` | A different chat model should be used |
| `tshirt_sizer.embeddings.endpoint` | `http://localhost:8000/v1/embeddings` | The embeddings API moved or changed port |
| `tshirt_sizer.embeddings.model` | `snowflake-embed` | A different embeddings model should be used |
| `tshirt_sizer.storage.chroma_dir` | `.chroma` | The vector store should live in a different folder |
| `tshirt_sizer.storage.collection` | `request_past_records_v1` | A new collection should be used for a different dataset |
| `tshirt_sizer.prompts.rubric_yaml_path` | `configs/rubric.yml` | The rubric file moved |

### Important config behavior

- The backend reads config at startup.
- If you change `config.yml`, restart the backend API.
- If you change the rubric through the API or GUI, the rubric is refreshed immediately.
- If you change the historical CSV examples, rebuild the vector store.
- If your model server requires authentication, the backend reads credentials from `LLM_API_KEY` and `EMBED_API_KEY`.

## How To Start The Backend With A Different Port Or Endpoint

Most users should not need this, but support sometimes does.

### Run backend on a different port

```bash
python -m sizer_core.api --port 8090
```

### Override the chat endpoint without editing `config.yml`

```bash
python -m sizer_core.api --llm_endpoint http://localhost:8000/v1/chat/completions
```

### Override the embeddings endpoint without editing `config.yml`

```bash
python -m sizer_core.api --embeddings_endpoint http://localhost:8000/v1/embeddings
```

### Point the web UI to a non-default backend port

```bash
cd web_ui
VITE_API_BASE_URL=http://127.0.0.1:8090 npm run dev
```

## API Endpoints In Plain English

| Endpoint | Method | What It Does |
| --- | --- | --- |
| `/health` | `GET` | Quick status check |
| `/config` | `GET` | Returns the active configuration |
| `/vector_store` | `GET` | Shows vector-store collection and current record count |
| `/vector_store/reset` | `POST` | Clears the active vector store |
| `/ingest` | `POST` | Adds one record |
| `/ingest_csv` | `POST` | Uploads a CSV file and optionally rebuilds the vector store |
| `/predict` | `POST` | Returns a size estimate for new request text |
| `/rubric` | `GET` | Returns the current rubric YAML |
| `/rubric` | `PUT` | Validates or saves rubric YAML |

## Common Tasks

### Rebuild the vector store from scratch

Use this when:

- The example CSV changed
- The store looks empty
- Search results look outdated

In the GUI:

1. Go to the CSV ingest section.
2. Select the CSV file.
3. Check `Reset store before ingest`.
4. Click `Ingest CSV`.

### Test a single estimate

In the GUI:

1. Paste the raw request text into the estimation area.
2. Click `Estimate Size`.
3. Review the decision.
4. Open `Estimation Trace` if the answer needs explanation.

### Validate a rubric before saving

In the GUI:

1. Open the rubric section.
2. Paste or edit the YAML.
3. Click `Validate`.
4. Save only after validation succeeds.

## Troubleshooting Guide

### Problem: The web UI does not start

Check:

- You are in the `web_ui` directory
- `npm install` completed successfully
- The backend port is correct
- You did not accidentally point the UI to the wrong API URL

Command:

```bash
cd web_ui
npm run dev
```

If the backend runs on a non-default port:

```bash
cd web_ui
VITE_API_BASE_URL=http://127.0.0.1:8090 npm run dev
```

### Problem: The backend starts, but prediction fails

Most common cause:

- The local LLM API on `localhost:8000` is not available

Check the backend health:

```bash
curl http://localhost:8088/health
```

Then check the LLM endpoints directly:

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen2.5","messages":[{"role":"user","content":"Reply with OK"}]}'
```

```bash
curl -X POST http://localhost:8000/v1/embeddings \
  -H "Content-Type: application/json" \
  -d '{"model":"snowflake-embed","input":"health check"}'
```

If those fail, the application is waiting on the local model server, not the web UI.
If your model server requires authentication, include the correct `Authorization: Bearer ...` header in these test calls.

### Problem: CSV upload fails

Check:

- The file is UTF-8
- The header contains `record_id`, `raw_text`, and `label_size`
- At least one row contains all three values

### Problem: The vector store count is zero

Possible reasons:

- No CSV was ingested
- Ingest failed
- The store was reset and not rebuilt
- The backend is pointing to a different Chroma directory or collection than expected

Check:

```bash
curl http://localhost:8088/vector_store
```

### Problem: The rubric save fails

Most common cause:

- Invalid YAML structure

The rubric must contain:

- A top-level `rubric` object
- A `title`
- A non-empty `sizes` list

### Problem: Results seem wrong after changing examples

Most common cause:

- The vector store was not rebuilt after updating the CSV

The system does not automatically rebuild the store just because the CSV file changed on disk.

## Support Checklist Before Escalating

Before handing the issue to engineering, collect these items:

1. The output of `curl http://localhost:8088/health`
2. The output of `curl http://localhost:8088/vector_store`
3. Whether the local LLM API on `localhost:8000` responds
4. The exact CSV file name used
5. Whether `Reset store before ingest` was checked
6. The raw request text that failed
7. The returned error message or screenshot
8. Whether the rubric was recently changed

## Basic Test Commands

Backend tests:

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```

Frontend build test:

```bash
cd web_ui
npm run build
```

## Project Structure Summary

For people who want a simple map of the repository:

| Folder | Purpose |
| --- | --- |
| [sizer_core/](/Users/gurukripa/projects/llm_sizer/sizer_core) | Core backend API and sizing pipeline |
| [web_ui/](/Users/gurukripa/projects/llm_sizer/web_ui) | Browser-based GUI |
| [configs/](/Users/gurukripa/projects/llm_sizer/configs) | Rubric and optional secrets |
| [prompts/](/Users/gurukripa/projects/llm_sizer/prompts) | Prompt templates used by the LLM |
| [views/](/Users/gurukripa/projects/llm_sizer/views) | Templates used to create vector-store views |
| [tests/](/Users/gurukripa/projects/llm_sizer/tests) | Automated tests |

## Final Notes

- `config.yml` is the main source of truth for endpoints and models.
- The web UI is only a client. The backend API does the real work.
- Updating the CSV changes the example base only after you ingest it.
- Updating the rubric changes future prediction behavior.
- The local LLM service on `localhost:8000` is a hard dependency for prediction and embeddings.

For operational steps, incident handling, and support workflows, use [RUNBOOK.md](/Users/gurukripa/projects/llm_sizer/RUNBOOK.md).
