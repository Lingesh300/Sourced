"""Sourced API entry point."""
import os

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
from .supabase_api import request_project
from .documents import router as document_router
from .intake import router as intake_router
from .projects import router as project_router
from .jobs import router as job_router
from .resume import router as resume_router

from .interview import router as interview_router
app = FastAPI(title="Sourced", version="0.1.0")
app.include_router(document_router)
app.include_router(intake_router)
app.include_router(project_router)
app.include_router(job_router)
app.include_router(resume_router)
from .membership import router as membership_router
app.include_router(membership_router)
app.include_router(interview_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")],
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "applicant", "status": "ok"}


@app.get("/health/db")
def database_health() -> dict[str, str]:
    if request_project("/rest/v1/rpc/applicant_health", post=True) is not True:
        raise HTTPException(503, "Database check failed.")
    return {"database": "ok"}


@app.get("/api/v1/me")
def account(credentials: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False))):
    if credentials is None:
        raise HTTPException(401, "Please sign in.")
    user = request_project("/auth/v1/user", token=credentials.credentials)
    if not isinstance(user, dict) or not user.get("id"):
        raise HTTPException(401, "Please sign in again.")
    return {"id": user["id"], "email": user.get("email")}

