import json
import sys
from pathlib import Path
from urllib.error import URLError

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool

ROOT_DIR = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT_DIR / "ros2_ws/src/missionhub_agent"),
)

from missionhub_agent.cloud_client import APIError, MissionHubClient


app = FastAPI(
    title="MissionHub Dashboard Proxy",
    docs_url=None,
    redoc_url=None,
)

client = MissionHubClient()


@app.get("/connection")
def connection():
    return {
        "mode": client.mode,
    }


@app.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PATCH", "DELETE"],
)
async def proxy(path: str, request: Request):
    root = path.split("/")[0]

    if root not in {"missions", "robots", "health", "ready"}:
        raise HTTPException(404, "Endpoint not allowed")

    if any(part in {".", ".."} for part in path.split("/")):
        raise HTTPException(400, "Invalid path")

    payload = None

    if request.method in {"POST", "PATCH"}:
        body = await request.body()

        if body:
            try:
                payload = json.loads(body)
            except ValueError as exc:
                raise HTTPException(400, "Invalid JSON") from exc

    try:
        result = await run_in_threadpool(
            client.request,
            request.method,
            f"/{path}",
            payload,
        )

    except APIError as exc:
        raise HTTPException(
            exc.status_code,
            str(exc),
        ) from exc

    except (URLError, TimeoutError) as exc:
        raise HTTPException(
            502,
            "MissionHub backend is unavailable",
        ) from exc

    if request.method == "DELETE":
        return Response(status_code=204)

    status_code = (
        201
        if request.method == "POST" and path == "missions"
        else 200
    )

    return Response(
        content=json.dumps(result),
        media_type="application/json",
        status_code=status_code,
    )


if __name__ == "__main__":
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8002,
    )
