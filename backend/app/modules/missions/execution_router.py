from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.core.dynamodb import (
    get_missions_table,
    get_robots_table,
)
from app.modules.missions.exceptions import (
    MissionConflictError,
    MissionNotFoundError,
)
from app.modules.missions.orchestration import MissionOrchestrator
from app.modules.missions.reports import MissionReportService
from app.modules.missions.repository import MissionRepository
from app.modules.missions.schemas import (
    MissionAssign,
    MissionExecution,
    MissionProgress,
    MissionResponse,
    MissionResult,
)
from app.modules.robots.repository import RobotRepository
from app.modules.robots.schemas import RobotResponse

router = APIRouter(
    prefix="/missions",
    tags=["Mission Execution"],
)


def transition(*args, **kwargs):
    orchestrator = MissionOrchestrator(get_missions_table())

    try:
        return orchestrator.transition(*args, **kwargs)

    except MissionNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc

    except MissionConflictError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post(
    "/{mission_id}/assign",
    response_model=MissionResponse,
)
def assign_mission(mission_id: UUID, data: MissionAssign):
    robot = RobotRepository(get_robots_table()).get(data.robot_id)

    if robot is None:
        raise HTTPException(404, "Robot not found")

    if RobotResponse.from_robot(robot).status != "online":
        raise HTTPException(409, "Robot is offline")

    mission = MissionRepository(get_missions_table()).get(mission_id)

    if mission is None:
        raise HTTPException(404, "Mission not found")

    if mission.mission_type not in robot.capabilities:
        raise HTTPException(
            409,
            "Robot does not support this mission type",
        )

    return transition(
        mission_id,
        expected_status="pending",
        changes={
            "status": "assigned",
            "assigned_robot_id": data.robot_id,
            "current_stage": "Waiting for robot",
            "progress": 0,
        },
    )


@router.post(
    "/{mission_id}/start",
    response_model=MissionResponse,
)
def start_mission(mission_id: UUID, data: MissionExecution):
    return transition(
        mission_id,
        expected_status="assigned",
        robot_id=data.robot_id,
        changes={
            "status": "running",
            "started_at": datetime.now(UTC).isoformat(),
            "current_stage": "Starting execution",
        },
    )


@router.post(
    "/{mission_id}/progress",
    response_model=MissionResponse,
)
def update_progress(mission_id: UUID, data: MissionProgress):
    return transition(
        mission_id,
        expected_status="running",
        robot_id=data.robot_id,
        minimum_progress=data.progress,
        changes={
            "progress": data.progress,
            "current_stage": data.current_stage,
        },
    )


@router.post(
    "/{mission_id}/complete",
    response_model=MissionResponse,
)
def complete_mission(mission_id: UUID, data: MissionResult):
    mission = transition(
        mission_id,
        expected_status="running",
        robot_id=data.robot_id,
        changes={
            "status": "completed",
            "progress": 100,
            "current_stage": "Mission completed",
            "completed_at": datetime.now(UTC).isoformat(),
            "result": data.result,
        },
    )

    MissionReportService().save_safely(mission)
    return mission


@router.post(
    "/{mission_id}/fail",
    response_model=MissionResponse,
)
def fail_mission(mission_id: UUID, data: MissionResult):
    mission = transition(
        mission_id,
        expected_status="running",
        robot_id=data.robot_id,
        changes={
            "status": "failed",
            "current_stage": "Mission failed",
            "completed_at": datetime.now(UTC).isoformat(),
            "result": data.result,
        },
    )

    MissionReportService().save_safely(mission)
    return mission
