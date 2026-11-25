from fastapi import FastAPI

from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=f"{settings.app_name} API",
    description="Cloud-Based Autonomous Robot Mission Orchestration Platform",
    version=settings.app_version,
    debug=settings.app_debug,
)


@app.get("/", tags=["System"])
def root():
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "message": f"Welcome to {settings.app_name} API",
    }


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "service": "missionhub-backend",
    }
