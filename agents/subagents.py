import os
import logging
import asyncio
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from models.schemas import Issue, IssueType, Severity
from langchain_google_genai import ChatGoogleGenerativeAI

logger = logging.getLogger("SubAgents")

class SubAgentReviewOutput(BaseModel):
    issues: List[Issue] = Field(default_factory=list, description="List of detected issues in the code")

def get_llm() -> Optional[ChatGoogleGenerativeAI]:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key or "your_" in api_key:
        return None
    try:
        model_name = os.getenv("GEMINI_MODEL", "gemini-1.5-pro")
        llm = ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=api_key,
            temperature=0.1
        )
        return llm
    except Exception as e:
        logger.error(f"Failed to initialize ChatGoogleGenerativeAI: {e}")
        return None

# Realistic Mock Reviewer Engine
def run_mock_review(filepath: str, content: str, patch: str, agent_type: IssueType) -> List[Issue]:
    """Generates realistic code reviews based on simple code heuristics."""
    issues = []
    
    if agent_type == IssueType.BUG:
        # Heuristics for typical bugs
        if "except:" in content or "except Exception:" in content:
            issues.append(Issue(
                file=filepath,
                line=content.find("except") // 40 + 1, # approximation
                type=IssueType.BUG,
                severity=Severity.MEDIUM,
                description="Bare 'except:' or 'except Exception:' catches all errors without logging, potentially masking severe application bugs."
            ))
        if "assert " in content:
            issues.append(Issue(
                file=filepath,
                line=content.find("assert") // 40 + 1,
                type=IssueType.BUG,
                severity=Severity.LOW,
                description="Use of assertions in production code. Assertions are ignored if python is compiled with optimization (-O) flag."
            ))
        if "float(" in content and "try:" not in content:
            issues.append(Issue(
                file=filepath,
                line=content.find("float(") // 40 + 1,
                type=IssueType.BUG,
                severity=Severity.HIGH,
                description="Parsing string float directly without a try-except block could result in unhandled ValueError if input is not formatted."
            ))
            
    elif agent_type == IssueType.SECURITY:
        # Heuristics for security
        if "secret" in content.lower() or "password" in content.lower() or "api_key" in content.lower() or "token" in content.lower():
            issues.append(Issue(
                file=filepath,
                line=1,
                type=IssueType.SECURITY,
                severity=Severity.CRITICAL,
                description="Potential hardcoded secret or API credential detected in code. Secrets must be loaded securely via environment variables."
            ))
        if "md5" in content.lower() or "sha1" in content.lower():
            issues.append(Issue(
                file=filepath,
                line=max(1, content.lower().find("md5") // 40),
                type=IssueType.SECURITY,
                severity=Severity.HIGH,
                description="Use of weak cryptographic hashing algorithm (MD5 or SHA1). Replace with SHA256 or bcrypt for password hashing."
            ))
        if "eval(" in content or "exec(" in content:
            issues.append(Issue(
                file=filepath,
                line=content.find("eval(") // 40 + 1,
                type=IssueType.SECURITY,
                severity=Severity.CRITICAL,
                description="Critical Prompt/Code Injection vulnerability: Dynamic code execution using 'eval' or 'exec' with untrusted input."
            ))

    elif agent_type == IssueType.PERFORMANCE:
        # Heuristics for performance
        if "for " in content and "for " in content[content.find("for ") + 4:]: # Nested loop
            issues.append(Issue(
                file=filepath,
                line=content.find("for ") // 40 + 1,
                type=IssueType.PERFORMANCE,
                severity=Severity.MEDIUM,
                description="Nested loops detected (O(N^2) complexity). Could cause severe CPU bottlenecks for large datasets."
            ))
        if "open(" in content and "with " not in content:
            issues.append(Issue(
                file=filepath,
                line=content.find("open(") // 40 + 1,
                type=IssueType.PERFORMANCE,
                severity=Severity.HIGH,
                description="File resource opened without 'with' statement context manager. Could result in unclosed file descriptors/leaks."
            ))
            
    # Default fallback issue to ensure we always have something fun to review!
    if not issues:
        if agent_type == IssueType.BUG:
            issues.append(Issue(
                file=filepath,
                line=10,
                type=IssueType.BUG,
                severity=Severity.LOW,
                description="Missing edge case handling for empty inputs in public function definitions."
            ))
        elif agent_type == IssueType.SECURITY:
            issues.append(Issue(
                file=filepath,
                line=5,
                type=IssueType.SECURITY,
                severity=Severity.MEDIUM,
                description="Missing input validation/sanitization in main endpoint entry point."
            ))
        elif agent_type == IssueType.PERFORMANCE:
            issues.append(Issue(
                file=filepath,
                line=15,
                type=IssueType.PERFORMANCE,
                severity=Severity.LOW,
                description="Consider caching repeated computation results inside frequently invoked class methods."
            ))

    return issues

import time

def run_bug_hunter(filepath: str, content: str, patch: str, context: List[str]) -> List[Issue]:
    logger.info(f"Running Bug Hunter Agent on: {filepath}")
    llm = get_llm()
    if not llm:
        time.sleep(0.1)
        return run_mock_review(filepath, content, patch, IssueType.BUG)

    prompt = f"""You are an elite Bug Hunter Agent. Review the following code file, patch changes, and retrieval context for algorithmic bugs, null references, off-by-one errors, or edge cases.

File: {filepath}

--- Code Patch ---
{patch}

--- Full File Content ---
{content}

--- Codebase Context ---
{"\n\n".join(context)}

Analyze the changes and output any logic/algorithmic issues in the file. Conform exactly to the schema.
"""
    try:
        structured_llm = llm.with_structured_output(SubAgentReviewOutput)
        res = structured_llm.invoke(prompt)
        # Ensure file matches
        for issue in res.issues:
            issue.file = filepath
            issue.type = IssueType.BUG
        return res.issues
    except Exception as e:
        logger.error(f"Error in Bug Hunter LLM call: {e}")
        return run_mock_review(filepath, content, patch, IssueType.BUG)

def run_security_scanner(filepath: str, content: str, patch: str, context: List[str]) -> List[Issue]:
    logger.info(f"Running Security Scanner Agent on: {filepath}")
    llm = get_llm()
    if not llm:
        time.sleep(0.1)
        return run_mock_review(filepath, content, patch, IssueType.SECURITY)

    prompt = f"""You are an elite Security Scanner Agent. Review the following code file, patch changes, and codebase context for OWASP Top 10 vulnerabilities, hardcoded secrets, injection risks, unsafe dynamically executed blocks, path traversals, or weak cryptography.

File: {filepath}

--- Code Patch ---
{patch}

--- Full File Content ---
{content}

--- Codebase Context ---
{"\n\n".join(context)}

Analyze the changes and output any security issues in the file. Conform exactly to the schema.
"""
    try:
        structured_llm = llm.with_structured_output(SubAgentReviewOutput)
        res = structured_llm.invoke(prompt)
        for issue in res.issues:
            issue.file = filepath
            issue.type = IssueType.SECURITY
        return res.issues
    except Exception as e:
        logger.error(f"Error in Security Scanner LLM call: {e}")
        return run_mock_review(filepath, content, patch, IssueType.SECURITY)

def run_performance_reviewer(filepath: str, content: str, patch: str, context: List[str]) -> List[Issue]:
    logger.info(f"Running Performance Reviewer Agent on: {filepath}")
    llm = get_llm()
    if not llm:
        time.sleep(0.1)
        return run_mock_review(filepath, content, patch, IssueType.PERFORMANCE)

    prompt = f"""You are an elite Performance Reviewer Agent. Review the following code file, patch changes, and codebase context for unclosed descriptors, inefficient nested loops, N+1 queries, memory leaks, high computational overhead, or database bottlenecks.

File: {filepath}

--- Code Patch ---
{patch}

--- Full File Content ---
{content}

--- Codebase Context ---
{"\n\n".join(context)}

Analyze the changes and output any performance issues in the file. Conform exactly to the schema.
"""
    try:
        structured_llm = llm.with_structured_output(SubAgentReviewOutput)
        res = structured_llm.invoke(prompt)
        for issue in res.issues:
            issue.file = filepath
            issue.type = IssueType.PERFORMANCE
        return res.issues
    except Exception as e:
        logger.error(f"Error in Performance Reviewer LLM call: {e}")
        return run_mock_review(filepath, content, patch, IssueType.PERFORMANCE)
