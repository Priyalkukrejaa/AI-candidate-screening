import streamlit as st
import pandas as pd
import requests
import time

# --- CONSTANTS ---
API_BASE_URL = "https://ai-candidate-screening-production.up.railway.app/api"

# Status ordering for visual pipeline
STATUS_ORDER = {
    "Pending": 0,
    "Resume Parsed": 1,
    "Github Parsed": 2,
    "LLM Evaluated": 3,
    "Shortlisted": 4,
    "Completed": 5,
    "Interview Scheduled": 6,
    "Failed": -1
}

STATUS_EMOJI = {
    "Pending":            "⏳ Pending",
    "Resume Parsed":      "📄 Resume Parsed",
    "Github Parsed":      "💻 GitHub Done",
    "LLM Evaluated":      "🤖 AI Evaluated",
    "Shortlisted":        "⭐ Shortlisted",
    "Completed":          "✅ Completed",
    "Interview Scheduled":"🗓️ Interview Set",
    "Failed":             "❌ Failed",
}

# --- PAGE CONFIG ---
st.set_page_config(page_title="Visl ATS Dashboard", layout="wide")
st.title("🚀 Visl AI Recruitment Engine")

# ==========================================
# SIDEBAR: DATA UPLOAD
# ==========================================
with st.sidebar:
    st.header("Upload Data")
    jd_text = st.text_area("Paste Job Description here:", height=200)
    uploaded_file = st.file_uploader("Upload Candidates CSV", type=["csv"])

    if st.button("Start AI Evaluation"):
        if uploaded_file and jd_text:
            with st.spinner("Uploading and starting evaluation..."):
                files = {"file": (uploaded_file.name, uploaded_file.getvalue(), "text/csv")}
                data  = {"jd_text": jd_text}
                try:
                    response = requests.post(f"{API_BASE_URL}/upload-candidates", files=files, data=data)
                    if response.status_code == 200:
                        st.success("✅ Uploaded successfully! Pipeline started.")
                        time.sleep(1)
                        st.rerun()
                    else:
                        st.error(f"Error: {response.text}")
                except Exception as e:
                    st.error(f"Failed to connect to backend: {e}")
        else:
            st.warning("Please provide both a Job Description and a CSV file.")

    st.divider()

    # Upload Test Results (second stage)
    st.subheader("📥 Upload Test Results")
    test_results_file = st.file_uploader("Upload Test Results CSV", type=["csv"], key="test_results")
    if st.button("Submit Test Results"):
        if test_results_file:
            with st.spinner("Uploading test results..."):
                try:
                    files = {"file": (test_results_file.name, test_results_file.getvalue(), "text/csv")}
                    res = requests.post(f"{API_BASE_URL}/upload-test-results", files=files)
                    if res.status_code == 200:
                        st.success(res.json()["message"])
                        time.sleep(1)
                        st.rerun()
                    else:
                        st.error(f"Error: {res.text}")
                except Exception as e:
                    st.error(f"Connection error: {e}")
        else:
            st.warning("Please upload a CSV file first.")

# ==========================================
# FETCH DATA
# ==========================================
try:
    response   = requests.get(f"{API_BASE_URL}/candidates")
    candidates = response.json() if response.status_code == 200 else []
except Exception as e:
    st.error(f"Backend unreachable: {e}")
    candidates = []

if not candidates:
    st.info("No candidates found in the database. Please upload a CSV to begin.")
    st.stop()

df = pd.DataFrame(candidates)
for col in ['ai_resume_score', 'github_score', 'test_la', 'test_code']:
    if col not in df.columns:
        df[col] = 0.0
    df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0.0)

# ==========================================
# LIVE PIPELINE STATUS TABLE
# ==========================================
st.subheader("🔄 Live Pipeline Status")

# Auto-refresh controls
col_r1, col_r2 = st.columns([1, 5])
with col_r1:
    auto_refresh = st.toggle("Auto-refresh", value=True)
with col_r2:
    if st.button("🔄 Refresh Now"):
        st.rerun()

# Build the live status table
pipeline_df = df[['name', 'email', 'status', 'ai_resume_score', 'github_score', 'github_top_skills', 'test_la', 'test_code']].copy()
pipeline_df['status'] = pipeline_df['status'].map(lambda s: STATUS_EMOJI.get(s, s))
pipeline_df.columns = ['Name', 'Email', 'Pipeline Stage', 'AI Score', 'GitHub Score', 'Top Skills', 'Test LA', 'Test Code']

# Color rows by status
def color_status(val):
    if "✅" in str(val) or "⭐" in str(val) or "🗓️" in str(val):
        return 'background-color: #1a4731; color: white'
    elif "❌" in str(val):
        return 'background-color: #4a1a1a; color: white'
    elif "⏳" in str(val):
        return 'background-color: #2a2a1a; color: white'
    else:
        return 'background-color: #1a2a4a; color: white'

st.dataframe(
    pipeline_df.style.applymap(color_status, subset=['Pipeline Stage']),
    use_container_width=True,
    height=400
)

# Pipeline progress bar
total      = len(df)
done       = len(df[df['status'].isin(['Completed', 'Shortlisted', 'Interview Scheduled'])])
failed     = len(df[df['status'] == 'Failed'])
processing = total - done - failed

col_m1, col_m2, col_m3, col_m4 = st.columns(4)
col_m1.metric("Total",      total)
col_m2.metric("Processing", processing)
col_m3.metric("Done",       done)
col_m4.metric("Failed",     failed)

if processing > 0:
    st.progress(done / total, text=f"{done}/{total} candidates evaluated")

st.divider()

# ==========================================
# SCORING WEIGHTS + LEADERBOARD
# ==========================================
st.subheader("⚙️ Scoring Weights")
c1, c2, c3 = st.columns(3)
with c1:
    ai_weight     = st.slider("AI Resume Match (%)", 0, 100, 40)
with c2:
    github_weight = st.slider("GitHub Score (%)",    0, 100, 40)
with c3:
    test_weight   = st.slider("Internal Tests (%)",  0, 100, 20)

if (ai_weight + github_weight + test_weight) != 100:
    st.error("⚠️ Weights must add up to 100%!")
else:
    df['avg_test'] = (df['test_la'] + df['test_code']) / 2.0
    df['Final Score'] = (
        (df['ai_resume_score'] * (ai_weight     / 100.0)) +
        (df['github_score']    * (github_weight / 100.0)) +
        (df['avg_test']        * (test_weight   / 100.0))
    ).round(2)

    df = df.sort_values(by='Final Score', ascending=False).reset_index(drop=True)

    st.subheader("🏆 Candidate Leaderboard")
    leaderboard_df = df[['name', 'email', 'status', 'Final Score', 'ai_resume_score', 'github_score', 'avg_test']].copy()
    leaderboard_df.columns = ['Name', 'Email', 'Status', 'Final Score', 'AI Score', 'GitHub Score', 'Avg Test']
    st.dataframe(
        leaderboard_df.style.highlight_max(subset=['Final Score'], color='#1a4731'),
        use_container_width=True
    )

    st.divider()

    # ==========================================
    # AI INSIGHTS + INTERVIEW SCHEDULING
    # ==========================================
    st.subheader("🧠 AI Insights & Interview Scheduling")
    st.caption("Only showing candidates who have completed evaluation.")

    completed_df = df[df['status'].isin(['Completed', 'Shortlisted', 'Interview Scheduled'])]

    if completed_df.empty:
        st.info("⏳ No candidates have finished evaluation yet. Check the pipeline table above.")
    else:
        for _, row in completed_df.iterrows():
            label = f"{row['name']} — Score: {row['Final Score']} — {STATUS_EMOJI.get(row['status'], row['status'])}"
            with st.expander(label):
                d1, d2 = st.columns(2)
                with d1:
                    st.markdown("**🤖 AI Resume Reasoning:**")
                    st.info(row.get('ai_explanation') or "No explanation generated.")
                with d2:
                    st.markdown("**💻 GitHub Analysis:**")
                    st.write(f"- **Top Skills:** {row.get('github_top_skills') or 'None Detected'}")
                    st.write(f"- **GitHub Score:** {row.get('github_score', 0):.1f}")
                    if row.get('github_profile'):
                        st.write(f"- **Profile:** [View GitHub]({row['github_profile']})")

                st.divider()

                if row.get('meet_link') and row.get('meet_link') != 0:
                    st.success(f"🗓️ Interview Scheduled! [Join Google Meet]({row['meet_link']})")
                else:
                    if st.button(f"🗓️ Schedule Interview for {row['name']}", key=f"schedule_{row['id']}"):
                        with st.spinner("Generating Google Meet link..."):
                            try:
                                res = requests.post(f"{API_BASE_URL}/schedule-interview/{row['id']}")
                                if res.status_code == 200:
                                    st.success("Interview scheduled!")
                                    time.sleep(1)
                                    st.rerun()
                                else:
                                    st.error(f"Failed: {res.text}")
                            except Exception as e:
                                st.error(f"Error: {e}")

# ==========================================
# AUTO-REFRESH (at bottom so it doesn't block rendering)
# ==========================================
if auto_refresh and processing > 0:
    time.sleep(4)
    st.rerun()