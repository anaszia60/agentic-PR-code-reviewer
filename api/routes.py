import logging
from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import Dict, Any, List
from pydantic import BaseModel
from models.schemas import ReviewSession, Fix
from agents.graph import get_graph

logger = logging.getLogger("APIRoutes")
router = APIRouter(prefix="/api")

# In-memory storage for active PR IDs and completed session logs
active_pr_ids: List[str] = ["demo-101"]

class DecisionRequest(BaseModel):
    fix_id: str
    decision: str # "approved" or "rejected"

def get_session_by_pr(pr_id: str) -> ReviewSession:
    """Helper to reconstruct the ReviewSession from LangGraph thread state."""
    graph = get_graph()
    config = {"configurable": {"thread_id": pr_id}}
    state_info = graph.get_state(config)
    
    if not state_info or not state_info.values:
        # If thread has not been executed, trigger a mock ingestion run to bootstrap it!
        # This guarantees that navigating to the live dashboard page instantly launches a demo!
        logger.info(f"Thread {pr_id} not found in checkpointer. Auto-initializing new review run.")
        initial_state = {
            "pr_id": pr_id,
            "repo_name": "sandbox/review-demo",
            "commit_sha": "abc1234def",
            "pr_title": "Feature: Upgrade auth security and refactor utils loops",
            "pr_body": "Resolves login performance bottlenecks and secure connection issues.",
            "changed_files": [],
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
        # Run graph up to the interrupt
        graph.invoke(initial_state, config)
        state_info = graph.get_state(config)
        
    state = state_info.values
    
    # Construct schema object
    return ReviewSession(
        pr_id=state.get("pr_id", pr_id),
        repo_name=state.get("repo_name", "unknown/repo"),
        commit_sha=state.get("commit_sha", "unknown"),
        pr_title=state.get("pr_title", ""),
        pr_body=state.get("pr_body", ""),
        status=state.get("status", "pending"),
        issues=state.get("issues", []),
        fixes=state.get("fixes", []),
        evaluations=state.get("evaluations", {}),
        human_decisions=state.get("human_decisions", {}),
        applied_fixes=state.get("applied_fixes", []),
        cost=state.get("cost", 0.0),
        tokens_used=state.get("tokens_used", 0)
    )

@router.get("/sessions", response_model=List[str])
async def list_active_sessions():
    """Returns list of active PR Review session IDs."""
    return active_pr_ids

@router.get("/session/{pr_id}", response_model=ReviewSession)
async def get_session(pr_id: str):
    """Retrieves full review session state for a given PR."""
    try:
        session = get_session_by_pr(pr_id)
        return session
    except Exception as e:
        logger.error(f"Error fetching session {pr_id}: {e}")
        raise HTTPException(status_code=404, detail=f"Review session {pr_id} not found.")

@router.post("/session/{pr_id}/decide")
async def register_decision(pr_id: str, payload: DecisionRequest):
    """Saves developer approval/rejection decision for a specific fix."""
    graph = get_graph()
    config = {"configurable": {"thread_id": pr_id}}
    state_info = graph.get_state(config)
    
    if not state_info or not state_info.values:
        raise HTTPException(status_code=404, detail="Review session thread not found.")
        
    current_decisions = state_info.values.get("human_decisions", {})
    
    # Update decisions dictionary
    current_decisions[payload.fix_id] = payload.decision
    
    # Write updated decisions back to LangGraph checkpointer
    graph.update_state(
        config,
        {"human_decisions": current_decisions},
        as_node="human_in_the_loop"
    )
    
    logger.info(f"Registered decision '{payload.decision}' for fix {payload.fix_id} in thread {pr_id}.")
    return {"status": "success", "decisions": current_decisions}

def run_resume_graph(pr_id: str):
    """Worker function to resume graph thread execution."""
    try:
        graph = get_graph()
        config = {"configurable": {"thread_id": pr_id}}
        
        # Resume flow (invoking with None continues execution from the checkpoint)
        logger.info(f"Invoking graph resumption for thread: {pr_id}")
        graph.invoke(None, config)
        logger.info(f"Graph flow completed for thread: {pr_id}")
    except Exception as e:
        logger.error(f"Error while resuming graph thread {pr_id}: {e}")

@router.post("/session/{pr_id}/resume")
async def resume_session(pr_id: str, background_tasks: BackgroundTasks):
    """Resumes graph execution after all human decisions are captured."""
    graph = get_graph()
    config = {"configurable": {"thread_id": pr_id}}
    state_info = graph.get_state(config)
    
    if not state_info or not state_info.values:
        raise HTTPException(status_code=404, detail="Session thread not found.")
        
    decisions = state_info.values.get("human_decisions", {})
    
    # Ensure there are no pending fixes before continuing
    pending_fixes = [fid for fid, dec in decisions.items() if dec == "pending"]
    if pending_fixes:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot resume. Decisions are still pending for fixes: {pending_fixes}"
        )
        
    # Trigger background execution task so the endpoint responds immediately
    background_tasks.add_task(run_resume_graph, pr_id)
    return {"status": "resumed", "detail": "Code Review workflow is finishing in the background."}
