from sqlalchemy import Column, Integer, String, Float, Text
from .database import Base

class Candidate(Base):
    __tablename__ = "candidates"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    email = Column(String, unique=True, index=True)
    
    # Status Lifecycle
    status = Column(String, default="Pending") # Pending, Resume Parsed, Github Parsed, LLM Evaluated, Completed, Failed
    error_message = Column(Text, nullable=True)

    # Raw Upload Data
    resume_link = Column(String)
    github_profile = Column(String)
    
    # Normalized Test Scores (0-100)
    test_la = Column(Float, nullable=True)
    test_code = Column(Float, nullable=True)

    # GitHub Evaluation
    github_score = Column(Float, nullable=True)
    github_top_skills = Column(String, nullable=True) # Stored as comma-separated string
    github_commits = Column(Integer, nullable=True)

    # AI Evaluation
    ai_resume_score = Column(Float, nullable=True)
    ai_explanation = Column(Text, nullable=True)