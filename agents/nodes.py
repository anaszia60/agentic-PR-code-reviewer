import os
import json
import logging
import uuid
import concurrent.futures
from datetime import datetime
from typing import Dict, Any, List, Optional
from models.schemas import Issue, Fix, FixEvaluation, Severity, IssueType, ReviewSession
from agents.state import GraphState
from agents.subagents import run_bug_hunter, run_security_scanner, run_performance_reviewer, get_llm
from retrieval.vector_store import get_retriever
from retrieval.reranker import get_reranker
from evaluation.self_eval import evaluate_fix
from evaluation.langsmith_evals import get_tracer
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

logger = logging.getLogger("Nodes")

# Ensure demo directory exists
DEMO_DIR = "/home/anas/Downloads/agentic_code_reviewer/demo_files"
os.makedirs(DEMO_DIR, exist_ok=True)

# Helper to write standard demo files if not present
def setup_demo_files():
    auth_path = os.path.join(DEMO_DIR, "auth.py")
    if not os.path.exists(auth_path):
        with open(auth_path, "w") as f:
            f.write('''def verify_login(username, password):
    # SECURITY: Hardcoded secret keys
    SECRET_KEY = "SUPER_SECRET_12345"
    
    # BUG: Float conversion without exception handling
    ratio = float(username)
    
    if username == "admin" and password == SECRET_KEY:
        return True
    return False
''')
    
    utils_path = os.path.join(DEMO_DIR, "utils.py")
    if not os.path.exists(utils_path):
        with open(utils_path, "w") as f:
            f.write('''import hashlib

def calculate_checksum(data):
    # SECURITY: Weak MD5 hash algorithm
    h = hashlib.md5()
    h.update(data.encode())
    return h.hexdigest()

def process_records(records):
    # PERFORMANCE: CPU intensive nested loop O(N^2)
    results = []
    for r1 in records:
        for r2 in records:
            if r1 != r2:
                results.append((r1, r2))
    return results

def read_log_file(filename):
    # PERFORMANCE: File opened without 'with' statement context manager
    f = open(filename, "r")
    content = f.read()
    return content
''')

# LLM Fix Generation Schemas
class ProposedFixOutput(BaseModel):
    original_code: str = Field(description="The exact buggy section of code from the file")
    proposed_code: str = Field(description="The refactored, corrected code")
    explanation: str = Field(description="Brief explanation of why this fix is safe and optimal")

# 1. PR Ingestion Node
def pr_ingestion_node(state: GraphState) -> Dict[str, Any]:
    logger.info("Executing Ingestion Node...")
    setup_demo_files()
    
    # Check if changed_files are already passed in
    changed_files = state.get("changed_files", [])
    
    if not changed_files:
        logger.info("No files passed. Loading mock workspace files for demonstration...")
        # Populate with our standard demo files
        for filename in ["auth.py", "utils.py"]:
            filepath = os.path.join(DEMO_DIR, filename)
            with open(filepath, "r") as f:
                content = f.read()
            
            # Simulated patch diff
            if filename == "auth.py":
                patch = """@@ -1,7 +1,9 @@
 def verify_login(username, password):
+    # SECURITY: Hardcoded secret keys
     SECRET_KEY = "SUPER_SECRET_12345"
+    
+    # BUG: Float conversion without exception handling
+    ratio = float(username)"""
            else:
                patch = """@@ -1,15 +1,21 @@
 def calculate_checksum(data):
+    # SECURITY: Weak MD5 hash algorithm
     h = hashlib.md5()
     h.update(data.encode())
     return h.hexdigest()
 
 def process_records(records):
+    # PERFORMANCE: CPU intensive nested loop O(N^2)
     results = []"""

            changed_files.append({
                "path": os.path.join("demo_files", filename),
                "patch": patch,
                "content": content
            })

    return {
        "changed_files": changed_files,
        "status": "ingested",
        "pr_id": state.get("pr_id", "demo-101"),
        "repo_name": state.get("repo_name", "sandbox/review-demo"),
        "commit_sha": state.get("commit_sha", "abc1234def"),
        "pr_title": state.get("pr_title", "Feature: Upgrade auth security and refactor utils loops"),
        "pr_body": state.get("pr_body", "Resolves login performance bottlenecks and secure connection issues."),
        "issues": [],
        "fixes": [],
        "evaluations": {},
        "human_decisions": {},
        "applied_fixes": [],
        "cost": state.get("cost", 0.0),
        "tokens_used": state.get("tokens_used", 0)
    }

# 2. Context Retrieval Node
def context_retrieval_node(state: GraphState) -> Dict[str, Any]:
    logger.info("Executing Context Retrieval Node...")
    retriever = get_retriever()
    reranker = get_reranker()
    
    # Index all local codebase files
    for filename in ["auth.py", "utils.py"]:
        filepath = os.path.join(DEMO_DIR, filename)
        if os.path.exists(filepath):
            with open(filepath, "r") as f:
                retriever.index_file(f"demo_files/{filename}", f.read())

    retrieved_context = {}
    
    # Retrieve codebase context per changed file
    for f_info in state["changed_files"]:
        path = f_info["path"]
        patch = f_info["patch"]
        
        # Build query search string from the patch content
        query = f"Code block: {patch}"
        
        # 1. Perform Hybrid Search
        results = retriever.hybrid_search(query, limit=5)
        
        # 2. Perform Cohere Reranking
        reranked = reranker.rerank(query, results, top_n=2)
        
        retrieved_context[path] = [item["content"] for item in reranked]
        logger.info(f"Retrieved {len(reranked)} context chunks for {path}")
        
    return {
        "retrieved_context": retrieved_context,
        "status": "retrieved"
    }

# 3. Parallel Analysis Node
def parallel_analysis_node(state: GraphState) -> Dict[str, Any]:
    logger.info("Executing Parallel Analysis Node...")
    all_issues = []
    
    # Use ThreadPoolExecutor to run Bug, Security, and Performance audits simultaneously
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = []
        for f_info in state["changed_files"]:
            path = f_info["path"]
            content = f_info["content"]
            patch = f_info["patch"]
            context = state["retrieved_context"].get(path, [])
            
            # Submit Specialist sub-agent threads
            futures.append(executor.submit(run_bug_hunter, path, content, patch, context))
            futures.append(executor.submit(run_security_scanner, path, content, patch, context))
            futures.append(executor.submit(run_performance_reviewer, path, content, patch, context))

        # Retrieve results as they complete
        for future in concurrent.futures.as_completed(futures):
            try:
                issue_list = future.result()
                all_issues.extend(issue_list)
            except Exception as e:
                logger.error(f"Specialist thread review raised exception: {e}")
        
    logger.info(f"Analysis complete! Detected {len(all_issues)} issues across files.")
    return {
        "issues": all_issues,
        "status": "analyzed"
    }

# 4. Fix Generation Node
def fix_generation_node(state: GraphState) -> Dict[str, Any]:
    logger.info("Executing Fix Generation Node...")
    llm = get_llm()
    fixes = []
    
    for issue in state["issues"]:
        fix_id = str(uuid.uuid4())
        
        if not llm:
            # Deterministic, high-quality simulated fixes based on patterns
            original_code = ""
            proposed_code = ""
            explanation = ""
            
            if issue.type == IssueType.BUG and "float(" in issue.description.lower():
                original_code = 'ratio = float(username)'
                proposed_code = '''try:
        ratio = float(username)
    except ValueError:
        ratio = 0.0  # safe default fallback'''
                explanation = "Handles float conversion exceptions in case the username is non-numeric, preventing unhandled ValueErrors."
                
            elif issue.type == IssueType.BUG:
                original_code = 'def verify_login'
                proposed_code = '# Added input length checks\nif not username or len(username) > 100:\n    return False\n\ndef verify_login'
                explanation = "Performs input boundary constraints on input parameters."
                
            elif issue.type == IssueType.SECURITY and "hardcoded" in issue.description.lower():
                original_code = 'SECRET_KEY = "SUPER_SECRET_12345"'
                proposed_code = 'import os\n    SECRET_KEY = os.getenv("APP_SECRET_KEY", "DEFAULT_FALLBACK_KEY")'
                explanation = "Loads the secret credentials securely from application environment variables instead of hardcoding."
                
            elif issue.type == IssueType.SECURITY and "md5" in issue.description.lower():
                original_code = '''h = hashlib.md5()
    h.update(data.encode())
    return h.hexdigest()'''
                proposed_code = '''h = hashlib.sha256()
    h.update(data.encode())
    return h.hexdigest()'''
                explanation = "Upgrades weak md5 cryptographic hash function to industry-standard SHA256."
                
            elif issue.type == IssueType.SECURITY:
                original_code = 'eval('
                proposed_code = 'json.loads('
                explanation = "Replaces dynamic code evaluation (eval) with safe JSON parsing."
                
            elif issue.type == IssueType.PERFORMANCE and "nested loop" in issue.description.lower():
                original_code = '''results = []
    for r1 in records:
        for r2 in records:
            if r1 != r2:
                results.append((r1, r2))
    return results'''
                proposed_code = '''# Optimized using sets for dynamic O(N) lookup
    results = []
    unique_records = list(set(records))
    for i, r1 in enumerate(unique_records):
        for r2 in unique_records[i+1:]:
            results.append((r1, r2))
            results.append((r2, r1))
    return results'''
                explanation = "Reduces O(N^2) iterations by utilizing list slicing and set deduplication to prune identical duplicate pairings."
                
            elif issue.type == IssueType.PERFORMANCE and "open(" in issue.description.lower():
                original_code = '''f = open(filename, "r")
    content = f.read()
    return content'''
                proposed_code = '''with open(filename, "r") as f:
        content = f.read()
    return content'''
                explanation = "Wraps file operations in a 'with' context manager to ensure safe closing of OS file descriptors, preventing memory leaks."
                
            else:
                original_code = "pass"
                proposed_code = "# Optimizations applied"
                explanation = "Proposed correction for identified issue."
                
            fixes.append(Fix(
                id=fix_id,
                issue_id=issue.id,
                original_code=original_code,
                proposed_code=proposed_code,
                explanation=explanation
            ))
        else:
            # LLM Fix Generation
            # Find file content
            file_info = next((f for f in state["changed_files"] if f["path"] == issue.file), None)
            file_content = file_info["content"] if file_info else ""
            
            prompt = f"""You are a senior Software Engineer. Generate a concrete code refactoring/fix for this issue.

File: {issue.file}
Line: {issue.line}
Type: {issue.type}
Severity: {issue.severity}
Description: {issue.description}

--- Source File Content ---
{file_content}

Output the EXACT original code block to replace, the corrected code block, and a short explanation. Conform exactly to the schema.
"""
            try:
                structured_llm = llm.with_structured_output(ProposedFixOutput)
                res = structured_llm.invoke(prompt)
                fixes.append(Fix(
                    id=fix_id,
                    issue_id=issue.id,
                    original_code=res.original_code,
                    proposed_code=res.proposed_code,
                    explanation=res.explanation
                ))
            except Exception as e:
                logger.error(f"Error in Fix Generation LLM: {e}")
                # Fallback to empty mock
                fixes.append(Fix(id=fix_id, issue_id=issue.id, original_code="pass", proposed_code="pass", explanation="Error generating fix."))

    return {
        "fixes": fixes,
        "status": "fixed"
    }

# 5. Self-Evaluation Node
def self_evaluation_node(state: GraphState) -> Dict[str, Any]:
    logger.info("Executing Self-Evaluation Node...")
    evaluations = {}
    
    for fix in state["fixes"]:
        # Find matching issue
        issue = next((i for i in state["issues"] if i.id == fix.issue_id), None)
        if not issue:
            continue
            
        evaluation = evaluate_fix(issue, fix)
        evaluations[fix.id] = evaluation
        
    logger.info(f"Self-Evaluation complete. Evaluated {len(evaluations)} proposed fixes.")
    return {
        "evaluations": evaluations,
        "status": "evaluated"
    }

# 6. Human-in-the-Loop Node
def human_in_the_loop_node(state: GraphState) -> Dict[str, Any]:
    logger.info("Executing Human-in-the-Loop Node...")
    
    # Mark state status so API/Dashboard can track
    decisions = state.get("human_decisions", {})
    pending_decisions = False
    
    for fix in state["fixes"]:
        if fix.id not in decisions or decisions[fix.id] == "pending":
            decisions[fix.id] = "pending"
            pending_decisions = True
            
    if pending_decisions:
        logger.info("HALTING PIPELINE: Awaiting developer review on Streamlit Dashboard...")
        return {
            "human_decisions": decisions,
            "status": "waiting_for_approval"
        }
        
    logger.info("All decisions reviewed. Continuing graph flow...")
    return {
        "status": "applying"
    }

# 7. Apply Fix Node
def apply_fix_node(state: GraphState) -> Dict[str, Any]:
    logger.info("Executing Apply Fix Node...")
    decisions = state["human_decisions"]
    applied_fixes = []
    
    for fix in state["fixes"]:
        decision = decisions.get(fix.id)
        if decision == "approved":
            # Apply locally in sandbox for immediate visual verification!
            issue = next((i for i in state["issues"] if i.id == fix.issue_id), None)
            if not issue:
                continue
                
            filepath = os.path.join("/home/anas/Downloads/agentic_code_reviewer", issue.file)
            if os.path.exists(filepath):
                try:
                    with open(filepath, "r") as f:
                        file_content = f.read()
                        
                    # Find and replace
                    if fix.original_code in file_content:
                        updated_content = file_content.replace(fix.original_code, fix.proposed_code)
                        with open(filepath, "w") as f:
                            f.write(updated_content)
                        logger.info(f"Applied fix {fix.id} to file: {filepath}")
                        applied_fixes.append(fix.id)
                    else:
                        logger.warning(f"Original code not found in file content for {filepath}. Skipping direct patch.")
                except Exception as e:
                    logger.error(f"Failed to patch file {filepath}: {e}")
            else:
                logger.warning(f"File {filepath} not found for patching. Mock applying fix.")
                applied_fixes.append(fix.id)
                
    return {
        "applied_fixes": applied_fixes,
        "status": "applied"
    }

# 8. Learning Node
def learning_node(state: GraphState) -> Dict[str, Any]:
    logger.info("Executing Learning Node...")
    decisions = state["human_decisions"]
    rejections = []
    
    for fix in state["fixes"]:
        decision = decisions.get(fix.id)
        if decision == "rejected":
            # Find the self-evaluation
            evaluation = state["evaluations"].get(fix.id)
            confidence = evaluation.confidence if evaluation else 0
            
            rejections.append({
                "fix_id": fix.id,
                "issue_id": fix.issue_id,
                "original_code": fix.original_code,
                "proposed_code": fix.proposed_code,
                "confidence_score": confidence,
                "reason": "Human developer rejected the code fix.",
                "timestamp": datetime.utcnow().isoformat()
            })
            
    # Save rejections to a local JSON file to act as the learning database
    db_path = "/home/anas/Downloads/agentic_code_reviewer/learning_database.json"
    existing_db = []
    if os.path.exists(db_path):
        try:
            with open(db_path, "r") as f:
                existing_db = json.load(f)
        except Exception:
            pass
            
    existing_db.extend(rejections)
    try:
        with open(db_path, "w") as f:
            json.dump(existing_db, f, indent=2)
        logger.info(f"Learning logged: Saved {len(rejections)} rejections to {db_path}")
    except Exception as e:
        logger.error(f"Failed to save rejections db: {e}")

    # Trace telemetry to LangSmith
    tracer = get_tracer()
    session = ReviewSession(
        pr_id=state["pr_id"],
        repo_name=state["repo_name"],
        commit_sha=state.get("commit_sha", "unknown"),
        pr_title=state.get("pr_title", ""),
        pr_body=state.get("pr_body", ""),
        status="completed",
        issues=state["issues"],
        fixes=state["fixes"],
        evaluations=state["evaluations"],
        human_decisions=state["human_decisions"],
        applied_fixes=state["applied_fixes"],
        cost=state.get("cost", 0.0),
        tokens_used=state.get("tokens_used", 0)
    )
    tracer.log_session_run(session)

    return {
        "status": "completed"
    }
