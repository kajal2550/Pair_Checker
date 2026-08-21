# PairCheck — Cost Ceiling & Scalability Analysis

---

## 1. Cost Ceiling

### Stated Daily Budget Ceiling
> **PairCheck must remain below $5.00 per day under the stated realistic hackathon demo usage assumptions.**

### Baseline Demo Usage Assumptions (1 Full Day)
- **Active Users / Testers:** 25 users
- **PR Reviews per User:** 4 reviews/day
- **Total PR Reviews:** 100 reviews/day
- **AI Calls per PR Review:** 2 calls (1 Primary Groq Analysis + 1 Secondary Verification)
- **Total Model Calls:** 200 model invocations/day
- **Average Tokens per Review:**
  - *Primary Call:* 1,500 input tokens (PR patch/diff + prompt) + 500 output tokens
  - *Verification Call:* 2,500 input tokens (PR patch + initial analysis + review prompt) + 500 output tokens
  - *Combined per Review:* 4,000 input tokens + 1,000 output tokens (5,000 tokens total)
- **Retry / Overhead Buffer:** 10% overhead for rate-limit retries or follow-up chat turns.

---

## 2. Cost Calculation

### Pricing Assumptions
*(Pricing assumption — verify against provider pricing before production deployment)*
- **Primary Provider (Groq — Llama 3.3 70B / Compound Mini):**
  - Input: $0.59 / 1M tokens ($0.00000059/token)
  - Output: $0.79 / 1M tokens ($0.00000079/token)
- **Secondary Verifier (Anthropic Claude 3.5 Sonnet / Haiku / Secondary Groq Tier):**
  - Blended Input: $3.00 / 1M tokens ($0.0000030/token)
  - Blended Output: $15.00 / 1M tokens ($0.0000150/token)
  *(When routed to secondary Groq tier during fallback, cost drops to ~$0.70/1M tokens).*

### Step-by-Step Cost Breakdown per Review
1. **Primary Analysis Call (Groq):**
   $$\text{Input: } 1,500 \times \$0.00000059 = \$0.000885$$
   $$\text{Output: } 500 \times \$0.00000079 = \$0.000395$$
   $$\text{Primary Subtotal} = \$0.00128$$

2. **Secondary Verification Call (Anthropic / Verifier):**
   $$\text{Input: } 2,500 \times \$0.00000300 = \$0.007500$$
   $$\text{Output: } 500 \times \$0.00001500 = \$0.007500$$
   $$\text{Verification Subtotal} = \$0.01500$$
   *(If secondary Groq tier is used: Subtotal is $\approx \$0.00200$)*

3. **Combined Baseline per PR Review:**
   $$\text{Base Cost} = \$0.00128 + \$0.01500 = \$0.01628$$
   $$\text{With 10\% Retry Overhead} = \$0.01628 \times 1.10 = \mathbf{\$0.0179} \text{ per PR review}$$

### Full-Day Demo Cost (100 Reviews)
$$\text{Daily Total} = 100 \text{ reviews} \times \$0.0179 = \mathbf{\$1.79 \text{ / day}}$$
*(Comfortably within our **$5.00/day** cost ceiling, leaving a 2.8× safety buffer).*

---

## 3. Current Hackathon Usage Workload Cost

| Workload Scope | Number of Reviews | Total AI Calls | Estimated Tokens | Estimated Cost |
|---|---|---|---|---|
| **1 Single PR Review** | 1 review | 2 calls | 5,500 tokens | **$0.018** |
| **10 PR Reviews** | 10 reviews | 20 calls | 55,000 tokens | **$0.18** |
| **100 PR Reviews** | 100 reviews | 200 calls | 550,000 tokens | **$1.79** |
| **Full-Day Realistic Demo** | 100 reviews + tests | 250 calls | 700,000 tokens | **$2.35** |

---

## 4. What Breaks at 10,000 Users?

An honest technical analysis of scaling bottlenecks when transitioning from a local prototype to 10,000 concurrent daily users:

### 1. API Rate Limits
- **The Bottleneck:** 10,000 active developers generating 40,000 reviews/day creates ~80,000 LLM calls/day (~55 calls/minute average, spiking to 300+ calls/minute during peak hours).
- **Failure Mode:** Standard public tier rate limits (RPM / TPM) on Groq and Anthropic will immediately throttle requests with HTTP 429 errors. Without an asynchronous queue and enterprise tier quotas, user requests will fail en masse.

### 2. AI Cost
- **The Bottleneck:** 40,000 two-model reviews/day $\times \$0.0179 = \mathbf{\$716.00/\text{day}}$ ($\approx \mathbf{\$21,480/\text{month}}$).
- **Failure Mode:** The secondary verification step becomes the cost driver (~85% of total LLM expenditure). Without tiered model routing, token truncation, and caching identical diff hashes, token costs scale linearly with user count.

### 3. Latency & User Experience
- **The Bottleneck:** Each review executes two sequential LLM calls (Primary Analysis: ~1.5s + Secondary Verification: ~2.5s = ~4.0s total roundtrip).
- **Failure Mode:** In a synchronous HTTP request/response model, users experience long blocking spinners. Any network jitter or model retry doubles latency to 8–12s, leading to client-side timeouts.

### 4. Backend Capacity (Single Process)
- **The Bottleneck:** Current backend runs as a single Uvicorn/FastAPI process on a single host.
- **Failure Mode:** Python's event loop and server CPU will bottleneck on concurrent JSON parsing, SSL handshakes, and open socket connections under thousands of concurrent HTTP requests.

### 5. Queueing
- **The Bottleneck:** Currently, requests execute immediately upon arrival.
- **Failure Mode:** Traffic spikes (e.g. morning merge rushes) will overwhelm backend worker threads and third-party API rate limits without a durable message broker (Redis / Celery / BullMQ) to smooth out traffic bursts.

### 6. Database / Storage
- **The Bottleneck:** Evaluation metrics and PR review states currently persist in local files (`results.json`, memory).
- **Failure Mode:** Local filesystem writes suffer from race conditions and lock contention under multi-threaded concurrency. A scalable multi-tenant SQL database (PostgreSQL with read-replicas) is mandatory.

### 7. Provider Failure & Outages
- **The Bottleneck:** Third-party LLM providers periodically suffer elevated latency, degraded performance, or regional outages.
- **Failure Mode:** If Groq or Anthropic experiences an outage, a naive fallback can cascade traffic to the backup provider, instantly exceeding the backup's rate limit.

### 8. Concurrency Control
- **The Bottleneck:** Multiple developers submitting reviews to the same pull request simultaneously creates redundant duplicate LLM runs.
- **Failure Mode:** Wasted API budget and contradictory review comments posted to the same PR thread.

---

## 5. Proposed 10,000 User Architecture

```
[ Developer Clients (Web / GitHub Webhooks) ]
                      │
                      ▼
        [ Cloudflare CDN & WAF / DDoS ]
                      │
                      ▼
            [ Load Balancer (ALB) ]
                      │
       ┌──────────────┴──────────────┐
       ▼                             ▼
[ FastAPI Service #1 ]      [ FastAPI Service #N ] (Auto-scaling cluster)
       │                             │
       └──────────────┬──────────────┘
                      │ (Enqueue review task)
                      ▼
         [ Redis Cluster / Task Queue ]
                      │
       ┌──────────────┴──────────────┐
       ▼                             ▼
 [ AI Worker Pool #1 ]        [ AI Worker Pool #M ] (Async Worker Pods)
       │                             │
       ├─────────────────────────────┤
       ▼                             ▼
 [ Semantic Cache ]           [ Model Router & Circuit Breaker ]
 (Redis / ChromaDB)                  │
                       ┌─────────────┴─────────────┐
                       ▼                           ▼
            [ Primary Groq Engine ]     [ Secondary Verifier Engine ]
            (Fast Initial Analysis)     (Anthropic / Claude / Fallback)
                       │                           │
                       └─────────────┬─────────────┘
                                     │ (Combined & Scored)
                                     ▼
                      [ PostgreSQL Cluster (Supabase) ]
                      (Review History & Audit Logs)
                                     │
                                     ▼
                      [ WebSocket / Webhook Dispatcher ]
                      (Real-time updates to UI / GitHub PR)
```

### Component Breakdown
1. **Load Balancer & API Gateway:** Distributes incoming HTTP/WebSocket traffic evenly across stateless FastAPI nodes with SSL termination and IP rate-limiting.
2. **Auto-Scaling FastAPI Cluster:** Handles auth verification, PR payload ingestion, and webhook processing statelessly.
3. **Redis Task Queue (BullMQ / Celery):** Buffers incoming PR review requests, preventing API rate-limit exhaustion during sudden traffic spikes.
4. **Asynchronous AI Worker Pool:** Pulls jobs from the queue, enforces token budgets, and manages two-model orchestration.
5. **Semantic Cache & Diff Hashing:** Caches analysis for identical code diff chunks, eliminating up to 30% of duplicate LLM calls.
6. **Model Router & Circuit Breaker:** Dynamically routes requests, monitors provider error rates, and switches providers automatically during degradation.
7. **PostgreSQL Relational Store:** Houses PR review history, confidence audit trails, and multi-tenant user accounts.
8. **Real-Time Notification Dispatcher:** Pushes completed review updates to the React frontend via WebSockets and posts review comments back to GitHub via GitHub Apps API.

---

## 6. Cost-Control Strategies

| Strategy | Description | Status |
|---|---|---|
| **Max Diff Token Truncation** | Cap PR patches to 4,000 tokens; truncate massive lockfiles and generated code. | **IMPLEMENTED** |
| **Provider Fallback & Retries** | Automatic retry with backoff on 429s and automatic secondary model routing. | **IMPLEMENTED** |
| **Sanitized Error Recovery** | Graceful fallback to single-model mode if verifier is exhausted without crashing. | **IMPLEMENTED** |
| **Semantic Diff Caching** | Cache LLM review results by `sha256(diff + prompt)` to eliminate duplicate runs. | *PROPOSED* |
| **Tiered Model Routing** | Route small PRs (<50 lines) to lighter models; reserve heavy models for complex PRs. | *PROPOSED* |
| **Async Background Queuing** | Queue reviews in Redis/Celery to smooth out spikes and stay under provider RPM limits. | *PROPOSED* |
| **Per-User Daily Quotas** | Enforce a hard cap of 20 PR reviews per user/day on free tiers to prevent abuse. | *PROPOSED* |
| **Prompt Token Compression** | Strip redundant boilerplate from diffs and AST representations before prompting. | *PROPOSED* |

---

## 7. Current Prototype Limitations

- **Localhost Single Instance:** Running on a single Uvicorn process; cannot handle concurrent load beyond local testing.
- **In-Memory / Local Storage:** Results and evaluation runs persist to local JSON files (`evaluation/results.json`), not a clustered database.
- **Synchronous HTTP Flow:** Browser waits on an open HTTP connection while both models finish (~3–5s).
- **Public API Quota Vulnerability:** Bound to developer-tier rate limits and credit balances on third-party providers.

---

## 8. Judge Answer

### Question: *"What breaks at 10,000 users?"*

> **"At 10,000 daily users, the system breaks across three primary dimensions: third-party API rate limits, sequential roundtrip latency, and linear token expenditure. Generating ~80,000 two-model LLM calls daily would instantly breach standard provider RPM/TPM ceilings and cause client timeouts in our current synchronous HTTP architecture. Furthermore, un-cached verification calls would drive daily API expenses to over $700/day. Scaling to 10,000 users requires transitioning from our synchronous prototype to an asynchronous Redis job queue with auto-scaling worker pods, implementing semantic diff caching to eliminate redundant evaluations, and establishing enterprise provider rate limits with horizontal FastAPI load balancing."**
