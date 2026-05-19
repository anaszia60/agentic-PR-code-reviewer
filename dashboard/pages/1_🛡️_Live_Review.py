import streamlit as st
import requests
import time

# Configure page
st.set_page_config(page_title="Live PR Review - Agentic Code Reviewer", page_icon="🛡️", layout="wide")

# Re-apply premium styling to ensure alignment across multiple pages
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=JetBrains+Mono:wght@400;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    .stApp {
        background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
        color: #f8fafc;
    }
    
    .glass-card {
        background: rgba(30, 41, 59, 0.45);
        backdrop-filter: blur(16px);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 16px;
        padding: 24px;
        margin-bottom: 20px;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.25);
    }
    
    .issue-card {
        background: rgba(30, 41, 59, 0.6);
        backdrop-filter: blur(12px);
        border-radius: 12px;
        padding: 20px;
        margin-bottom: 16px;
        transition: all 0.25s ease;
    }
    
    .issue-card-approved {
        border: 1px solid rgba(52, 211, 153, 0.4);
        box-shadow: 0 0 15px rgba(52, 211, 153, 0.08);
    }
    
    .issue-card-rejected {
        border: 1px solid rgba(239, 68, 68, 0.3);
        box-shadow: 0 0 15px rgba(239, 68, 68, 0.05);
        opacity: 0.8;
    }
    
    .issue-card-pending {
        border: 1px solid rgba(255, 255, 255, 0.08);
    }
    
    .badge {
        padding: 4px 10px;
        border-radius: 6px;
        font-size: 0.8rem;
        font-weight: 600;
        display: inline-block;
        margin-right: 8px;
    }
    
    .badge-BUG {
        background: rgba(59, 130, 246, 0.15);
        border: 1px solid rgb(59, 130, 246);
        color: #bfdbfe;
    }
    .badge-SECURITY {
        background: rgba(239, 68, 68, 0.15);
        border: 1px solid rgb(239, 68, 68);
        color: #fca5a5;
    }
    .badge-PERFORMANCE {
        background: rgba(234, 179, 8, 0.15);
        border: 1px solid rgb(234, 179, 8);
        color: #fef08a;
    }
    
    .severity-CRITICAL {
        background: rgba(239, 68, 68, 0.25);
        color: #fca5a5;
        border: 1px solid rgb(239, 68, 68);
    }
    .severity-HIGH {
        background: rgba(249, 115, 22, 0.2);
        color: #fed7aa;
        border: 1px solid rgb(249, 115, 22);
    }
    .severity-MEDIUM {
        background: rgba(234, 179, 8, 0.2);
        color: #fef08a;
        border: 1px solid rgb(234, 179, 8);
    }
    .severity-LOW {
        background: rgba(16, 185, 129, 0.2);
        color: #a7f3d0;
        border: 1px solid rgb(16, 185, 129);
    }
    
    /* Code Diff Views */
    .diff-container {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 16px;
        margin-top: 12px;
        margin-bottom: 12px;
    }
    
    .diff-box {
        padding: 12px;
        border-radius: 8px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.85rem;
        background: #0b0f19;
        border: 1px solid rgba(255, 255, 255, 0.05);
    }
    
    .diff-box h5 {
        margin-top: 0;
        margin-bottom: 8px;
        font-size: 0.9rem;
        color: #94a3b8;
        border-bottom: 1px solid rgba(255, 255, 255, 0.08);
        padding-bottom: 4px;
    }
</style>
""", unsafe_allow_html=True)

st.title("🛡️ Live PR Review Dashboard")
st.markdown("<p style='color:#94a3b8;'>Inspect code issues, critique proposed fixes, and run automated sandbox merges.</p>", unsafe_allow_html=True)

# 1. Fetch Session List
BASE_URL = "http://127.0.0.1:8000/api"

@st.cache_data(ttl=1)
def fetch_active_sessions():
    try:
        res = requests.get(f"{BASE_URL}/sessions", timeout=2)
        if res.status_code == 200:
            return res.json()
    except Exception:
        pass
    return ["demo-101"] # fallback list

sessions = fetch_active_sessions()

# Sidebar controls
with st.sidebar:
    st.markdown("### 🔍 Select Active PR")
    selected_pr_id = st.selectbox("Pull Request ID", sessions)
    
    st.markdown("---")
    st.markdown("### 🤖 Graph Engine Status")
    
    # Reload button
    if st.button("🔄 Refresh Data"):
        st.cache_data.clear()
        st.rerun()

# 2. Fetch Session Data
session_data = None
try:
    res = requests.get(f"{BASE_URL}/session/{selected_pr_id}", timeout=2)
    if res.status_code == 200:
        session_data = res.json()
except Exception:
    st.error("Could not fetch PR session from backend API. Make sure the FastAPI service is running.")
    st.info("💡 To spin up backend, execute: `uvicorn main:app --reload`")

if session_data:
    # Render Session Header
    status = session_data.get("status", "pending")
    status_color = "#38bdf8" if status == "waiting_for_approval" else ("#34d399" if status == "completed" else "#94a3b8")
    
    st.markdown(f"""
    <div class='glass-card'>
        <div style='display:flex; justify-content:space-between; align-items:center;'>
            <div>
                <h3 style='margin:0;'>{session_data.get("pr_title")}</h3>
                <p style='color:#94a3b8; margin: 4px 0 0 0;'>Repo: {session_data.get("repo_name")} | PR #{session_data.get("pr_id")} | Commit: <code style='color:#a78bfa;'>{session_data.get("commit_sha")[:7]}</code></p>
            </div>
            <div style='text-align:right;'>
                <span class='badge' style='background: rgba(255,255,255,0.05); border: 1px solid {status_color}; color: {status_color}; font-size:1rem; padding: 6px 16px;'>{status.upper().replace("_", " ")}</span>
            </div>
        </div>
        <p style='margin: 12px 0 0 0; color:#cbd5e1; font-size:0.95rem;'>{session_data.get("pr_body")}</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Issues & Fixes
    issues = session_data.get("issues", [])
    fixes = session_data.get("fixes", [])
    evaluations = session_data.get("evaluations", {})
    decisions = session_data.get("human_decisions", {})
    applied = session_data.get("applied_fixes", [])
    
    if not issues:
        st.success("🎉 No issues identified! All sub-agents gave the code a green light.")
    else:
        st.subheader(f"⚠️ Flagged Issues ({len(issues)})")
        
        # Build a lookup dictionary from fixes mapped by issue_id
        fixes_lookup = {}
        for f in fixes:
            issue_id = f.get("issue_id") if isinstance(f, dict) else getattr(f, "issue_id", None)
            if issue_id:
                fixes_lookup[issue_id] = f
        
        # Loop through issues
        for idx, issue in enumerate(issues):
            # Find matching fix using the lookup dictionary
            issue_id = issue.get("id") if isinstance(issue, dict) else getattr(issue, "id", None)
            issue_type = issue.get("type") if isinstance(issue, dict) else getattr(issue, "type", "BUG")
            severity = issue.get("severity") if isinstance(issue, dict) else getattr(issue, "severity", "MEDIUM")
            file_path = issue.get("file") if isinstance(issue, dict) else getattr(issue, "file", "unknown.py")
            line_no = issue.get("line") if isinstance(issue, dict) else getattr(issue, "line", 1)
            description = issue.get("description") if isinstance(issue, dict) else getattr(issue, "description", "")
            
            fix = fixes_lookup.get(issue_id)
            fix_id = fix.get("id") if isinstance(fix, dict) else getattr(fix, "id", "") if fix else ""
            decision = decisions.get(fix_id, "pending")
            
            # Card styling class based on decision
            card_class = "issue-card-approved" if decision == "approved" else ("issue-card-rejected" if decision == "rejected" else "issue-card-pending")
            
            st.markdown(f"""
            <div class='issue-card {card_class}'>
                <div style='display:flex; justify-content:space-between; align-items:start;'>
                    <div>
                        <span class='badge badge-{issue_type}'>{issue_type}</span>
                        <span class='badge severity-{severity}'>{severity}</span>
                        <span style='color:#94a3b8; font-size:0.9rem;'>File: <code>{file_path}</code> | Line: {line_no}</span>
                        <h4 style='margin: 8px 0 0 0;'>{description}</h4>
                    </div>
                </div>
            """, unsafe_allow_html=True)
            
            if fix:
                explanation = fix.get("explanation") if isinstance(fix, dict) else getattr(fix, "explanation", "")
                original_code = fix.get("original_code") if isinstance(fix, dict) else getattr(fix, "original_code", "")
                proposed_code = fix.get("proposed_code") if isinstance(fix, dict) else getattr(fix, "proposed_code", "")
                
                st.markdown("<h5 style='margin-bottom:6px; color:#c084fc;'>💡 Proposed Correction:</h5>", unsafe_allow_html=True)
                st.markdown(f"<p style='color:#cbd5e1; font-size:0.95rem; margin-top:0;'>{explanation}</p>", unsafe_allow_html=True)
                
                # Render Diffs Side-by-Side
                col_orig, col_prop = st.columns(2)
                with col_orig:
                    st.markdown("<div class='diff-box'><h5>Original Code</h5></div>", unsafe_allow_html=True)
                    st.code(original_code, language="python")
                with col_prop:
                    st.markdown("<div class='diff-box'><h5>Proposed Fix</h5></div>", unsafe_allow_html=True)
                    st.code(proposed_code, language="python")
                    
                # Self-critique score
                eval_obj = evaluations.get(fix_id)
                if eval_obj:
                    # Draw confidence progress bar
                    conf = eval_obj.get("confidence") if isinstance(eval_obj, dict) else getattr(eval_obj, "confidence", 90)
                    correctness = eval_obj.get("correctness_score") if isinstance(eval_obj, dict) else getattr(eval_obj, "correctness_score", 90)
                    security = eval_obj.get("security_score") if isinstance(eval_obj, dict) else getattr(eval_obj, "security_score", 90)
                    compatibility = eval_obj.get("compatibility_score") if isinstance(eval_obj, dict) else getattr(eval_obj, "compatibility_score", 90)
                    risk_lvl = eval_obj.get("risk_level") if isinstance(eval_obj, dict) else getattr(eval_obj, "risk_level", "LOW")
                    reasoning = eval_obj.get("reasoning") if isinstance(eval_obj, dict) else getattr(eval_obj, "reasoning", "")
                    
                    bar_color = "green" if conf >= 85 else ("orange" if conf >= 65 else "red")
                    
                    st.markdown(f"""
                    <div style='margin-top: 12px; display:flex; align-items:center; justify-content:space-between;'>
                        <div style='width: 70%;'>
                            <span style='font-size:0.9rem; color:#94a3b8;'>Agent Confidence Score</span>
                            <div style='background:rgba(255,255,255,0.05); height:8px; border-radius:4px; margin-top:4px;'>
                                <div style='background:{bar_color}; width:{conf}%; height:8px; border-radius:4px;'></div>
                            </div>
                        </div>
                        <div style='font-size:1.4rem; font-weight:800; color:#f8fafc;'>{conf}%</div>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    with st.expander("📝 View Multi-agent Self-Critique Scores"):
                        crit_cols = st.columns(4)
                        crit_cols[0].metric("Correctness", f"{correctness}%")
                        crit_cols[1].metric("Security", f"{security}%")
                        crit_cols[2].metric("Compatibility", f"{compatibility}%")
                        crit_cols[3].metric("Risk Impact", risk_lvl)
                        st.markdown(f"**Critique Logic:** *{reasoning}*")
                
                # Approve / Reject actions
                st.markdown("<br>", unsafe_allow_html=True)
                btn_cols = st.columns([1, 1, 4])
                
                # Decide endpoints
                approve_clicked = btn_cols[0].button("✅ Approve", key=f"app_{fix_id}")
                reject_clicked = btn_cols[1].button("❌ Reject", key=f"rej_{fix_id}")
                
                if approve_clicked:
                    try:
                        requests.post(f"{BASE_URL}/session/{selected_pr_id}/decide", json={"fix_id": fix_id, "decision": "approved"})
                        st.cache_data.clear()
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed to submit approval: {e}")
                        
                if reject_clicked:
                    try:
                        requests.post(f"{BASE_URL}/session/{selected_pr_id}/decide", json={"fix_id": fix_id, "decision": "rejected"})
                        st.cache_data.clear()
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed to submit rejection: {e}")
            
            st.markdown("</div>", unsafe_allow_html=True)
            
        # Summary Actions Bar
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
        st.subheader("🏁 Finish Review Session")
        
        # Check decisions pending
        pending_fixes = [fid for fid, dec in decisions.items() if dec == "pending"]
        
        if pending_fixes:
            st.info(f"💡 Submitting reviews requires a choice on all proposed refactors. Remaining pending decisions: {len(pending_fixes)}")
            st.button("🚀 Apply Approved Fixes", disabled=True)
        else:
            st.success("Ready! All changes have been approved or rejected.")
            
            if status in ["applied", "completed"]:
                st.info("Pipeline already run and changes successfully merged/committed!")
                if applied:
                    st.markdown("**Applied fixes list:**")
                    for app_id in applied:
                        st.markdown(f"- Code Fix: `{app_id}` was successfully compiled and written to your local file editor sandbox.")
            else:
                resume_clicked = st.button("🚀 Apply Approved Fixes", key="resume_graph_btn")
                if resume_clicked:
                    with st.spinner("Resuming LangGraph state machine..."):
                        try:
                            res = requests.post(f"{BASE_URL}/session/{selected_pr_id}/resume")
                            if res.status_code == 200:
                                st.success("Pipeline resumed! Applying patches to local file sandbox...")
                                time.sleep(1.5)
                                st.cache_data.clear()
                                st.rerun()
                            else:
                                st.error(f"Error resuming graph: {res.text}")
                        except Exception as e:
                            st.error(f"Network error: {e}")
                            
        st.markdown("</div>", unsafe_allow_html=True)
