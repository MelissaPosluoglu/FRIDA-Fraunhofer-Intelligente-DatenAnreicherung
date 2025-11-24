from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, HTTPException, status
from sqlmodel import SQLModel, Session, select

from app.config import settings
from app.auth.hashing import hash_password
from app.routes import login, user, scraper
from app.routes.extract import router as extract_router
from app.routes.chat import router as chat_router
from app.routes.jobs import router as jobs_router   # Jobs router
from app.routes.fda_scraper_route import router as fda_router  # FDA router
from app.routes.medtech_sites import router as medtech_sites_router  # ⬅️ NEU: dein Medtech-Sites Router
from app.routes.media import router as media_router

from app.database.postgres import engine
from app.models.user_model import Role, User
from app.scheduler.scheduler_db import job_scheduler
from app.database.minio import test_minio_connection


from app.seeds.medtech_seeds import seed_medtech_sites  # noqa: F401

# ─── LIFESPAN HANDLER ────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for app startup and shutdown.
    Handles:
    1) Creating tables
    2) Ensuring a default admin user exists
    3) Seeding medtech sites
    4) Starting and shutting down the job scheduler
    """
    # 1) Create all database tables
    SQLModel.metadata.create_all(engine)

    # 2) Ensure a default admin user exists
    with Session(engine) as session:
        stmt = select(User)
        existing_user = session.exec(stmt).first()
        if not existing_user:
            admin = User(
                username=settings.ADMIN_USERNAME,
                hashed_password=hash_password(settings.ADMIN_PASSWORD),
                role=Role.admin
            )
            session.add(admin)
            session.commit()
            print(f"🔧 Created default admin user: {settings.ADMIN_USERNAME}")
        else:
            print(f"🔧 Default admin user already exists: {settings.ADMIN_USERNAME}")
    # Seed medtech sites
    seed_medtech_sites(session)
    # 3) Start scheduler
    try:
        job_scheduler.load_and_start()
    except Exception as e:
        print(f"Failed to start scheduler: {e}")

    yield

    # Shutdown scheduler gracefully
    try:
        job_scheduler.scheduler.shutdown()
    except Exception as e:
        print(f"Error shutting down scheduler: {e}")

# ─── FASTAPI APP CONFIG ──────────────────────────────────────────────────────────
app = FastAPI(
    title="FRIDA",
    version="1.0.0",
    description="""Data Extraction Application""",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
    swagger_ui_parameters={"requestCredentials": "include"},
)

# ─── CORS CONFIG ─────────────────────────────────────────────────────────────────
origins = [
    "http://localhost:5173",
    "http://host.docker.internal:5173",
    "http://frontend:5173",
    "http://10.36.94.36:5173",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── HEALTH CHECKS ──────────────────────────────────────────────────────────────
@app.get("/minio-test", summary="MinIO Connection Test", tags=["Database Test"])
def minio_test():
    """Check if the MinIO object storage connection works."""
    return test_minio_connection()


@app.get("/llm-config-test")
def get_llm_config():
    """Return current LLM configuration (env, host, model)."""
    return {
        "env": settings.Config.env_file,
        "use_ollama": getattr(settings, "USE_OLLAMA", False),
        "ollama_host": settings.OLLAMA_HOST,
        "ollama_model": settings.OLLAMA_MODEL,
        "ollama_model_agent": getattr(settings, "OLLAMA_MODEL_AGENT", None),
        "azure_model_browser_use": getattr(settings, "AZURE_MODEL_BROWSER_USE", None),
    }

# ─── ROUTERS ─────────────────────────────────────────────────────────────────────
app.include_router(login.router)
app.include_router(user.router)
app.include_router(scraper.router)
app.include_router(extract_router)
app.include_router(chat_router)
app.include_router(media_router)

# FDA endpoints under /api
app.include_router(
    fda_router,
    prefix="/api",
    tags=["fda"]
)

# Jobs endpoints under /api
app.include_router(
    jobs_router,
    prefix="/api",
    tags=["jobs"]
)

# Medtech-Sites endpoints under /api
app.include_router(
    medtech_sites_router,
    prefix="/api",
    tags=["medtech-sites"]
)

# ─── SCHEDULER STATUS ────────────────────────────────────────────────────────────
@app.get("/scheduler-status", summary="Scheduler Status", tags=["Scheduler"])
def scheduler_status():
    """
    Return scheduler state:
    - Whether it's running
    - List of jobs with next run times
    """
    try:
        status_payload = {
            "running": job_scheduler.scheduler.running,
            "jobs": [
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run": str(job.next_run_time) if job.next_run_time else None
                }
                for job in job_scheduler.scheduler.get_jobs()
            ]
        }
        return status_payload
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get scheduler status: {str(e)}"
        )


# ─── ROOT ENDPOINT ──────────────────────────────────────────────────────────────
@app.get("/", summary="Root Health Check", tags=["Root"])
async def root():
    return {"message": "Hello, World"}
