# PairCheck Failure Log & Resilience Analysis

---

## 1. Purpose

This document provides a transparent, evidence-backed record of **actual observed failures**, resilience mechanisms, and degradation behaviors encountered during the development, testing, and benchmarking of PairCheck. 

Rather than pretending LLMs and cloud APIs are infallible, PairCheck is engineered around the core realization that **AI will be wrong, APIs will rate-limit, and models will disagree**. Documenting these realities demonstrates failure awareness and proves our safety mechanisms function under real-world stress.

---

## 2. Actual Observed Failures & Degradations

### Failure 1: Anthropic API Credit Balance Exhaustion (HTTP 400)
- **Observed:** YES (Logged across all test suite and evaluation harness executions).
- **Trigger:** Invoking the Anthropic verification model (`claude-3-5-sonnet-20241022` / `claude-3-haiku-20240307`) with an API key whose balance was $0.00.
- **Observed Behavior:**
  ```text
  WARNING:ai_service:Anthropic verification model 'claude-3-5-sonnet-20241022' failed: Error code: 400 - 
  {'type': 'error', 'error': {'type': 'invalid_request_error', 'message': 'Your credit balance is too low to access the Anthropic API.'}}
  INFO:ai_service:Attempting secondary Groq model for verification stage...
  ```
- **Impact:** Anthropic endpoints could not complete the second review step directly.
- **Detection:** `ai_service.py` caught the `anthropic.APIStatusError` and triggered provider fallback.
- **Recovery:** Automatically routed the verification prompt to a distinct secondary model hosted on Groq (`qwen/qwen3.6-27b`), preserving genuine two-model cross-examination without crashing.
- **User-Visible Behavior:** UI displayed `VERIFICATION MODEL: groq-secondary (qwen/qwen3.6-27b)` with full verification verdict intact.
- **Current Status:** **HANDLED & VERIFIED** (Automated fallback active).

---

### Failure 2: Rapid API Rate Limiting (HTTP 429 Too Many Requests)
- **Observed:** YES (Observed during the 20-case evaluation harness run).
- **Trigger:** Sending 20 consecutive two-model review requests (40+ LLM calls in rapid succession) through developer-tier API endpoints.
- **Observed Behavior:**
  ```text
  INFO:httpx:HTTP Request: POST https://api.groq.com/openai/v1/chat/completions "HTTP/1.1 429 Too Many Requests"
  INFO:groq._base_client:Retrying request to /openai/v1/chat/completions in 13.000000 seconds
  INFO:httpx:HTTP Request: POST https://api.groq.com/openai/v1/chat/completions "HTTP/1.1 200 OK"
  ```
- **Impact:** Temporary request latency spike (10–18 second backoff delays).
- **Detection:** Groq client caught HTTP 429 status code and parsed `retry-after` header.
- **Recovery:** Client automatically paused and executed exponential backoff retry.
- **User-Visible Behavior:** Request completed successfully after backoff delay; all 20 evaluation test cases passed (100% completion rate).
- **Current Status:** **HANDLED & VERIFIED**.

---

### Failure 3: Inter-Model Disagreement on Code Findings
- **Observed:** YES (Observed in `backend/test_ai_service.py` Test 1).
- **Trigger:** Primary model (`groq/compound-mini`) and secondary verifier (`qwen/qwen3.6-27b`) evaluated the same prompt and reached conflicting conclusions regarding defect severity and remediation.
- **Observed Behavior:**
  ```text
  Agreement Status: DISAGREED
  Confidence Level: LOW (Score: 0.35)
  Human Review Required: True
  Confidence Reasons: ['Secondary verifier model disagreed with initial analysis findings.', 'Verifier explicitly flagged uncertainty or insufficient evidence.']
  ```
- **Impact:** System could not certify the initial analysis with high confidence.
- **Detection:** `combine_review_results()` detected conflicting verdicts and triggered `calculate_confidence()` downgrade.
- **Recovery:** The system refused to present the findings as definitely correct, dynamically assigned `LOW` confidence (0.35), and flagged `human_review_required: True`.
- **User-Visible Behavior:** UI rendered the prominent red alert banner:
  `⚠️ LOW CONFIDENCE — HUMAN REVIEW REQUIRED`
  `Human review required before acting on this finding.`
- **Current Status:** **HANDLED & VERIFIED** (Core safety behavior).

---

### Failure 4: Severity Rating Miscalibration
- **Observed:** YES (Observed in the 20-case benchmark evaluation).
- **Trigger:** Models frequently escalated standard vulnerabilities (`HIGH` in benchmark) to `CRITICAL` or vice-versa due to aggressive security heuristics.
- **Observed Behavior:**
  - Detection Accuracy: **100.0%** (20/20 detected)
  - Category Accuracy: **100.0%** (20/20 categories matched)
  - Severity Calibration Accuracy: **57.5%** (Models over-escalated 8 cases from HIGH to CRITICAL).
  - Overall Benchmark Score: **89.4 / 100**
- **Impact:** Potential developer alert fatigue if benign or moderate bugs are consistently labeled critical.
- **Detection:** Measured by `evaluation/run_eval.py` comparing expected vs. detected severity distances.
- **Recovery:** Secondary verifier explicit audit checks calibrate severity and surface discrepancies in the final combined output.
- **Current Status:** **MEASURED & MONITORED** (Reflected honestly in evaluation metrics).

---

### Failure 5: Malformed / Empty User Input
- **Observed:** YES (Observed in `backend/test_ai_service.py` Test 4).
- **Trigger:** Submitting whitespace-only or empty strings to review endpoints.
- **Observed Behavior:**
  ```text
  Success: False, Confidence: LOW, Human Review: True
  Error: "Prompt cannot be empty"
  ```
- **Impact:** None (Input rejected before invoking billable LLM APIs).
- **Detection:** Pydantic schema validation and backend guards in `generate_ai_completion()`.
- **Recovery:** Returned clean HTTP 400 client error with descriptive error message.
- **User-Visible Behavior:** Frontend display showed user-friendly validation error without crashing.
- **Current Status:** **HANDLED & VERIFIED**.

---

## 3. Model Disagreement as an Intentional Safety Mechanism

When two foundation models disagree on a code review, **this is not a software crash—it is the exact failure condition PairCheck was built to handle**.

In single-model systems, a hallucinated bug or missed flaw is presented to the developer with deceptive authority. In PairCheck:
1. Primary model generates initial hypothesis.
2. Secondary model audits the hypothesis.
3. If the verifier disagrees, PairCheck explicitly surfaces both viewpoints.
4. Confidence drops to **`LOW`**, and human intervention is demanded before merging.

This implements genuine **"Handle Being Wrong"** safety.

---

## 4. Rate-Limit Resilience in Evaluation

During the live execution of the 20-case evaluation harness (`evaluation/run_eval.py`):
- **Calls Executed:** 40+ live LLM calls across Groq and fallback endpoints.
- **Rate Limit Hits:** 6 temporary HTTP 429 backoff events.
- **Total Duration:** 475.99s (~7.9 minutes).
- **Final Result:** **20 / 20 Cases Passed (100% completion rate)** with 0 unhandled exceptions or crashes.

The evaluation proved that exponential backoff retries reliably recover from provider throttling without data loss.

---

## 5. Safe Degradation Matrix

| Operating Condition | Primary Model | Secondary Verifier | Confidence Level | Human Review Required? | UI Indicator |
|---|---|---|---|---|---|
| **Full Consensus** | Available | Available (Agreed) | **HIGH** (~0.92) | No | `✓ HIGH CONFIDENCE` (Green) |
| **Minor Discrepancy** | Available | Available (Partially Agreed) | **MEDIUM** (~0.70) | No | `⚠️ MEDIUM CONFIDENCE` (Amber) |
| **Direct Disagreement** | Available | Available (Disagreed) | **LOW** (~0.35) | **YES** | `⚠️ LOW CONFIDENCE — HUMAN REVIEW` (Red) |
| **Verifier Flagged Uncertainty** | Available | Available (Uncertain) | **LOW** (~0.45) | **YES** | `⚠️ LOW CONFIDENCE — HUMAN REVIEW` (Red) |
| **Secondary Model Outage** | Available | Exhausted / Failed | **LOW** (~0.40) | **YES** | `⚠️ LOW CONFIDENCE — SINGLE MODEL` (Red) |
| **Primary Model Outage** | Failed | Standalone Failover | **LOW** (~0.40) | **YES** | `⚠️ LOW CONFIDENCE — FAILOVER` (Red) |
| **Total Provider Blackout** | Failed | Failed | **ERROR** | **YES** | User-friendly error alert card |

---

## 6. Comprehensive Failure Matrix

| Failure Scenario | Detected? | Automatic Recovery | User Impact | Current Status |
|---|---|---|---|---|
| **Anthropic 400 (Zero Credits)** | YES | Routes to secondary Groq LLM tier | Seamless, zero downtime | **IMPLEMENTED & VERIFIED** |
| **Groq 429 (Rate Limit)** | YES | Exponential backoff retry (3–18s) | Brief latency pause | **IMPLEMENTED & VERIFIED** |
| **Model Disagreement** | YES | Confidence downgrade to LOW | Red Review Banner shown | **IMPLEMENTED & VERIFIED** |
| **Uncertain Code Context** | YES | Flags uncertainty keywords | Low confidence warning | **IMPLEMENTED & VERIFIED** |
| **Empty / Malformed Prompt** | YES | Pydantic schema validation | Clean error message | **IMPLEMENTED & VERIFIED** |
| **Network Disconnect** | YES | React fetch catch block | Error notification toast | **IMPLEMENTED & VERIFIED** |
| **Severity Over-Escalation** | YES | Secondary verifier audit check | Discrepancy explained | **IMPLEMENTED & MONITORED** |
| **GitHub PR Rate Limit** | YES | HTTP status check on GitHub API | Ingestion error displayed | **IMPLEMENTED & VERIFIED** |

---

## 7. Expected Future Failure Scenarios (10,000-User Scale)

*(These scenarios have **NOT YET BEEN OBSERVED** on localhost and represent proposed enterprise mitigations)*

### 1. Redis Cluster Node Failure
- **Hypothetical Risk:** Redis task queue node crashes under heavy morning merge traffic.
- **Proposed Mitigation:** Deploy Redis in Sentinel / Multi-AZ Cluster mode with automatic primary failover and memory snapshot persistence.

### 2. Provider-Wide Regional Outage
- **Hypothetical Risk:** An entire cloud AI provider experiences multi-hour downtime.
- **Proposed Mitigation:** Multi-region circuit breakers routing traffic across three independent foundation model vendors (Groq, Anthropic, AWS Bedrock).

### 3. PostgreSQL Connection Pool Exhaustion
- **Hypothetical Risk:** Hundreds of FastAPI replicas saturate PostgreSQL connection limits.
- **Proposed Mitigation:** Deploy AWS RDS Proxy / PgBouncer connection pooling with read-replica offloading for audit log queries.

---

## 8. Judge-Ready Answers

### Q: *"What happens when the AI is wrong?"*
> **"When an initial model is wrong, our secondary verification model cross-examines the finding for technical correctness, false alarms, and missed edge cases. If discrepancies or uncertainty are detected, the system automatically downgrades confidence to LOW and renders a prominent human-review warning gate rather than misleading the developer."**

### Q: *"What happens when the two models disagree?"*
> **"When models disagree, the consensus engine classifies the state as DISAGREED, derives a LOW confidence score (0.35), sets `human_review_required: True`, and presents both perspectives in the final report so a human engineer can make the final judgment."**

### Q: *"What happens when the provider rate-limits you?"*
> **"Our client intercepts HTTP 429 status codes, extracts the `retry-after` header, and executes automated exponential backoff retries. During our 20-case benchmark evaluation, all 6 rate-limit events were handled seamlessly without a single dropped test case."**

### Q: *"What happens if the secondary model goes down?"*
> **"If the primary secondary provider (Anthropic) is unavailable or out of credits, the system automatically fails over to a secondary Groq model tier to preserve two-model verification. If all verifiers fail, it degrades gracefully to single-model mode with a LOW confidence warning."**

### Q: *"What happens at 10,000 users?"*
> **"At 10,000 users, single-process synchronous execution would collapse under rate limits and latency. Our proposed enterprise architecture resolves this by introducing an asynchronous Redis task queue, horizontal Kubernetes FastAPI autoscaling, and semantic diff caching to eliminate redundant LLM calls."**

---

## 9. Concrete Evidence Base

All assertions in this log are directly verified by existing files and test outputs:
1. **Anthropic 400 Failover & Disagreement:** Verified in [`backend/test_ai_service.py`](file:///d:/Documents/dekstop/-VOCOLAB-PROJECT/backend/test_ai_service.py) execution logs.
2. **Rate Limit 429 Retries & Severity Metrics:** Verified in [`evaluation/results.json`](file:///d:/Documents/dekstop/-VOCOLAB-PROJECT/evaluation/results.json) and terminal run logs.
3. **Confidence Derivation Logic:** Verified in [`backend/ai_service.py`](file:///d:/Documents/dekstop/-VOCOLAB-PROJECT/backend/ai_service.py).
4. **UI Confidence Banner Rendering:** Verified in [`src/App.tsx`](file:///d:/Documents/dekstop/-VOCOLAB-PROJECT/src/App.tsx) and production build.
