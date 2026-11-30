from fastapi import APIRouter, HTTPException

from app.core.dynamodb import (
    get_missions_table,
    get_robots_table,
)
from app.modules.missions.models import MissionStatus
from app.modules.missions.repository import MissionRepository
from app.modules.missions.schemas import MissionResponse
from app.modules.robots.repository import RobotRepository
from app.modules.robots.schemas import (
    RobotHeartbeat,
    RobotRegister,
    RobotResponse,
)

router = APIRouter(
    prefix="/robots",
    tags=["Robots"],
)


@router.post("", response_model=RobotResponse)
def register_robot(data: RobotRegister):
    repository = RobotRepository(get_robots_table())
    robot = repository.register(data)
    return RobotResponse.from_robot(robot)


@router.get("", response_model=list[RobotResponse])
def list_robots():
    repository = RobotRepository(get_robots_table())

    return [RobotResponse.from_robot(robot) for robot in repository.list_all()]


@router.get("/{robot_id}", response_model=RobotResponse)
def get_robot(robot_id: str):
    repository = RobotRepository(get_robots_table())
    robot = repository.get(robot_id)

    if robot is None:
        raise HTTPException(404, "Robot not found")

    return RobotResponse.from_robot(robot)


@router.post(
    "/{robot_id}/heartbeat",
    response_model=RobotResponse,
)
def heartbeat(robot_id: str, data: RobotHeartbeat):
    repository = RobotRepository(get_robots_table())

    robot = repository.heartbeat(
        robot_id,
        data.battery_level,
    )

    if robot is None:
        raise HTTPException(404, "Robot not found")

    return RobotResponse.from_robot(robot)


@router.get(
    "/{robot_id}/mission",
    response_model=MissionResponse | None,
)
def get_assigned_mission(robot_id: str):
    robots = RobotRepository(get_robots_table())

    if robots.get(robot_id) is None:
        raise HTTPException(404, "Robot not found")

    missions = MissionRepository(get_missions_table()).list_all()

    active = [
        mission
        for mission in missions
        if mission.assigned_robot_id == robot_id
        and mission.status
        in {
            MissionStatus.ASSIGNED,
            MissionStatus.RUNNING,
        }
    ]

    if not active:
        return None

    active.sort(
        key=lambda mission: (
            mission.status != MissionStatus.RUNNING,
            -int(mission.priority),
            mission.created_at,
        )
    )

    return active[0]
