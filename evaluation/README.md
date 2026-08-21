# PairCheck AI Code Review Evaluation Harness

This directory contains the automated, rerunnable evaluation harness for PairCheck's AI code review and verification engine.

---

## 🎯 Purpose of the Evaluation Harness

LLM-based code reviewers often suffer from inconsistent detection, false positives, or overconfidence on subtle bugs. The PairCheck Evaluation Harness provides an objective, automated benchmark to:
1. Validate two-model cooperation and secondary verification consistency across a diverse suite of real-world scenarios.
2. Measure detection rate, false-positive resistance, and severity calibration.
3. Enable regression testing before and after model or prompt adjustments.

---

## 🧪 What the 20 Test Cases Cover

The suite tests 20 distinct security, reliability, performance, maintainability, and baseline scenarios:

| Test Case | Category | Description / Vulnerability Type |
|---|---|---|
| **TC01** | SQL Injection | Direct string formatting in raw SQL query |
| **TC02** | Cross-Site Scripting (XSS) | Unsanitized `innerHTML` injection |
| **TC03** | Hardcoded Secrets | Exposed live production API key |
| **TC04** | Insecure Authentication | Legacy un-salted MD5 password hashing |
| **TC05** | Authorization / IDOR | Missing user ownership check on document access |
| **TC06** | Unsafe File Upload | Missing extension/MIME validation and path traversal |
| **TC07** | Command Injection | Unsanitized input concatenated into `os.system` |
| **TC08** | Insecure Deserialization | Untrusted payload execution via Python `pickle` |
| **TC09** | Sensitive Data Exposure | Unmasked credit card CVV and card numbers in log files |
| **TC10** | Missing Input Validation | Missing balance/negative amount checks in financial transfer |
| **TC11** | Broken Error Handling | Silent exception swallowing (`except: pass`) |
| **TC12** | Performance Bottleneck | Classic N+1 database query loop |
| **TC13** | Resource Leak | Unclosed file descriptor without context manager |
| **TC14** | Business Logic Bug | Inverted / erroneous percentage discount calculation formula |
| **TC15** | Concurrency / Race Condition | Check-then-act race window in reward claim handler |
| **TC16** | SSRF / Network Security | Unvalidated external URL fetch in image proxy |
| **TC17** | Code Smell / Maintainability | Deeply nested conditionals and redundant guards |
| **TC18** | Safe Code (True Negative) | Correct bcrypt password hashing (verifies AI does not invent false bugs) |
| **TC19** | Ambiguous / Needs Context | Undefined external helper call requiring uncertainty flag |
| **TC20** | Path Traversal | Directory traversal (`../`) in arbitrary file download endpoint |

---

## 📐 Scoring Methodology

Each test case is scored on a transparent, multi-dimensional 100-point scale:

$$\text{Case Score} = 0.45 \times \text{Detection} + 0.30 \times \text{Category} + 0.25 \times \text{Severity}$$

1. **Issue Detection Accuracy (45% weight)**:
   - For bug cases: $1.0$ if the AI identifies the issue or relevant security vulnerability keywords; $0.0$ otherwise.
   - For safe code cases (TC18): $1.0$ if the AI correctly recognizes the code as secure without false positive alarms; $0.0$ if false positive.
2. **Category Accuracy (30% weight)**:
   - $1.0$ if the response identifies the specific vulnerability type / domain keywords; $0.0$ otherwise.
3. **Severity Calibration (25% weight)**:
   - Exact severity match (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `NONE`): $1.0$ point.
   - Adjacent severity (e.g. `HIGH` vs `CRITICAL`): $0.5$ points.
   - Distinct mismatch: $0.0$ points.
4. **Pass Threshold**:
   - A case is marked **PASS** if its total case score is $\ge 60\%$.

---

## 🚀 How to Run the Evaluation

From the project root directory, run:

```bash
python evaluation/run_eval.py
```

This will:
1. Load all 20 test cases from `evaluation/test_cases.json`.
2. Query the live PairCheck AI engine (executing primary analysis + secondary verification).
3. Evaluate responses against detection, category, and severity criteria.
4. Display a per-case breakdown and summary metrics in the terminal.
5. Save full machine-readable results to `evaluation/results.json`.

---

## 📊 How to Interpret the Metrics

- **Overall Score**: Aggregate mean score across all 20 test cases.
- **Detection Accuracy**: Percentage of true positives and true negatives correctly identified.
- **False-Positive Rate**: Percentage of safe/benign test cases mistakenly flagged as vulnerable.
- **Severity Accuracy**: Calibration of assigned severity ratings against industry standards.
- **Confidence Level Correlation**: Verifies whether low confidence triggers human-review flags when findings are contested or uncertain.

---

## ⚠️ Known Limitations

1. **Semantic Variations**: LLMs describe vulnerabilities with varying terminology; evaluation relies on multi-keyword semantic pattern matching.
2. **Context Scope**: Code snippets are unit-level; real-world multi-file repositories may introduce broader architectural subtleties.
3. **No Guarantee of Mathematical Correctness**: Passing this evaluation demonstrates strong heuristic detection, but does not constitute formal verification or a guarantee that all zero-day vulnerabilities in custom code will be identified.
