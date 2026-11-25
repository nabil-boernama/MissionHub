from fastapi import FastAPI

app = FastAPI(
    title="MissionHub API",
    description="Cloud-Based Autonomous Robot Mission Orchestration Platform",
    version="0.1.0",
)


@app.get("/", tags=["System"])
def root():
    return {
        "service": "MissionHub",
        "version": "0.1.0",
        "message": "Welcome to MissionHub API",
    }


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "service": "missionhub-backend",
    }
