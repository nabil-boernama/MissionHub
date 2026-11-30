from uuid import UUID

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, HTTPException

from app.core.dynamodb import get_missions_table
from app.modules.missions.models import MissionStatus
from app.modules.missions.reports import MissionReportService
from app.modules.missions.repository import MissionRepository

router = APIRouter(
    prefix="/missions",
    tags=["Mission Reports"],
)


def get_finished_mission(mission_id: UUID):
    mission = MissionRepository(get_missions_table()).get(mission_id)

    if mission is None:
        raise HTTPException(404, "Mission not found")

    if mission.status not in {
        MissionStatus.COMPLETED,
        MissionStatus.FAILED,
    }:
        raise HTTPException(
            409,
            "Mission execution has not finished",
        )

    return mission


@router.get("/{mission_id}/report")
def download_report(mission_id: UUID):
    mission = get_finished_mission(mission_id)

    try:
        return MissionReportService().download(mission)

    except ClientError as exc:
        code = exc.response["Error"]["Code"]

        if code in {"NoSuchKey", "404", "NotFound"}:
            raise HTTPException(
                404,
                "Report not found. Generate it first.",
            ) from exc

        raise HTTPException(
            503,
            "Report storage is unavailable",
        ) from exc

    except BotoCoreError as exc:
        raise HTTPException(
            503,
            "Report storage is unavailable",
        ) from exc


@router.post("/{mission_id}/report")
def generate_report(mission_id: UUID):
    mission = get_finished_mission(mission_id)

    try:
        return MissionReportService().save(mission)

    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(
            503,
            "Could not store mission report",
        ) from exc
