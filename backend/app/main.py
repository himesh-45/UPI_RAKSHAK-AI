import datetime
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .database import engine, Base, SessionLocal
from .models.db_models import User
from .core.auth import get_password_hash
from .core.security import rate_limiter

def init_admin():
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.email == settings.ADMIN_EMAIL).first()
        if not admin:
            admin = User(
                email=settings.ADMIN_EMAIL,
                hashed_password=get_password_hash(settings.ADMIN_PASSWORD)
            )
            db.add(admin)
            db.commit()
        else:
            admin.hashed_password = get_password_hash(settings.ADMIN_PASSWORD)
            db.commit()
    finally:
        db.close()

# Create DB tables & seed admin user
Base.metadata.create_all(bind=engine)
init_admin()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Multilingual Evidence-Based Digital-Payment Scam Detection & Prevention Platform",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    # The built frontend is same-origin; only other origins need listing
    allow_origins=[o.strip() for o in settings.ALLOWED_ORIGINS.split(",") if o.strip()],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def on_startup():
    init_admin()
    # Render's free plan wipes the database on every restart. Put the labelled demo rows
    # back so the "Simulated demo data" view is never empty (live data is not touched).
    try:
        from .scripts.seed_db import seed_database
        seed_database()
    except Exception as exc:  # the app must still start if seeding fails
        print(f"Demo data seeding skipped: {exc}")
    from .channels.telegram import start_telegram_background_tasks
    await start_telegram_background_tasks()

@app.on_event("shutdown")
async def on_shutdown():
    from .channels.telegram import stop_telegram_background_tasks
    await stop_telegram_background_tasks()

@app.get("/api/health", tags=["Health"])
def health_check():
    from .detectors.nlp_classifier import nlp_classifier
    from .detectors.ocr_pipeline import ocr_pipeline
    from .detectors.url_scanner import url_scanner
    from .rag.retriever import rag_retriever
    from .channels.telegram import get_telegram_info

    return {
        "status": "ok",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "offline_ready": True,
        "engines": {
            "nlp_loaded": nlp_classifier.model is not None,
            "ocr_available": ocr_pipeline.ocr_available,
            "ocr_engine": ocr_pipeline.ocr_engine,
            "url_brands_indexed": len(url_scanner.all_legitimate_domains),
            "rag_knowledge_entries": len(rag_retriever.chunks)
        },
        "channels": {
            "telegram": get_telegram_info()
        },
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z"
    }

from .routes import analyze, assistant, report, dashboard, history, auth, study, reputation, admin
from .channels.telegram import router as telegram_router
from .database import get_db

@app.post("/api/feedback", response_model=analyze.UserFeedbackResponse, tags=["Threat Analysis"], dependencies=[Depends(rate_limiter)])
def api_feedback_alias(req: analyze.UserFeedbackRequest, db: SessionLocal = Depends(get_db)):
    return analyze.submit_feedback(req, db)

# Include Routers
app.include_router(analyze.router, prefix=settings.API_PREFIX)
app.include_router(assistant.router, prefix=settings.API_PREFIX)
app.include_router(report.router, prefix=settings.API_PREFIX)
app.include_router(dashboard.router, prefix=settings.API_PREFIX)
app.include_router(history.router, prefix=settings.API_PREFIX)
app.include_router(auth.router, prefix=settings.API_PREFIX)
app.include_router(study.router, prefix=settings.API_PREFIX)
app.include_router(reputation.router, prefix=settings.API_PREFIX)
app.include_router(admin.router, prefix=settings.API_PREFIX)
app.include_router(telegram_router, prefix=settings.API_PREFIX)

# Serve production frontend if frontend/dist exists
import os
_FRONTEND_DIST = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "frontend",
    "dist"
)
if os.path.exists(_FRONTEND_DIST):
    from fastapi.staticfiles import StaticFiles
    from starlette.responses import FileResponse

    _assets_dir = os.path.join(_FRONTEND_DIST, "assets")
    if os.path.exists(_assets_dir):
        app.mount("/assets", StaticFiles(directory=_assets_dir), name="static_assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa_frontend(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="API route not found")
        target = os.path.join(_FRONTEND_DIST, full_path)
        if full_path and os.path.exists(target) and os.path.isfile(target):
            return FileResponse(target)
        index_file = os.path.join(_FRONTEND_DIST, "index.html")
        if os.path.exists(index_file):
            return FileResponse(index_file)
        return {"error": "Frontend build not found"}
