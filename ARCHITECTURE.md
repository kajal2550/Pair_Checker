# PairCheck Architecture Documentation

---

## 1. System Overview

PairCheck is an AI-powered GitHub pull request and code review system built with a **two-model cooperative review pipeline** and an **AI confidence & human-review safety layer** ("Handle Being Wrong"). 

The complete request lifecycle follows a disciplined pipeline:
$$\text{User Request / PR URL} \longrightarrow \text{React Frontend} \longrightarrow \text{FastAPI Backend} \longrightarrow \text{Context Injection} \longrightarrow \text{Primary Groq Model} \longrightarrow \text{Secondary Verifier Model} \longrightarrow \text{Agreement Engine} \longrightarrow \text{Confidence Derivation} \longrightarrow \text{Human Review Gate} \longrightarrow \text{Structured Result} \longrightarrow \text{React UI}$$

---

## 2. Current Architecture (Implemented)

All components listed below are **`[IMPLEMENTED]`** and verified in the codebase:

```
[ Developer / User ]
        │ (1. Input PR URL / Prompt)
        ▼
[ React 18 + Vite Frontend ] ──[ CLIENT ]
        │ (2. POST /api/ai-chat or /api/ingest-pr)
        ▼
[ FastAPI Backend Application ] ──[ APPLICATION (Backend Isolated) ]
        │ (3. GitHub API / PR Context Injection)
        ▼
┌──────────────────────────────────────────────────────────┐
│ AI Review Pipeline (Two-Model Cooperation)              │
│                                                          │
│  [ Primary Reviewer: Groq (Llama 3.3 / Compound Mini) ]  │
│         │ (4. Generates Initial Analysis)                │
│         ▼                                                │
│  [ Secondary Verifier: Anthropic Claude / Qwen 3.6 ]     │
│         │ (5. Cross-Examines for Errors & False Alarms)  │
│         ▼                                                │
│  [ Agreement & Consensus Analyzer ]                      │
└──────────────────────────────────────────────────────────┘
        │ (6. Disagreements, Uncertainty, Severity Deltas)
        ▼
┌──────────────────────────────────────────────────────────┐
│ Safety Layer: "Handle Being Wrong"                       │
│                                                          │
│  [ Multi-Signal Confidence Engine ]                      │
│         │ (7. Calculates HIGH / MEDIUM / LOW Score)      │
│         ▼                                                │
│  [ Human Review Escalation Gate ]                        │
│    - LOW    ──> ⚠️ HUMAN REVIEW REQUIRED                 │
│    - MEDIUM ──> ⚠️ VERIFY BEFORE ACTION                  │
│    - HIGH   ──> ✓ FULLY CONSISTENT                       │
└──────────────────────────────────────────────────────────┘
        │ (8. Returns Unified JSON Schema)
        ▼
[ React Assistant Interface ]
        │ (9. Renders Verified Findings, Badges & Confidence Banner)
        ▼
[ Developer / Reviewer ]
```

---

## 3. Request Flow Step-by-Step

1. **User Input / PR Ingestion:** User inputs a GitHub Pull Request URL or custom code review prompt in the React UI.
2. **Client Request Dispatch:** React client sends a JSON payload `{ "prompt": "...", "system_prompt": "..." }` to `POST http://localhost:8000/api/ai-chat`.
3. **Context & Diff Injection:** FastAPI backend extracts changed files, commit metadata, line additions, and deletions from the GitHub API and enriches the review prompt.
4. **Primary Initial Analysis (`initial_groq_analysis()`):** The primary model (Groq) executes high-speed initial code examination, identifying potential bugs, security vulnerabilities, or code smells.
5. **Secondary Verification (`anthropic_verification()`):** The initial analysis and original code diff are forwarded to a second independent model (Anthropic Claude / Secondary Verifier LLM). The verifier specifically evaluates:
   - Technical correctness
   - Missed vulnerabilities
   - False positives
   - Severity calibration
6. **Agreement & Consensus Determination:** Backend compares primary and secondary outputs to classify agreement (`AGREED`, `PARTIALLY AGREED`, or `DISAGREED`).
7. **Confidence Calculation (`calculate_confidence()`):** The multi-signal confidence engine scores the review based on model agreement, conflicting severity notes, and verifier uncertainty phrases.
8. **Human Review Escalation Decision:** If the models disagree, if uncertainty is flagged, or if single-model fallback was used, the system sets `human_review_required: true` and assigns `LOW` confidence.
9. **Structured API Response:** Backend bundles `final_content`, `verification_used`, `primary_model`, `verification_model`, `verification_agreement`, `confidence_level`, `confidence_score`, and `human_review_required` into a clean JSON response.
10. **UI Rendering:** React dashboard renders the final findings prominently, decorated with model badges, verification verdicts, and the highlighted confidence banner.

---

## 4. Security Boundary & Isolation

- **Zero Client-Side Exposure:** Provider credentials (`GROQ_API_KEY`, `ANTHROPIC_API_KEY`) reside strictly within the backend `.env.local` file and server environment.
- **Frontend Isolation:** The React application has zero access to third-party AI provider tokens and communicates exclusively with the local FastAPI backend.
- **Payload Sanitization:** All error strings and exception messages pass through `sanitize_error_message()` to ensure no API key tokens or authorization headers are logged to terminal or returned in HTTP responses.
- **No Training Retention:** Code snippets are analyzed transiently and never persisted into external model training datasets.

---

## 5. Failure Handling & Resilience

| Failure Scenario | Mitigation Strategy | Implemented Behavior |
|---|---|---|
| **Primary Provider Rate Limit (429)** | Exponential Backoff & Retry | Client automatically pauses and retries request up to 3 times before fallback. |
| **Primary Provider Outage** | Automated Single-Model Failover | Automatically routes to standalone secondary provider if Groq is unavailable. |
| **Secondary Verifier Quota Exhaustion** | Model Failover to Secondary Tier | Seamlessly routes verification to secondary Groq tier (e.g. `qwen/qwen3.6-27b`) to preserve two-model cooperation. |
| **Total Verifier Unavailability** | Graceful Single-Model Degradation | Returns primary analysis with `verification_used: false` and flags `LOW` confidence + `HUMAN REVIEW REQUIRED`. |
| **Model Hallucination / Disagreement** | Cross-Examination & Warning Banner | Disagreements automatically downgrade confidence to `LOW` and trigger the human review escalation banner. |
| **Malformed / Empty User Input** | Pydantic Schema Validation | Returns clean HTTP 400 with descriptive error message without invoking AI APIs. |

---

## 6. Current Prototype Limitations

To maintain strict engineering honesty, the current localhost prototype has the following boundaries:
- **Localhost Single Instance:** Operates as a single Uvicorn process on `127.0.0.1:8000`.
- **Synchronous Execution:** The client waits on a synchronous HTTP connection while both models complete (~3–5 seconds).
- **No Distributed Queue:** Does not yet feature Celery/Redis queue buffering.
- **No Horizontal Autoscaling:** Kubernetes pod autoscaling is not deployed on localhost.
- **File-Based Benchmark Storage:** Evaluation results persist to `evaluation/results.json` rather than a distributed database cluster.

---

## 7. Future 10,000-User Scale Architecture

*(Full technical specification available in [`docs/SCALABILITY_ARCHITECTURE.md`](file:///d:/Documents/dekstop/-VOCOLAB-PROJECT/docs/SCALABILITY_ARCHITECTURE.md))*

All components listed below are **`[PROPOSED]`** for enterprise production scale:
- **`[PROPOSED]` Cloudflare WAF & API Gateway:** Edge rate limiting (120 req/min/user) and DDoS mitigation.
- **`[PROPOSED]` Stateless FastAPI Cluster:** Kubernetes Horizontal Pod Autoscaler scaling from 5 to 30 replicas.
- **`[PROPOSED]` Redis Job Queue (BullMQ/Celery):** Buffering review requests to smooth out sudden traffic spikes.
- **`[PROPOSED]` Asynchronous AI Worker Pods:** Decoupled worker pool executing two-model workflows asynchronously.
- **`[PROPOSED]` Semantic Diff Caching:** Redis SHA-256 commit patch cache eliminating duplicate review runs.
- **`[PROPOSED]` Multi-Tenant PostgreSQL (Supabase):** Partitioned relational storage with Row-Level Security (RLS) for audit history.

---

## 8. Architectural Design Decisions

1. **Why Two Models?** Single-model code reviews suffer from high hallucination rates and confirmation bias. Independent verification by a second distinct model catches false positives and surfaces edge cases.
2. **Why Derive Confidence?** LLMs are often confidently wrong. Deriving confidence from consensus signals prevents misleading developers with false certainty.
3. **Why Human-Review Escalation?** The goal of AI code review is developer augmentation. When models disagree, human developer oversight is safely and explicitly requested.
4. **Why Backend-Only Secrets?** Storing keys server-side guarantees zero risk of token leaks via browser bundle reverse-engineering.
5. **Why an Integrated Evaluation Harness?** Rerunnable 20-case benchmarking (`evaluation/run_eval.py`) ensures verifiable regression testing across model or prompt iterations.
