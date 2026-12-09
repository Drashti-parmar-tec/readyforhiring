from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers.auth import router as auth_router
from app.routers.career import router as career_router
from app.routers.chat import router as chat_router
from app.routers.courses import router as courses_router
from app.routers.dashboard import router as dashboard_router
from app.routers.interview import router as interview_router
from app.routers.resume import router as resume_router

settings = get_settings()

allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:5175",
    "http://127.0.0.1:5175",
    # VS Code Dev Tunnel used to share the frontend for testing.
    "https://w8z8j3rg-5173.inc1.devtunnels.ms",
]

if settings.FRONTEND_URL:
    allowed_origins.append(settings.FRONTEND_URL.rstrip("/"))

# Remove duplicate origins while preserving their order.
allowed_origins = list(dict.fromkeys(allowed_origins))

app = FastAPI(
    title="ReadyForHiring API",
    description="AI-powered career preparation platform",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(career_router)
app.include_router(chat_router)
app.include_router(courses_router)
app.include_router(interview_router)
app.include_router(dashboard_router)
app.include_router(resume_router)


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "ok"}
