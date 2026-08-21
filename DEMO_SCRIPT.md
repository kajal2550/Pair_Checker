# PairCheck — 90-Second Live Demo Script

---

## ⏱️ Timing & Stage Breakdown

### 0:00 – 0:15 | The Hook & The Problem
> **Presenter:**
> *"Hi judges. AI code review is transforming software development, but it has a dangerous blind spot: standard AI reviewers are frequently **confidently wrong**—inventing false bugs or missing critical exploits with absolute linguistic confidence.*
>
> *This is **PairCheck**: an AI pull request review system where one model reviews your code, and a second model independently challenges the review before confidence-gated human action."*

---

### 0:15 – 0:35 | GitHub PR Ingestion & Context Enrichment
> **Presenter:** *(Screen shares `http://localhost:3000`)*
> *"Let's test this live on a real GitHub Pull Request. I'll paste a PR URL here and click **Ingest PR**.*
>
> *Immediately, PairCheck parses the commit metadata, addition/deletion stats, and the exact code patch diff. The developer gets instant visibility into the changed files without leaving the dashboard."*

---

### 0:35 – 0:60 | Two-Model Peer Review & Disagreement Detection
> **Presenter:** *(Clicks "Full Code Review")*
> *"Now watch our two-model cooperation pipeline in action.*
>
> *Step 1: Our primary Groq engine rapidly performs initial vulnerability and code smell detection.*
>
> *Step 2: Instead of showing this blindly to the developer, PairCheck forwards the initial finding and diff to an independent second model—our verifier. The verifier audits the primary output for false positives, correctness, and missed edge cases.*
>
> *Notice our consensus badge: PairCheck detected whether the models **Agreed**, **Partially Agreed**, or **Disagreed**."*

---

### 1:00 – 1:15 | "Handle Being Wrong" (AI Confidence & Human Review Gate)
> **Presenter:** *(Points to confidence badge and warning banner)*
> *"Here is where PairCheck truly sets itself apart: **Handling Being Wrong**.*
>
> *Our multi-signal confidence engine derives a calibrated score. When models disagree or flag uncertainty, PairCheck doesn't pretend to be certain. It drops confidence to **LOW** and triggers this prominent warning banner:*
>
> `⚠️ LOW CONFIDENCE — HUMAN REVIEW REQUIRED`
>
> *We safely gate high-risk actions by demanding human-in-the-loop oversight before merging."*

---

### 1:15 – 1:30 | Evaluation Harness, Cost & Conclusion
> **Presenter:**
> *"We didn't just build a prototype—we proved it with a 20-case automated benchmark suite covering SQLi, XSS, Race Conditions, and Safe Code true negatives, scoring **89.4 out of 100** with a **0% false-positive rate**.*
>
> *All of this costs less than **2 cents per review** with zero API keys exposed in the frontend.*
>
> *PairCheck turns AI code review from a risky gamble into a verifiable, peer-reviewed safety layer. Thank you!"*
