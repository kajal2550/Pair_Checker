import sys
import os

# Configure UTF-8 encoding for Windows terminal output
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

# Add parent directory to path so imports work cleanly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.ai_service import (
    generate_ai_completion,
    initial_groq_analysis,
    anthropic_verification,
    combine_review_results,
    calculate_confidence
)

def run_tests():
    print("=== PairCheck Two-Model Cooperation & AI Confidence Safety Layer Test ===")
    
    # Test 1: Full Two-Model Review Pipeline
    print("\n[Test 1] Testing Two-Model Review Flow (Groq Initial -> Verifier Model)...")
    res1 = generate_ai_completion("Review a pull request that adds JWT token verification.")
    
    print(f"Success: {res1['success']}")
    print(f"Verification Used: {res1.get('verification_used')}")
    print(f"Primary Model: {res1.get('primary_provider')} ({res1.get('primary_model')})")
    print(f"Verification Model: {res1.get('verification_provider')} ({res1.get('verification_model')})")
    print(f"Agreement Status: {res1.get('verification_agreement')}")
    print(f"Confidence Level: {res1.get('confidence_level')} (Score: {res1.get('confidence_score')})")
    print(f"Human Review Required: {res1.get('human_review_required')}")
    print(f"Confidence Reasons: {res1.get('confidence_reasons')}")
    
    assert res1['success'] is True, f"Two-model completion failed: {res1.get('error')}"
    assert res1.get('verification_used') is True, "Verification stage should be active"
    assert res1.get('primary_provider') == 'groq', "Primary provider should be groq"

    # Test 2: AI Confidence Derivation Unit Tests (HIGH, MEDIUM, LOW)
    print("\n[Test 2] Testing Confidence Derivation Logic (calculate_confidence)...")
    
    # Case 2A: HIGH Confidence (Agreement, no conflict/uncertainty)
    conf_high = calculate_confidence(
        agreement_status="AGREED",
        initial_analysis="Found NO security vulnerabilities.",
        verification_analysis="I AGREE with the initial findings. Everything is secure.",
        verification_used=True
    )
    print(f"  HIGH Case -> Level: {conf_high['confidence_level']}, Score: {conf_high['confidence_score']}, Human Review: {conf_high['human_review_required']}")
    assert conf_high['confidence_level'] == "HIGH", "Agreement should yield HIGH confidence"
    assert conf_high['human_review_required'] is False, "HIGH confidence should not require human review"
    assert conf_high['confidence_score'] >= 0.80, "HIGH confidence score should be >= 0.80"

    # Case 2B: MEDIUM Confidence (Partial agreement / minor discrepancies)
    conf_med = calculate_confidence(
        agreement_status="PARTIALLY AGREED",
        initial_analysis="Code has potential performance bottleneck.",
        verification_analysis="I PARTIALLY AGREE. Performance is fine, but exception handling could be improved.",
        verification_used=True
    )
    print(f"  MEDIUM Case -> Level: {conf_med['confidence_level']}, Score: {conf_med['confidence_score']}, Human Review: {conf_med['human_review_required']}")
    assert conf_med['confidence_level'] == "MEDIUM", "Partial agreement should yield MEDIUM confidence"
    assert conf_med['human_review_required'] is False, "MEDIUM confidence should not require human review"

    # Case 2C: LOW Confidence (Disagreement between models)
    conf_low_disagree = calculate_confidence(
        agreement_status="DISAGREED",
        initial_analysis="No issues found.",
        verification_analysis="I DISAGREE. There is a critical SQL injection vulnerability on line 42.",
        verification_used=True
    )
    print(f"  LOW Case (Disagreement) -> Level: {conf_low_disagree['confidence_level']}, Score: {conf_low_disagree['confidence_score']}, Human Review: {conf_low_disagree['human_review_required']}")
    assert conf_low_disagree['confidence_level'] == "LOW", "Disagreement should yield LOW confidence"
    assert conf_low_disagree['human_review_required'] is True, "LOW confidence MUST require human review"
    assert conf_low_disagree['confidence_score'] < 0.50, "LOW confidence score should be < 0.50"

    # Case 2D: LOW Confidence (Explicit verifier uncertainty / insufficient evidence)
    conf_low_uncertain = calculate_confidence(
        agreement_status="VERIFIED",
        initial_analysis="Analyzed function.",
        verification_analysis="UNCERTAIN. Insufficient context provided to confirm if SQL injection is possible.",
        verification_used=True
    )
    print(f"  LOW Case (Uncertainty) -> Level: {conf_low_uncertain['confidence_level']}, Score: {conf_low_uncertain['confidence_score']}, Human Review: {conf_low_uncertain['human_review_required']}")
    assert conf_low_uncertain['confidence_level'] == "LOW", "Verifier uncertainty should yield LOW confidence"
    assert conf_low_uncertain['human_review_required'] is True, "LOW confidence MUST require human review"

    # Case 2E: LOW Confidence (Unverified single-model fallback)
    conf_low_single = calculate_confidence(
        agreement_status="SINGLE_MODEL",
        initial_analysis="Unverified output.",
        verification_analysis="",
        verification_used=False
    )
    print(f"  LOW Case (Single-Model) -> Level: {conf_low_single['confidence_level']}, Human Review: {conf_low_single['human_review_required']}")
    assert conf_low_single['confidence_level'] == "LOW", "Single-model fallback should yield LOW confidence"
    assert conf_low_single['human_review_required'] is True, "Single-model fallback MUST require human review"

    # Test 3: Modular Functions
    print("\n[Test 3] Testing Modular Functions (initial_groq_analysis, anthropic_verification, combine_review_results)...")
    init_res = initial_groq_analysis("Check for SQL injection in: query = 'SELECT * FROM users WHERE id=' + user_input")
    assert init_res['success'] is True, "initial_groq_analysis failed"
    
    ver_res = anthropic_verification("SQL injection query check", init_res['analysis'])
    assert ver_res['success'] is True, "anthropic_verification failed"

    comb_res = combine_review_results("SQL injection query check", init_res, ver_res)
    assert comb_res['success'] is True, "combine_review_results failed"
    assert "confidence_level" in comb_res, "combine_review_results should return confidence_level"
    print("Modular functions verified successfully.")

    # Test 4: Empty Prompt Handling
    print("\n[Test 4] Testing Invalid Request (Empty Prompt)...")
    res4 = generate_ai_completion("")
    print(f"Success: {res4['success']} (Expected: False), Confidence: {res4.get('confidence_level')}, Human Review: {res4.get('human_review_required')}")
    assert res4['success'] is False, "Empty prompt should fail gracefully"
    assert res4['human_review_required'] is True, "Empty prompt should trigger human review requirement"

    print("\n=== ALL AI CONFIDENCE & TWO-MODEL TESTS PASSED SUCCESSFULLY ===")

if __name__ == "__main__":
    run_tests()
