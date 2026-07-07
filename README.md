# 🤖 AI-Powered Applicant Tracking System (ATS)

An intelligent Applicant Tracking System (ATS) powered by Generative AI that automates resume screening, technical profile analysis, and interview scheduling. Built using a modern decoupled architecture with **FastAPI** and **Streamlit**, this project demonstrates production-level backend design, asynchronous processing, and seamless third-party API integrations.

---

## Features

### 🤖 AI Resume Evaluation
- Analyze resumes using **Groq LLM API**
- Match resumes against job descriptions
- Generate AI-powered candidate scores
- Identify strengths, weaknesses, and missing skills
- Provide recruiter-friendly hiring recommendations

### 💻 GitHub Technical Profiling
- Analyze candidate GitHub profiles using the GitHub REST API
- Extract repositories, languages, and technology stack
- Evaluate coding activity and project consistency
- Generate technical insights for recruiters

### 📅 Automated Interview Scheduling
- Integrate with Google Calendar API
- Automatically create interview events
- Send calendar invitations
- Avoid scheduling conflicts

### 📊 Recruiter Dashboard
- Built using **Streamlit**
- Upload resumes
- View AI-generated evaluations
- Analyze GitHub profiles
- Track candidate status
- Schedule interviews from one interface

### ⚡ Fast & Scalable Backend
- Built with **FastAPI**
- Fully asynchronous API endpoints
- Decoupled frontend and backend architecture
- Easy deployment on cloud platforms

---

# 🏗️ Architecture

```text
                    +----------------------+
                    |   Streamlit Frontend |
                    | Recruiter Dashboard  |
                    +----------+-----------+
                               |
                        REST API Calls
                               |
                               ▼
                    +----------------------+
                    |    FastAPI Backend   |
                    +----------+-----------+
                               |
       ------------------------------------------------
       |                    |                        |
       ▼                    ▼                        ▼
+---------------+   +----------------+   +----------------------+
|   Groq API    |   | GitHub REST API|   | Google Calendar API  |
| Resume Review |   | Profile Review |   | Interview Scheduling |
+---------------+   +----------------+   +----------------------+
```

---

# 🛠️ Tech Stack

| Category | Technology |
|----------|------------|
| Language | Python |
| Frontend | Streamlit |
| Backend | FastAPI |
| ASGI Server | Uvicorn |
| AI | Groq API |
| Technical Profiling | GitHub REST API |
| Scheduling | Google Calendar API |
| Deployment | Railway, Streamlit Community Cloud |
| Environment Variables | python-dotenv |

---

# 📂 Project Structure

```text
ai-ats-project/
│
├── backend/
│   ├── api/
│   ├── services/
│   ├── models/
│   ├── utils/
│   ├── main.py
│   ├── requirements.txt
│   └── .env
│
├── frontend/
│   ├── app.py
│   ├── pages/
│   ├── components/
│   └── requirements.txt
│
├── assets/
│
├── README.md
│
└── .gitignore
```

---

# ⚙️ Installation

## 1. Clone the Repository

```bash
git clone https://github.com/yourusername/ai-ats-project.git

cd ai-ats-project
```

---

## 2. Create a Virtual Environment

### Windows

```bash
python -m venv venv

venv\Scripts\activate
```

### macOS / Linux

```bash
python3 -m venv venv

source venv/bin/activate
```

---

## 3. Install Dependencies

### Backend

```bash
cd backend

pip install -r requirements.txt
```

### Frontend

```bash
cd ../frontend

pip install -r requirements.txt
```

---

# 🔑 Environment Variables

Create a `.env` file inside the backend folder.

```env
GROQ_API_KEY=your_groq_api_key

GITHUB_TOKEN=your_github_token

GOOGLE_CREDENTIALS_PATH=credentials.json

BACKEND_URL=http://localhost:8000
```

---

# ▶️ Running the Application

## Start FastAPI Backend

```bash
cd backend

uvicorn main:app --reload
```

Backend will be available at

```
http://localhost:8000
```

---

## Start Streamlit Frontend

```bash
cd frontend

streamlit run app.py
```

Frontend will be available at

```
http://localhost:8501
```

---

# 🔄 Workflow

```text
Recruiter Uploads Resume
            │
            ▼
     AI Resume Evaluation
        (Groq API)
            │
            ▼
 Candidate Match & Scoring
            │
            ▼
 GitHub Profile Analysis
            │
            ▼
 Technical Insights
            │
            ▼
Recruiter Reviews Candidate
            │
            ▼
 Interview Scheduled
 (Google Calendar API)
```

---

# 📸 Screenshots

> Add screenshots of your application here.

### Dashboard

```
assets/dashboard.png
```

### Resume Evaluation

```
assets/resume-analysis.png
```

### GitHub Analysis

```
assets/github-analysis.png
```

### Interview Scheduling

```
assets/calendar.png
```

---

# 🌟 Future Improvements

- Authentication & Role-Based Access Control
- Resume OCR Support
- Candidate Ranking Dashboard
- Email Notifications
- PostgreSQL Database Integration
- Docker Support
- Kubernetes Deployment
- Redis Queue for Background Jobs
- Multi-Agent AI Pipeline
- Analytics Dashboard

---

# 🤝 Contributing

Contributions are welcome!

1. Fork the repository
2. Create your feature branch

```bash
git checkout -b feature/new-feature
```

3. Commit your changes

```bash
git commit -m "Add new feature"
```

4. Push to the branch

```bash
git push origin feature/new-feature
```

5. Open a Pull Request

---

# 📄 License

This project is licensed under the MIT License.

---

# 👨‍💻 Author

Priyal Kukreja
