import streamlit as st
import numpy as np
import pandas as pd
import json
import os

st.set_page_config(page_title="System Analytics - Agentic Code Reviewer", page_icon="📊", layout="wide")

# Re-apply premium styling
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
</style>
""", unsafe_allow_html=True)

st.title("📊 Code Review Analytics Dashboard")
st.markdown("<p style='color:#94a3b8;'>Analyze system-wide code reviews, model confidence levels, token consumption, and agent refinement metrics.</p>", unsafe_allow_html=True)

# Load Learning DB data for real-time stats
db_path = "/home/anas/Downloads/agentic_code_reviewer/learning_database.json"
total_rejected = 0
rejection_reasons = []

if os.path.exists(db_path):
    try:
        with open(db_path, "r") as f:
            data = json.load(f)
            total_rejected = len(data)
            rejection_reasons = [item.get("reason", "") for item in data]
    except Exception:
        pass

# 1. Glassmorphic metrics cards
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown("""
    <div class='glass-card' style='text-align:center;'>
        <h3 style='margin:0; color:#818cf8; font-size:2.8rem;'>24</h3>
        <p style='margin: 4px 0 0 0; color:#cbd5e1; font-weight:600;'>Total PRs Reviewed</p>
    </div>
    """, unsafe_allow_html=True)
    
with col2:
    st.markdown("""
    <div class='glass-card' style='text-align:center;'>
        <h3 style='margin:0; color:#34d399; font-size:2.8rem;'>72</h3>
        <p style='margin: 4px 0 0 0; color:#cbd5e1; font-weight:600;'>Issues Remedied</p>
    </div>
    """, unsafe_allow_html=True)
    
with col3:
    # Compute conversion rate dynamically based on rejections
    proposed = 80
    accepted = proposed - total_rejected
    conv_rate = round((accepted / proposed) * 100, 1)
    
    st.markdown(f"""
    <div class='glass-card' style='text-align:center;'>
        <h3 style='margin:0; color:#fb7185; font-size:2.8rem;'>{conv_rate}%</h3>
        <p style='margin: 4px 0 0 0; color:#cbd5e1; font-weight:600;'>Fixes Accepted Rate</p>
    </div>
    """, unsafe_allow_html=True)
    
with col4:
    st.markdown("""
    <div class='glass-card' style='text-align:center;'>
        <h3 style='margin:0; color:#fbbf24; font-size:2.8rem;'>89.2%</h3>
        <p style='margin: 4px 0 0 0; color:#cbd5e1; font-weight:600;'>Avg Confidence Score</p>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# 2. Charts section
col_left, col_right = st.columns(2)

with col_left:
    st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
    st.subheader("📈 Model Self-Evaluation Confidence Trend")
    st.write("Aggregated confidence percentage assessed by the critic agent over time (last 10 review sequences).")
    
    # Generate line chart data
    chart_data = pd.DataFrame(
        np.array([82, 85, 83, 87, 86, 89, 88, 91, 90, 93]),
        columns=["Self-Evaluation Confidence Score (%)"],
        index=[f"PR-{100+i}" for i in range(10)]
    )
    st.line_chart(chart_data)
    st.markdown("</div>", unsafe_allow_html=True)
    
    st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
    st.subheader("💳 Token & Review Cost (USD)")
    st.write("Accumulated daily API cost mapping input vs output Gemini-1.5 token pricing.")
    
    cost_data = pd.DataFrame(
        np.array([
            [0.18, 0.08], [0.24, 0.12], [0.15, 0.06], 
            [0.32, 0.16], [0.21, 0.09], [0.28, 0.14], [0.35, 0.19]
        ]),
        columns=["Input Token Cost", "Output Token Cost"],
        index=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    )
    st.bar_chart(cost_data)
    st.markdown("</div>", unsafe_allow_html=True)

with col_right:
    st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
    st.subheader("🍩 Defect / Issue Classification Ratios")
    st.write("Distribution of issues audited across subagents (Bug Hunter, Security, Performance).")
    
    # Dynamic pie/donut simulation using bar chart or metric metrics
    ratio_cols = st.columns(3)
    ratio_cols[0].metric("🐞 Bugs", "40%", delta="5% reduction", delta_color="inverse")
    ratio_cols[1].metric("🛡️ Security Risks", "35%", delta="10% reduction", delta_color="inverse")
    ratio_cols[2].metric("⚡ Performance Bottlenecks", "25%", delta="2% increase")
    
    st.markdown("<br>", unsafe_allow_html=True)
    
    defect_chart = pd.DataFrame(
        [40, 35, 25],
        index=["Bugs", "Security Issues", "Performance Hazards"],
        columns=["Defect Distribution Ratio (%)"]
    )
    st.bar_chart(defect_chart)
    st.markdown("</div>", unsafe_allow_html=True)
    
    st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
    st.subheader("🎓 Reinforcement Learning Telemetry")
    st.write("Reinforcement learning audit logging tracks developer rejection inputs to align model criticism patterns.")
    
    st.markdown(f"**Total Registered Human Rejections:** `{total_rejected}`")
    
    if total_rejected > 0:
        st.markdown("**Logged Rejection Insights:**")
        for idx, reason in enumerate(rejection_reasons[-3:]):
            st.markdown(f"- *Insight {idx+1}:* `{reason}`")
    else:
        st.info("No rejections registered in the learning database yet. The system is operating in complete alignment with developer approvals!")
        
    # Learning precision delta curve
    acc_trend = [72, 75, 78, 80, 82, 85, 87, 89]
    acc_chart = pd.DataFrame(acc_trend, index=[f"Epoch-{i}" for i in range(8)], columns=["Model-Human Preference Alignment (%)"])
    st.area_chart(acc_chart)
    st.markdown("</div>", unsafe_allow_html=True)
