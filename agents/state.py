from typing import TypedDict, List, Dict, Any, Optional
from models.schemas import Issue, Fix, FixEvaluation

class GraphState(TypedDict):
    pr_id: str
    repo_name: str
    commit_sha: str
    pr_title: str
    pr_body: str
    
    # Files being reviewed: [{'path': str, 'patch': str, 'content': str}]
    changed_files: List[Dict[str, Any]]
    
    # Context search results: {filepath: [context_chunks]}
    retrieved_context: Dict[str, List[str]]
    
    # Review components
    issues: List[Issue]
    fixes: List[Fix]
    evaluations: Dict[str, FixEvaluation] # fix_id -> FixEvaluation
    
    # Human decisions: fix_id -> 'approved' | 'rejected' | 'pending'
    human_decisions: Dict[str, str]
    applied_fixes: List[str] # List of fix_ids successfully applied
    
    # Telemetry and status
    status: str # 'ingested', 'retrieved', 'analyzed', 'evaluated', 'waiting_for_approval', 'applying', 'completed', 'failed'
    tokens_used: int
    cost: float
    error: Optional[str]
    metadata: Dict[str, Any]
