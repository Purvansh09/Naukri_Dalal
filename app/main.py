from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auth, jobs, applications, approvals, followup, analytics, billing, resumes
from app.services.scheduler import start_scheduler

app = FastAPI(title="JobAgent API", version="1.0.0", docs_url="/docs")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(jobs.router, prefix="/jobs", tags=["jobs"])
app.include_router(applications.router, prefix="/applications", tags=["applications"])
app.include_router(approvals.router, prefix="/approvals", tags=["approvals"])
app.include_router(followup.router, prefix="/followups", tags=["followups"])
app.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
app.include_router(billing.router, prefix="/billing", tags=["billing"])
app.include_router(resumes.router, prefix="/resumes", tags=["resumes"])


@app.on_event("startup")
async def startup():
    start_scheduler()


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}
