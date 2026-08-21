# PairCheck — Prior-Art Check

## Why We Did This

As part of the hackathon evaluation requirements, we conducted a prior-art analysis to identify the closest existing solutions in the AI code-review domain, analyze their current capabilities, and articulate PairCheck's specific architectural and engineering differentiators.

---

## Existing Product 1

- **Name:** CodeRabbit
- **Website:** https://coderabbit.ai
- **What it does:** An AI-powered code review tool that integrates directly into GitHub and GitLab pull requests to provide line-by-line review comments, pull request summaries, commit walk-throughs, and interactive conversational chat on PRs.
- **Why it is similar:** Both PairCheck and CodeRabbit analyze GitHub pull request diffs, metadata, and changed files to identify potential bugs, security issues, performance bottlenecks, and code quality concerns using LLMs.
- **How PairCheck differs:** CodeRabbit relies primarily on single-engine generation per comment with proprietary heuristic guardrails, whereas PairCheck implements an explicit **two-model cross-examination architecture** where a primary reviewer (Groq) is independently audited by a second distinct verifier (Anthropic Claude / secondary LLM) that checks for false positives and explicitly outputs a consensus-derived confidence rating with human-review escalation banners.

---

## Existing Product 2

- **Name:** Qodo PR-Agent (formerly CodiumAI PR-Agent)
- **Website:** https://www.qodo.ai (Open Source: https://github.com/Codium-ai/pr-agent)
- **What it does:** An open-source and enterprise AI pull request assistant that provides automated PR descriptions, code reviews, suggestions, test generation, and security checks across GitHub, GitLab, and Bitbucket.
- **Why it is similar:** Both systems ingest GitHub PR URLs/APIs, parse changed file patches and additions/deletions, and prompt foundation models to highlight defects, security vulnerabilities, and improvements.
- **How PairCheck differs:** While Qodo PR-Agent focuses heavily on broad automation commands (e.g., `/describe`, `/improve`, `/generate_tests`) driven by single configurable prompts per command, PairCheck focuses specifically on the **"Handle Being Wrong" safety pipeline**—dynamically calculating a multi-signal AI confidence score (HIGH, MEDIUM, LOW) based on whether the independent verifier agrees, partially agrees, or flags uncertainty, and automatically triggering a prominent "HUMAN REVIEW REQUIRED" gate when models disagree.

---

## Existing Product 3

- **Name:** Ellipsis
- **Website:** https://www.ellipsis.dev
- **What it does:** An autonomous AI software engineer for pull requests that reviews code changes on GitHub, tests code logic, identifies regressions, and creates automatic pull requests to fix flagged issues.
- **Why it is similar:** Both tools analyze GitHub pull request code changes to spot bugs, security vulnerabilities, and logic flaws before merge.
- **How PairCheck differs:** Ellipsis is designed for autonomous code generation and automatic fix commits, whereas PairCheck focuses on transparent peer-review pair programming with a dedicated **20-case objective evaluation harness (`evaluation/run_eval.py`)** that tests model consensus across 20 distinct categories with automated regression scoring.

---

## PairCheck's Differentiation

Based strictly on the features implemented and verified in this codebase:

1. **Genuine Two-Model Cooperative Review Engine**: PairCheck does not simply query one LLM or use a secondary model only as a catastrophic fallback. Instead, the primary analysis (Groq) is fed into an independent secondary verifier (Anthropic Claude or secondary verification LLM) to check for correctness, missed issues, and false positives.
2. **Transparent Agreement & Consensus Detection**: The secondary model evaluates whether it agrees, partially agrees, or disagrees with the primary findings, creating a transparent audit trail of agreement rather than a single black-box output.
3. **Multi-Signal AI Confidence & Human-Review Safety Layer ("Handle Being Wrong")**: The system derives a meaningful confidence level (`HIGH`, `MEDIUM`, `LOW`) and numeric score based on model alignment and verifier uncertainty keywords. When models disagree or uncertainty is detected, it automatically renders a prominent `⚠️ LOW CONFIDENCE — HUMAN REVIEW REQUIRED` warning.
4. **Automated, Rerunnable 20-Case Evaluation Harness**: Includes an integrated benchmark suite (`evaluation/test_cases.json` & `evaluation/run_eval.py`) that tests 20 distinct code situations (e.g., SQLi, XSS, SSRF, IDOR, Race Conditions, Safe Code true negatives, and Ambiguous context) with automated accuracy and false-positive tracking.
5. **Robust Local-First Resilience**: Full fallback recovery between models and rate-limit backoff handling with zero API keys or secrets exposed in frontend code or client DOM.

---

## Honest Positioning

- **What PairCheck is NOT claiming**:
  - We do not claim to have invented the concept of AI code review or pull request ingestion.
  - We do not claim our local application is already a global multi-tenant SaaS.
  - We do not claim that AI confidence scoring provides mathematical certainty or a zero-error guarantee.
  - We do not claim that Anthropic Claude is the sole verifier, acknowledging that when Anthropic quota is exhausted, the architecture seamlessly routes to a distinct secondary model to preserve two-model cooperation.
- **What PairCheck actually contributed**:
  - A clean, working pair-programming architecture demonstrating how multi-model consensus and explicit disagreement detection can mitigate hallucinated code review findings and safely escalate low-confidence conclusions to human developers.

---

### Three Closest Existing Products

| Existing Product | Website | Core Similarity | PairCheck Difference |
|---|---|---|---|
| **CodeRabbit** | [coderabbit.ai](https://coderabbit.ai) | AI PR summary and automated code review comments on GitHub PRs. | PairCheck uses an explicit two-model peer-review cross-examination with dynamic disagreement detection. |
| **Qodo PR-Agent** | [qodo.ai](https://www.qodo.ai) | Open-source GitHub PR ingestion, diff review, and vulnerability detection. | PairCheck implements a dedicated "Handle Being Wrong" confidence gate that automatically triggers human-review escalation banners on contested findings. |
| **Ellipsis** | [ellipsis.dev](https://www.ellipsis.dev) | Automated GitHub PR defect detection and review bot. | PairCheck features an integrated 20-case rerunnable evaluation harness measuring detection, category, and severity calibration. |
