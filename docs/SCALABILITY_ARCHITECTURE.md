# PairCheck — Technical Scalability Architecture Specification (10,000 Users)

This document details the target enterprise architecture required to scale PairCheck from the local developer prototype to **10,000 daily active users** handling **40,000 PR reviews per day**.

---

## 1. System Scale Target & Traffic Profile

| Metric | Target Value |
|---|---|
| **Daily Active Users (DAU)** | 10,000 developers |
| **Daily Pull Request Reviews** | 40,000 PR reviews / day |
| **Model Invocations** | 80,000 model calls / day (2 calls / review) |
| **Peak Review Traffic** | ~60 reviews / minute (Spike: ~200 reviews / min) |
| **Average Payload Size** | 25 KB diff payload (~4,000 tokens) |
| **Target P95 End-to-End Latency** | < 6.0 seconds (Async webhook notification < 15s) |

---

## 2. Distributed Architecture Diagram

```
                       [ GitHub Webhooks / IDE Extensions / Web App ]
                                             │
                                             ▼
                              [ Cloudflare WAF & Edge Cache ]
                               (DDoS Protection, SSL, Rate Limiting)
                                             │
                                             ▼
                                [ AWS Application Load Balancer ]
                                             │
                      ┌──────────────────────┴──────────────────────┐
                      ▼                                             ▼
          [ FastAPI Stateless Pod 1 ]                   [ FastAPI Stateless Pod N ]
          (Autoscaling: 5 - 30 replicas)                (CPU/Memory target: 65%)
                      │                                             │
                      └──────────────────────┬──────────────────────┘
                                             │
                                             ▼
                               [ Redis Cluster (Job Queue) ]
                             (BullMQ / Celery Message Broker)
                                             │
                      ┌──────────────────────┴──────────────────────┐
                      ▼                                             ▼
            [ AI Worker Pod 1 ]                           [ AI Worker Pod M ]
            (Async Review Orchestrator)                   (Async Review Orchestrator)
                      │                                             │
                      ├──────────────────────┬──────────────────────┤
                      ▼                      ▼                      ▼
             [ Redis Diff Cache ]    [ Circuit Breaker ]    [ Rate Limit Token Bucket ]
             (SHA-256 Cache Hit)     (Provider Health)      (Strict RPM/TPM Enforcement)
                                             │
                      ┌──────────────────────┴──────────────────────┐
                      ▼                                             ▼
           [ Primary LLM Cluster ]                      [ Secondary Verifier LLM ]
           - Groq Enterprise Fleet                      - Anthropic Enterprise / Fallback
           - Llama 3.3 70B Fast Engine                  - Claude 3.5 Sonnet / Haiku
                      │                                             │
                      └──────────────────────┬──────────────────────┘
                                             │
                                             ▼
                           [ PostgreSQL Cluster (Primary/Replica) ]
                            - Multi-Tenant Accounts & Audit Logs
                            - Review Findings & Consensus Metrics
                                             │
                                             ▼
                             [ Notification / Webhook Dispatcher ]
                             - WebSocket server for live browser updates
                             - GitHub PR Comments & Status Checks API
```

---

## 3. Core Component Specifications

### 3.1. API Gateway & Ingress Layer
- **Technology:** Cloudflare Enterprise + AWS Application Load Balancer (ALB).
- **Responsibilities:**
  - Enforces IP-based and API token rate limiting (Token Bucket: 120 req/min per user).
  - Handles SSL/TLS termination and protects against DDoS attacks.
  - Terminates long-lived WebSocket connections for real-time frontend streaming.

### 3.2. Stateless FastAPI Application Cluster
- **Technology:** Containerized FastAPI (Python 3.13) running on Kubernetes (EKS / GKE).
- **Scaling Rule:** Horizontal Pod Autoscaler (HPA) targeting 65% CPU utilization (5 minimum to 30 maximum pods).
- **Responsibilities:**
  - GitHub Webhook signature validation (`X-Hub-Signature-256`).
  - PR diff extraction and token length validation (hard cap at 4,000 tokens).
  - Pushes review jobs to the Redis Queue and immediately returns `202 Accepted` with a `job_id`.

### 3.3. Asynchronous Job Queue & AI Worker Pool
- **Technology:** Redis Cluster + Celery / BullMQ workers.
- **Workflow:**
  1. Worker dequeues `ReviewJob`.
  2. Computes `diff_hash = sha256(repo + pr_number + head_sha + patch)`.
  3. Checks Redis Cache; if cache hit, returns stored result immediately.
  4. If cache miss, acquires rate-limit slot from the Token Bucket limiter.
  5. Dispatches Step 1 (Primary Groq Analysis) $\rightarrow$ Dispatches Step 2 (Secondary Verification).
  6. Executes `calculate_confidence()` to evaluate model agreement and human-review flags.
  7. Persists review report in PostgreSQL and notifies the developer via WebSocket/GitHub comment.

### 3.4. Multi-Tier Caching Strategy
- **L1 Diff Cache:** Caches exact commit patches (`TTL = 7 days`). Eliminates duplicate analyses when PR is reopened or re-reviewed without code changes.
- **L2 Semantic Fragment Cache:** Caches standardized review feedback on recurring boilerplate patterns (e.g. repeated file headers, standard package imports).

### 3.5. Circuit Breaker & Provider Fallback
- **Technology:** Python `pybreaker` / Envoy circuit breaking.
- **Failure Thresholds:**
  - If Primary Provider error rate exceeds 5% over a 60-second window, circuit trips to `HALF-OPEN` and shifts 50% traffic to Secondary Groq/Anthropic endpoints.
  - If provider returns `429 Too Many Requests`, worker automatically pauses queue consumption for that provider and backs off exponentially.

---

## 4. Cost Projections at 10,000 Users

| Optimization State | Daily LLM Cost | Monthly LLM Cost | Cost per Review |
|---|---|---|---|
| **Un-optimized (Naive Sequential Calls)** | $716.00 | $21,480 | $0.0179 |
| **With Diff Caching (25% Hit Rate)** | $537.00 | $16,110 | $0.0134 |
| **With Dynamic Model Tiering (Small PRs $\rightarrow$ Lighter Model)** | $358.00 | $10,740 | $0.0089 |
| **Full Optimization (Caching + Tiering + Prompt Compression)** | **$268.50** | **$8,055** | **$0.0067** |

---

## 5. Security & Isolation Controls
1. **Zero Secret Persistence:** API keys stored exclusively in AWS Secrets Manager / Vault with automated rotation; never logged or returned in responses.
2. **Tenant Isolation:** Multi-tenant PostgreSQL database partitioned by `organization_id` using Row-Level Security (RLS).
3. **Data Retention Policy:** Code diffs retained only for the duration of the review session; code is never stored in plaintext training sets.
