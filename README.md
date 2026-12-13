# Commercial Property Broker-Submission Intake & Underwriting Triage Engine

An enterprise-grade, horizontally scalable **Commercial Property (P&C) Broker-Submission Intake & Underwriting Triage Engine** built with **LangGraph**, **Google AI Studio (`google-genai`)**, **Qdrant Hybrid Search**, **PostgreSQL 16 (JSONB + Alembic)**, **FastAPI (SSE)**, and a **React 19 + TypeScript + Tailwind v4 Underwriter Workbench**.

> **Live Interactive Workbench Demo (GitHub Pages):** [https://srivatsabaggi7.github.io/slm-underwriting-triage/](https://srivatsabaggi7.github.io/slm-underwriting-triage/) *(client-side pipeline simulation; run `docker compose up --build -d` locally for live Gemini + Qdrant + PostgreSQL)*

### Live LangSmith Evaluation Benchmarks (`gemini-3.5-flash-lite` · 20 Multi-Page PDF Scenarios)

| Metric | Live Score | Verification Target |
| :--- | :--- | :--- |
| **Extraction Field F1** | **`0.9993`** | Ground-truth COPE & valuation extraction (`0.9842` pre-normalization baseline) |
| **TIV Math Accuracy** | **`1.0000`** | `abs((Building + BPP + BI) - TIV) <= $1.00` deterministic check |
| **Triage Precision** | **`1.0000`** | Exact-match Priority 1–5 disposition across all 5 categories |
| **Stage 4 Verifier Pass Rate** | **`1.0000`** | SHA-256 reconciliation, Retry Authority Floor & manual citations |

Full scenario breakdown: [`data/eval_report.json`](data/eval_report.json) · Offline test suite: **122 passed** (`uv run pytest -m "not live_llm"`)

---

## Architectural Principles

1. **Strict Separation of Concerns**: Small Language Models (`gemini-3.5-flash-lite` primary, `gemma-4-26b-a4b-it` fallback) handle unstructured multi-format document comprehension and NAICS/taxonomy grounding. **100% deterministic Python code** enforces financial TIV math, span grounding, schema bounds, underwriting appetite rules, and final release authority.
2. **Bounded Fault Tolerance (Max 3 Attempts)**: Every external-I/O or non-deterministic stage executes inside a strict 3-attempt validation loop. Exhausting 3 attempts halts automated quoting and routes the submission to the **Human-in-the-Loop (HITL) Exception Console** with structured `StageError` logs.
3. **Zero-Spend Cloud Discipline**: Designed for Google AI Studio Free Tier (`google-genai` + `gemini-embedding-001`) and Dockerized open-source Qdrant + PostgreSQL 16, with zero-crash local fallbacks when external services are offline.
4. **Contract-First Engineering**: Every pipeline boundary, API endpoint, database record, and React component strictly adheres to Pydantic v2 (`CommercialPropertySubmission`, `AuditBundle`) and TypeScript domain schemas.

---

## System & LangGraph Pipeline Architecture

```mermaid
flowchart TD
    A["Broker Bundle (.eml, .pdf, .xlsx)"] --> B["Stage 1: Ingest & Validate (PyMuPDF / Docling Fallback)"]
    B -->|"Valid (density >= 150 chars/pg)"| C["Stage 2: Hybrid RAG + Constrained SLM Extract"]
    B -->|"Retry < 3 (switch to fallback_layout)"| B
    B -->|"3rd Failure"| HITL["HITL Exception Console (PostgreSQL + SSE Alert)"]

    C -->|"Qdrant Hybrid Search / Local Top-500 NAICS Fallback"| C1["Stage 2 Deterministic Validator (Schema, TIV Math, NAICS, Span Grounding, Temporal)"]
    C1 -->|"Valid + SHA-256"| D["Stage 3: 100% Deterministic Triage Rules (Priority 1 -> 5)"]
    C1 -->|"Retry < 3 (inject StageError feedback)"| C
    C1 -->|"3rd Failure"| HITL

    HITL -->|"POST /api/submissions/{id}/resolve (Verified COPE)"| D

    D --> E["Stage 4: Verifier & Release Gate (SHA-256 Match, Retry Authority Floor, Manual Citations)"]
    E -->|"Passed"| F["Persist JSONB Audit Bundle & Emit STAGE_4_RELEASED SSE"]
    E -->|"Retry < 3"| E
    E -->|"3rd Failure"| HITL
```

---

## Deterministic Underwriting Triage Rules (Priority 1 -> 5)

| Priority | Disposition | Deterministic Trigger Conditions |
| :--- | :--- | :--- |
| **1** | `DECLINE` | `hazard_grade == 'Prohibited'`, `vacancy_pct > 40.0`, `total_insured_value > $100M`, or `iso_construction_class == 1` & `sprinklered == 'None'` & `TIV > $5M` |
| **2** | `INCOMPLETE_SUBMISSION` | Missing ACORD 140, missing Loss Runs, `< 3` years loss history, or any mandatory COPE/valuation field is `None` (generates actionable Broker Follow-Up Checklist) |
| **3** | `SENIOR_REFERRAL` | `$25M <= TIV <= $100M`, `claims_count_5yr >= 3` or `incurred_losses_5yr > $250K`, `Tier_1_Coastal` wind or SFHA Flood Zone (`A/AE/V/VE`), pre-1980 building with unverified or `> 20`-yr-old roof, non-USD currency, or backdated effective date |
| **4** | `STANDARD_QUEUE` | Complete in-appetite risk outside straight-through Auto-Quote criteria (including any submission with `ingestion_attempts > 1` or `extraction_attempts > 1`) |
| **5** | `AUTO_QUOTE` | Clean 1st-pass extraction (`attempts == 1`), `TIV < $5M`, `ISO Class >= 4`, `Full` sprinklers, `0` claims & `$0` incurred losses, `Inland` wind, and Flood Zone `X` |

---

## Repository Structure

```text
slm-underwriting-triage/
├── docker-compose.yml              # PostgreSQL 16, Qdrant, FastAPI backend, Nginx+React frontend
├── Makefile                        # make up, make down, make test, make test-live, make seed, make eval
├── alembic.ini                     # Alembic migration config
├── src/
│   ├── core/                       # config.py, PII-redacting logging.py, telemetry.py
│   ├── schemas/                    # CommercialPropertySubmission, StageError, RuleTrace, AuditBundle
│   ├── ingestion/                  # Multi-format parser (.eml, .pdf, .xlsx) + density/encrypt validator
│   ├── rag/                        # Qdrant Hybrid Search + local top-500 NAICS & manual fallback
│   ├── extraction/                 # google-genai SLM client (XML fencing + 429/503 backoff) + validator
│   ├── triage/                     # Pure Python Priority 1-5 rules engine + broker checklist generator
│   ├── verifier/                   # Stage 4 SHA-256 reconciliation, retry authority floor & citations
│   ├── graph/                      # LangGraph StateGraph + bounded 3-retry routing + checkpointing
│   ├── db/                         # SQLAlchemy 2.x JSONB models, repository, Alembic migrations
│   └── api/                        # FastAPI endpoints, SSE event bus, HITL resolution workflow
├── frontend/                       # React 19 + TypeScript + Tailwind v4 Underwriter Workbench
├── scripts/                        # Synthetic PDF generator, Qdrant seeder, LangSmith evaluation suite
└── tests/                          # Unit, Integration, Adversarial Edge Cases, and 20 BDD scenarios
```

---

## Quickstart & Local Execution

### 1. Environment Configuration
```bash
cp .env.example .env
# Populate GEMINI_API_KEY (Google AI Studio) and optional LANGSMITH_API_KEY
```

### 2. Start Infrastructure & Seed Knowledge Base
```bash
docker compose up -d postgres qdrant
uv run alembic upgrade head
uv run python -m scripts.seed_qdrant_knowledge_base
```

### 3. Run Backend & Frontend Locally
```bash
# Terminal 1: FastAPI Backend + SSE
uv run uvicorn src.api.main:app --reload --port 8000

# Terminal 2: React Underwriter Workbench
cd frontend && npm run dev
```

Or launch the full 4-container stack:
```bash
docker compose up --build -d
```

---

## Testing & Evaluation Benchmarks

Run the deterministic test suite (122 tests across unit, integration, adversarial edge-cases, and 20 synthetic multi-page PDF BDD scenarios):
```bash
uv run pytest -m "not live_llm" -v
```

Run the live Google AI Studio smoke test (rate-limited with 2.5s cooldown):
```bash
uv run pytest -m "live_llm" -v
```

Run the 20-scenario evaluation benchmark (`data/eval_report.json`):
```bash
uv run python -m scripts.run_langsmith_eval
# Pass --live to benchmark against live Google AI Studio models
```

### Latest Live LangSmith Evaluation Results ([`data/eval_report.json`](data/eval_report.json))
| Metric | Score | Scope |
| :--- | :--- | :--- |
| **Mode** | `live_llm` | `gemini-3.5-flash-lite` + LangSmith tracing active |
| **Total BDD Scenarios** | `20` | All 5 dispositions (`AUTO_QUOTE`, `STANDARD_QUEUE`, `SENIOR_REFERRAL`, `INCOMPLETE_SUBMISSION`, `DECLINE`) |
| **Extraction Field F1** | `0.9993` | Grounded COPE & valuation extraction across 20 synthetic PDFs |
| **TIV Math Accuracy** | `1.0000` | `abs((Building + BPP + BI) - TIV) <= $1.00` |
| **Triage Precision** | `1.0000` | Exact-match Priority 1–5 disposition |
| **Stage 4 Verifier Pass Rate** | `1.0000` | Cryptographic SHA-256 reconciliation & manual citations |

---

## Production Cloud Scaling Notes (Google Cloud Upgrade Path)

To promote this local zero-spend reference implementation to high-throughput enterprise production on Google Cloud:
- **Compute**: Deploy the FastAPI backend as a horizontally auto-scaling **Google Cloud Run** service (`--min-instances=1`, `--concurrency=40`, HTTP/2 enabled for SSE streaming).
- **Model Inference**: Swap the `google-genai` AI Studio client configuration to **Vertex AI** (`vertexai=True`, regional endpoints) with **Provisioned Throughput** and VPC Service Controls for zero data retention.
- **Persistence & Checkpointing**: Point `DATABASE_URL` and `LANGGRAPH_CHECKPOINT_DB_URI` to **Cloud SQL for PostgreSQL 16** (with IAM DB auth and private IP via Serverless VPC Access).
- **Vector Knowledge Base**: Migrate Qdrant to **Qdrant Cloud** (managed cluster with TLS + API key) or **Vertex AI Vector Search** for multi-region underwriting manual and NAICS retrieval.
- **Document Ingestion**: Offload large 500-page SOV / Loss Run PDFs to **Cloud Tasks** + **Document AI** / GPU-backed Docling workers writing parsed Markdown to Cloud Storage.
