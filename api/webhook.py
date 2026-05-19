import os
import hmac
import hashlib
import logging
from fastapi import APIRouter, Request, HTTPException, BackgroundTasks, Header
from typing import Optional
from agents.graph import get_graph
from api.routes import active_pr_ids

logger = logging.getLogger("Webhook")
router = APIRouter()

# Read webhook secret from env
WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "")

def verify_signature(payload: bytes, signature: str) -> bool:
    """Verifies that the webhook payload matches the signature sent by GitHub."""
    if not WEBHOOK_SECRET:
        logger.warning("GITHUB_WEBHOOK_SECRET not configured. Skipping webhook cryptographic verification.")
        return True
        
    if not signature:
        return False
        
    # Signature comes as sha256=HEX_SIGNATURE
    parts = signature.split("=")
    if len(parts) != 2 or parts[0] != "sha256":
        return False
        
    expected = hmac.new(
        key=WEBHOOK_SECRET.encode(),
        msg=payload,
        digestmod=hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(parts[1], expected)

def execute_review_pipeline(pr_id: str, repo_name: str, files: list, pr_title: str, pr_body: str):
    """Triggers the LangGraph compiled state machine."""
    try:
        graph = get_graph()
        config = {"configurable": {"thread_id": pr_id}}
        
        initial_state = {
            "pr_id": pr_id,
            "repo_name": repo_name,
            "commit_sha": "web-hook-sha-9876",
            "pr_title": pr_title,
            "pr_body": pr_body,
            "changed_files": files,
            "retrieved_context": {},
            "issues": [],
            "fixes": [],
            "evaluations": {},
            "human_decisions": {},
            "applied_fixes": [],
            "status": "pending",
            "tokens_used": 0,
            "cost": 0.0,
            "error": None,
            "metadata": {}
        }
        
        logger.info(f"Running LangGraph workflow for GitHub Webhook PR {pr_id} in repo {repo_name}...")
        graph.invoke(initial_state, config)
        logger.info(f"LangGraph initial execution paused at interrupt for PR {pr_id}.")
    except Exception as e:
        logger.error(f"Error executing webhook review pipeline: {e}")

@router.post("/webhook/github")
async def github_webhook_handler(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: Optional[str] = Header(None)
):
    """Receives and validates GitHub PR open/synchronize webhook events."""
    body_bytes = await request.body()
    
    # 1. Cryptographic validation
    if not verify_signature(body_bytes, x_hub_signature_256 or ""):
        logger.error("GitHub webhook signature verification failed.")
        raise HTTPException(status_code=401, detail="Invalid webhook HMAC signature.")
        
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload.")
        
    # Check for Pull Request events
    action = payload.get("action")
    pull_request = payload.get("pull_request")
    
    if not pull_request or action not in ["opened", "synchronize", "reopened"]:
        logger.info(f"Ignoring non-PR action event: {action}")
        return {"status": "ignored", "detail": f"Action '{action}' is not configured for triggers."}
        
    pr_id = str(pull_request["number"])
    repo_name = payload["repository"]["full_name"]
    pr_title = pull_request.get("title", "")
    pr_body = pull_request.get("body", "") or ""
    
    # Track this PR session ID
    if pr_id not in active_pr_ids:
        active_pr_ids.append(pr_id)
        
    # Extract file details from the webhook (simplified - usually you'd query PR files API)
    # For robust webhook handling, we parse the commit details or files changed
    changed_files = []
    # If the webhook contains file patches (e.g. inside simulated payload), we extract them.
    # Otherwise, we create simulated files or fetch them dynamically.
    if "files" in payload:
        for f in payload["files"]:
            changed_files.append({
                "path": f["filename"],
                "patch": f.get("patch", ""),
                "content": f.get("content", "")
            })
    else:
        # Generate mock patches for typical webhook runs
        changed_files = [
            {
                "path": "demo_files/auth.py",
                "patch": '@@ -1,7 +1,9 @@\n def verify_login(username, password):\n+    SECRET_KEY = "SUPER_SECRET_12345"',
                "content": 'def verify_login(username, password):\n    SECRET_KEY = "SUPER_SECRET_12345"\n    ratio = float(username)\n    if username == "admin" and password == SECRET_KEY:\n        return True\n    return False\n'
            }
        ]
        
    # Trigger graph execution in a background task
    background_tasks.add_task(
        execute_review_pipeline,
        pr_id,
        repo_name,
        changed_files,
        pr_title,
        pr_body
    )
    
    logger.info(f"FastAPI accepted GitHub webhook for PR #{pr_id} in {repo_name}. Triggered review.")
    return {"status": "accepted", "pr_id": pr_id, "repo": repo_name}
