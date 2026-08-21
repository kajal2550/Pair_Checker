# PairCheck

> **An AI-powered GitHub PR review system where one model reviews the code and a second model challenges the review before confidence-gated human action.**

---

## 🛑 Problem: AI Code Reviewers Are Confidently Wrong

LLMs are increasingly used to review code changes and pull requests. However, standard single-model AI reviewers suffer from critical flaws:
1. **Hallucinated Deficiencies:** Flagging non-existent bugs or misinterpreting business logic.
2. **False Confidence:** Presenting incorrect conclusions with absolute linguistic certainty.
3. **No Consensus Audit:** Zero independent cross-examination of review findings before developers act on them.

**PairCheck solves this** by introducing an explicit **two-model cross-examination pipeline** and an **AI confidence & human-review safety layer** ("Handle Being Wrong").

---

## 🛠️ What We Built (Implemented Features)

- **GitHub Pull Request Ingestion:** Ingests public GitHub PR URLs, parses changed files, line addition/deletion metrics, and commit diffs.
- **PR & Diff Context Analysis:** Enriches review prompts with structured file patches and context.
- **Primary AI Code Review:** High-speed initial analysis by Groq (`groq/compound-mini` / Llama 3.3).
- **Independent Secondary AI Verification:** Cross-examination by a distinct second model (Anthropic Claude 3.5 / secondary LLM) auditing for false alarms, correctness, and missed issues.
- **Consensus & Disagreement Detection:** Structured comparison classifying review alignment (`AGREED`, `PARTIALLY AGREED`, `DISAGREED`).
- **Multi-Signal Confidence Engine:** Derives calibrated `HIGH`, `MEDIUM`, or `LOW` confidence scores.
- **Human-Review Escalation Gate:** Automatically triggers a prominent `⚠️ LOW CONFIDENCE — HUMAN REVIEW REQUIRED` warning when models disagree or flag uncertainty.
- **Provider Fallback & Fault Tolerance:** Gracefully switches from Anthropic to secondary Groq tiers if credits/quotas expire.
- **Rate-Limit Retry with Exponential Backoff:** Intercepts HTTP 429 errors and retries automatically.
- **20-Case Benchmark Evaluation Harness:** Automated, rerunnable evaluation suite (`evaluation/run_eval.py`) testing 20 diverse real-world code review scenarios.
- **Security & Quality Auditing:** Dedicated audit chips for SQLi, XSS, secrets, performance, and error handling.
- **Visual Verification Badges:** Real-time badges for `TWO-MODEL VERIFIED`, model versions, and agreement status.
- **Backend Secret Isolation:** 100% of API keys remain in backend `.env.local`; zero secrets in browser code or client DOM.

---

## 🧠 Why This Is More Than an API Wrapper

PairCheck is not a basic UI forwarding a prompt to an LLM endpoint. Our engineering contributions include:
- **Two-Model Peer Review Pipeline:** Orchestrates multi-step, multi-vendor LLM execution where the output of the first model is cross-examined by an independent second model.
- **Dynamic Disagreement & Uncertainty Parsing:** Heuristically extracts consensus signals, severity shifts, and verifier uncertainty phrases.
- **Algorithmic Confidence Scoring:** Mathematically derives confidence from consensus signals rather than trusting a single model's self-reported certainty.
- **Safety Escalation Gating:** Enforces human oversight whenever confidence drops below safety thresholds.
- **Automated Resilience Routing:** Handles credit exhaustion, rate-limit backoffs, and degraded single-model fallback without crashing.
- **Objective Benchmark Suite:** 20-case evaluation measuring detection, false positives, and severity calibration.

---

## 🏗️ Architecture

```
[ User / PR URL ] ──> [ React 18 UI ] ──> [ FastAPI Backend ] ──> [ Groq Primary Reviewer ] ──> [ Secondary Verifier ] ──> [ Confidence Engine ] ──> [ Human Review Gate ] ──> [ Structured Result ]
```

### Architecture Artifacts
- 📘 [Full Architecture Specification (`ARCHITECTURE.md`)](./ARCHITECTURE.md)
- 📐 [Current Implemented Architecture SVG Diagram](./docs/paircheck_architecture.svg)
- 🚀 [10,000-User Enterprise Scale Architecture (`docs/SCALABILITY_ARCHITECTURE.md`)](./docs/SCALABILITY_ARCHITECTURE.md)
- 📊 [10,000-User Scale Architecture SVG Diagram](./docs/paircheck_scale_architecture.svg)

---

## 🔄 AI Verification Pipeline

```
GitHub Pull Request Diff
          │
          ▼
Step 1: Primary Groq Analysis (Fast Initial Defect Detection)
          │
          ▼
Step 2: Secondary AI Verification (Cross-Examines Initial Findings)
          │
          ▼
Step 3: Agreement & Consensus Classification (AGREED / PARTIAL / DISAGREED)
          │
          ▼
Step 4: Multi-Signal Confidence Calculation (HIGH / MEDIUM / LOW)
          │
          ▼
Step 5: Human Review Decision Gate (Flags Actionable Review on Conflict)
          │
          ▼
Step 6: Unified Structured Response Rendered in React Dashboard
```

---

## 🛡️ "Handle Being Wrong" (Safety Layer)

| Confidence Level | Score Range | Trigger Conditions | UI Presentation | Human Review Required? |
|---|---|---|---|---|
| **HIGH** | `0.85 – 0.95` | Both models agree strongly with zero uncertainty. | `✓ HIGH CONFIDENCE — Both model analyses are consistent.` (Green) | No |
| **MEDIUM** | `0.60 – 0.75` | Models partially agree or differ on minor severity notes. | `⚠️ MEDIUM CONFIDENCE — VERIFY BEFORE ACTION` (Amber) | No |
| **LOW** | `0.25 – 0.45` | Models disagree, verifier flags uncertainty, or single-model fallback. | `⚠️ LOW CONFIDENCE — HUMAN REVIEW REQUIRED` (Red) | **YES** |

---

## 🧪 20-Case Benchmark Evaluation Results

PairCheck includes an automated, rerunnable evaluation harness (`evaluation/run_eval.py`) that evaluates 20 diverse, structured code-review scenarios:

| Metric | Benchmark Result | Notes |
|---|---|---|
| **Total Test Cases** | **20 / 20** | Covers SQLi, XSS, Secrets, IDOR, SSRF, Race Conditions, Safe Code, etc. |
| **Pass Rate ($\ge 60\%$)** | **100.0%** (20 passed) | All 20 cases passed minimum composite threshold. |
| **Issue Detection Accuracy** | **100.0%** | True Positives + True Negatives correctly identified. |
| **False-Positive Rate** | **0.0%** | Safe code baseline (TC18) correctly identified without false alarms. |
| **Category Accuracy** | **100.0%** | Identified the correct vulnerability/defect classification. |
| **Severity Accuracy** | **57.5%** | **Real limitation:** Models frequently over-escalated `HIGH` bugs to `CRITICAL`. |
| **⭐ Composite Benchmark Score** | **89.4 / 100** | $(0.45 \times \text{Det}) + (0.30 \times \text{Cat}) + (0.25 \times \text{Sev})$ |

> **Note on the 57.5% Severity Score:** We intentionally report this calibration limitation. Because LLMs exhibit aggressive severity escalation, PairCheck's confidence and human-review layer is essential to prevent developer alert fatigue.

*Reference: [`evaluation/test_cases.json`](./evaluation/test_cases.json), [`evaluation/run_eval.py`](./evaluation/run_eval.py), [`evaluation/results.json`](./evaluation/results.json).*

---

## ⚠️ Failure Awareness & Resilience

PairCheck documents **actual observed failures** in [`FAILURE_LOG.md`](./FAILURE_LOG.md):
- **Anthropic 400 (Zero Balance):** Detected automatically $\rightarrow$ Routed to secondary Groq LLM tier (`qwen/qwen3.6-27b`).
- **HTTP 429 Rate Limits:** Detected automatically $\rightarrow$ Exponential backoff retried and succeeded across all 20 benchmark runs.
- **Model Disagreements:** Detected automatically $\rightarrow$ Assigned `LOW` confidence and triggered `HUMAN REVIEW REQUIRED`.
- **Malformed Input:** Rejected gracefully with HTTP 400 without invoking billable LLM APIs.

---

## 💰 Cost Ceiling & Assumptions

- **Target Demo Scenario:** 25 developers $\times$ 4 reviews/day = 100 PR reviews/day (200 model calls).
- **Tokens per Review:** 4,000 input tokens + 1,000 output tokens = 5,000 tokens total.
- **Estimated Cost per Review:** **$0.0179** (~1.8 cents / review).
- **Daily Demo Workload Cost:** **$1.79 / day**.
- **Stated Daily Budget Ceiling:** **$5.00 / day** *(2.8× safety buffer)*.

*(Pricing assumptions based on standard developer-tier pricing; details in [`COST_AND_SCALE.md`](./COST_AND_SCALE.md)).*

---

## 📈 What Breaks at 10,000 Users?

At 10,000 daily users (~40,000 PR reviews / 80,000 LLM calls daily):
1. **API Rate Limits:** Immediate HTTP 429 throttling without token bucket rate limiting.
2. **AI Cost:** Un-cached two-model reviews would cost **~$716.00/day** (~$21,480/month).
3. **Sequential Latency:** 4–6s synchronous roundtrips cause browser request timeouts.
4. **Single-Process Contention:** Single Uvicorn process bottlenecks on open sockets and CPU event loop.

### Proposed 10,000-User Enterprise Architecture (`[PROPOSED]`)
- **API Gateway & Load Balancer:** Cloudflare WAF + AWS ALB with IP rate limiting.
- **Stateless FastAPI Replicas:** Kubernetes autoscaling (5–30 pods).
- **Redis Job Queue:** BullMQ / Celery message broker smoothing traffic bursts.
- **Asynchronous AI Worker Pods:** Decoupled review workers executing two-model pipelines.
- **Semantic Diff Cache:** Redis SHA-256 commit patch cache (saves ~30% in redundant API costs).
- **PostgreSQL Database:** Partitioned multi-tenant storage with Row-Level Security (RLS).

*(Details in [`docs/SCALABILITY_ARCHITECTURE.md`](./docs/SCALABILITY_ARCHITECTURE.md)).*

---

## 🔍 Prior Art & Market Comparison

| Competitor | Core Similarity | PairCheck Differentiator |
|---|---|---|
| **CodeRabbit** (`coderabbit.ai`) | AI PR summary and automated line comments. | PairCheck uses an explicit two-model peer-review cross-examination with dynamic disagreement detection. |
| **Qodo PR-Agent** (`qodo.ai`) | Open-source GitHub PR diff ingestion and reviews. | PairCheck implements a dedicated "Handle Being Wrong" confidence gate that automatically triggers human-review warning banners on contested findings. |
| **Ellipsis** (`ellipsis.dev`) | Automated GitHub PR defect detection and review bot. | PairCheck features an integrated 20-case rerunnable evaluation harness measuring detection, category, and severity calibration. |

*(Details in [`prior_art.md`](./prior_art.md)).*

---

## 🔒 Security & Key Isolation

- **Backend Configuration Only:** Secrets (`GROQ_API_KEY`, `ANTHROPIC_API_KEY`) reside in server `.env.local`.
- **Zero Frontend Leakage:** React client communicates exclusively with the local backend; zero provider keys are bundled or exposed in DOM/console.
- **Sanitized Traces:** Exception handlers sanitize authorization headers and tokens before logging.

---

## 💻 Tech Stack

- **Frontend:** React 18, TypeScript, Vite, Vanilla CSS Design System.
- **Backend:** FastAPI, Python 3.10+, Uvicorn, Pydantic, HTTPX.
- **AI Models:** Groq (Llama 3.3 70B / Compound Mini), Anthropic Claude 3.5 Sonnet / Haiku, Secondary Groq Tier (Qwen 3.6 27B).
- **Ingestion & Tools:** GitHub REST API, Python `dotenv`, Pytest.
- **Benchmarking:** Custom 20-case evaluation harness (`evaluation/run_eval.py`).

---

## ⚡ Local Development Quickstart

### 1. Backend Setup
```bash
# Install Python dependencies
pip install fastapi uvicorn groq anthropic python-dotenv httpx pydantic pytest

# Configure API Keys in .env.local (in project root)
# GROQ_API_KEY=your_groq_api_key_here
# ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Start FastAPI backend
python -m uvicorn backend.main:app --port 8000 --reload
```

### 2. Frontend Setup
```bash
# Install dependencies
npm install

# Start Vite dev server
npm run dev
```
Open [http://localhost:3000](http://localhost:3000) in your browser.

### 3. Run Benchmark Evaluation
```bash
python evaluation/run_eval.py
```

### 4. Run Unit Tests
```bash
python backend/test_ai_service.py
```

---

## ⏱️ 90-Second Demo Sequence

1. **Open Dashboard:** Navigate to `http://localhost:3000`.
2. **Load GitHub PR:** Ingest a sample PR URL (e.g. `https://github.com/facebook/react/pull/31665`) to load changed files, diffs, and addition/deletion metrics.
3. **Trigger Review:** Click "Full Code Review" or enter a security query.
4. **Witness Two-Model Verification:** Watch the backend orchestrate Step 1 (Primary Groq Review) followed by Step 2 (Secondary AI Verification).
5. **Inspect Consensus & Badges:** Observe the `TWO-MODEL VERIFIED` badge and agreement status.
6. **Demonstrate Safety Layer:** Observe the confidence score badge and the dynamic `⚠️ LOW CONFIDENCE — HUMAN REVIEW REQUIRED` warning banner when models detect uncertainty or disagreement.
7. **Highlight Benchmark:** Reference the 20-case evaluation harness with an 89.4/100 composite score.

---

## 🎯 Judge Q&A Cheat Sheet

1. **What did you build vs. what did the AI API provide?**
   *We built the two-model orchestration engine, context enrichment pipeline, consensus and disagreement classifier, dynamic confidence calculation, human-review escalation safety layer, and 20-case evaluation harness.*
2. **What happens when the AI is wrong?**
   *The secondary model audits the initial finding for false alarms. If discrepancies or uncertainty exist, confidence drops to LOW and the system renders an actionable human-review warning gate.*
3. **What happens when the two models disagree?**
   *The consensus engine flags `DISAGREED`, derives a `LOW` confidence score (0.35), sets `human_review_required: True`, and highlights both perspectives in the final report.*
4. **Why do you need two models?**
   *Single models exhibit confirmation bias and hallucinate with high linguistic confidence. An independent second model provides objective cross-examination.*
5. **How did you evaluate the system?**
   *We created a 20-case automated evaluation suite (`evaluation/run_eval.py`) across 20 distinct categories, achieving a composite score of 89.4/100.*
6. **What is your false-positive rate?**
   *0.0% across our benchmark suite, accurately identifying secure code (TC18) without generating false alarms.*
7. **Why is severity accuracy only 57.5%?**
   *LLMs exhibit aggressive security heuristics that over-escalate moderate bugs to critical. This real-world limitation is why our human-review safety layer is vital.*
8. **What happens if a provider rate-limits you?**
   *The client intercepts HTTP 429s and executes automatic exponential backoff retries (tested and verified in our benchmark run).*
9. **What breaks at 10,000 users?**
   *Rate limits, synchronous request latency, and linear token costs (~$716/day). We designed an asynchronous Redis queue and semantic diff caching architecture to solve this.*
10. **How would you reduce cost?**
    *By caching identical commit diffs in Redis (saving ~30%) and routing small PRs to lighter models.*
11. **What is actually deployed vs. proposed?**
    *The two-model review engine, confidence safety layer, PR ingestion, and evaluation harness are fully implemented locally. The Redis cluster, K8s autoscaling, and PostgreSQL DB are proposed future designs.*
12. **What is the strongest technical contribution?**
    *A genuine 'Handle Being Wrong' safety architecture that transforms model disagreements into transparent human-in-the-loop decisions.*

---

## ⚠️ Known Limitations

- **Localhost Prototype:** Currently runs locally on `localhost:3000` / `localhost:8000`.
- **Synchronous Execution:** AI calls execute in a single synchronous HTTP request cycle without background worker queues.
- **Severity Calibration:** Models tend to over-escalate severity ratings.
- **No Mathematical Guarantee:** Heuristic consensus does not constitute formal software verification.

---

## Security Review Test
PairCheck security review validation.

---
## Security Review Test
PairCheck security review validation.
---

## 📁 Project Artifacts Directory

| Artifact | File Link | Description |
|---|---|---|
| **System Architecture** | [`ARCHITECTURE.md`](./ARCHITECTURE.md) | Complete system specification and request flow. |
| **Current Architecture Diagram** | [`docs/paircheck_architecture.svg`](./docs/paircheck_architecture.svg) | Presentation-ready SVG of implemented system. |
| **Enterprise Scale Architecture** | [`docs/SCALABILITY_ARCHITECTURE.md`](./docs/SCALABILITY_ARCHITECTURE.md) | Technical specification for 10,000 users. |
| **10K Scale Architecture Diagram** | [`docs/paircheck_scale_architecture.svg`](./docs/paircheck_scale_architecture.svg) | SVG diagram of proposed 10K architecture. |
| **Cost Ceiling Analysis** | [`COST_AND_SCALE.md`](./COST_AND_SCALE.md) | Step-by-step cost breakdown and budget ceiling. |
| **Failure Log & Resilience** | [`FAILURE_LOG.md`](./FAILURE_LOG.md) | Real observed failures, rate limits, and recovery. |
| **Prior-Art Market Check** | [`prior_art.md`](./prior_art.md) | Competitive comparison with CodeRabbit, Qodo, Ellipsis. |
| **Evaluation Test Cases** | [`evaluation/test_cases.json`](./evaluation/test_cases.json) | 20 structured benchmark code review scenarios. |
| **Evaluation Runner** | [`evaluation/run_eval.py`](./evaluation/run_eval.py) | Automated rerunnable benchmark runner script. |
| **Evaluation Results** | [`evaluation/results.json`](./evaluation/results.json) | Machine-readable benchmark scores and metrics. |
| **Submission Checklist** | [`SUBMISSION_CHECKLIST.md`](./SUBMISSION_CHECKLIST.md) | Verified hackathon submission checklist. |
| **90-Second Demo Script** | [`DEMO_SCRIPT.md`](./DEMO_SCRIPT.md) | Live demo presentation pitch script. |
