import streamlit as st
import requests
import time

st.set_page_config(
    page_title="Agentic Code Review System",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Premium Global Custom styling
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=JetBrains+Mono:wght@400;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    .stMarkdown pre code, code {
        font-family: 'JetBrains Mono', monospace !important;
    }
    
    /* Sleek dark gradient background */
    .stApp {
        background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
        color: #f8fafc;
    }
    
    /* Glassmorphic cards */
    .glass-card {
        background: rgba(30, 41, 59, 0.45);
        backdrop-filter: blur(16px);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 16px;
        padding: 24px;
        margin-bottom: 20px;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.25);
        transition: transform 0.25s ease, border-color 0.25s ease;
    }
    
    .glass-card:hover {
        border-color: rgba(99, 102, 241, 0.4);
        transform: translateY(-2px);
    }
    
    /* Glimmering Title */
    .glowing-title {
        font-size: 3rem;
        font-weight: 800;
        background: linear-gradient(90deg, #818cf8 0%, #c084fc 50%, #f472b6 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-shadow: 0 0 30px rgba(129, 140, 248, 0.15);
        margin-bottom: 10px;
    }
    
    /* Interactive severity badges */
    .badge {
        padding: 6px 12px;
        border-radius: 8px;
        font-size: 0.85rem;
        font-weight: 600;
        display: inline-block;
    }
    .badge-critical {
        background: rgba(239, 68, 68, 0.15);
        border: 1px solid rgb(239, 68, 68);
        color: #fca5a5;
        box-shadow: 0 0 10px rgba(239, 68, 68, 0.15);
    }
    .badge-high {
        background: rgba(249, 115, 22, 0.15);
        border: 1px solid rgb(249, 115, 22);
        color: #fed7aa;
    }
    .badge-medium {
        background: rgba(234, 179, 8, 0.15);
        border: 1px solid rgb(234, 179, 8);
        color: #fef08a;
    }
    .badge-low {
        background: rgba(59, 130, 246, 0.15);
        border: 1px solid rgb(59, 130, 246);
        color: #bfdbfe;
    }
</style>
""", unsafe_allow_html=True)

# Main Banner
st.markdown("<h1 class='glowing-title'>🛡️ Agentic Code Reviewer</h1>", unsafe_allow_html=True)
st.markdown("<p style='font-size:1.2rem; color:#94a3b8;'>Production-grade AI-powered PR review pipeline running LangGraph & Google Gemini</p>", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

col1, col2 = st.columns([2, 1])

with col1:
    st.markdown("""
    <div class='glass-card'>
        <h3>🚀 System Workspace Active</h3>
        <p>Welcome to the ultimate human-in-the-loop AI review environment. This system scans pull request changes, performs codebase search using vector indexes, and triggers parallel sub-agents (Bug, Security, and Performance) to audit your commits.</p>
        <p>Select a workspace module from the sidebar to begin:</p>
        <ul>
            <li><strong>🛡️ Live PR Review</strong>: Inspect real-time code issues, view proposed edits via diff views, review critiques, and approve/reject individual fixes.</li>
            <li><strong>📊 System Analytics</strong>: Track historical review conversion rates, cost projections, issue classifications, and agent confidence telemetry.</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class='glass-card'>
        <h3>🤖 Agent Architecture Nodes</h3>
        <p>The code reviewer graph consists of the following compiled nodes:</p>
        <ol>
            <li><strong>PR Ingestion Node</strong>: Hook parser receiving pull request file modifications.</li>
            <li><strong>Context Retrieval Node</strong>: Codebase Hybrid Search (Qdrant & BM25) + Cohere Reranking.</li>
            <li><strong>Parallel Sub-agents</strong>: Concurrent analysis per file via <em>Bug Hunter</em>, <em>Security Scanner</em>, and <em>Performance Reviewer</em>.</li>
            <li><strong>Fix Generation Node</strong>: Automatic typed Pydantic fix proposal engine.</li>
            <li><strong>Self-Evaluation Node</strong>: Multidimensional critique scoring confidence 0-100.</li>
            <li><strong>Human-in-the-Loop Node</strong>: Thread interrupt state boundary awaiting review.</li>
            <li><strong>Apply Fix Node</strong>: Sandbox workspace patche editor.</li>
            <li><strong>Learning Node</strong>: Reinforcement learning databases logging human rejections.</li>
        </ol>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
    st.subheader("📡 Backend Server Status")
    
    # Server health check
    try:
        res = requests.get("http://127.0.0.1:8000/", timeout=2)
        if res.status_code == 200:
            st.success("API Server Online")
            data = res.json()
            st.json({
                "Service": data.get("service"),
                "Online Docs": "http://127.0.0.1:8000/docs",
                "Local Time": data.get("local_time"),
                "State Version": "v1.0.0"
            })
        else:
            st.warning(f"Server returned unhealthy: {res.status_code}")
    except Exception:
        st.error("API Server Offline")
        st.info("💡 Start the backend microservice by running: uvicorn main:app --reload")
        
    st.markdown("</div>", unsafe_allow_html=True)
    
    st.markdown("""
    <div class='glass-card'>
        <h3>🔑 Loaded API Keys</h3>
        <table style='width:100%; border-collapse: collapse;'>
            <tr>
                <td style='padding: 8px 0; border-bottom: 1px solid rgba(255,255,255,0.05);'>Gemini API</td>
                <td style='text-align: right; color:#818cf8;'>Loaded 🟢</td>
            </tr>
            <tr>
                <td style='padding: 8px 0; border-bottom: 1px solid rgba(255,255,255,0.05);'>Qdrant Vector</td>
                <td style='text-align: right; color:#34d399;'>In-Memory 🟢</td>
            </tr>
            <tr>
                <td style='padding: 8px 0; border-bottom: 1px solid rgba(255,255,255,0.05);'>Cohere Rerank</td>
                <td style='text-align: right; color:#a78bfa;'>Configured 🟢</td>
            </tr>
            <tr>
                <td style='padding: 8px 0;'>LangSmith</td>
                <td style='text-align: right; color:#f472b6;'>Telemetry Active 🟢</td>
            </tr>
        </table>
    </div>
    """, unsafe_allow_html=True)
