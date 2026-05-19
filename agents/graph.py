import logging
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from agents.state import GraphState
from agents.nodes import (
    pr_ingestion_node,
    context_retrieval_node,
    parallel_analysis_node,
    fix_generation_node,
    self_evaluation_node,
    human_in_the_loop_node,
    apply_fix_node,
    learning_node
)

logger = logging.getLogger("Graph")

def build_graph():
    # 1. Initialize State Graph
    workflow = StateGraph(GraphState)

    # 2. Add Nodes
    workflow.add_node("pr_ingestion", pr_ingestion_node)
    workflow.add_node("context_retrieval", context_retrieval_node)
    workflow.add_node("parallel_analysis", parallel_analysis_node)
    workflow.add_node("fix_generation", fix_generation_node)
    workflow.add_node("self_evaluation", self_evaluation_node)
    workflow.add_node("human_in_the_loop", human_in_the_loop_node)
    workflow.add_node("apply_fix", apply_fix_node)
    workflow.add_node("learning", learning_node)

    # 3. Define Flow / Edges
    workflow.set_entry_point("pr_ingestion")
    
    workflow.add_edge("pr_ingestion", "context_retrieval")
    workflow.add_edge("context_retrieval", "parallel_analysis")
    workflow.add_edge("parallel_analysis", "fix_generation")
    workflow.add_edge("fix_generation", "self_evaluation")
    workflow.add_edge("self_evaluation", "human_in_the_loop")
    workflow.add_edge("human_in_the_loop", "apply_fix")
    workflow.add_edge("apply_fix", "learning")
    workflow.add_edge("learning", END)

    # 4. Compile with Checkpoint and interrupt before the Human-in-the-Loop Node
    memory = MemorySaver()
    compiled_graph = workflow.compile(
        checkpointer=memory,
        interrupt_before=["human_in_the_loop"]
    )
    
    logger.info("LangGraph code reviewer graph compiled successfully.")
    return compiled_graph

# Compiled graph singleton
_graph = None

def get_graph():
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph

def run_review(data: dict) -> dict:
    """Synchronously executes the code review graph for a custom payload (PR ID and files list)."""
    changed_files = []
    for f in data.get("files", []):
        changed_files.append({
            "path": f.get("filename", "unknown.py"),
            "patch": f.get("patch", ""),
            "content": f.get("content", f.get("patch", ""))
        })
        
    initial_state = {
        "pr_id": data.get("pr_id", "test-001"),
        "repo_name": data.get("repo", "sandbox/review-demo"),
        "commit_sha": "abc1234def",
        "pr_title": data.get("title", "Test Pull Request"),
        "pr_body": "Testing automated review script.",
        "changed_files": changed_files,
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
    
    graph = get_graph()
    config = {"configurable": {"thread_id": data.get("pr_id", "test-001")}}
    
    # Invoke the compiled LangGraph pipeline
    final_state = graph.invoke(initial_state, config)
    
    # Formulate list of evaluations with standard compatibility support
    evals_dict = final_state.get("evaluations", {})
    evals_list = []
    for fix_id, ev in evals_dict.items():
        # Inject confidence_score alias to ensure compatibility with all print scripts
        setattr(ev, "confidence_score", getattr(ev, "confidence", 90))
        evals_list.append(ev)
        
    return {
        "issues": final_state.get("issues", []),
        "fixes": final_state.get("fixes", []),
        "evaluations": evals_list,
        "raw_evaluations": evals_dict,
        "status": final_state.get("status", "pending")
    }
