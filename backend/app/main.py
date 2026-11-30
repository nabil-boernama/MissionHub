import logging

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, HTTPException

from app.core.config import get_settings
from app.core.dynamodb import get_missions_table, get_robots_table
from app.modules.missions.execution_router import router as execution_router
from app.modules.missions.report_router import router as reports_router
from app.modules.missions.router import router as missions_router
from app.modules.robots.router import router as robots_router

logger = logging.getLogger(__name__)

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
        "message": f"Welcome to {settings.app_name} API - Robot Mission Orchestration",
    }


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "service": "missionhub-backend",
    }


@app.get("/ready", tags=["Health"])
def readiness_check():
    try:
        tables = [
            get_missions_table(),
            get_robots_table(),
        ]

        for table in tables:
            table.load()

            if table.table_status != "ACTIVE":
                logger.warning(
                    "DynamoDB table %s is not active: %s",
                    table.name,
                    table.table_status,
                )

                raise HTTPException(
                    status_code=503,
                    detail="Application is not ready",
                )

    except (BotoCoreError, ClientError) as exc:
        logger.exception("DynamoDB readiness check failed")

        raise HTTPException(
            status_code=503,
            detail="Application is not ready",
        ) from exc

    return {
        "status": "ready",
        "database": "connected",
    }


app.include_router(missions_router)

app.include_router(robots_router)
app.include_router(execution_router)

app.include_router(reports_router)
