import streamlit as st
import pandas as pd
import requests
import time

# --- CONSTANTS ---
API_BASE_URL = "https://ai-candidate-screening-production.up.railway.app/api"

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
                data = {"jd_text": jd_text}
                try:
                    response = requests.post(f"{API_BASE_URL}/upload-candidates", files=files, data=data)
                    if response.status_code == 200:
                        st.success("✅ Uploaded successfully! Pipeline started.")
                        time.sleep(1)
                        # Safely trigger reload
                        try:
                            st.rerun()
                        except AttributeError:
                            st.experimental_rerun()
                    else:
                        st.error(f"Error: {response.text}")
                except Exception as e:
                    st.error(f"Failed to connect to backend: {e}")
        else:
            st.warning("Please provide both a Job Description and a CSV file.")

# ==========================================
# MAIN PAGE: FETCH & DISPLAY DATA
# ==========================================
try:
    response = requests.get(f"{API_BASE_URL}/candidates")
    candidates = response.json() if response.status_code == 200 else []
except Exception as e:
    st.error(f"Backend is not running. Please start FastAPI first. ({e})")
    candidates = []

if not candidates:
    st.info("No candidates found in the database. Please upload a CSV to begin.")
else:
    # --- AUTO-REFRESH LOGIC ---
    # Check if anyone is still in the pipeline
    pending_candidates = [
        c for c in candidates 
        if c.get('status') in ['Pending', 'Resume Parsed', 'Github Parsed', 'LLM Evaluated']
    ]

    if pending_candidates:
        st.warning(f"⏳ {len(pending_candidates)} candidates are currently processing in the background. Auto-refreshing...")
        time.sleep(3) # Pause for 3 seconds
        try:
            st.rerun()
        except AttributeError:
            st.experimental_rerun()

    # --- SCORING WEIGHTS ---
    st.subheader("⚙️ Scoring Weights")
    col1, col2, col3 = st.columns(3)
    with col1:
        ai_weight = st.slider("AI Resume Match (%)", 0, 100, 40)
    with col2:
        github_weight = st.slider("GitHub Score (%)", 0, 100, 40)
    with col3:
        test_weight = st.slider("Internal Tests (%)", 0, 100, 20)
        
    if (ai_weight + github_weight + test_weight) != 100:
        st.error("Weights must add up to 100%!")
    else:
        # --- CALCULATE FINAL SCORES ---
        df = pd.DataFrame(candidates)
        
        # Ensure numeric columns exist
        for col in ['ai_resume_score', 'github_score', 'test_la', 'test_code']:
            if col not in df.columns:
                df[col] = 0.0
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0.0)

        # Calculate average test score
        df['avg_test_score'] = (df['test_la'] + df['test_code']) / 2.0
        
        # Final Weighted Score
        df['final_score'] = (
            (df['ai_resume_score'] * (ai_weight / 100.0)) +
            (df['github_score'] * (github_weight / 100.0)) +
            (df['avg_test_score'] * (test_weight / 100.0))
        ).round(2)
        
        # Sort by top candidates
        df = df.sort_values(by='final_score', ascending=False).reset_index(drop=True)

        # --- LEADERBOARD ---
        st.subheader("🏆 Candidate Leaderboard")
        display_df = df[['name', 'email', 'status', 'final_score', 'ai_resume_score', 'github_score', 'avg_test_score']]
        st.dataframe(display_df, use_container_width=True)
        
        # --- DETAILED INSIGHTS & ACTIONS ---
        st.subheader("🧠 AI Insights & Interview Scheduling")
        for _, row in df.iterrows():
            with st.expander(f"{row['name']} - Score: {row['final_score']} - Status: {row['status']}"):
                st.write(f"**Email:** {row['email']}")
                st.write(f"**GitHub Profile:** {row.get('github_profile', 'N/A')}")
                st.write(f"**Top Skills Found:** {row.get('github_top_skills', 'None Detected')}")
                
                st.markdown("### AI Resume Analysis")
                st.info(row.get('ai_explanation', 'No explanation generated.'))
                
                # Interview Action
                if row.get('meet_link'):
                    st.success(f"🗓️ Interview Scheduled: [Join Google Meet]({row['meet_link']})")
                else:
                    if st.button(f"🗓️ Schedule Interview for {row['name']}", key=f"schedule_{row['id']}"):
                        with st.spinner("Generating Google Meet link..."):
                            try:
                                res = requests.post(f"{API_BASE_URL}/schedule-interview/{row['id']}")
                                if res.status_code == 200:
                                    st.success("Interview scheduled! Refreshing...")
                                    time.sleep(1)
                                    try:
                                        st.rerun()
                                    except AttributeError:
                                        st.experimental_rerun()
                                else:
                                    st.error(f"Failed to schedule: {res.text}")
                            except Exception as e:
                                st.error(f"Error connecting to calendar API: {e}")