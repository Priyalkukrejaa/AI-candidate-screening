import os
import io
import json
import time
import datetime
import smtplib
import requests
import pandas as pd
import PyPDF2
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from fastapi import FastAPI, Depends, BackgroundTasks, UploadFile, File, HTTPException, Form
from sqlalchemy.orm import Session
from sqlalchemy import text
from groq import Groq
from dotenv import load_dotenv

# Google API Imports
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

from . import models, database

# Load environment variables
load_dotenv()
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# Gmail credentials from .env
GMAIL_SENDER  = os.getenv("GMAIL_SENDER")   # your Gmail address
GMAIL_APP_PWD = os.getenv("GMAIL_APP_PWD")  # Gmail App Password (not your login password)

# Score threshold: candidates above this get a test invite email
SHORTLIST_THRESHOLD = 60.0

# Google Calendar OAuth scope
SCOPES = ['https://www.googleapis.com/auth/calendar.events']

# ==========================================
# DATABASE MIGRATION (add meet_link if missing)
# ==========================================
try:
    with database.engine.connect() as conn:
        conn.execute(text("ALTER TABLE candidates ADD COLUMN meet_link VARCHAR"))
        conn.commit()
except Exception:
    pass  # Column already exists — safe to ignore

models.Base.metadata.create_all(bind=database.engine)
app = FastAPI(title="Visl AI Recruitment Engine")


# ==========================================
# HELPER: SEND EMAIL VIA GMAIL SMTP
# ==========================================

def send_shortlist_email(candidate_name: str, candidate_email: str, test_link: str):
    """
    Sends a shortlist notification email with a test link to the candidate.
    Uses Gmail SMTP with an App Password (2FA must be enabled on the sender account).
    Set GMAIL_SENDER and GMAIL_APP_PWD in your .env file.
    """
    if not GMAIL_SENDER or not GMAIL_APP_PWD:
        print(f"[EMAIL SKIPPED] GMAIL_SENDER or GMAIL_APP_PWD not set in .env")
        return

    subject = "Congratulations! You've Been Shortlisted – Visl AI Labs"
    body = f"""
Hi {candidate_name},

Congratulations! After reviewing your profile, we are pleased to inform you that 
you have been shortlisted for the next stage of our hiring process at Visl AI Labs.

Please complete the following assessment within 48 hours:

👉 Test Link: {test_link}

This test evaluates your logical aptitude and coding skills. Make sure you're in a 
quiet environment before you begin.

Best of luck!

— Visl AI Labs Recruitment Team
"""
    try:
        msg = MIMEMultipart()
        msg['From']    = GMAIL_SENDER
        msg['To']      = candidate_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain'))

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(GMAIL_SENDER, GMAIL_APP_PWD)
            server.sendmail(GMAIL_SENDER, candidate_email, msg.as_string())

        print(f"[EMAIL SENT] Shortlist email sent to {candidate_email}")
    except Exception as e:
        print(f"[EMAIL FAILED] Could not send to {candidate_email}: {str(e)}")


# ==========================================
# HELPER: PARSE RESUME (LOCAL OR URL)
# ==========================================

def parse_real_resume(resume_link: str) -> str:
    """Extracts text from a local PDF path or a public URL."""
    try:
        if resume_link.startswith("http://") or resume_link.startswith("https://"):
            response = requests.get(resume_link, timeout=10)
            response.raise_for_status()
            pdf_file = io.BytesIO(response.content)
        else:
            if not os.path.exists(resume_link):
                raise FileNotFoundError(f"Local resume not found at: {resume_link}")
            pdf_file = open(resume_link, "rb")

        reader = PyPDF2.PdfReader(pdf_file)
        extracted_text = ""
        for page in reader.pages:
            extracted_text += page.extract_text() + "\n"

        if not (resume_link.startswith("http://") or resume_link.startswith("https://")):
            pdf_file.close()

        return extracted_text.strip()
    except Exception as e:
        raise Exception(f"Failed to read PDF: {str(e)}")


# ==========================================
# HELPER: GITHUB PROFILE ANALYSIS
# ==========================================

def fetch_real_github_data(github_profile: str) -> dict:
    """
    Fetches top 5 repos for the candidate's GitHub username.
    Returns a score, top skills (languages), and estimated commits.
    Handles empty/missing profiles gracefully.
    """
    # Guard: empty or clearly invalid profile
    if not github_profile or str(github_profile).strip() in ("", "nan", "None"):
        return {"score": 0.0, "top_skills": "No GitHub provided", "commits": 0}

    username = github_profile.rstrip('/').split('/')[-1]
    if not username:
        return {"score": 0.0, "top_skills": "Invalid GitHub URL", "commits": 0}

    headers = {}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"token {token}"

    url = f"https://api.github.com/users/{username}/repos?sort=updated&per_page=5"
    response = requests.get(url, headers=headers, timeout=10)

    if response.status_code != 200:
        return {"score": 50.0, "top_skills": "Profile fetch failed", "commits": 0}

    repos = response.json()
    languages = set()
    total_stars = 0

    for repo in repos:
        if repo.get("language"):
            languages.add(repo["language"])
        total_stars += repo.get("stargazers_count", 0)

    base_score  = 65.0
    lang_bonus  = min(len(languages) * 5, 20)
    star_bonus  = min(total_stars * 2, 15)
    final_score = min(base_score + lang_bonus + star_bonus, 100.0)

    return {
        "score":      float(final_score),
        "top_skills": ", ".join(list(languages)[:3]) if languages else "None Detected",
        "commits":    len(repos) * 12
    }


# ==========================================
# HELPER: LLM RESUME EVALUATION
# ==========================================

def call_real_llm_evaluation(resume_text: str, jd_text: str) -> dict:
    system_prompt = """
    You are an expert technical recruiter. Evaluate the provided resume against the job description.
    You MUST output your response in strict JSON format. Do not include markdown formatting or extra text.
    The JSON must contain exactly two keys:
    - "score": A float between 0 and 100 representing the match percentage.
    - "explanation": A 2-sentence reasoning for this score highlighting specific matched or missing skills.
    """
    user_prompt = f"JOB DESCRIPTION:\n{jd_text}\n\nCANDIDATE RESUME:\n{resume_text}"

    try:
        chat_completion = groq_client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt}
            ],
            model="llama-3.3-70b-versatile",  # Updated from deprecated llama3-8b-8192
            temperature=0.2,
            response_format={"type": "json_object"}
        )
        return json.loads(chat_completion.choices[0].message.content)
    except Exception as e:
        return {"score": 0.0, "explanation": f"LLM Evaluation failed: {str(e)}"}


# ==========================================
# BACKGROUND PIPELINE WORKER
# ==========================================

def process_candidate_pipeline(candidate_id: int, jd_text: str):
    """
    Runs the full evaluation pipeline for a single candidate in the background:
    1. Parse resume
    2. Fetch GitHub data
    3. LLM evaluation
    4. Auto-shortlist + send email if score >= threshold
    """
    db = database.SessionLocal()
    candidate = None
    try:
        candidate = db.query(models.Candidate).filter(models.Candidate.id == candidate_id).first()
        if not candidate:
            return

        # --- Step 1: Resume ---
        try:
            resume_text = parse_real_resume(candidate.resume_link)
            candidate.status = "Resume Parsed"
            db.commit()
        except Exception as e:
            candidate.status = "Failed"
            candidate.error_message = f"Resume Error: {str(e)}"
            db.commit()
            return

        # --- Step 2: GitHub ---
        try:
            github_meta = fetch_real_github_data(candidate.github_profile)
            candidate.github_score      = github_meta["score"]
            candidate.github_top_skills = github_meta["top_skills"]
            candidate.github_commits    = github_meta["commits"]
            candidate.status = "Github Parsed"
            db.commit()
        except Exception as e:
            candidate.status = "Failed"
            candidate.error_message = f"GitHub Error: {str(e)}"
            db.commit()
            return

        # --- Step 3: LLM ---
        try:
            ai_result = call_real_llm_evaluation(resume_text, jd_text)
            candidate.ai_resume_score = ai_result.get("score", 0.0)
            candidate.ai_explanation  = ai_result.get("explanation", "No explanation provided.")
            candidate.status = "LLM Evaluated"
            db.commit()
        except Exception as e:
            candidate.status = "Failed"
            candidate.error_message = f"AI Error: {str(e)}"
            db.commit()
            return

        # --- Step 4: Compute preliminary score & auto-shortlist ---
        # Using equal weights (40/40/20) as defaults for background pipeline decision
        preliminary_score = (
            (candidate.ai_resume_score * 0.40) +
            (candidate.github_score * 0.40) +
            (((candidate.test_la or 0) + (candidate.test_code or 0)) / 2 * 0.20)
        )

        if preliminary_score >= SHORTLIST_THRESHOLD:
            candidate.status = "Shortlisted"
            db.commit()
            # Send test invite email
            test_link = os.getenv("TEST_LINK", "https://your-test-platform-link.com")
            send_shortlist_email(candidate.name, candidate.email, test_link)
        else:
            candidate.status = "Completed"
            db.commit()

    except Exception as global_err:
        if candidate:
            candidate.status = "Failed"
            candidate.error_message = f"Critical Failure: {str(global_err)}"
            db.commit()
    finally:
        db.close()


# ==========================================
# GOOGLE CALENDAR AUTH
# ==========================================

def get_calendar_service():
    """Handles OAuth 2.0 flow for Google Calendar."""
    creds = None
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
    return build('calendar', 'v3', credentials=creds)


# ==========================================
# API ROUTES
# ==========================================

@app.get("/")
def read_root():
    return {"message": "Visl ATS API is running"}


@app.get("/api/candidates")
def get_candidates(db: Session = Depends(database.get_db)):
    candidates = db.query(models.Candidate).all()
    return [
        {
            "id":               c.id,
            "name":             c.name,
            "email":            c.email,
            "status":           c.status,
            "resume_link":      c.resume_link,
            "github_profile":   c.github_profile,
            "github_score":     getattr(c, 'github_score', 0) or 0,
            "github_top_skills":getattr(c, 'github_top_skills', ''),
            "github_commits":   getattr(c, 'github_commits', 0) or 0,
            "ai_resume_score":  getattr(c, 'ai_resume_score', 0) or 0,
            "ai_explanation":   getattr(c, 'ai_explanation', ''),
            "test_la":          getattr(c, 'test_la', 0) or 0,
            "test_code":        getattr(c, 'test_code', 0) or 0,
            "meet_link":        getattr(c, 'meet_link', None),
        }
        for c in candidates
    ]


@app.post("/api/upload-candidates")
async def upload_candidates(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    jd_text: str = Form(...),
    db: Session = Depends(database.get_db)
):
    """Accepts a CSV (output of prep_data.py), inserts candidates, queues pipeline."""
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted.")
    try:
        contents = await file.read()
        df = pd.read_csv(io.BytesIO(contents))
        df.columns = df.columns.str.strip()
        inserted_count = 0

        for _, row in df.iterrows():
            existing = db.query(models.Candidate).filter(
                models.Candidate.email == str(row['Email'])
            ).first()
            if existing:
                continue

            # Handle empty GitHub gracefully
            github = str(row.get('GitHub Profile', ''))
            if github.lower() in ('nan', 'none', ''):
                github = ''

            new_candidate = models.Candidate(
                name           = str(row['Name']),
                email          = str(row['Email']),
                github_profile = github,
                resume_link    = str(row['Resume Link']),
                test_la        = float(row['test_la'])   if 'test_la'   in row and str(row['test_la'])   not in ('nan','') else 0.0,
                test_code      = float(row['test_code']) if 'test_code' in row and str(row['test_code']) not in ('nan','') else 0.0,
                status         = "Pending"
            )
            db.add(new_candidate)
            db.commit()
            db.refresh(new_candidate)
            inserted_count += 1
            background_tasks.add_task(process_candidate_pipeline, new_candidate.id, jd_text)

        return {"message": f"Successfully queued {inserted_count} candidates for evaluation."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/upload-test-results")
async def upload_test_results(
    file: UploadFile = File(...),
    db: Session = Depends(database.get_db)
):
    """
    Second-stage upload: recruiter uploads updated test scores CSV.
    Expected columns: Email, test_la, test_code
    Updates scores for matched candidates and re-evaluates shortlisting.
    """
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted.")
    try:
        contents = await file.read()
        df = pd.read_csv(io.BytesIO(contents))
        df.columns = df.columns.str.strip()

        updated_count = 0
        for _, row in df.iterrows():
            candidate = db.query(models.Candidate).filter(
                models.Candidate.email == str(row['Email'])
            ).first()
            if not candidate:
                continue

            if 'test_la' in row and str(row['test_la']) not in ('nan', ''):
                candidate.test_la = float(row['test_la'])
            if 'test_code' in row and str(row['test_code']) not in ('nan', ''):
                candidate.test_code = float(row['test_code'])

            # Re-evaluate shortlist status based on updated scores
            updated_score = (
                ((candidate.ai_resume_score or 0) * 0.40) +
                ((candidate.github_score or 0) * 0.40) +
                (((candidate.test_la or 0) + (candidate.test_code or 0)) / 2 * 0.20)
            )
            if updated_score >= SHORTLIST_THRESHOLD:
                candidate.status = "Shortlisted"
            
            db.commit()
            updated_count += 1

        return {"message": f"Updated test scores for {updated_count} candidates."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/schedule-interview/{candidate_id}")
def schedule_interview(candidate_id: int, db: Session = Depends(database.get_db)):
    """Creates a Google Calendar event with a Meet link for the selected candidate."""
    candidate = db.query(models.Candidate).filter(models.Candidate.id == candidate_id).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    try:
        service = get_calendar_service()

        tomorrow   = datetime.datetime.now() + datetime.timedelta(days=1)
        start_time = tomorrow.replace(hour=10, minute=0,  second=0, microsecond=0).isoformat()
        end_time   = tomorrow.replace(hour=10, minute=45, second=0, microsecond=0).isoformat()

        event = {
            'summary':     f'Interview: {candidate.name} - Founding AI Engineer',
            'description': 'Automated interview scheduled via Visl ATS.',
            'start':       {'dateTime': start_time, 'timeZone': 'Asia/Kolkata'},
            'end':         {'dateTime': end_time,   'timeZone': 'Asia/Kolkata'},
            'attendees':   [{'email': candidate.email}],
            'conferenceData': {
                'createRequest': {
                    'requestId': f"visl-interview-{candidate.id}-{int(time.time())}",
                    'conferenceSolutionKey': {'type': 'hangoutsMeet'}
                }
            }
        }

        event      = service.events().insert(calendarId='primary', body=event, conferenceDataVersion=1).execute()
        meet_link  = event.get('hangoutLink')

        candidate.meet_link = meet_link
        candidate.status    = "Interview Scheduled"
        db.commit()

        return {"message": "Interview scheduled successfully", "meet_link": meet_link}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to schedule interview: {str(e)}")
