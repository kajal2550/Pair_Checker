import os
import re
import logging
from typing import Dict, Any, Optional, List
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_service")

# Ensure environment variables are loaded from project root .env.local
env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env.local"))
load_dotenv(dotenv_path=env_path)
load_dotenv()  # Fallback load

GROQ_PRIMARY_MODELS = [
    "groq/compound-mini",
    "groq/compound",
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant"
]

GROQ_SECONDARY_VERIFICATION_MODELS = [
    "qwen/qwen3.6-27b",
    "allam-2-7b"
]

CLAUDE_VERIFICATION_MODELS = [
    "claude-3-5-sonnet-20241022",
    "claude-3-haiku-20240307",
    "claude-3-opus-20240229"
]

def sanitize_error_message(err_str: str) -> str:
    """Sanitize error messages to ensure API keys are never exposed in logs or return values."""
    if not err_str:
        return "Unknown error occurred"
    sanitized = re.sub(r'gsk_[A-Za-z0-9_-]+', '[REDACTED_GROQ_KEY]', err_str)
    sanitized = re.sub(r'sk-ant-[A-Za-z0-9_-]+', '[REDACTED_ANTHROPIC_KEY]', sanitized)
    return sanitized

def get_groq_client():
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key or key == "YOUR_GROQ_KEY_HERE":
        return None
    try:
        from groq import Groq
        return Groq(api_key=key, timeout=15.0)
    except Exception as e:
        logger.error(f"Failed to initialize Groq client: {sanitize_error_message(str(e))}")
        return None

def get_anthropic_client():
    key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not key or key == "YOUR_ANTHROPIC_KEY_HERE":
        return None
    try:
        from anthropic import Anthropic
        return Anthropic(api_key=key, timeout=15.0)
    except Exception as e:
        logger.error(f"Failed to initialize Anthropic client: {sanitize_error_message(str(e))}")
        return None

def calculate_confidence(
    agreement_status: str,
    initial_analysis: str,
    verification_analysis: str,
    verification_used: bool = True
) -> Dict[str, Any]:
    """
    Derives a meaningful AI confidence level (HIGH, MEDIUM, LOW), confidence score (0.0 to 1.0),
    confidence reasons, and human review requirement based on:
    - Model agreement status (AGREED, PARTIALLY AGREED, DISAGREED, VERIFIED, SINGLE_MODEL)
    - Presence of conflicting findings or contradictory severity notes
    - Explicit verifier uncertainty keywords
    - Whether verification stage ran successfully
    """
    reasons: List[str] = []

    if not verification_used or agreement_status == "SINGLE_MODEL":
        return {
            "confidence_level": "LOW",
            "confidence_score": 0.40,
            "human_review_required": True,
            "confidence_reasons": ["Unverified single-model analysis; secondary model verification was unavailable."]
        }

    v_upper = (verification_analysis or "").upper()

    # Detect conflict / uncertainty phrases in verification output
    uncertainty_keywords = [
        "UNCERTAIN", "NOT SURE", "INSUFFICIENT CONTEXT", "NOT ENOUGH EVIDENCE",
        "NEEDS HUMAN REVIEW", "REQUIRES HUMAN REVIEW", "FALSE POSITIVE",
        "CONTRADICTION", "UNCLEAR", "MIGHT BE INCORRECT"
    ]
    has_uncertainty = any(kw in v_upper for kw in uncertainty_keywords)
    has_disagreement = ("DISAGREE" in v_upper and "AGREE" not in v_upper) or agreement_status == "DISAGREED"
    has_partial_agreement = "PARTIALLY AGREE" in v_upper or agreement_status == "PARTIALLY AGREED"
    has_full_agreement = ("AGREE" in v_upper or agreement_status == "AGREED") and not has_disagreement and not has_partial_agreement

    # Derive confidence level and score
    if has_disagreement:
        level = "LOW"
        score = 0.35
        reasons.append("Secondary verifier model disagreed with initial analysis findings.")
        if has_uncertainty:
            reasons.append("Verifier explicitly flagged uncertainty or insufficient evidence.")
    elif has_uncertainty:
        level = "LOW"
        score = 0.45
        reasons.append("Verifier detected uncertainty, potential false positives, or insufficient evidence.")
    elif has_partial_agreement:
        level = "MEDIUM"
        score = 0.70
        reasons.append("Models partially agreed; minor discrepancies or severity differences noted.")
    elif has_full_agreement or agreement_status == "VERIFIED":
        level = "HIGH"
        score = 0.92
        reasons.append("Both AI model analyses are consistent and fully verified.")
    else:
        level = "MEDIUM"
        score = 0.65
        reasons.append("Secondary verification completed with moderate alignment.")

    human_review = (level == "LOW")

    return {
        "confidence_level": level,
        "confidence_score": round(score, 2),
        "human_review_required": human_review,
        "confidence_reasons": reasons
    }

def initial_groq_analysis(prompt: str, system_prompt: Optional[str] = None) -> Dict[str, Any]:
    """
    Step 1: Send request to Groq model for initial code/PR analysis.
    """
    groq_client = get_groq_client()
    if not groq_client:
        return {
            "success": False,
            "provider": "groq",
            "model": None,
            "analysis": None,
            "error": "Groq API key missing or unconfigured."
        }

    sys_instruction = system_prompt or "You are PairCheck Primary AI Reviewer. Perform a thorough initial code/PR analysis."
    
    for model in GROQ_PRIMARY_MODELS:
        try:
            messages = [
                {"role": "system", "content": sys_instruction},
                {"role": "user", "content": prompt}
            ]
            response = groq_client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.7,
                max_tokens=1024
            )
            if response and response.choices and len(response.choices) > 0:
                text_out = response.choices[0].message.content
                if text_out and text_out.strip():
                    return {
                        "success": True,
                        "provider": "groq",
                        "model": model,
                        "analysis": text_out.strip(),
                        "error": None
                    }
        except Exception as e:
            err_msg = sanitize_error_message(str(e))
            logger.warning(f"Groq primary model '{model}' failed: {err_msg}")

    return {
        "success": False,
        "provider": "groq",
        "model": None,
        "analysis": None,
        "error": "All primary Groq models failed to generate initial analysis."
    }

def anthropic_verification(prompt: str, initial_analysis: str, system_prompt: Optional[str] = None) -> Dict[str, Any]:
    """
    Step 2 & 3: Send initial Groq analysis to Anthropic Claude as a SECOND independent verification step.
    Evaluates: correctness, missed issues, false positives, security concerns, severity.
    """
    verification_prompt = (
        f"You are the PairCheck Secondary Verifier AI.\n"
        f"User Prompt/Task: {prompt}\n\n"
        f"--- INITIAL GROQ MODEL ANALYSIS ---\n"
        f"{initial_analysis}\n"
        f"--- END INITIAL ANALYSIS ---\n\n"
        f"Please perform a second independent verification review of the initial analysis above. Specifically evaluate:\n"
        f"1. Correctness & Technical Accuracy\n"
        f"2. Missed Issues or Edge Cases\n"
        f"3. False Positives\n"
        f"4. Security Concerns & Severity\n"
        f"5. Final Verdict: State clearly if you AGREE, PARTIALLY AGREE, or DISAGREE with the initial findings, followed by your verification summary."
    )

    anthropic_client = get_anthropic_client()
    if anthropic_client:
        for model in CLAUDE_VERIFICATION_MODELS:
            try:
                kwargs = {
                    "model": model,
                    "max_tokens": 1024,
                    "messages": [{"role": "user", "content": verification_prompt}]
                }
                if system_prompt:
                    kwargs["system"] = f"You are PairCheck Verification Agent using {model}."

                response = anthropic_client.messages.create(**kwargs)
                if response and response.content:
                    text_content = "".join([block.text for block in response.content if hasattr(block, 'text')])
                    if text_content and text_content.strip():
                        return {
                            "success": True,
                            "provider": "anthropic",
                            "model": model,
                            "verification": text_content.strip(),
                            "error": None
                        }
            except Exception as e:
                err_msg = sanitize_error_message(str(e))
                logger.warning(f"Anthropic verification model '{model}' failed: {err_msg}")

    # Fallback to secondary distinct Groq model for verification if Anthropic quota/client is unavailable
    logger.info("Attempting secondary Groq model for verification stage...")
    groq_client = get_groq_client()
    if groq_client:
        for model in GROQ_SECONDARY_VERIFICATION_MODELS:
            try:
                messages = [
                    {"role": "system", "content": "You are PairCheck Independent Secondary Verifier."},
                    {"role": "user", "content": verification_prompt}
                ]
                response = groq_client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=0.5,
                    max_tokens=1024
                )
                if response and response.choices and len(response.choices) > 0:
                    text_out = response.choices[0].message.content
                    if text_out and text_out.strip():
                        return {
                            "success": True,
                            "provider": "groq-secondary",
                            "model": model,
                            "verification": text_out.strip(),
                            "error": None
                        }
            except Exception as e:
                err_msg = sanitize_error_message(str(e))
                logger.warning(f"Secondary verification Groq model '{model}' failed: {err_msg}")

    return {
        "success": False,
        "provider": "anthropic",
        "model": None,
        "verification": None,
        "error": "Verification model stage failed."
    }

def combine_review_results(prompt: str, initial_res: Dict[str, Any], verification_res: Dict[str, Any]) -> Dict[str, Any]:
    """
    Step 4 & 5: Combine findings into a structured final two-model verified report with AI Confidence Safety Layer.
    """
    initial_analysis = initial_res.get("analysis", "")
    verification_analysis = verification_res.get("verification", "")
    
    # Determine agreement status
    v_upper = (verification_analysis or "").upper()
    if "AGREE" in v_upper and "DISAGREE" not in v_upper and "PARTIALLY AGREE" not in v_upper:
        agreement_status = "AGREED"
    elif "DISAGREE" in v_upper:
        agreement_status = "DISAGREED"
    elif "PARTIALLY AGREE" in v_upper:
        agreement_status = "PARTIALLY AGREED"
    else:
        agreement_status = "VERIFIED"

    # Calculate Confidence and Human Review Safety Layer
    conf = calculate_confidence(
        agreement_status=agreement_status,
        initial_analysis=initial_analysis,
        verification_analysis=verification_analysis,
        verification_used=True
    )

    final_content = (
        f"### 🤖 INITIAL ANALYSIS ({initial_res.get('provider', 'Groq').upper()}: {initial_res.get('model', 'primary')})\n"
        f"{initial_analysis}\n\n"
        f"---\n\n"
        f"### 🛡️ SECONDARY VERIFICATION ({verification_res.get('provider', 'Anthropic').upper()}: {verification_res.get('model', 'verifier')})\n"
        f"**Verdict:** {agreement_status} | **Confidence:** {conf['confidence_level']} ({int(conf['confidence_score']*100)}%)\n\n"
        f"{verification_analysis}"
    )

    return {
        "success": True,
        "verification_used": True,
        "primary_provider": initial_res.get("provider", "groq"),
        "primary_model": initial_res.get("model", "groq/compound-mini"),
        "verification_provider": verification_res.get("provider", "anthropic"),
        "verification_model": verification_res.get("model", "claude-3-5-sonnet"),
        "verification_agreement": agreement_status,
        "confidence_level": conf["confidence_level"],
        "confidence_score": conf["confidence_score"],
        "human_review_required": conf["human_review_required"],
        "confidence_reasons": conf["confidence_reasons"],
        "initial_analysis": initial_analysis,
        "verification_analysis": verification_analysis,
        "final_content": final_content,
        # Backward compatibility fields
        "content": final_content,
        "provider": f"{initial_res.get('provider', 'groq')} + {verification_res.get('provider', 'anthropic')}",
        "model": f"{initial_res.get('model', 'groq/compound-mini')} verified by {verification_res.get('model', 'claude-3-5-sonnet')}",
        "fallback_used": False,
        "error": None
    }

def generate_ai_completion(prompt: str, system_prompt: Optional[str] = None) -> Dict[str, Any]:
    """
    Main orchestration entry point:
    Executes Genuine Two-Model Cooperation with AI Confidence & Human Review Safety Layer.
    """
    if not prompt or not prompt.strip():
        return {
            "success": False,
            "verification_used": False,
            "primary_provider": None,
            "primary_model": None,
            "verification_provider": None,
            "verification_model": None,
            "verification_agreement": None,
            "confidence_level": "LOW",
            "confidence_score": 0.0,
            "human_review_required": True,
            "confidence_reasons": ["Invalid request: Prompt cannot be empty."],
            "initial_analysis": None,
            "verification_analysis": None,
            "final_content": None,
            "content": None,
            "provider": None,
            "model": None,
            "fallback_used": False,
            "error": "Invalid request: Prompt cannot be empty."
        }

    logger.info("Executing Step 1: Initial Groq Analysis...")
    initial_res = initial_groq_analysis(prompt, system_prompt)

    if not initial_res["success"]:
        logger.warning(f"Groq initial analysis failed. Error: {initial_res.get('error')}. Attempting standalone verification provider...")
        # Fallback single provider
        anthropic_client = get_anthropic_client()
        if anthropic_client:
            for model in CLAUDE_VERIFICATION_MODELS:
                try:
                    res = anthropic_client.messages.create(
                        model=model,
                        max_tokens=1024,
                        messages=[{"role": "user", "content": prompt}]
                    )
                    if res and res.content:
                        text_out = "".join([b.text for b in res.content if hasattr(b, 'text')])
                        conf = calculate_confidence("SINGLE_MODEL", text_out, "", verification_used=False)
                        return {
                            "success": True,
                            "verification_used": False,
                            "primary_provider": "anthropic",
                            "primary_model": model,
                            "verification_provider": None,
                            "verification_model": None,
                            "verification_agreement": "SINGLE_MODEL",
                            "confidence_level": conf["confidence_level"],
                            "confidence_score": conf["confidence_score"],
                            "human_review_required": conf["human_review_required"],
                            "confidence_reasons": conf["confidence_reasons"],
                            "initial_analysis": text_out,
                            "verification_analysis": None,
                            "final_content": text_out,
                            "content": text_out,
                            "provider": "anthropic",
                            "model": model,
                            "fallback_used": True,
                            "error": None
                        }
                except Exception as e:
                    logger.error(f"Fallback Anthropic attempt failed: {sanitize_error_message(str(e))}")

        return {
            "success": False,
            "verification_used": False,
            "primary_provider": None,
            "primary_model": None,
            "verification_provider": None,
            "verification_model": None,
            "verification_agreement": None,
            "confidence_level": "LOW",
            "confidence_score": 0.0,
            "human_review_required": True,
            "confidence_reasons": [f"Initial AI analysis failed: {initial_res.get('error')}"],
            "initial_analysis": None,
            "verification_analysis": None,
            "final_content": None,
            "content": None,
            "provider": None,
            "model": None,
            "fallback_used": False,
            "error": f"Initial AI analysis failed: {initial_res.get('error')}"
        }

    logger.info("Executing Step 2: Secondary AI Verification...")
    verification_res = anthropic_verification(prompt, initial_res["analysis"], system_prompt)

    if verification_res["success"]:
        logger.info("Step 3: Combining Two-Model Review Findings & Calculating Confidence...")
        return combine_review_results(prompt, initial_res, verification_res)

    # If verification step fails, return initial Groq analysis with LOW confidence and notice
    logger.warning("Verification step was unavailable. Returning initial Groq analysis with LOW confidence.")
    initial_text = initial_res["analysis"]
    conf = calculate_confidence("SINGLE_MODEL", initial_text, "", verification_used=False)
    return {
        "success": True,
        "verification_used": False,
        "primary_provider": initial_res["provider"],
        "primary_model": initial_res["model"],
        "verification_provider": None,
        "verification_model": None,
        "verification_agreement": "SINGLE_MODEL",
        "confidence_level": conf["confidence_level"],
        "confidence_score": conf["confidence_score"],
        "human_review_required": conf["human_review_required"],
        "confidence_reasons": conf["confidence_reasons"],
        "initial_analysis": initial_text,
        "verification_analysis": None,
        "final_content": initial_text,
        "content": initial_text,
        "provider": initial_res["provider"],
        "model": initial_res["model"],
        "fallback_used": False,
        "error": None
    }
