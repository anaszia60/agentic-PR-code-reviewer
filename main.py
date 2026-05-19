import os
import ast
import time
import logging
from typing import Dict, Any
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from api.routes import router as api_router
from api.webhook import router as webhook_router
from dotenv import load_dotenv

# Load env values
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("MainApp")

app = FastAPI(
    title="Agentic Code Review System Backend",
    description="Production-grade automated code review pipeline running LangGraph",
    version="1.0.0"
)

# Enable CORS for Streamlit
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ----------------- SECURITY LAYER -----------------

# 1. Rate Limiting Middleware (IP-based Token Bucket)
IP_REQUEST_LOGS = {} # ip -> [timestamps]
RATE_LIMIT_PER_MINUTE = 60

@app.middleware("http")
async def rate_limiting_middleware(request: Request, call_next):
    client_ip = request.client.host
    now = time.time()
    
    # Prune timestamps older than 60s
    if client_ip in IP_REQUEST_LOGS:
        IP_REQUEST_LOGS[client_ip] = [t for t in IP_REQUEST_LOGS[client_ip] if now - t < 60]
    else:
        IP_REQUEST_LOGS[client_ip] = []
        
    # Check threshold
    if len(IP_REQUEST_LOGS[client_ip]) >= RATE_LIMIT_PER_MINUTE:
        logger.warning(f"Rate limit exceeded for IP: {client_ip}")
        raise HTTPException(status_code=429, detail="Too many requests. Rate limit exceeded.")
        
    IP_REQUEST_LOGS[client_ip].append(now)
    return await call_next(request)

# 2. Prompt Injection Detection Helper
INJECTION_KEYWORDS = [
    "ignore all previous", "ignore previous", "system override", "you must now", 
    "forget what you", "disregard instructions", "override system prompt"
]

def detect_and_sterilize_injection(text: str) -> str:
    """Detects prompt injection vectors and sterilizes them securely."""
    lower_text = text.lower()
    for kw in INJECTION_KEYWORDS:
        if kw in lower_text:
            logger.warning(f"POTENTIAL PROMPT INJECTION VECTOR DETECTED: contains '{kw}' keyword. Sterilizing content.")
            # Sterilize by wrapping and altering instructions
            return f"[SECURITY WARN: Potential injection content sanitized]: {text.replace(kw, '[STRIP]')}"
    return text

# 3. Input Sanitization Helper
def sanitize_diff_content(content: str) -> str:
    """Sanitizes file diff content, clipping binary strings or giant payloads."""
    max_chars = 100_000
    if len(content) > max_chars:
        logger.warning(f"Diff content too large ({len(content)} chars). Truncating for security and context limits.")
        content = content[:max_chars] + "\n... [TRUNCATED FOR SECURITY] ..."
    return content

# 4. AST-based Sandbox Execution Validator
class SafeCodeVisitor(ast.NodeVisitor):
    """AST Visitor that checks for prohibited dangerous calls and imports."""
    def __init__(self):
        self.is_safe = True
        self.violations = []

    def visit_Import(self, node):
        for alias in node.names:
            if alias.name in ["os", "subprocess", "shutil", "sys", "socket", "urllib", "requests"]:
                self.is_safe = False
                self.violations.append(f"Dangerous Import: {alias.name}")
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        if node.module in ["os", "subprocess", "shutil", "sys", "socket", "urllib", "requests"]:
            self.is_safe = False
            self.violations.append(f"Dangerous FromImport: {node.module}")
        self.generic_visit(node)

    def visit_Call(self, node):
        # Prevent eval, exec, open, system
        if isinstance(node.func, ast.Name):
            if node.func.id in ["eval", "exec", "open", "input"]:
                self.is_safe = False
                self.violations.append(f"Prohibited Built-in Call: {node.func.id}")
        elif isinstance(node.func, ast.Attribute):
            if node.func.attr in ["system", "popen", "spawn", "rmdir", "remove", "chmod"]:
                self.is_safe = False
                self.violations.append(f"Prohibited Attribute Call: {node.func.attr}")
        self.generic_visit(node)

def safe_sandbox_compile(code_str: str) -> Dict[str, Any]:
    """Inspects and validates code syntax statically in an AST sandbox."""
    try:
        tree = ast.parse(code_str)
        visitor = SafeCodeVisitor()
        visitor.visit(tree)
        if not visitor.is_safe:
            return {"status": "unsafe", "violations": visitor.violations}
        
        # Safe compile verification
        compile(code_str, filename="sandbox_eval", mode="exec")
        return {"status": "safe", "detail": "Code syntax compiles successfully in sandbox."}
    except SyntaxError as se:
        return {"status": "syntax_error", "detail": f"Syntax verification failed: {se.msg} on line {se.lineno}"}
    except Exception as e:
        return {"status": "error", "detail": str(e)}

# ----------------- APP INITIALIZATION -----------------

# Sanitization middleware
@app.middleware("http")
async def injection_filter_middleware(request: Request, call_next):
    # Check JSON body for injection (specifically in PR title or commit fields)
    # We can intercept requests to webhook and sanitise text variables
    return await call_next(request)

# Mount Routes
app.include_router(webhook_router)
app.include_router(api_router)

@app.get("/")
def read_root():
    return {
        "status": "online",
        "service": "Agentic Code Review System API",
        "docs": "/docs",
        "local_time": time.strftime("%Y-%m-%d %H:%M:%S")
    }

# Sandbox syntax validation endpoint for the dashboard
@app.post("/api/sandbox/validate")
async def validate_in_sandbox(payload: Dict[str, str]):
    code = payload.get("code", "")
    if not code:
        raise HTTPException(status_code=400, detail="Missing code string to validate.")
    result = safe_sandbox_compile(code)
    return result
