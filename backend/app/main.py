import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.demo_seed import ensure_demo_accounts
from app.database import SessionLocal, engine
from app.database import Base
from app.routers import admin, auth, chat, courses, files, groups, learning, personal, progress, users

app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if os.getenv("SEED_DEMO") == "1": ensure_demo_accounts(db)
        db.commit()
    finally:
        db.close()


app.include_router(auth.router)
app.include_router(users.router)
app.include_router(files.router)
app.include_router(admin.router)
app.include_router(courses.router)
app.include_router(groups.router)
app.include_router(learning.router)
app.include_router(personal.router)
app.include_router(chat.router)
app.include_router(progress.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "ai": "configured" if settings.gemini_api_key else "not-configured"}
