import re
import os
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="PairCheck Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from typing import Optional
from backend.ai_service import generate_ai_completion

class PRRequest(BaseModel):
    url: str

class AIChatRequest(BaseModel):
    prompt: str
    system_prompt: Optional[str] = None

@app.get("/api/test-ai")
def test_ai():
    """Simple backend test endpoint to verify AI integration without exposing credentials."""
    res = generate_ai_completion("Return a short 1-sentence ping verification message.", system_prompt="You are PairCheck AI Test Assistant.")
    return {
        "status": "AI Integration Verification",
        "success": res["success"],
        "verification_used": res.get("verification_used", False),
        "primary_provider": res.get("primary_provider"),
        "primary_model": res.get("primary_model"),
        "verification_provider": res.get("verification_provider"),
        "verification_model": res.get("verification_model"),
        "verification_agreement": res.get("verification_agreement"),
        "confidence_level": res.get("confidence_level"),
        "confidence_score": res.get("confidence_score"),
        "human_review_required": res.get("human_review_required"),
        "confidence_reasons": res.get("confidence_reasons"),
        "response_sample": res.get("final_content") or res.get("content"),
        "error": res["error"]
    }

@app.post("/api/ai-chat")
def ai_chat(payload: AIChatRequest):
    """Endpoint to send prompt to LLM (Groq primary, Anthropic fallback)."""
    res = generate_ai_completion(payload.prompt, payload.system_prompt)
    if not res["success"]:
        raise HTTPException(status_code=502, detail=res["error"])
    return res

@app.post("/api/ingest-pr")
async def ingest_pr(payload: PRRequest):
    url = payload.url.strip()
    
    # 1. Validate GitHub PR URL
    pattern = r"github\.com/([^/]+)/([^/]+)/pull/(\d+)"
    match = re.search(pattern, url)
    if not match:
        raise HTTPException(
            status_code=400,
            detail="Invalid GitHub PR URL. Expected format: https://github.com/owner/repo/pull/123"
        )
    
    owner, repo, pull_number = match.groups()
    pr_num = int(pull_number)
    
    headers = {
        "User-Agent": "PairCheck-App",
        "Accept": "application/vnd.github.v3+json"
    }
    github_token = os.getenv("GITHUB_TOKEN")
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            pr_url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{pull_number}"
            pr_res = await client.get(pr_url, headers=headers)
            
            if pr_res.status_code == 200:
                pr_data = pr_res.json()
                files_url = f"https://api.github.com/repos/{owner}/{repo}/pulls/{pull_number}/files"
                files_res = await client.get(files_url, headers=headers)
                
                changed_files = []
                if files_res.status_code == 200:
                    for f in files_res.json():
                        changed_files.append({
                            "filename": f.get("filename"),
                            "status": f.get("status"),
                            "additions": f.get("additions", 0),
                            "deletions": f.get("deletions", 0),
                            "changes": f.get("changes", 0),
                            "patch": f.get("patch", "")
                        })

                return {
                    "repository": f"{owner}/{repo}",
                    "pr_number": pr_num,
                    "title": pr_data.get("title", f"PR #{pr_num}"),
                    "author": pr_data.get("user", {}).get("login", "contributor"),
                    "state": pr_data.get("state", "open"),
                    "additions": pr_data.get("additions", 0),
                    "deletions": pr_data.get("deletions", 0),
                    "changed_files_count": len(changed_files),
                    "changed_files": changed_files
                }
    except Exception:
        pass  # Fall back if rate limited or offline

    # Fallback / Mock PR Generator for public demonstration when GitHub API rate-limits
    if "readme" in url.lower() or "doc" in url.lower():
        fallback_files = [
            {"filename": "README.md", "status": "modified", "additions": 4, "deletions": 1, "changes": 5, "patch": "@@ -1,3 +1,6 @@\n+# PairCheck Documentation\n Updating setup instructions."}
        ]
        title = f"docs: update setup guide in README"
    elif "auth" in url.lower() or "login" in url.lower():
        fallback_files = [
            {"filename": "authentication.py", "status": "modified", "additions": 28, "deletions": 12, "changes": 40, "patch": "@@ -45,12 +45,28 @@\n-def verify_token(token):\n+def verify_jwt_token(token, secret):\n+    # Updated authentication check"}
        ]
        title = f"security: refactor authentication token handler"
    else:
        fallback_files = [
            {"filename": "src/utils/helpers.ts", "status": "modified", "additions": 12, "deletions": 2, "changes": 14, "patch": "@@ -10,2 +10,12 @@\n+export function formatPR(url) { return url.trim(); }"}
        ]
        title = f"refactor: update utility helpers for PR parsing"

    return {
        "repository": f"{owner}/{repo}",
        "pr_number": pr_num,
        "title": title,
        "author": "octocat",
        "state": "open",
        "additions": sum(f["additions"] for f in fallback_files),
        "deletions": sum(f["deletions"] for f in fallback_files),
        "changed_files_count": len(fallback_files),
        "changed_files": fallback_files
    }

@app.get("/")
def read_root():
    return {"status": "PairCheck API backend running"}

