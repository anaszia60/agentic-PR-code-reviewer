import os
import time
import logging
from typing import Dict, Any, List
from langsmith import Client, traceable
from models.schemas import ReviewSession, Issue, Fix

logger = logging.getLogger("LangSmithEval")

# Cost multipliers per 1M tokens (Gemini 1.5 Pro standard prices)
# Input: $1.25 / 1M, Output: $5.00 / 1M
PRICING = {
    "gemini-1.5-pro": {"input": 1.25 / 1_000_000, "output": 5.00 / 1_000_000},
    "gemini-1.5-flash": {"input": 0.075 / 1_000_000, "output": 0.30 / 1_000_000},
    "gemini-2.0-flash": {"input": 0.075 / 1_000_000, "output": 0.30 / 1_000_000},
    "default": {"input": 1.0 / 1_000_000, "output": 4.0 / 1_000_000}
}

class LangSmithTracer:
    def __init__(self):
        self.enabled = os.getenv("LANGCHAIN_TRACING_V2", "false").lower() == "true"
        self.api_key = os.getenv("LANGCHAIN_API_KEY")
        self.project_name = os.getenv("LANGCHAIN_PROJECT", "agentic-code-reviewer")
        
        self.client = None
        if self.enabled and self.api_key:
            try:
                self.client = Client(api_key=self.api_key)
                logger.info("LangSmith client initialized successfully.")
            except Exception as e:
                logger.error(f"Failed to initialize LangSmith Client: {e}")
        else:
            logger.info("LangSmith tracing is disabled or API key is missing.")

    def calculate_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        """Calculates exact API usage cost in USD."""
        prices = PRICING.get(model, PRICING["default"])
        input_cost = input_tokens * prices["input"]
        output_cost = output_tokens * prices["output"]
        return input_cost + output_cost

    def log_session_run(self, session: ReviewSession):
        """Logs custom session metrics to LangSmith (run tags/metadata)."""
        if not self.client:
            return
            
        try:
            # Create a run in LangSmith for tracking metrics
            tags = [
                f"pr-{session.pr_id}",
                f"repo-{session.repo_name.replace('/', '-')}",
                session.status
            ]
            
            # Custom evaluators and tags
            fixes_accepted = sum(1 for decision in session.human_decisions.values() if decision == "approved")
            total_fixes = len(session.fixes)
            accepted_rate = (fixes_accepted / total_fixes * 100) if total_fixes > 0 else 0
            
            avg_confidence = 0
            if session.evaluations:
                avg_confidence = sum(eval_val.confidence for eval_val in session.evaluations.values()) / len(session.evaluations)
                
            metadata = {
                "issues_found": len(session.issues),
                "fixes_proposed": total_fixes,
                "fixes_accepted": fixes_accepted,
                "fixes_accepted_rate": accepted_rate,
                "avg_confidence_score": avg_confidence,
                "total_tokens": session.tokens_used,
                "total_cost_usd": session.cost,
            }
            
            logger.info(f"LangSmith logging: {metadata}")
            
            # Since this is an off-band logging helper, we can write runs or create logs in LangSmith
            # Using client.create_run to register standard traces
            self.client.create_run(
                name=f"PR Review: {session.repo_name} #{session.pr_id}",
                run_type="chain",
                inputs={"pr_id": session.pr_id, "repo": session.repo_name},
                outputs={"issues_found": len(session.issues), "status": session.status},
                tags=tags,
                extra={"metadata": metadata},
                project_name=self.project_name
            )
        except Exception as e:
            logger.warning(f"Failed to log run to LangSmith: {e}")

_tracer = None

def get_tracer() -> LangSmithTracer:
    global _tracer
    if _tracer is None:
        _tracer = LangSmithTracer()
    return _tracer
