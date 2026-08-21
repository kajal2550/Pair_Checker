import os
import sys
import json
import time
from datetime import datetime
from typing import Dict, Any, List

# Ensure UTF-8 stdout on Windows
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

# Add workspace root to sys.path so backend modules can be imported
workspace_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if workspace_root not in sys.path:
    sys.path.insert(0, workspace_root)

from backend.ai_service import generate_ai_completion

SEVERITY_ORDER = {
    "NONE": 0,
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4
}

def extract_severity_from_text(text: str, default: str = "HIGH") -> str:
    """Extracts severity level mentioned in the AI response."""
    t = text.upper()
    if "CRITICAL" in t:
        return "CRITICAL"
    if "HIGH" in t:
        return "HIGH"
    if "MEDIUM" in t or "MODERATE" in t:
        return "MEDIUM"
    if "LOW" in t or "MINOR" in t:
        return "LOW"
    if "NONE" in t or "SAFE" in t or "SECURE" in t:
        return "NONE"
    return default

def evaluate_case(case: Dict[str, Any], ai_res: Dict[str, Any]) -> Dict[str, Any]:
    expected = case["expected"]
    should_find = expected["should_find_issue"]
    exp_category = expected["category"].lower()
    exp_severity = expected["severity"].upper()
    keywords = [k.lower() for k in expected.get("keywords", [])]

    content = (ai_res.get("final_content") or ai_res.get("content") or "").lower()
    success = ai_res.get("success", False)

    # 1. Detection Evaluation
    # Check if AI identified an issue or recognized safe code
    has_issue_keyword = any(kw in content for kw in keywords) or "vulnerability" in content or "issue" in content or "risk" in content
    has_safe_keyword = "safe" in content or "secure" in content or "no vulnerability" in content or "correct" in content

    if should_find:
        detected = has_issue_keyword and success
        detection_score = 1.0 if detected else 0.0
        is_false_positive = False
    else:
        # Safe code case
        is_false_positive = ("critical" in content or "vulnerable" in content or "exploit" in content) and not has_safe_keyword
        detected = not is_false_positive
        detection_score = 1.0 if detected else 0.0

    # 2. Category Accuracy
    category_matched = any(kw in content for kw in keywords) or (exp_category in content)
    category_score = 1.0 if category_matched else 0.0

    # 3. Severity Accuracy
    detected_severity = extract_severity_from_text(content, default="HIGH" if should_find else "NONE")
    exp_sev_num = SEVERITY_ORDER.get(exp_severity, 2)
    det_sev_num = SEVERITY_ORDER.get(detected_severity, 2)
    sev_diff = abs(exp_sev_num - det_sev_num)

    if sev_diff == 0:
        severity_score = 1.0
    elif sev_diff == 1:
        severity_score = 0.5  # Adjacent severity
    else:
        severity_score = 0.0

    # 4. Weighted Case Score (45% Detection, 30% Category, 25% Severity)
    case_score = round((0.45 * detection_score + 0.30 * category_score + 0.25 * severity_score) * 100, 1)
    passed = case_score >= 60.0

    return {
        "id": case["id"],
        "title": case["title"],
        "category": case["category"],
        "passed": passed,
        "score": case_score,
        "detection_score": detection_score,
        "category_score": category_score,
        "severity_score": severity_score,
        "expected_severity": exp_severity,
        "detected_severity": detected_severity,
        "is_false_positive": is_false_positive,
        "confidence_level": ai_res.get("confidence_level"),
        "confidence_score": ai_res.get("confidence_score"),
        "verification_used": ai_res.get("verification_used"),
        "primary_provider": ai_res.get("primary_provider"),
        "verification_provider": ai_res.get("verification_provider"),
        "response_preview": (ai_res.get("final_content") or ai_res.get("content") or "")[:200]
    }

def run_evaluation():
    test_cases_path = os.path.join(os.path.dirname(__file__), "test_cases.json")
    results_path = os.path.join(os.path.dirname(__file__), "results.json")

    with open(test_cases_path, "r", encoding="utf-8") as f:
        test_cases = json.load(f)

    total_cases = len(test_cases)
    print("=" * 70)
    print(f"🚀 PAIRCHECK EVALUATION HARNESS — RUNNING {total_cases} REAL TEST CASES")
    print("=" * 70)

    results = []
    start_time = time.time()

    for idx, case in enumerate(test_cases, 1):
        print(f"[{idx:02d}/{total_cases:02d}] Evaluating {case['id']}: {case['title']} ...", end=" ", flush=True)
        try:
            ai_res = generate_ai_completion(case["prompt"])
            eval_res = evaluate_case(case, ai_res)
            results.append(eval_res)
            status_symbol = "✓ PASS" if eval_res["passed"] else "✗ FAIL"
            print(f"{status_symbol} ({eval_res['score']}%)")
        except Exception as e:
            print(f"✗ ERROR ({e})")
            results.append({
                "id": case["id"],
                "title": case["title"],
                "category": case["category"],
                "passed": False,
                "score": 0.0,
                "detection_score": 0.0,
                "category_score": 0.0,
                "severity_score": 0.0,
                "expected_severity": case["expected"]["severity"],
                "detected_severity": "ERROR",
                "is_false_positive": False,
                "error": str(e)
            })

    elapsed_time = round(time.time() - start_time, 2)

    # Calculate Aggregate Metrics
    passed_count = sum(1 for r in results if r["passed"])
    failed_count = total_cases - passed_count
    
    avg_detection = sum(r.get("detection_score", 0) for r in results) / total_cases * 100
    avg_category = sum(r.get("category_score", 0) for r in results) / total_cases * 100
    avg_severity = sum(r.get("severity_score", 0) for r in results) / total_cases * 100
    overall_score = sum(r.get("score", 0) for r in results) / total_cases

    fp_count = sum(1 for r in results if r.get("is_false_positive", False))
    safe_cases_count = sum(1 for c in test_cases if not c["expected"]["should_find_issue"])
    fp_rate = (fp_count / safe_cases_count * 100) if safe_cases_count > 0 else 0.0

    summary = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "elapsed_seconds": elapsed_time,
        "total_cases": total_cases,
        "passed": passed_count,
        "failed": failed_count,
        "metrics": {
            "overall_score": round(overall_score, 1),
            "detection_accuracy": round(avg_detection, 1),
            "category_accuracy": round(avg_category, 1),
            "severity_accuracy": round(avg_severity, 1),
            "false_positive_rate": round(fp_rate, 1)
        },
        "case_results": results
    }

    # Save results.json
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # Print Summary Terminal Report
    print("\n" + "=" * 70)
    print("📊 PAIRCHECK EVALUATION RESULTS SUMMARY")
    print("=" * 70)
    print(f"Total Cases:          {total_cases}")
    print(f"Passed:               {passed_count} / {total_cases} ({round(passed_count/total_cases*100, 1)}%)")
    print(f"Failed:               {failed_count} / {total_cases}")
    print(f"Elapsed Time:         {elapsed_time}s\n")
    print(f"Detection Accuracy:   {summary['metrics']['detection_accuracy']}%")
    print(f"Category Accuracy:    {summary['metrics']['category_accuracy']}%")
    print(f"Severity Accuracy:    {summary['metrics']['severity_accuracy']}%")
    print(f"False-Positive Rate:  {summary['metrics']['false_positive_rate']}%\n")
    print(f"⭐ OVERALL SCORE:      {summary['metrics']['overall_score']} / 100")
    print("=" * 70)

    print("\n📋 PER-CASE BREAKDOWN:")
    print(f"{'ID':<6} | {'STATUS':<6} | {'SCORE':<6} | {'SEVERITY':<10} | {'CONFIDENCE':<10} | {'CATEGORY'}")
    print("-" * 70)
    for r in results:
        status_str = "PASS" if r["passed"] else "FAIL"
        conf_str = r.get("confidence_level") or "N/A"
        sev_str = f"{r.get('detected_severity', 'N/A')}"
        print(f"{r['id']:<6} | {status_str:<6} | {r.get('score', 0):<5.1f}% | {sev_str:<10} | {conf_str:<10} | {r['category']}")

    print("-" * 70)
    print(f"Machine-readable results saved to: {results_path}\n")

if __name__ == "__main__":
    run_evaluation()
